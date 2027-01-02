"""FastAPI backend for GatiMetric — carbon estimation, advisor, fleet auditor, auth & reports."""

from __future__ import annotations

import io
import logging
import os
import re
import sqlite3
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Any

import pandas as pd
from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from carbon_predictor.advisor import (
    audit_fleet_csv,
    compare_vehicles_india,
    list_reference_catalog,
)
from carbon_predictor.auth import (
    clear_session_cookie,
    create_access_token,
    get_current_user,
    hash_password,
    set_session_cookie,
    verify_password,
)
from carbon_predictor.config import (
    ALLOWED_PLOT_NAMES,
    METADATA_PATH,
    MODEL_BUNDLE_PATH,
    PLOTS_DIR,
    SAMPLE_FLEET_PATH,
    load_india_factors,
)
from carbon_predictor.db import (
    DuplicateEmailError,
    check_db_ready,
    create_user,
    delete_audit,
    delete_comparison,
    get_audit,
    get_audit_trends,
    get_comparison,
    get_user_by_email,
    init_db,
    list_audits,
    list_comparisons,
    save_audit,
    save_comparison,
)
from carbon_predictor.predict import CarbonEstimator
from carbon_predictor.reports import generate_comparison_pdf, generate_fleet_audit_pdf
from carbon_predictor.schemas import (
    BuyerCompareRequest,
    LoginRequest,
    PredictionResponse,
    RegisterRequest,
    SaveAuditRequest,
    SaveComparisonRequest,
    UserPublic,
    VehicleSpecInput,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("gatimetric_api")

_estimator: CarbonEstimator | None = None
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _is_synthetic_guard_enabled() -> bool:
    require_real = os.getenv("REQUIRE_REAL_DATA", "").strip().lower() in ("1", "true", "yes")
    is_prod = os.getenv("APP_ENV", "").strip().lower() in ("prod", "production")
    allow_synth = os.getenv("ALLOW_SYNTHETIC_MODEL", "").strip().lower() in ("1", "true", "yes")
    return require_real or (is_prod and not allow_synth)


def validate_loaded_model_source(metadata: dict[str, Any]) -> None:
    """Refuse unintended synthetic_fallback artifacts in production."""
    if _is_synthetic_guard_enabled() and metadata.get("data_source") == "synthetic_fallback":
        raise RuntimeError(
            "Production startup guard refused synthetic_fallback model. "
            "Train on real NRCan data or set ALLOW_SYNTHETIC_MODEL=true explicitly."
        )


def get_estimator() -> CarbonEstimator:
    global _estimator
    if _estimator is None:
        if not MODEL_BUNDLE_PATH.exists() or not METADATA_PATH.exists():
            raise HTTPException(
                status_code=503,
                detail="Model artifacts missing. Run `python -m carbon_predictor.train` first.",
            )
        est = CarbonEstimator(MODEL_BUNDLE_PATH, METADATA_PATH)
        validate_loaded_model_source(est.metadata)
        _estimator = est
    return _estimator


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    logger.info("Initialized SQLAlchemy workspace database.")
    try:
        est = get_estimator()
        logger.info(
            "Loaded CarbonEstimator (%s, data_source=%s) and cached SHAP TreeExplainer.",
            est.model_name,
            est.metadata.get("data_source", "unknown"),
        )
    except HTTPException:
        logger.warning(
            "Model bundle not present at startup; /predict will return 503 until trained."
        )
    yield


app = FastAPI(
    title="GatiMetric API — India Vehicle Carbon Intelligence",
    description=(
        "Physics + spec-only ML estimator with conformalized ~90% intervals, CEA v22.0 FY 2025–26 "
        "grid-aware EV accounting, 2W/3W/LCV India GHG Program factors, buyer break-even advisor, "
        "fleet CSV auditor with drift diagnostics, and ESG PDF reporting."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

allowed_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000",
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in allowed_origins if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Lightweight pure-Python per-IP sliding-window rate limiter (no Redis required).
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_RATE_LIMIT_RULES: list[tuple[str, int, int]] = [
    ("/auth/", 20, 60),
    ("/audit", 15, 60),
    ("/predict", 60, 60),
    ("/compare", 60, 60),
]
_MAX_RATE_BUCKETS = 4096
_MAX_AUDIT_ROWS = 5000
_MAX_AUDIT_COLS = 50
_MAX_CELL_CHARS = 256
_LAST_CLEANUP_TS = 0.0


def reset_rate_limiter() -> None:
    global _LAST_CLEANUP_TS
    _RATE_BUCKETS.clear()
    _LAST_CLEANUP_TS = 0.0


def _resolve_client_ip(request: Request) -> str:
    """Trust X-Forwarded-For only from configured proxies (prevents IP spoofing)."""
    direct_host = request.client.host if request.client else "unknown"
    trust_all = os.getenv("TRUST_PROXY_HEADERS", "").strip().lower() in ("1", "true", "yes")
    trusted_proxies = {
        p.strip() for p in os.getenv("TRUSTED_PROXIES", "").split(",") if p.strip()
    }
    if trust_all or direct_host in trusted_proxies:
        fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if fwd:
            return fwd
    return direct_host


def _evict_stale_buckets(now: float, max_window_s: int = 60) -> None:
    global _LAST_CLEANUP_TS
    if now - _LAST_CLEANUP_TS < 30.0 and len(_RATE_BUCKETS) < _MAX_RATE_BUCKETS:
        return
    _LAST_CLEANUP_TS = now
    stale_keys = [
        k for k, dq in _RATE_BUCKETS.items() if not dq or (now - dq[-1] > max_window_s)
    ]
    for k in stale_keys:
        _RATE_BUCKETS.pop(k, None)
    # Hard bound if flooded with unique IPs inside one window.
    if len(_RATE_BUCKETS) > _MAX_RATE_BUCKETS:
        overflow = len(_RATE_BUCKETS) - _MAX_RATE_BUCKETS
        for k in list(_RATE_BUCKETS.keys())[:overflow]:
            _RATE_BUCKETS.pop(k, None)


@app.middleware("http")
async def rate_limit_and_latency(request: Request, call_next):
    enabled = os.getenv("RATE_LIMIT_ENABLED", "true").strip().lower() not in ("0", "false", "no")
    path = request.url.path
    if enabled and request.method != "OPTIONS":
        for prefix, limit, window_s in _RATE_LIMIT_RULES:
            if path.startswith(prefix):
                now = time.monotonic()
                _evict_stale_buckets(now, window_s)
                client_ip = _resolve_client_ip(request)
                key = f"{client_ip}:{prefix}"
                bucket = _RATE_BUCKETS[key]
                while bucket and now - bucket[0] > window_s:
                    bucket.popleft()
                if len(bucket) >= limit:
                    retry_after = max(1, int(window_s - (now - bucket[0])))
                    return JSONResponse(
                        status_code=429,
                        content={"detail": "Too many requests. Please slow down and try again."},
                        headers={"Retry-After": str(retry_after)},
                    )
                bucket.append(now)
                break

    t0 = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
    return response


def _build_price_overrides(
    petrol_price_inr: float | None,
    diesel_price_inr: float | None,
    cng_price_inr: float | None,
    electricity_price_inr: float | None,
) -> dict[str, float]:
    out: dict[str, float] = {}
    if petrol_price_inr is not None and petrol_price_inr > 0:
        out["petrol_per_l"] = petrol_price_inr
    if diesel_price_inr is not None and diesel_price_inr > 0:
        out["diesel_per_l"] = diesel_price_inr
    if cng_price_inr is not None and cng_price_inr > 0:
        out["cng_per_kg"] = cng_price_inr
    if electricity_price_inr is not None and electricity_price_inr > 0:
        out["electricity_per_kwh"] = electricity_price_inr
    return out


def _safe_filename(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", raw.strip()).strip("_").lower()
    return cleaned[:48] or "gatimetric_report"


@app.get("/health")
def health() -> dict[str, Any]:
    loaded = MODEL_BUNDLE_PATH.exists() and METADATA_PATH.exists()
    model_ready = False
    data_source = "missing"
    if loaded:
        try:
            data_source = str(get_estimator().metadata.get("data_source", "unknown"))
            model_ready = True
        except Exception:
            data_source = "unavailable"
    db_ready = check_db_ready()
    factors = load_india_factors()
    grid_cfg = factors["grid_intensity_gco2_per_kwh"]
    default_key = grid_cfg["default_preset"]
    return {
        "status": "ok" if (model_ready and db_ready) else "degraded",
        "brand": "GatiMetric",
        "model_ready": model_ready,
        "data_source": data_source,
        "database_ready": db_ready,
        "version": "2.0.0",
        "default_grid_preset": default_key,
        "default_grid_gco2_per_kwh": float(grid_cfg["presets"][default_key]["gco2_per_kwh"]),
    }


@app.get("/ready")
def ready() -> JSONResponse:
    """Strict readiness probe returning 503 if model or DB is unavailable."""
    h = health()
    code = 200 if (h["model_ready"] and h["database_ready"]) else 503
    return JSONResponse(status_code=code, content=h)


@app.get("/factors")
def get_factors() -> dict[str, Any]:
    return load_india_factors()


@app.get("/catalog")
def get_catalog(
    segment: str | None = Query(default=None),
    fuel_type: str | None = Query(default=None),
    q: str | None = Query(default=None),
) -> dict[str, Any]:
    return list_reference_catalog(segment=segment, fuel_type=fuel_type, q=q)


@app.get("/model-info")
def model_info() -> dict[str, Any]:
    est = get_estimator()
    return est.metadata


@app.get("/model-plots/{plot_name}")
def get_model_plot(plot_name: str):
    if plot_name not in ALLOWED_PLOT_NAMES:
        raise HTTPException(status_code=404, detail="Requested diagnostic plot not found.")
    plot_path = PLOTS_DIR / plot_name
    if not plot_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Plot not generated yet. Run `python -m carbon_predictor.evaluate`.",
        )
    return FileResponse(plot_path, media_type="image/png")


@app.post("/predict", response_model=PredictionResponse)
def predict(spec: VehicleSpecInput) -> PredictionResponse:
    est = get_estimator()
    try:
        return est.predict(spec, include_explanations=True)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/compare")
def compare(req: BuyerCompareRequest) -> dict[str, Any]:
    try:
        return compare_vehicles_india(req)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/audit/sample")
def audit_sample_fleet(
    driving_profile: str = "city_india_traffic",
    grid_preset: str = "india_national_fy25_26",
    custom_grid_gco2_per_kwh: float | None = None,
    include_wtt: bool = True,
    include_td_loss: bool = False,
    petrol_price_inr: float | None = None,
    diesel_price_inr: float | None = None,
    cng_price_inr: float | None = None,
    electricity_price_inr: float | None = None,
) -> dict[str, Any]:
    est = get_estimator()
    try:
        df = pd.read_csv(SAMPLE_FLEET_PATH)
        return audit_fleet_csv(
            df,
            est,
            driving_profile=driving_profile,
            grid_preset=grid_preset,
            custom_grid_gco2_per_kwh=custom_grid_gco2_per_kwh,
            include_wtt=include_wtt,
            include_td_loss=include_td_loss,
            prices=_build_price_overrides(
                petrol_price_inr, diesel_price_inr, cng_price_inr, electricity_price_inr
            ),
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="Sample fleet CSV not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Sample fleet audit failed")
        raise HTTPException(status_code=500, detail=f"Sample audit failed: {exc}") from exc


@app.post("/audit")
async def audit_fleet(
    file: UploadFile = File(...),
    driving_profile: str = Form("city_india_traffic"),
    grid_preset: str = Form("india_national_fy25_26"),
    custom_grid_gco2_per_kwh: float | None = Form(None),
    include_wtt: bool = Form(True),
    include_td_loss: bool = Form(False),
    petrol_price_inr: float | None = Form(None),
    diesel_price_inr: float | None = Form(None),
    cng_price_inr: float | None = Form(None),
    electricity_price_inr: float | None = Form(None),
) -> JSONResponse:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a valid .csv file.")
    raw_bytes = await file.read()
    if len(raw_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="CSV exceeds 10 MB upload limit.")
    try:
        df = pd.read_csv(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to parse CSV: {exc}") from exc
    if df.empty:
        raise HTTPException(status_code=400, detail="Uploaded CSV contains no rows.")
    if len(df.columns) > _MAX_AUDIT_COLS:
        raise HTTPException(
            status_code=413, detail=f"CSV exceeds maximum column limit ({_MAX_AUDIT_COLS})."
        )
    if len(df) > _MAX_AUDIT_ROWS:
        raise HTTPException(
            status_code=413, detail=f"CSV exceeds maximum row limit ({_MAX_AUDIT_ROWS})."
        )
    for col in df.select_dtypes(include=["object"]).columns:
        max_len = df[col].dropna().astype(str).str.len().max()
        if pd.notna(max_len) and int(max_len) > _MAX_CELL_CHARS:
            raise HTTPException(
                status_code=422,
                detail=f"Column '{col}' contains a value exceeding {_MAX_CELL_CHARS} characters.",
            )
    est = get_estimator()
    try:
        result = audit_fleet_csv(
            df,
            est,
            driving_profile=driving_profile,
            grid_preset=grid_preset,
            custom_grid_gco2_per_kwh=custom_grid_gco2_per_kwh,
            include_wtt=include_wtt,
            include_td_loss=include_td_loss,
            prices=_build_price_overrides(
                petrol_price_inr, diesel_price_inr, cng_price_inr, electricity_price_inr
            ),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return JSONResponse(content=result)


# ---------------- Optional Auth & Saved Workspace ----------------


@app.post("/auth/register", response_model=UserPublic, status_code=201)
def register(payload: RegisterRequest, response: Response) -> dict[str, Any]:
    init_db()
    if not EMAIL_RE.match(payload.email.strip()):
        raise HTTPException(status_code=422, detail="Please provide a valid email address.")
    try:
        pw_hash = hash_password(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    try:
        user = create_user(payload.name, payload.email, pw_hash)
    except (sqlite3.IntegrityError, DuplicateEmailError) as exc:
        raise HTTPException(
            status_code=409, detail="An account with this email already exists."
        ) from exc
    token = create_access_token(user["id"], user["email"])
    set_session_cookie(response, token)
    return user


@app.post("/auth/login", response_model=UserPublic)
def login(payload: LoginRequest, response: Response) -> dict[str, Any]:
    init_db()
    user = get_user_by_email(payload.email)
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token(user["id"], user["email"])
    set_session_cookie(response, token)
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "created_at": user["created_at"],
    }


@app.post("/auth/logout")
def logout(response: Response) -> dict[str, str]:
    clear_session_cookie(response)
    return {"status": "signed_out"}


@app.get("/auth/me", response_model=UserPublic)
def auth_me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return user


@app.get("/saved/audits")
def api_list_audits(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return {"items": list_audits(user["id"])}


@app.post("/saved/audits", status_code=201)
def api_save_audit(
    payload: SaveAuditRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return save_audit(user["id"], payload.title, payload.audit_result)


@app.get("/saved/audits/{audit_id}")
def api_get_audit(
    audit_id: int,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    record = get_audit(user["id"], audit_id)
    if not record:
        raise HTTPException(status_code=404, detail="Saved audit not found.")
    return record


@app.delete("/saved/audits/{audit_id}")
def api_delete_audit(
    audit_id: int,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    if not delete_audit(user["id"], audit_id):
        raise HTTPException(status_code=404, detail="Saved audit not found.")
    return {"status": "deleted"}


@app.get("/saved/audits/{audit_id}/pdf")
def api_audit_pdf(
    audit_id: int,
    user: dict[str, Any] = Depends(get_current_user),
) -> Response:
    record = get_audit(user["id"], audit_id)
    if not record:
        raise HTTPException(status_code=404, detail="Saved audit not found.")
    pdf_bytes = generate_fleet_audit_pdf(record["title"], record["audit_result"])
    fname = f"gatimetric_audit_{_safe_filename(record['title'])}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@app.get("/saved/comparisons")
def api_list_comparisons(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return {"items": list_comparisons(user["id"])}


@app.post("/saved/comparisons", status_code=201)
def api_save_comparison(
    payload: SaveComparisonRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return save_comparison(
        user["id"], payload.title, payload.request_params, payload.comparison_result
    )


@app.get("/saved/comparisons/{comparison_id}")
def api_get_comparison(
    comparison_id: int,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    record = get_comparison(user["id"], comparison_id)
    if not record:
        raise HTTPException(status_code=404, detail="Saved comparison not found.")
    return record


@app.delete("/saved/comparisons/{comparison_id}")
def api_delete_comparison(
    comparison_id: int,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    if not delete_comparison(user["id"], comparison_id):
        raise HTTPException(status_code=404, detail="Saved comparison not found.")
    return {"status": "deleted"}


@app.get("/saved/comparisons/{comparison_id}/pdf")
def api_comparison_pdf(
    comparison_id: int,
    user: dict[str, Any] = Depends(get_current_user),
) -> Response:
    record = get_comparison(user["id"], comparison_id)
    if not record:
        raise HTTPException(status_code=404, detail="Saved comparison not found.")
    pdf_bytes = generate_comparison_pdf(record["title"], record["comparison_result"])
    fname = f"gatimetric_compare_{_safe_filename(record['title'])}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@app.get("/saved/trends")
def api_saved_trends(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return {"items": get_audit_trends(user["id"])}

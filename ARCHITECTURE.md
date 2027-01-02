# GatiMetric — System Architecture & Technical Workflow

This document holds the **behind-the-scenes engineering, ML pipeline, data lineage, and security design** so the product UI can stay clean and jargon-free for everyday buyers and fleet operators.

---

## 1. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend (Next.js 14 App Router + TypeScript)"]
        UI_HOME["/ — Overview & Interactive Preview"]
        UI_EST["/estimate — Single Vehicle Estimator"]
        UI_CMP["/compare — Buyer Advisor & Break-Even"]
        UI_FLT["/fleet — Fleet CSV Auditor & PDF Export"]
        UI_HIS["/history — Optional Signed-In Workspace"]
        UI_MC["/model-card — Live Metrics & Benchmarks"]
        PROXY["/api/[...path]/route.ts<br/>Runtime Node Proxy"]
    end

    subgraph Backend["Backend API (FastAPI + Pydantic)"]
        API["api/main.py<br/>REST, CORS, CSRF, Latency"]
        AUTH["auth.py<br/>scrypt + HttpOnly JWT"]
        DB["db.py<br/>SQLite local / Postgres prod"]
        PDF["reports.py<br/>ReportLab Vector PDF"]
    end

    subgraph Core["Estimation & Decision Engine"]
        ROUTER["predict.py<br/>CarbonEstimator Router"]
        PHY["physics.py<br/>Stoichiometry, Anomalies, Grid"]
        ML["train.py / features.py<br/>GroupKFold CV + CQR 90%"]
        SHAP["explain.py<br/>Cached Grouped SHAP"]
        DRIFT["drift.py<br/>SciPy KS-test / PSI"]
        ADV["advisor.py<br/>Catalog, Break-Even, Auditor"]
    end

    subgraph Data["Data & Factor Layer"]
        NRCAN["NRCan 2015–2024 CSV<br/>10,060 real 4W records"]
        CAT["india_reference_vehicles.csv<br/>57 curated Indian presets"]
        FACTORS["config/india_factors.yaml<br/>CEA FY25–26, IPCC, India GHG"]
    end

    Client --> PROXY --> API
    API --> AUTH --> DB
    API --> PDF
    API --> ROUTER
    API --> ADV
    ADV --> DRIFT
    ADV --> ROUTER
    ROUTER --> PHY
    ROUTER --> ML
    ML --> SHAP
    NRCAN --> ML
    CAT --> ADV
    FACTORS --> PHY
    FACTORS --> ADV
```

---

## 2. Four-Mode Estimation Routing (Why Not Just ML?)

Every prediction request is routed through the simplest, most defensible method:

1. **Direct Fuel Math (`physics`):** When fuel consumption (`L/100km` or `kg/100km`) is known on ICE/CNG/Hybrid vehicles, exact stoichiometry applies:
   - Petrol: `2.31 kg CO₂/L` (`23.1 × L/100km` g/km)
   - Diesel: `2.68 kg CO₂/L`
   - CNG: `2.69 kg CO₂/kg`
   - Petrol (E20): `1.85 kg CO₂/L` net fossil basis *(excludes 20% biogenic ethanol; ~3–6% energy penalty caveat disclosed)*
   - Flags `anomaly_flag = True` when a reported CO₂ value deviates `>12%` from stoichiometry.
2. **Spec-Only ML (`ml_spec`):** Invoked **only** when fuel consumption is missing on a 4W ICE/CNG/Hybrid vehicle.
   - Preprocessing (`ColumnTransformer` cloned inside every CV fold — zero leakage): `SimpleImputer` + `StandardScaler` + `OneHotEncoder(handle_unknown="ignore")`.
   - Split strategy: `GroupShuffleSplit` + 5-fold `GroupKFold` grouped by `Make + Model` so vehicle trims cannot leak across train/test.
   - Uncertainty: **Split-Conformalized Quantile Regression (CQR)** producing calibrated ~90% prediction intervals (`q_low`, `q_high`, `q_hat`).
   - E20 handling: Scales Petrol baseline prediction (`1.85 / 2.31`) instead of treating E20 as an unseen OHE category, preventing fuel-volume/cost inversion.
   - Explainability: Cached `shap.TreeExplainer` (supports both `.feature_importances_` and sklearn `HistGradientBoostingRegressor._predictors`) with OHE columns summed into parent features so inactive fuels never appear as misleading drivers.
3. **EV Grid Math (`ev_grid`):** Zero tailpipe CO₂; operating CO₂ uses `kWh/100km × grid_gco2_per_kwh × (1 + charging_loss)`, with optional `AT&C / T&D loss (~15%)` toggle when comparing WTW.
4. **Non-4W Reference Lookup (`factor_lookup`):** Two-wheelers, three-wheelers, and LCVs (`<3.5T`) bypass the 4W ML model completely and use **India GHG Program (2015)** reference factors (or user-provided `kWh/100km` for e-2W/e-3W/e-LCV).

---

## 3. Addressing the Canada (NRCan) vs. India Data Gap

- **Problem:** India currently lacks a freely downloadable, clean 10,000+ row car-by-car CO₂ CSV.
- **How GatiMetric handles it honestly:**
  1. **Direct mileage bypasses Canada entirely:** Any user picking a curated Indian model from `india_reference_vehicles.csv` or typing their own `km/L` gets direct India-valid stoichiometry.
  2. **Non-4W & EVs bypass Canada entirely:** 2W/3W/LCV use India GHG Program factors; EVs use **CEA v22.0 FY 2025–26 (`675 gCO₂/kWh`)**.
  3. **Fallback range & OOD disclosure:** When 4W mileage is missing, the NRCan `2015–2024` model returns a **~90% CQR interval** plus numeric + categorical out-of-distribution warnings (e.g., flagging `CNG` and `Hybrid` when absent as separate NRCan fuel codes).
  4. **Easy swap path:** Replacing `load_nrcan_dataset()` in `backend/src/carbon_predictor/data.py` with licensed Indian ARAI/OBD logs retrains the entire stack with zero API or UI changes.

---

## 4. Verified Model Benchmark (NRCan 2015–2024, 10,060 Rows)

- **Physics baseline** *(consumption known, `n=2,028`)*: `MAE 3.41` · `RMSE 4.05` · `R² 0.9950`
- **Winning spec-only ML:** `HistGradientBoosting`
  - 5-fold GroupKFold CV: `RMSE 20.47 ± 0.69` · `R² 0.8874`
  - Untouched test (`n=2,028`): `MAE 16.67` · `RMSE 24.16` · `R² 0.8207`
  - CQR 90% interval empirical test coverage (NRCan test split only): **`90.4%`** row-level (avg width `69.5 g/km`, `q_hat 7.98`) · group-level max-score diagnostic **`94.0%`** (avg width `87.7 g/km`, `q_hat 17.09`).
  - Per-fuel empirical coverage (row CQR): `Petrol 91.3% (n=1,016)` · `Premium Petrol 88.7% (n=893)` · `E85 95.7% (n=70)` · `Diesel 93.9% (n=49)`. Worst class coverage: `Two-seater 72.4% (n=116)`.
  - Artifact consistency: `model_bundle.joblib` and `metadata.json` share `artifact_id` and `sklearn_version`, validated at startup by `validate_artifact_consistency()`.
- **Runner-ups (CV RMSE):** `LightGBM 20.54`, `RandomForest 21.07`, `Ridge 25.73`, `LinearRegression 25.75`, `DummyBaseline 61.47`.
- **Domain drift check:** `backend/src/carbon_predictor/drift.py` runs SciPy KS-tests / PSI and unseen-category rates comparing uploaded 4W ICE fleets against the training distribution.

---

## 5. Auth, Persistence, Reports & Security

- **Guest-first access:** Core estimation, buyer comparison, and fleet auditing work without login.
- **Optional Workspace Accounts:** Stdlib memory-hard **`scrypt`** password hashing (`N=16384, r=8, p=1`, 16-byte random salt) + signed HS256 JWT stored in `HttpOnly; SameSite=Lax` cookie (`COOKIE_SECURE` defaults to `true` when `APP_ENV=production`, `false` locally) + Origin check on cookie-authenticated mutations. `JWT_SECRET` (≥32 chars) is **mandatory** in production.
- **Production Guard, Readiness & Rate Limiting:** `APP_ENV=production` / `REQUIRE_REAL_DATA=true` refuses `synthetic_fallback` artifacts unless `ALLOW_SYNTHETIC_MODEL=true`. `/health` runs a real `SELECT 1` DB connectivity probe; `/ready` returns `503` if either the model or DB is unavailable. Bounded pure-Python sliding-window per-IP rate limiting (`_MAX_RATE_BUCKETS = 4096`, stale eviction, trusted-proxy `X-Forwarded-For` handling via `TRUST_PROXY_HEADERS` / `TRUSTED_PROXIES`) protects `/auth/*`, `/audit`, `/predict`, and `/compare` (`429` + `Retry-After`).
- **CSV Resource Protection:** `/audit` enforces max upload size (`10 MB`), max rows (`5,000`), max columns (`50`), and max cell length (`256` chars) before full audit processing.
- **Database:** SQLAlchemy (`DATABASE_URL` env var). Uses SQLite locally (`backend/artifacts/gatimetric.db`) and swaps cleanly to PostgreSQL in production.
- **Cross-user isolation:** All `/saved/*` queries scope strictly by `user_id`, returning `404` on foreign IDs to avoid enumeration.
- **PDF Reports:** Pure-Python vector PDF generation via `reportlab` (no GTK/WeasyPrint DLL dependencies).
- **Runtime API Proxy:** `frontend/src/app/api/[...path]/route.ts` reads `BACKEND_INTERNAL_URL` at runtime and forwards `Set-Cookie` headers properly under Next.js `output: "standalone"`.

---

## 6. Failure Modes & Mitigations

| Risk / Failure Mode | Mitigation in Code |
|---|---|
| **Dirty fleet CSV** (bad fuel, `inf`, `cyl=1`, duplicate IDs) | Alias normalization + row-level skip with concise Pydantic messages (batch never crashes with 422/500) |
| **E20 cost inversion** (unseen category back-solve) | Predicts Petrol baseline, scales CO₂ by net-fossil ratio (`1.85/2.31`), prices fuel consistently |
| **Unseen / extreme vehicle specs** | Numeric P1–P99 + categorical OOD checks (`known_categories` fit strictly on `X_train`) |
| **Cross-user access / CSRF** | User-scoped SQLAlchemy queries (`404` on foreign IDs) + Origin check on cookie mutations |
| **Standalone Next.js env baking** | Runtime Node Route Handler proxy (`/api/[...path]`) forwarding `Set-Cookie` cleanly |

---

## 7. Cloud Production & Scaling Roadmap

| Stage | Target | Architecture |
|---|---|---|
| **Stage 1 (Current)** | Single deployment / portfolio / pilot SMBs | Vercel (Next.js) + Render/Railway (FastAPI + Docker) + managed PostgreSQL |
| **Stage 2 (Pilot Growth)** | 10–100 fleets, 50k–500k vehicles | Alembic migrations, Redis/Celery async CSV workers, MLflow registry, scheduled retraining |
| **Stage 3 (India Scale)** | Lenders, marketplaces, enterprise fleets | Licensed Indian ARAI / VAHAN / OBD telematics calibration, ONNX Runtime serving, K8s autoscaling |

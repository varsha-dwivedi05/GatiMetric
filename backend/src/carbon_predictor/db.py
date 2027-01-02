"""Dual-backend persistence layer via SQLAlchemy 2.x (SQLite locally, PostgreSQL in prod).

Reads DATABASE_URL:
  - sqlite:///path/to/gatimetric.db  (local default, zero setup)
  - sqlite:///:memory:               (tests)
  - postgres://... / postgresql://... / postgresql+psycopg://...  (Render / Neon / Supabase / RDS)
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import (
    Column,
    Engine,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Table,
    Text,
    create_engine,
    delete,
    event,
    insert,
    select,
    text,
)
from sqlalchemy.exc import IntegrityError

from carbon_predictor.config import get_database_url


class DuplicateEmailError(Exception):
    """Raised when registering an email that already exists."""


metadata = MetaData()

users_table = Table(
    "users",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("name", Text, nullable=False),
    Column("email", Text, nullable=False, unique=True),
    Column("password_hash", Text, nullable=False),
    Column("created_at", Text, nullable=False),
)

saved_audits_table = Table(
    "saved_audits",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("title", Text, nullable=False),
    Column("created_at", Text, nullable=False),
    Column("driving_profile", Text, nullable=False),
    Column("grid_label", Text, nullable=False),
    Column("grid_gco2_per_kwh", Float, nullable=False),
    Column("include_wtt", Integer, nullable=False),
    Column("include_td_loss", Integer, nullable=False),
    Column("total_vehicles", Integer, nullable=False),
    Column("total_annual_co2_tonnes", Float, nullable=False),
    Column("total_annual_energy_cost_inr", Float, nullable=False),
    Column("total_ev_switch_saving_t_yr", Float, nullable=False),
    Column("total_ev_switch_saving_inr_yr", Float, nullable=False),
    Column("payload_json", Text, nullable=False),
)

saved_comparisons_table = Table(
    "saved_comparisons",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("user_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("title", Text, nullable=False),
    Column("created_at", Text, nullable=False),
    Column("segment", Text, nullable=False),
    Column("annual_km", Float, nullable=False),
    Column("driving_profile", Text, nullable=False),
    Column("grid_gco2_per_kwh", Float, nullable=False),
    Column("include_wtt", Integer, nullable=False),
    Column("include_td_loss", Integer, nullable=False),
    Column("baseline_label", Text, nullable=False),
    Column("request_json", Text, nullable=False),
    Column("payload_json", Text, nullable=False),
)

Index("idx_audits_user", saved_audits_table.c.user_id, saved_audits_table.c.created_at.desc())
Index(
    "idx_comps_user",
    saved_comparisons_table.c.user_id,
    saved_comparisons_table.c.created_at.desc(),
)

_ENGINES: dict[str, Engine] = {}


def normalize_database_url(database_url: str | None = None) -> str:
    """Normalize SQLite paths and upgrade postgres:// -> postgresql+psycopg://."""
    url = (database_url or get_database_url()).strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    if url.startswith("sqlite:///") and url != "sqlite:///:memory:":
        raw = url.removeprefix("sqlite:///")
        path = Path(raw)
        path.parent.mkdir(parents=True, exist_ok=True)
    return url


def get_engine(database_url: str | None = None) -> Engine:
    """Return cached SQLAlchemy engine for the normalized DATABASE_URL."""
    url = normalize_database_url(database_url)
    engine = _ENGINES.get(url)
    if engine is not None:
        return engine

    if url.startswith("sqlite:"):
        engine = create_engine(
            url,
            connect_args={"check_same_thread": False},
            future=True,
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_conn: Any, _rec: Any) -> None:
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    else:
        engine = create_engine(url, pool_pre_ping=True, future=True)

    _ENGINES[url] = engine
    return engine


def init_db(database_url: str | None = None) -> None:
    """Create tables idempotently on SQLite or PostgreSQL."""
    engine = get_engine(database_url)
    metadata.create_all(engine)


def check_db_ready(database_url: str | None = None) -> bool:
    """Lightweight connectivity probe (SELECT 1) for /health and /ready."""
    try:
        engine = get_engine(database_url)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def create_user(
    name: str, email: str, password_hash: str, database_url: str | None = None
) -> dict[str, Any]:
    clean_email = email.strip().lower()
    created_at = _now_iso()
    engine = get_engine(database_url)
    try:
        with engine.begin() as conn:
            res = conn.execute(
                insert(users_table).values(
                    name=name.strip(),
                    email=clean_email,
                    password_hash=password_hash,
                    created_at=created_at,
                )
            )
            uid = int(res.inserted_primary_key[0])
    except IntegrityError as exc:
        raise DuplicateEmailError("An account with this email already exists.") from exc
    return {"id": uid, "name": name.strip(), "email": clean_email, "created_at": created_at}


def get_user_by_email(email: str, database_url: str | None = None) -> dict[str, Any] | None:
    engine = get_engine(database_url)
    with engine.connect() as conn:
        row = conn.execute(
            select(
                users_table.c.id,
                users_table.c.name,
                users_table.c.email,
                users_table.c.password_hash,
                users_table.c.created_at,
            ).where(users_table.c.email == email.strip().lower())
        ).mappings().first()
    return dict(row) if row else None


def get_user_by_id(user_id: int, database_url: str | None = None) -> dict[str, Any] | None:
    engine = get_engine(database_url)
    with engine.connect() as conn:
        row = conn.execute(
            select(
                users_table.c.id,
                users_table.c.name,
                users_table.c.email,
                users_table.c.created_at,
            ).where(users_table.c.id == user_id)
        ).mappings().first()
    return dict(row) if row else None


def save_audit(
    user_id: int, title: str, audit_result: dict[str, Any], database_url: str | None = None
) -> dict[str, Any]:
    summary = audit_result.get("summary", {})
    created_at = _now_iso()
    engine = get_engine(database_url)
    with engine.begin() as conn:
        res = conn.execute(
            insert(saved_audits_table).values(
                user_id=user_id,
                title=title.strip(),
                created_at=created_at,
                driving_profile=str(summary.get("driving_profile", "city_india_traffic")),
                grid_label=str(summary.get("grid_label", "")),
                grid_gco2_per_kwh=float(summary.get("grid_gco2_per_kwh", 0.0)),
                include_wtt=1 if summary.get("include_wtt", True) else 0,
                include_td_loss=1 if summary.get("include_td_loss", False) else 0,
                total_vehicles=int(summary.get("total_vehicles", 0)),
                total_annual_co2_tonnes=float(summary.get("total_annual_co2_tonnes", 0.0)),
                total_annual_energy_cost_inr=float(
                    summary.get("total_annual_energy_cost_inr", 0.0)
                ),
                total_ev_switch_saving_t_yr=float(summary.get("total_ev_switch_saving_t_yr", 0.0)),
                total_ev_switch_saving_inr_yr=float(
                    summary.get("total_ev_switch_saving_inr_yr", 0.0)
                ),
                payload_json=json.dumps(audit_result),
            )
        )
        aid = int(res.inserted_primary_key[0])
    return {"id": aid, "title": title.strip(), "created_at": created_at, "summary": summary}


def list_audits(user_id: int, database_url: str | None = None) -> list[dict[str, Any]]:
    t = saved_audits_table
    engine = get_engine(database_url)
    with engine.connect() as conn:
        rows = conn.execute(
            select(
                t.c.id,
                t.c.title,
                t.c.created_at,
                t.c.driving_profile,
                t.c.grid_label,
                t.c.grid_gco2_per_kwh,
                t.c.include_wtt,
                t.c.include_td_loss,
                t.c.total_vehicles,
                t.c.total_annual_co2_tonnes,
                t.c.total_annual_energy_cost_inr,
                t.c.total_ev_switch_saving_t_yr,
                t.c.total_ev_switch_saving_inr_yr,
            )
            .where(t.c.user_id == user_id)
            .order_by(t.c.created_at.desc(), t.c.id.desc())
        ).mappings().all()
    return [
        {
            **dict(r),
            "include_wtt": bool(r["include_wtt"]),
            "include_td_loss": bool(r["include_td_loss"]),
        }
        for r in rows
    ]


def get_audit(
    user_id: int, audit_id: int, database_url: str | None = None
) -> dict[str, Any] | None:
    t = saved_audits_table
    engine = get_engine(database_url)
    with engine.connect() as conn:
        row = conn.execute(
            select(t).where(t.c.id == audit_id, t.c.user_id == user_id)
        ).mappings().first()
    if not row:
        return None
    d = dict(row)
    payload = json.loads(d.pop("payload_json"))
    d["include_wtt"] = bool(d["include_wtt"])
    d["include_td_loss"] = bool(d["include_td_loss"])
    d["audit_result"] = payload
    return d


def delete_audit(user_id: int, audit_id: int, database_url: str | None = None) -> bool:
    t = saved_audits_table
    engine = get_engine(database_url)
    with engine.begin() as conn:
        res = conn.execute(delete(t).where(t.c.id == audit_id, t.c.user_id == user_id))
    return (res.rowcount or 0) > 0


def save_comparison(
    user_id: int,
    title: str,
    request_params: dict[str, Any],
    comparison_result: dict[str, Any],
    database_url: str | None = None,
) -> dict[str, Any]:
    created_at = _now_iso()
    engine = get_engine(database_url)
    with engine.begin() as conn:
        res = conn.execute(
            insert(saved_comparisons_table).values(
                user_id=user_id,
                title=title.strip(),
                created_at=created_at,
                segment=str(comparison_result.get("segment", request_params.get("segment", "All"))),
                annual_km=float(
                    comparison_result.get("annual_km", request_params.get("annual_km", 15000))
                ),
                driving_profile=str(
                    comparison_result.get(
                        "driving_profile",
                        request_params.get("driving_profile", "city_india_traffic"),
                    )
                ),
                grid_gco2_per_kwh=float(comparison_result.get("grid_gco2_per_kwh", 0.0)),
                include_wtt=1 if comparison_result.get("include_wtt", True) else 0,
                include_td_loss=1 if comparison_result.get("include_td_loss", False) else 0,
                baseline_label=str(comparison_result.get("baseline_label", "")),
                request_json=json.dumps(request_params),
                payload_json=json.dumps(comparison_result),
            )
        )
        cid = int(res.inserted_primary_key[0])
    return {"id": cid, "title": title.strip(), "created_at": created_at}


def list_comparisons(user_id: int, database_url: str | None = None) -> list[dict[str, Any]]:
    t = saved_comparisons_table
    engine = get_engine(database_url)
    with engine.connect() as conn:
        rows = conn.execute(
            select(
                t.c.id,
                t.c.title,
                t.c.created_at,
                t.c.segment,
                t.c.annual_km,
                t.c.driving_profile,
                t.c.grid_gco2_per_kwh,
                t.c.include_wtt,
                t.c.include_td_loss,
                t.c.baseline_label,
            )
            .where(t.c.user_id == user_id)
            .order_by(t.c.created_at.desc(), t.c.id.desc())
        ).mappings().all()
    return [
        {
            **dict(r),
            "include_wtt": bool(r["include_wtt"]),
            "include_td_loss": bool(r["include_td_loss"]),
        }
        for r in rows
    ]


def get_comparison(
    user_id: int, comparison_id: int, database_url: str | None = None
) -> dict[str, Any] | None:
    t = saved_comparisons_table
    engine = get_engine(database_url)
    with engine.connect() as conn:
        row = conn.execute(
            select(t).where(t.c.id == comparison_id, t.c.user_id == user_id)
        ).mappings().first()
    if not row:
        return None
    d = dict(row)
    d["request_params"] = json.loads(d.pop("request_json"))
    d["comparison_result"] = json.loads(d.pop("payload_json"))
    d["include_wtt"] = bool(d["include_wtt"])
    d["include_td_loss"] = bool(d["include_td_loss"])
    return d


def delete_comparison(user_id: int, comparison_id: int, database_url: str | None = None) -> bool:
    t = saved_comparisons_table
    engine = get_engine(database_url)
    with engine.begin() as conn:
        res = conn.execute(delete(t).where(t.c.id == comparison_id, t.c.user_id == user_id))
    return (res.rowcount or 0) > 0


def get_audit_trends(user_id: int, database_url: str | None = None) -> list[dict[str, Any]]:
    """Return chronological fleet emissions trend points for the authenticated user."""
    t = saved_audits_table
    engine = get_engine(database_url)
    with engine.connect() as conn:
        rows = conn.execute(
            select(
                t.c.id,
                t.c.title,
                t.c.created_at,
                t.c.total_vehicles,
                t.c.total_annual_co2_tonnes,
                t.c.total_annual_energy_cost_inr,
                t.c.total_ev_switch_saving_t_yr,
                t.c.grid_gco2_per_kwh,
            )
            .where(t.c.user_id == user_id)
            .order_by(t.c.created_at.asc(), t.c.id.asc())
        ).mappings().all()
    return [dict(r) for r in rows]

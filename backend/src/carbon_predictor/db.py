"""Minimal SQLite persistence layer for users, saved fleet audits, and saved comparisons.

Note: Uses Python stdlib sqlite3 (zero extra native dependencies) while reading DATABASE_URL.
If a PostgreSQL URL is supplied without SQLAlchemy/psycopg installed, raises a clear error.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from carbon_predictor.config import get_database_url


def resolve_sqlite_path(database_url: str | None = None) -> Path:
    url = database_url or get_database_url()
    if url.startswith("sqlite:///"):
        raw = url.removeprefix("sqlite:///")
        path = Path(raw)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path
    if url == "sqlite:///:memory:":
        return Path(":memory:")
    raise RuntimeError(
        f"DATABASE_URL='{url}' requires SQLAlchemy + driver (e.g. psycopg). "
        "This offline runtime uses stdlib sqlite3 — supply a sqlite:/// URL."
    )


@contextmanager
def get_conn(database_url: str | None = None) -> Iterator[sqlite3.Connection]:
    path = resolve_sqlite_path(database_url)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(database_url: str | None = None) -> None:
    """Create tables idempotently."""
    with get_conn(database_url) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS saved_audits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                driving_profile TEXT NOT NULL,
                grid_label TEXT NOT NULL,
                grid_gco2_per_kwh REAL NOT NULL,
                include_wtt INTEGER NOT NULL,
                include_td_loss INTEGER NOT NULL,
                total_vehicles INTEGER NOT NULL,
                total_annual_co2_tonnes REAL NOT NULL,
                total_annual_energy_cost_inr REAL NOT NULL,
                total_ev_switch_saving_t_yr REAL NOT NULL,
                total_ev_switch_saving_inr_yr REAL NOT NULL,
                payload_json TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS saved_comparisons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                segment TEXT NOT NULL,
                annual_km REAL NOT NULL,
                driving_profile TEXT NOT NULL,
                grid_gco2_per_kwh REAL NOT NULL,
                include_wtt INTEGER NOT NULL,
                include_td_loss INTEGER NOT NULL,
                baseline_label TEXT NOT NULL,
                request_json TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_audits_user ON saved_audits (user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_comps_user
                ON saved_comparisons (user_id, created_at DESC);
            """
        )


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def create_user(
    name: str, email: str, password_hash: str, database_url: str | None = None
) -> dict[str, Any]:
    clean_email = email.strip().lower()
    created_at = _now_iso()
    with get_conn(database_url) as conn:
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (name.strip(), clean_email, password_hash, created_at),
        )
        uid = int(cur.lastrowid)
    return {"id": uid, "name": name.strip(), "email": clean_email, "created_at": created_at}


def get_user_by_email(email: str, database_url: str | None = None) -> dict[str, Any] | None:
    with get_conn(database_url) as conn:
        row = conn.execute(
            "SELECT id, name, email, password_hash, created_at FROM users WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: int, database_url: str | None = None) -> dict[str, Any] | None:
    with get_conn(database_url) as conn:
        row = conn.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


def save_audit(
    user_id: int, title: str, audit_result: dict[str, Any], database_url: str | None = None
) -> dict[str, Any]:
    summary = audit_result.get("summary", {})
    created_at = _now_iso()
    with get_conn(database_url) as conn:
        cur = conn.execute(
            """
            INSERT INTO saved_audits (
                user_id, title, created_at, driving_profile, grid_label, grid_gco2_per_kwh,
                include_wtt, include_td_loss, total_vehicles, total_annual_co2_tonnes,
                total_annual_energy_cost_inr, total_ev_switch_saving_t_yr,
                total_ev_switch_saving_inr_yr, payload_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                title.strip(),
                created_at,
                str(summary.get("driving_profile", "city_india_traffic")),
                str(summary.get("grid_label", "")),
                float(summary.get("grid_gco2_per_kwh", 0.0)),
                1 if summary.get("include_wtt", True) else 0,
                1 if summary.get("include_td_loss", False) else 0,
                int(summary.get("total_vehicles", 0)),
                float(summary.get("total_annual_co2_tonnes", 0.0)),
                float(summary.get("total_annual_energy_cost_inr", 0.0)),
                float(summary.get("total_ev_switch_saving_t_yr", 0.0)),
                float(summary.get("total_ev_switch_saving_inr_yr", 0.0)),
                json.dumps(audit_result),
            ),
        )
        aid = int(cur.lastrowid)
    return {"id": aid, "title": title.strip(), "created_at": created_at, "summary": summary}


def list_audits(user_id: int, database_url: str | None = None) -> list[dict[str, Any]]:
    with get_conn(database_url) as conn:
        rows = conn.execute(
            """
            SELECT id, title, created_at, driving_profile, grid_label, grid_gco2_per_kwh,
                   include_wtt, include_td_loss, total_vehicles, total_annual_co2_tonnes,
                   total_annual_energy_cost_inr, total_ev_switch_saving_t_yr,
                   total_ev_switch_saving_inr_yr
            FROM saved_audits WHERE user_id = ? ORDER BY created_at DESC, id DESC
            """,
            (user_id,),
        ).fetchall()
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
    with get_conn(database_url) as conn:
        row = conn.execute(
            "SELECT * FROM saved_audits WHERE id = ? AND user_id = ?",
            (audit_id, user_id),
        ).fetchone()
    if not row:
        return None
    d = dict(row)
    payload = json.loads(d.pop("payload_json"))
    d["include_wtt"] = bool(d["include_wtt"])
    d["include_td_loss"] = bool(d["include_td_loss"])
    d["audit_result"] = payload
    return d


def delete_audit(user_id: int, audit_id: int, database_url: str | None = None) -> bool:
    with get_conn(database_url) as conn:
        cur = conn.execute(
            "DELETE FROM saved_audits WHERE id = ? AND user_id = ?",
            (audit_id, user_id),
        )
    return cur.rowcount > 0


def save_comparison(
    user_id: int,
    title: str,
    request_params: dict[str, Any],
    comparison_result: dict[str, Any],
    database_url: str | None = None,
) -> dict[str, Any]:
    created_at = _now_iso()
    with get_conn(database_url) as conn:
        cur = conn.execute(
            """
            INSERT INTO saved_comparisons (
                user_id, title, created_at, segment, annual_km, driving_profile,
                grid_gco2_per_kwh, include_wtt, include_td_loss, baseline_label,
                request_json, payload_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                title.strip(),
                created_at,
                str(comparison_result.get("segment", request_params.get("segment", "All"))),
                float(comparison_result.get("annual_km", request_params.get("annual_km", 15000))),
                str(
                    comparison_result.get(
                        "driving_profile",
                        request_params.get("driving_profile", "city_india_traffic"),
                    )
                ),
                float(comparison_result.get("grid_gco2_per_kwh", 0.0)),
                1 if comparison_result.get("include_wtt", True) else 0,
                1 if comparison_result.get("include_td_loss", False) else 0,
                str(comparison_result.get("baseline_label", "")),
                json.dumps(request_params),
                json.dumps(comparison_result),
            ),
        )
        cid = int(cur.lastrowid)
    return {"id": cid, "title": title.strip(), "created_at": created_at}


def list_comparisons(user_id: int, database_url: str | None = None) -> list[dict[str, Any]]:
    with get_conn(database_url) as conn:
        rows = conn.execute(
            """
            SELECT id, title, created_at, segment, annual_km, driving_profile,
                   grid_gco2_per_kwh, include_wtt, include_td_loss, baseline_label
            FROM saved_comparisons WHERE user_id = ? ORDER BY created_at DESC, id DESC
            """,
            (user_id,),
        ).fetchall()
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
    with get_conn(database_url) as conn:
        row = conn.execute(
            "SELECT * FROM saved_comparisons WHERE id = ? AND user_id = ?",
            (comparison_id, user_id),
        ).fetchone()
    if not row:
        return None
    d = dict(row)
    d["request_params"] = json.loads(d.pop("request_json"))
    d["comparison_result"] = json.loads(d.pop("payload_json"))
    d["include_wtt"] = bool(d["include_wtt"])
    d["include_td_loss"] = bool(d["include_td_loss"])
    return d


def delete_comparison(user_id: int, comparison_id: int, database_url: str | None = None) -> bool:
    with get_conn(database_url) as conn:
        cur = conn.execute(
            "DELETE FROM saved_comparisons WHERE id = ? AND user_id = ?",
            (comparison_id, user_id),
        )
    return cur.rowcount > 0


def get_audit_trends(user_id: int, database_url: str | None = None) -> list[dict[str, Any]]:
    """Return chronological fleet emissions trend points for the authenticated user."""
    with get_conn(database_url) as conn:
        rows = conn.execute(
            """
            SELECT id, title, created_at, total_vehicles, total_annual_co2_tonnes,
                   total_annual_energy_cost_inr, total_ev_switch_saving_t_yr,
                   grid_gco2_per_kwh
            FROM saved_audits WHERE user_id = ? ORDER BY created_at ASC, id ASC
            """,
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]

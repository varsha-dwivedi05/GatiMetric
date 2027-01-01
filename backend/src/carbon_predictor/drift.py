"""Uploaded Fleet vs. Training Domain Check using scipy KS-test, PSI, and unseen rates."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from carbon_predictor.features import NUMERIC_FEATURES

CATEGORICAL_CHECK_COLS = ("fuel_type", "vehicle_class", "transmission_type")


def _compute_psi(expected: np.ndarray, actual: np.ndarray, n_bins: int = 8) -> float:
    """Compute Population Stability Index using reference quantile bin edges."""
    if len(expected) < 10 or len(actual) < 5:
        return 0.0
    quantiles = np.linspace(0.0, 1.0, n_bins + 1)
    edges = np.unique(np.quantile(expected, quantiles))
    if len(edges) < 3:
        return 0.0
    edges[0] = -np.inf
    edges[-1] = np.inf
    exp_counts, _ = np.histogram(expected, bins=edges)
    act_counts, _ = np.histogram(actual, bins=edges)
    eps = 1e-4
    exp_pct = np.clip(exp_counts / max(len(expected), 1), eps, None)
    act_pct = np.clip(act_counts / max(len(actual), 1), eps, None)
    return float(np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct)))


def compute_fleet_drift(
    df_4w_ice: pd.DataFrame,
    metadata: dict[str, Any],
    reference_df: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """Compare uploaded 4W ICE fleet specs against the training reference domain."""
    n_rows = len(df_4w_ice)
    if n_rows < 5:
        return {
            "label": "Uploaded Fleet vs. Training Domain Check",
            "overall_status": "insufficient_data",
            "n_4w_ice_rows_checked": n_rows,
            "summary": (
                f"Only {n_rows} 4W ICE rows present; upload at least 5 rows for statistical "
                "domain-shift checks (KS test / PSI)."
            ),
            "numeric_checks": [],
            "categorical_checks": [],
            "note": (
                "Measures how closely uploaded 4W specs match the ML model's training domain; "
                "EVs and 2W/3W/LCV rows are excluded because they do not use the 4W ML model."
            ),
        }

    numeric_checks: list[dict[str, Any]] = []
    moderate_hits = 0
    severe_hits = 0

    if reference_df is not None and not reference_df.empty:
        for col in NUMERIC_FEATURES:
            if col not in df_4w_ice.columns or col not in reference_df.columns:
                continue
            ref_vals = pd.to_numeric(reference_df[col], errors="coerce").dropna().to_numpy()
            cur_vals = pd.to_numeric(df_4w_ice[col], errors="coerce").dropna().to_numpy()
            if len(ref_vals) < 10 or len(cur_vals) < 5:
                continue
            ks_res = stats.ks_2samp(ref_vals, cur_vals)
            ks_stat = float(ks_res.statistic)
            ks_pval = float(ks_res.pvalue)
            psi = _compute_psi(ref_vals, cur_vals)
            if psi >= 0.25 or (ks_stat >= 0.35 and ks_pval < 0.01):
                status = "significant_shift"
                severe_hits += 1
            elif psi >= 0.10 or (ks_stat >= 0.20 and ks_pval < 0.05):
                status = "moderate_shift"
                moderate_hits += 1
            else:
                status = "in_domain"
            numeric_checks.append(
                {
                    "feature": col,
                    "ks_stat": round(ks_stat, 3),
                    "ks_pvalue": round(ks_pval, 4),
                    "psi": round(psi, 3),
                    "ref_median": round(float(np.median(ref_vals)), 2),
                    "fleet_median": round(float(np.median(cur_vals)), 2),
                    "status": status,
                }
            )

    known_cats = metadata.get("known_categories", {})
    categorical_checks: list[dict[str, Any]] = []
    for col in CATEGORICAL_CHECK_COLS:
        if col not in df_4w_ice.columns:
            continue
        series = df_4w_ice[col].dropna().astype(str)
        if series.empty:
            continue
        known = set(known_cats.get(col, []))
        unseen_mask = ~series.isin(known) if known else pd.Series(False, index=series.index)
        unseen_rate = float(unseen_mask.mean())
        unseen_vals = sorted(series[unseen_mask].unique().tolist())
        if unseen_rate >= 0.20:
            status = "significant_shift"
            severe_hits += 1
        elif unseen_rate > 0:
            status = "moderate_shift"
            moderate_hits += 1
        else:
            status = "in_domain"
        categorical_checks.append(
            {
                "feature": col,
                "unseen_rate": round(unseen_rate, 3),
                "unseen_values": unseen_vals,
                "status": status,
            }
        )

    if severe_hits > 0:
        overall = "significant_shift"
        summary = (
            f"Domain shift detected on {severe_hits} feature(s) (and {moderate_hits} moderate). "
            "Treat spec-only ML estimates and 90% intervals cautiously for shifted vehicles."
        )
    elif moderate_hits > 0:
        overall = "moderate_shift"
        summary = (
            f"Moderate distribution shift on {moderate_hits} feature(s) vs. the training domain. "
            "Provide measured fuel consumption where possible to use exact stoichiometry."
        )
    else:
        overall = "in_domain"
        summary = "Uploaded 4W ICE fleet aligns well with the model's training domain."

    return {
        "label": "Uploaded Fleet vs. Training Domain Check",
        "overall_status": overall,
        "n_4w_ice_rows_checked": n_rows,
        "summary": summary,
        "numeric_checks": numeric_checks,
        "categorical_checks": categorical_checks,
        "note": (
            "Uses two-sample Kolmogorov-Smirnov (KS) tests, Population Stability Index (PSI), "
            "and unseen-category rate against the training split. Excludes EVs and 2W/3W/LCV."
        ),
    }

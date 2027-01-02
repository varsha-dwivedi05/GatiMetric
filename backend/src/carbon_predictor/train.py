"""Leakage-free ML training pipeline with GroupKFold CV, model benchmarking, and CQR intervals."""

from __future__ import annotations

import json
import time
import uuid
import warnings
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, KFold, train_test_split
from sklearn.pipeline import Pipeline

from carbon_predictor.config import (
    ARTIFACTS_DIR,
    COMPARISON_CSV_PATH,
    DRIFT_REFERENCE_PATH,
    METADATA_PATH,
    MODEL_BUNDLE_PATH,
    RANDOM_STATE,
    RAW_DATA_PATH,
)
from carbon_predictor.data import load_training_data
from carbon_predictor.explain import compute_global_shap
from carbon_predictor.features import (
    NUMERIC_FEATURES,
    RAW_SPEC_INPUT_COLS,
    build_preprocessor,
)
from carbon_predictor.physics import stoichiometry_co2_g_per_km

warnings.filterwarnings("ignore", category=UserWarning, module="lightgbm")

try:
    from lightgbm import LGBMRegressor

    HAS_LIGHTGBM = True
except Exception:  # pragma: no cover - optional fallback
    HAS_LIGHTGBM = False


def _build_candidates() -> dict[str, tuple[object, bool]]:
    """Return mapping of model_name -> (estimator, scale_numeric)."""
    candidates: dict[str, tuple[object, bool]] = {
        "DummyBaseline": (DummyRegressor(strategy="median"), False),
        "LinearRegression": (LinearRegression(), True),
        "Ridge": (Ridge(alpha=1.0, random_state=RANDOM_STATE), True),
        "RandomForest": (
            RandomForestRegressor(
                n_estimators=180,
                max_depth=16,
                min_samples_leaf=2,
                n_jobs=-1,
                random_state=RANDOM_STATE,
            ),
            False,
        ),
        "HistGradientBoosting": (
            HistGradientBoostingRegressor(
                max_iter=250,
                learning_rate=0.06,
                max_leaf_nodes=31,
                min_samples_leaf=10,
                random_state=RANDOM_STATE,
            ),
            False,
        ),
    }
    if HAS_LIGHTGBM:
        candidates["LightGBM"] = (
            LGBMRegressor(
                n_estimators=300,
                learning_rate=0.05,
                num_leaves=31,
                min_child_samples=15,
                subsample=0.85,
                colsample_bytree=0.85,
                random_state=RANDOM_STATE,
                n_jobs=-1,
                verbose=-1,
            ),
            False,
        )
    return candidates


def _regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    r2 = float(r2_score(y_true, y_pred))
    return {"mae": round(mae, 3), "rmse": round(rmse, 3), "r2": round(r2, 4)}


def _fit_conformal_quantile_intervals(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    groups_train: pd.Series | None,
    alpha: float = 0.10,
) -> tuple[Pipeline, Pipeline, float]:
    """Fit Split-Conformalized Quantile Regression (CQR) for calibrated ~90% intervals."""
    if groups_train is not None and groups_train.nunique() >= 10:
        splitter = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=RANDOM_STATE)
        fit_idx, cal_idx = next(splitter.split(X_train, y_train, groups=groups_train))
    else:
        fit_idx, cal_idx = train_test_split(
            np.arange(len(X_train)), test_size=0.20, random_state=RANDOM_STATE
        )

    X_fit, y_fit = X_train.iloc[fit_idx], y_train.iloc[fit_idx]
    X_cal, y_cal = X_train.iloc[cal_idx], y_train.iloc[cal_idx]

    q_low_pipe = Pipeline(
        steps=[
            ("preprocess", build_preprocessor(scale_numeric=False)),
            (
                "model",
                HistGradientBoostingRegressor(
                    loss="quantile",
                    quantile=alpha / 2.0,
                    max_iter=200,
                    learning_rate=0.06,
                    max_leaf_nodes=31,
                    random_state=RANDOM_STATE,
                ),
            ),
        ]
    )
    q_high_pipe = Pipeline(
        steps=[
            ("preprocess", build_preprocessor(scale_numeric=False)),
            (
                "model",
                HistGradientBoostingRegressor(
                    loss="quantile",
                    quantile=1.0 - alpha / 2.0,
                    max_iter=200,
                    learning_rate=0.06,
                    max_leaf_nodes=31,
                    random_state=RANDOM_STATE,
                ),
            ),
        ]
    )

    q_low_pipe.fit(X_fit, y_fit)
    q_high_pipe.fit(X_fit, y_fit)

    lo_cal = q_low_pipe.predict(X_cal)
    hi_cal = q_high_pipe.predict(X_cal)
    scores = np.maximum(lo_cal - y_cal.to_numpy(), y_cal.to_numpy() - hi_cal)
    n = len(scores)
    q_level = min(1.0, (1.0 - alpha) * (1.0 + 1.0 / max(n, 1)))
    q_hat = float(np.quantile(scores, q_level))

    # Group-level max-score calibration diagnostic (accounts for correlated trims per model).
    group_q_hat = q_hat
    if groups_train is not None:
        cal_groups = groups_train.iloc[cal_idx].to_numpy()
        g_df = pd.DataFrame({"group": cal_groups, "score": scores})
        g_max = g_df.groupby("group")["score"].max().to_numpy()
        if len(g_max) >= 5:
            g_level = min(1.0, (1.0 - alpha) * (1.0 + 1.0 / len(g_max)))
            group_q_hat = float(np.quantile(g_max, g_level))

    return q_low_pipe, q_high_pipe, round(q_hat, 3), round(group_q_hat, 3)


def _compute_training_quantiles(X_train: pd.DataFrame) -> dict[str, dict[str, float]]:
    quantiles: dict[str, dict[str, float]] = {}
    for col in NUMERIC_FEATURES:
        s = pd.to_numeric(X_train[col], errors="coerce").dropna()
        if len(s) > 0:
            quantiles[col] = {
                "p01": round(float(s.quantile(0.01)), 3),
                "p99": round(float(s.quantile(0.99)), 3),
                "median": round(float(s.median()), 3),
            }
    return quantiles


def _compute_slice_metrics(
    df_test: pd.DataFrame, y_true: np.ndarray, y_pred: np.ndarray, group_col: str
) -> list[dict[str, Any]]:
    rows = []
    for key, idx in df_test.groupby(group_col).groups.items():
        pos = df_test.index.get_indexer(idx)
        if len(pos) < 5:
            continue
        m = _regression_metrics(y_true[pos], y_pred[pos])
        rows.append({"group": str(key), "count": int(len(pos)), **m})
    rows.sort(key=lambda r: r["count"], reverse=True)
    return rows


def _build_limitations(data_source: str) -> list[str]:
    items: list[str] = []
    if data_source == "nrcan_co2_canada":
        items.append(
            "Training uses the NRCan / CO2 Emissions Canada dataset, which reflects "
            "North American test cycles rather than Indian ARAI / MIDC drive cycles."
        )
    else:
        items.append(
            "Training currently uses the built-in physics-consistent synthetic fallback dataset "
            "(not real vehicle test-cycle records). Place the NRCan CO2 Emissions Canada CSV at "
            "backend/data/raw/co2_emissions_canada.csv and re-run training to switch to real data."
        )
    items.extend(
        [
            "Spec-only ML applies to 4W ICE/CNG/Hybrid tailpipe CO2; EVs use CEA v22.0 FY 2025–26 "
            "national grid intensity (675 gCO2/kWh) and transparent charging/T&D formulas.",
            "2W, 3W, and LCV (<3.5T) vehicles route to India GHG Program (2015) reference factors "
            "(factor_lookup mode), outside the 4W ML model domain.",
            "India's CEA baseline covers busbar generation and excludes upstream coal mining and "
            "rail-freight WTT emissions — creating an upstream-boundary asymmetry vs. fuel WTT.",
            "Real-world traffic uplift, fuel prices, AT&C/T&D loss, and battery manufacturing debt "
            "are editable assumptions, not audited telematics measurements.",
            "Slice errors are typically higher for minority fuels, pickups, and rare trims.",
        ]
    )
    return items


def train_and_evaluate(raw_path: Path = RAW_DATA_PATH) -> dict[str, Any]:
    """Run complete leakage-free training, CV benchmarking, CQR calibration, and artifact export."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    df, data_source, data_hash = load_training_data(raw_path)

    # Filter only physically invalid target rows (never blind IQR that drops low-CO2 vehicles).
    valid_mask = (
        df["co2_emissions"].notna() & (df["co2_emissions"] > 0) & (df["co2_emissions"] < 1200)
    )
    dropped_invalid = int((~valid_mask).sum())
    df = df.loc[valid_mask].reset_index(drop=True)

    X = df[RAW_SPEC_INPUT_COLS].copy()
    y = df["co2_emissions"].astype(float)
    groups = df["model_group"] if "model_group" in df.columns else None

    # Hold out untouched test set grouped by vehicle model so trims don't leak across split.
    if groups is not None and groups.nunique() >= 20:
        gss = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=RANDOM_STATE)
        train_idx, test_idx = next(gss.split(X, y, groups=groups))
        split_strategy = "GroupShuffleSplit + 5-fold GroupKFold (by Make+Model)"
    else:
        train_idx, test_idx = train_test_split(
            np.arange(len(df)), test_size=0.20, random_state=RANDOM_STATE
        )
        split_strategy = "Random split + 5-fold KFold"

    X_train, y_train = (
        X.iloc[train_idx].reset_index(drop=True),
        y.iloc[train_idx].reset_index(drop=True),
    )
    X_test, y_test = (
        X.iloc[test_idx].reset_index(drop=True),
        y.iloc[test_idx].reset_index(drop=True),
    )
    df_test = df.iloc[test_idx].reset_index(drop=True)
    groups_train = groups.iloc[train_idx].reset_index(drop=True) if groups is not None else None

    # Task A: Physics stoichiometry baseline when fuel_consumption IS known.
    physics_mask = df_test["fuel_consumption"].notna()
    physics_preds = [
        stoichiometry_co2_g_per_km(float(fc), str(ft))
        for fc, ft in zip(
            df_test.loc[physics_mask, "fuel_consumption"],
            df_test.loc[physics_mask, "fuel_type"],
            strict=True,
        )
    ]
    physics_benchmark = _regression_metrics(
        y_test.loc[physics_mask].to_numpy(), np.array(physics_preds)
    )
    physics_benchmark["n_rows"] = int(physics_mask.sum())

    # Task B: Primary ML benchmark (spec-only, fuel_consumption MISSING).
    if groups_train is not None and groups_train.nunique() >= 10:
        cv_splits = list(GroupKFold(n_splits=5).split(X_train, y_train, groups=groups_train))
    else:
        cv_splits = list(
            KFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE).split(X_train, y_train)
        )

    candidates = _build_candidates()
    cv_results: list[dict[str, Any]] = []
    for name, (estimator, scale_num) in candidates.items():
        fold_maes, fold_rmses, fold_r2s = [], [], []
        t0 = time.perf_counter()
        for f_tr, f_va in cv_splits:
            pipe = Pipeline(
                steps=[
                    ("preprocess", build_preprocessor(scale_numeric=scale_num)),
                    ("model", clone(estimator)),
                ]
            )
            pipe.fit(X_train.iloc[f_tr], y_train.iloc[f_tr])
            preds = np.clip(pipe.predict(X_train.iloc[f_va]), 0.0, None)
            m = _regression_metrics(y_train.iloc[f_va].to_numpy(), preds)
            fold_maes.append(m["mae"])
            fold_rmses.append(m["rmse"])
            fold_r2s.append(m["r2"])
        cv_seconds = round(time.perf_counter() - t0, 2)
        cv_results.append(
            {
                "name": name,
                "cv_mae_mean": round(float(np.mean(fold_maes)), 3),
                "cv_mae_std": round(float(np.std(fold_maes)), 3),
                "cv_rmse_mean": round(float(np.mean(fold_rmses)), 3),
                "cv_rmse_std": round(float(np.std(fold_rmses)), 3),
                "cv_r2_mean": round(float(np.mean(fold_r2s)), 4),
                "cv_r2_std": round(float(np.std(fold_r2s)), 4),
                "cv_time_s": cv_seconds,
            }
        )

    # Select winner strictly by CV RMSE (never peeking at held-out test set!).
    cv_results.sort(key=lambda r: r["cv_rmse_mean"])
    best_name = cv_results[0]["name"]
    best_estimator, best_scale = candidates[best_name]

    # Refit winning pipeline on full training set and evaluate ONCE on untouched test set.
    best_pipe = Pipeline(
        steps=[
            ("preprocess", build_preprocessor(scale_numeric=best_scale)),
            ("model", clone(best_estimator)),
        ]
    )
    t_fit = time.perf_counter()
    best_pipe.fit(X_train, y_train)
    fit_ms = round((time.perf_counter() - t_fit) * 1000, 1)

    t_inf = time.perf_counter()
    test_preds = np.clip(best_pipe.predict(X_test), 0.0, None)
    inference_ms_per_row = round(((time.perf_counter() - t_inf) * 1000) / max(len(X_test), 1), 4)
    test_metrics = _regression_metrics(y_test.to_numpy(), test_preds)

    # Fit CQR uncertainty interval models on training split only.
    q_low_pipe, q_high_pipe, cqr_q_hat, group_cqr_q_hat = _fit_conformal_quantile_intervals(
        X_train, y_train, groups_train, alpha=0.10
    )
    raw_test_lo = q_low_pipe.predict(X_test)
    raw_test_hi = q_high_pipe.predict(X_test)
    test_lo = np.clip(raw_test_lo - cqr_q_hat, 0.0, None)
    test_hi = np.maximum(np.clip(raw_test_hi + cqr_q_hat, 0.0, None), test_lo)
    y_test_arr = y_test.to_numpy()
    covered_mask = (y_test_arr >= test_lo) & (y_test_arr <= test_hi)
    empirical_coverage = round(float(np.mean(covered_mask)), 4)
    avg_interval_width = round(float(np.mean(test_hi - test_lo)), 2)

    # Group-level max-score comparison diagnostic on untouched test split.
    g_lo = np.clip(raw_test_lo - group_cqr_q_hat, 0.0, None)
    g_hi = np.maximum(np.clip(raw_test_hi + group_cqr_q_hat, 0.0, None), g_lo)
    group_coverage = round(float(np.mean((y_test_arr >= g_lo) & (y_test_arr <= g_hi))), 4)
    group_width = round(float(np.mean(g_hi - g_lo)), 2)

    def _slice_cov(col: str) -> dict[str, dict[str, float | int]]:
        out: dict[str, dict[str, float | int]] = {}
        for key, idx in df_test.groupby(col).groups.items():
            pos = df_test.index.get_indexer(idx)
            if len(pos) < 5:
                continue
            out[str(key)] = {
                "count": int(len(pos)),
                "row_cqr_coverage": round(float(np.mean(covered_mask[pos])), 4),
                "avg_width_g_per_km": round(float(np.mean(test_hi[pos] - test_lo[pos])), 2),
            }
        return out

    coverage_by_fuel = _slice_cov("fuel_type")
    coverage_by_class = _slice_cov("vehicle_class")

    # Precompute global SHAP importance on a reproducible sample of X_train.
    global_shap = compute_global_shap(best_pipe, X_train, max_samples=500, seed=RANDOM_STATE)

    # Save compact training reference sample for runtime scipy KS-test / PSI drift checks.
    drift_ref = X_train.sample(n=min(1000, len(X_train)), random_state=RANDOM_STATE).reset_index(
        drop=True
    )
    drift_ref.to_csv(DRIFT_REFERENCE_PATH, index=False)

    # Slice metrics so poor performance on minority fuels cannot hide inside overall R2.
    slice_by_fuel = _compute_slice_metrics(df_test, y_test.to_numpy(), test_preds, "fuel_type")
    slice_by_class = _compute_slice_metrics(df_test, y_test.to_numpy(), test_preds, "vehicle_class")

    # Save artifacts cleanly with a shared artifact_id for strict consistency checks.
    artifact_id = uuid.uuid4().hex[:16]
    bundle = {
        "artifact_id": artifact_id,
        "sklearn_version": sklearn.__version__,
        "point_model": best_pipe,
        "q_low_model": q_low_pipe,
        "q_high_model": q_high_pipe,
        "cqr_q_hat": cqr_q_hat,
        "group_cqr_q_hat": group_cqr_q_hat,
        "model_name": best_name,
        "feature_cols": RAW_SPEC_INPUT_COLS,
    }
    joblib.dump(bundle, MODEL_BUNDLE_PATH)
    pd.DataFrame(cv_results).to_csv(COMPARISON_CSV_PATH, index=False)

    # Also save test predictions snapshot for evaluation plots (without leaking raw data).
    test_snapshot = pd.DataFrame(
        {
            "y_true": y_test.to_numpy(),
            "y_pred": test_preds,
            "interval_low": test_lo,
            "interval_high": test_hi,
            "fuel_type": df_test["fuel_type"].to_numpy(),
            "vehicle_class": df_test["vehicle_class"].to_numpy(),
        }
    )
    test_snapshot.to_csv(ARTIFACTS_DIR / "test_predictions.csv", index=False)

    # Compute known_categories strictly from X_train (zero test-set leakage).
    known_categories = {
        "fuel_type": sorted(X_train["fuel_type"].dropna().astype(str).unique().tolist()),
        "vehicle_class": sorted(X_train["vehicle_class"].dropna().astype(str).unique().tolist()),
        "transmission_type": sorted(
            X_train["transmission_type"].dropna().astype(str).unique().tolist()
        ),
    }

    metadata: dict[str, Any] = {
        "artifact_id": artifact_id,
        "model_name": best_name,
        "lightgbm_available": HAS_LIGHTGBM,
        "data_source": data_source,
        "data_source_label": (
            "NRCan / CO₂ Emissions Canada (Real Dataset)"
            if data_source == "nrcan_co2_canada"
            else "Physics-Consistent Synthetic Fallback (add NRCan CSV to data/raw/ for real data)"
        ),
        "data_hash": data_hash,
        "total_rows": int(len(df)),
        "dropped_invalid_rows": dropped_invalid,
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "split_strategy": split_strategy,
        "physics_benchmark": physics_benchmark,
        "best_model_test_metrics": test_metrics,
        "interval_calibration": {
            "target_coverage": 0.90,
            "empirical_test_coverage": empirical_coverage,
            "avg_interval_width_g_per_km": avg_interval_width,
            "cqr_q_hat": cqr_q_hat,
            "group_level_q_hat": group_cqr_q_hat,
            "group_level_test_coverage": group_coverage,
            "group_level_avg_width_g_per_km": group_width,
            "coverage_by_fuel": coverage_by_fuel,
            "coverage_by_class": coverage_by_class,
            "scope_note": (
                "Coverage measured on NRCan Canadian test split only — NOT guaranteed "
                "90% coverage for Indian-market vehicles."
            ),
        },
        "cv_results": cv_results,
        "global_shap_importance": global_shap,
        "slice_metrics_by_fuel": slice_by_fuel,
        "slice_metrics_by_class": slice_by_class,
        "training_quantiles": _compute_training_quantiles(X_train),
        "known_categories": known_categories,
        "efficiency": {
            "fit_time_ms": fit_ms,
            "inference_ms_per_row": inference_ms_per_row,
            "hardware": "CPU-only lightweight tabular model",
        },
        "sklearn_version": sklearn.__version__,
        "trained_at_utc": datetime.now(UTC).isoformat(),
        "limitations": _build_limitations(data_source),
    }

    with METADATA_PATH.open("w", encoding="utf-8") as fh:
        json.dump(metadata, fh, indent=2)

    print(f"Data source: {data_source} ({len(df)} rows)")
    print(f"Physics baseline (when consumption KNOWN): {physics_benchmark}")
    print(f"Best spec-only ML model (by 5-fold CV RMSE): {best_name}")
    print(f"Untouched test metrics: {test_metrics}")
    print(
        f"90% CQR interval coverage on test: {empirical_coverage * 100:.1f}% "
        f"(avg width: {avg_interval_width:.1f} g/km)"
    )
    print(f"Saved artifacts (incl. global SHAP + drift reference) to {ARTIFACTS_DIR}")
    return metadata


if __name__ == "__main__":
    train_and_evaluate()

"""Cached local and global SHAP helpers with grouped categorical contributions."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from carbon_predictor.features import get_clean_feature_label
from carbon_predictor.schemas import DriverContribution

try:
    import shap

    HAS_SHAP = True
except Exception:  # pragma: no cover
    HAS_SHAP = False

CATEGORICAL_PREFIXES = (
    ("fuel_type_", "Fuel"),
    ("vehicle_class_", "Class"),
    ("transmission_type_", "Transmission"),
    ("vehicle_size_tier_", "Size Tier"),
)

GROUP_LABELS = {
    "engine_size": "Engine Size (L)",
    "cylinders": "Cylinders",
    "gear_count": "Gear Count",
    "displacement_per_cylinder": "Displacement / Cylinder (L)",
    "fuel_type": "Fuel Type",
    "vehicle_class": "Vehicle Class",
    "transmission_type": "Transmission",
    "vehicle_size_tier": "Size Tier",
}


def _is_tree_model(estimator: Any) -> bool:
    return hasattr(estimator, "feature_importances_") or hasattr(estimator, "_predictors")


def build_tree_explainer(pipeline: Any) -> Any | None:
    """Build and return a reusable SHAP TreeExplainer for tree-based pipelines."""
    if not HAS_SHAP:
        return None
    try:
        estimator = pipeline.named_steps["model"]
        if _is_tree_model(estimator):
            return shap.TreeExplainer(estimator)
    except Exception:
        return None
    return None


def _map_encoded_to_group(fname: str) -> tuple[str, str]:
    for prefix, _label in CATEGORICAL_PREFIXES:
        if fname.startswith(prefix):
            return prefix.rstrip("_"), get_clean_feature_label(fname)
    return fname, get_clean_feature_label(fname)


def _group_local_shap_values(
    feat_names: list[str],
    x_row: np.ndarray,
    values: np.ndarray,
) -> list[tuple[str, str, float]]:
    """Aggregate OHE SHAP impacts into their parent categorical feature.

    Summing phi(active_cat) + sum(phi(inactive_cats)) preserves exact SHAP
    additivity while ensuring e.g. Diesel cars never display 'Fuel: Petrol (-5.2)'.
    """
    grouped: dict[str, list[Any]] = {}
    for fname, x_val, impact in zip(feat_names, x_row, values, strict=True):
        group_key, clean_label = _map_encoded_to_group(fname)
        is_cat = any(fname.startswith(p) for p, _ in CATEGORICAL_PREFIXES)
        if group_key not in grouped:
            grouped[group_key] = [0.0, None]
        grouped[group_key][0] += float(impact)
        if not is_cat:
            grouped[group_key][1] = clean_label
        elif float(x_val) > 0.5:
            grouped[group_key][1] = clean_label

    out: list[tuple[str, str, float]] = []
    for gkey, (total_impact, label) in grouped.items():
        if label is None:
            # Unseen category: fall back gracefully to parent label
            label = f"{GROUP_LABELS.get(gkey, gkey)}: (Unseen)"
        out.append((gkey, label, total_impact))
    return out


def explain_single_prediction(
    pipeline: Any,
    row_df: pd.DataFrame,
    top_k: int = 6,
    explainer: Any | None = None,
) -> list[DriverContribution]:
    """Return top grouped feature contributions pushing a tailpipe CO2 prediction up or down."""
    try:
        preprocessor = pipeline.named_steps["preprocess"]
        estimator = pipeline.named_steps["model"]
        X_trans = preprocessor.transform(row_df)
        feat_names = list(preprocessor.get_feature_names_out())

        values: np.ndarray | None = None
        if HAS_SHAP and _is_tree_model(estimator):
            active_explainer = explainer if explainer is not None else shap.TreeExplainer(estimator)
            shap_vals = active_explainer.shap_values(X_trans)
            arr = np.array(shap_vals)
            values = arr[0] if arr.ndim == 2 else arr
        elif hasattr(estimator, "coef_"):
            coef = np.array(estimator.coef_).ravel()
            values = coef * np.array(X_trans)[0]

        if values is None or len(values) != len(feat_names):
            return []

        grouped = _group_local_shap_values(feat_names, np.array(X_trans)[0], values)
        grouped.sort(key=lambda item: abs(item[2]), reverse=True)

        drivers: list[DriverContribution] = []
        for gkey, label, impact in grouped:
            if abs(impact) < 0.25:
                continue
            drivers.append(
                DriverContribution(
                    feature=gkey,
                    label=label,
                    impact_g_per_km=round(float(impact), 2),
                    direction="increases" if impact >= 0 else "decreases",
                )
            )
            if len(drivers) >= top_k:
                break
        return drivers
    except Exception:
        return []


def compute_global_shap(
    pipeline: Any,
    X_sample: pd.DataFrame,
    max_samples: int = 500,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Compute mean |SHAP| global importance grouped by raw feature name."""
    if X_sample.empty:
        return []
    try:
        sample = (
            X_sample.sample(n=max_samples, random_state=seed)
            if len(X_sample) > max_samples
            else X_sample
        )
        preprocessor = pipeline.named_steps["preprocess"]
        estimator = pipeline.named_steps["model"]
        X_trans = preprocessor.transform(sample)
        feat_names = list(preprocessor.get_feature_names_out())

        values: np.ndarray | None = None
        if HAS_SHAP and _is_tree_model(estimator):
            explainer = shap.TreeExplainer(estimator)
            shap_vals = explainer.shap_values(X_trans)
            values = np.array(shap_vals)
        elif hasattr(estimator, "coef_"):
            coef = np.array(estimator.coef_).ravel()
            values = np.array(X_trans) * coef[None, :]

        if values is None or values.ndim != 2 or values.shape[1] != len(feat_names):
            return []

        # Sum OHE columns within each parent feature per row, then take mean(|sum|)
        group_to_cols: dict[str, list[int]] = {}
        for idx, fname in enumerate(feat_names):
            gkey, _ = _map_encoded_to_group(fname)
            group_to_cols.setdefault(gkey, []).append(idx)

        results: list[dict[str, Any]] = []
        for gkey, cols in group_to_cols.items():
            grouped_row_shap = values[:, cols].sum(axis=1)
            mean_abs = float(np.mean(np.abs(grouped_row_shap)))
            results.append(
                {
                    "feature": gkey,
                    "label": GROUP_LABELS.get(gkey, gkey.replace("_", " ").title()),
                    "mean_abs_shap_g_per_km": round(mean_abs, 3),
                }
            )
        results.sort(key=lambda r: r["mean_abs_shap_g_per_km"], reverse=True)
        return results
    except Exception:
        return []

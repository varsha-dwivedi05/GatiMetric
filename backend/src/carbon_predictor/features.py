"""Leakage-free scikit-learn feature preprocessing builders."""

from __future__ import annotations

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

NUMERIC_FEATURES = [
    "engine_size",
    "cylinders",
    "gear_count",
    "displacement_per_cylinder",
]

CATEGORICAL_FEATURES = [
    "fuel_type",
    "vehicle_class",
    "transmission_type",
    "vehicle_size_tier",
]

RAW_SPEC_INPUT_COLS = [
    "engine_size",
    "cylinders",
    "gear_count",
    "displacement_per_cylinder",
    "fuel_type",
    "vehicle_class",
    "transmission_type",
    "vehicle_size_tier",
]


def build_preprocessor(scale_numeric: bool = True) -> ColumnTransformer:
    """Create a fresh ColumnTransformer (never reuse a mutated instance across fits)."""
    num_steps: list[tuple[str, object]] = [("imputer", SimpleImputer(strategy="median"))]
    if scale_numeric:
        num_steps.append(("scaler", StandardScaler()))

    cat_steps: list[tuple[str, object]] = [
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ]

    return ColumnTransformer(
        transformers=[
            ("num", Pipeline(steps=num_steps), NUMERIC_FEATURES),
            ("cat", Pipeline(steps=cat_steps), CATEGORICAL_FEATURES),
        ],
        verbose_feature_names_out=False,
    )


def get_clean_feature_label(raw_name: str) -> str:
    """Convert encoded feature name into a human-friendly label for UI/SHAP."""
    if raw_name.startswith("fuel_type_"):
        return f"Fuel: {raw_name.removeprefix('fuel_type_')}"
    if raw_name.startswith("vehicle_class_"):
        return f"Class: {raw_name.removeprefix('vehicle_class_')}"
    if raw_name.startswith("transmission_type_"):
        return f"Transmission: {raw_name.removeprefix('transmission_type_')}"
    if raw_name.startswith("vehicle_size_tier_"):
        return f"Size Tier: {raw_name.removeprefix('vehicle_size_tier_')}"
    mapping = {
        "engine_size": "Engine Size (L)",
        "cylinders": "Cylinders",
        "gear_count": "Gear Count",
        "displacement_per_cylinder": "Displacement / Cylinder (L)",
    }
    return mapping.get(raw_name, raw_name.replace("_", " ").title())

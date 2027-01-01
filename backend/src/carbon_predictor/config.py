"""Centralized paths, database URL, and cited India emission-factor configuration."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

# Resolve backend root reliably regardless of working directory.
REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = REPO_ROOT / "config" / "india_factors.yaml"
RAW_DATA_PATH = REPO_ROOT / "data" / "raw" / "co2_emissions_canada.csv"
SAMPLE_DATA_DIR = REPO_ROOT / "data" / "sample"
REFERENCE_VEHICLES_PATH = SAMPLE_DATA_DIR / "india_reference_vehicles.csv"
SAMPLE_FLEET_PATH = SAMPLE_DATA_DIR / "sample_fleet_dirty.csv"
ARTIFACTS_DIR = REPO_ROOT / "artifacts"
PLOTS_DIR = ARTIFACTS_DIR / "plots"
MODEL_BUNDLE_PATH = ARTIFACTS_DIR / "model_bundle.joblib"
METADATA_PATH = ARTIFACTS_DIR / "metadata.json"
COMPARISON_CSV_PATH = ARTIFACTS_DIR / "model_comparison.csv"
EVAL_SUMMARY_PATH = ARTIFACTS_DIR / "evaluation_summary.json"
DRIFT_REFERENCE_PATH = ARTIFACTS_DIR / "drift_reference.csv"
DEFAULT_DB_PATH = ARTIFACTS_DIR / "gatimetric.db"
JWT_SECRET_PATH = ARTIFACTS_DIR / ".jwt_secret"

RANDOM_STATE = 42

NUMERIC_SPEC_FEATURES = ["engine_size", "cylinders", "gear_count"]
CATEGORICAL_SPEC_FEATURES = [
    "fuel_type",
    "vehicle_class",
    "transmission_type",
    "vehicle_size_tier",
]
ALL_MODEL_FEATURES = (
    NUMERIC_SPEC_FEATURES
    + CATEGORICAL_SPEC_FEATURES
    + [
        "displacement_per_cylinder",
    ]
)

ALLOWED_PLOT_NAMES = (
    "pred_vs_actual.png",
    "residuals_by_fuel.png",
    "model_comparison_cv.png",
)


def get_database_url() -> str:
    """Return configured DATABASE_URL (defaults to local SQLite in artifacts/)."""
    return os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH.as_posix()}")


@lru_cache(maxsize=1)
def load_india_factors(path: Path = CONFIG_PATH) -> dict[str, Any]:
    """Load transparent, cited emission factors from YAML."""
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def clear_factors_cache() -> None:
    """Clear YAML factor cache (useful in tests)."""
    load_india_factors.cache_clear()


def get_grid_intensity(
    preset_key: str | None = None, custom_value: float | None = None
) -> tuple[float, str, str]:
    """Return (gco2_per_kwh, label, source) for the selected grid configuration."""
    if custom_value is not None:
        return float(custom_value), "Custom grid intensity", "User-supplied override"
    factors = load_india_factors()
    grid_cfg = factors["grid_intensity_gco2_per_kwh"]
    key = preset_key or grid_cfg["default_preset"]
    preset = grid_cfg["presets"].get(key)
    if preset is None:
        default_key = grid_cfg["default_preset"]
        preset = grid_cfg["presets"][default_key]
    return float(preset["gco2_per_kwh"]), preset["label"], preset["source"]

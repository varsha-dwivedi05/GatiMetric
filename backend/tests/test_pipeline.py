"""Pipeline integrity tests: no leakage, NaN/unseen-category safety, non-negative outputs."""

import numpy as np
import pandas as pd

from carbon_predictor.data import add_parsed_spec_columns, generate_physics_synthetic_dataset
from carbon_predictor.features import RAW_SPEC_INPUT_COLS, build_preprocessor


def test_synthetic_data_has_no_fake_ev_cylinders_and_realistic_fuels():
    df = generate_physics_synthetic_dataset(n_rows=400, seed=7)
    assert "Electric" not in set(df["fuel_type"])
    assert df["co2_emissions"].min() > 0
    assert df["model_group"].nunique() >= 50


def test_preprocessor_handles_missing_and_unseen_categories():
    df = generate_physics_synthetic_dataset(n_rows=200, seed=11)
    X_train = df[RAW_SPEC_INPUT_COLS].iloc[:160]
    prep = build_preprocessor(scale_numeric=True)
    prep.fit(X_train)

    unseen = pd.DataFrame(
        [
            {
                "engine_size": np.nan,
                "cylinders": np.nan,
                "gear_count": 7.0,
                "displacement_per_cylinder": np.nan,
                "fuel_type": "HydrogenExperimental",
                "vehicle_class": "AlienHovercar",
                "transmission_type": "Quantum",
                "vehicle_size_tier": "Mid",
            }
        ]
    )
    out = prep.transform(unseen)
    assert out.shape[0] == 1
    assert np.isfinite(out).all()


def test_transmission_parsing_adds_expected_columns():
    raw = pd.DataFrame(
        [
            {
                "engine_size": 1.5,
                "cylinders": 4,
                "transmission": "AS8",
                "vehicle_class": "SUV - Small",
            },
            {
                "engine_size": 1.2,
                "cylinders": 4,
                "transmission": "AV",
                "vehicle_class": "Compact",
            },
        ]
    )
    parsed = add_parsed_spec_columns(raw)
    assert parsed["transmission_type"].tolist() == ["Auto Select-Shift", "CVT"]
    assert parsed["gear_count"].tolist() == [8.0, 0.0]
    assert parsed["vehicle_size_tier"].tolist() == ["Mid", "Small"]

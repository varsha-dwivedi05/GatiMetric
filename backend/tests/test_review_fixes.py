"""Tests for senior review fixes: slice reliability, prod guard, rate limit, sanity script."""

from __future__ import annotations

import pytest
from api.main import app, reset_rate_limiter, validate_loaded_model_source
from fastapi.testclient import TestClient

from carbon_predictor.predict import CarbonEstimator
from carbon_predictor.schemas import VehicleSpecInput


def test_health_exposes_data_source():
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert "data_source" in body
    assert body["data_source"] in ("nrcan_co2_canada", "synthetic_fallback")


def test_diesel_spec_only_surfaces_slice_reliability_warning():
    est = CarbonEstimator()
    if est.metadata.get("data_source") != "nrcan_co2_canada":
        pytest.skip("Slice warning thresholds target real NRCan metadata")
    pred = est.predict(
        VehicleSpecInput(
            fuel_type="Diesel",
            engine_size=2.0,
            cylinders=4,
            transmission="A6",
            vehicle_class="SUV - Small",
        ),
        include_explanations=False,
    )
    assert pred.estimation_mode == "ml_spec"
    assert pred.slice_reliability_level == "low"
    assert pred.slice_reliability_note is not None
    assert "Diesel" in pred.slice_reliability_note


def test_production_guard_refuses_synthetic_fallback(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("ALLOW_SYNTHETIC_MODEL", raising=False)
    monkeypatch.delenv("REQUIRE_REAL_DATA", raising=False)
    with pytest.raises(RuntimeError, match="synthetic_fallback"):
        validate_loaded_model_source({"data_source": "synthetic_fallback"})

    # Real data passes guard
    validate_loaded_model_source({"data_source": "nrcan_co2_canada"})

    # Explicit opt-in allows synthetic
    monkeypatch.setenv("ALLOW_SYNTHETIC_MODEL", "true")
    validate_loaded_model_source({"data_source": "synthetic_fallback"})


def test_rate_limiter_returns_429(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    reset_rate_limiter()
    client = TestClient(app)
    statuses = []
    for _ in range(22):
        r = client.post("/auth/login", json={"email": "nobody@test.local", "password": "wrong"})
        statuses.append(r.status_code)
    reset_rate_limiter()
    assert 429 in statuses

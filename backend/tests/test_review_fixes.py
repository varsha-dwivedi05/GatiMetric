"""Tests for senior review fixes (round 1 & 2)."""

from __future__ import annotations

import pytest
from api.main import (
    _RATE_BUCKETS,
    _resolve_client_ip,
    app,
    reset_rate_limiter,
    validate_loaded_model_source,
)
from fastapi.testclient import TestClient

from carbon_predictor.auth import _get_jwt_secret
from carbon_predictor.predict import CarbonEstimator, validate_artifact_consistency
from carbon_predictor.schemas import VehicleSpecInput


def test_health_and_ready_check_db():
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["data_source"] in ("nrcan_co2_canada", "synthetic_fallback")
    assert isinstance(body["database_ready"], bool)
    ready = client.get("/ready")
    assert ready.status_code in (200, 503)


def test_diesel_slice_reliability_and_sample_sizes():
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
    assert pred.slice_fuel_sample_size is not None and pred.slice_fuel_sample_size > 0
    assert pred.slice_class_sample_size is not None and pred.slice_class_sample_size > 0
    assert pred.slice_reliability_note is not None and "Diesel" in pred.slice_reliability_note


def test_production_guard_refuses_synthetic_fallback(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("ALLOW_SYNTHETIC_MODEL", raising=False)
    monkeypatch.delenv("REQUIRE_REAL_DATA", raising=False)
    with pytest.raises(RuntimeError, match="synthetic_fallback"):
        validate_loaded_model_source({"data_source": "synthetic_fallback"})
    validate_loaded_model_source({"data_source": "nrcan_co2_canada"})
    monkeypatch.setenv("ALLOW_SYNTHETIC_MODEL", "true")
    validate_loaded_model_source({"data_source": "synthetic_fallback"})


def test_jwt_secret_mandatory_in_production(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(RuntimeError, match="32 characters"):
        _get_jwt_secret()
    monkeypatch.setenv("JWT_SECRET", "short")
    with pytest.raises(RuntimeError, match="32 characters"):
        _get_jwt_secret()
    monkeypatch.setenv("JWT_SECRET", "a" * 32)
    assert _get_jwt_secret() == b"a" * 32


def test_artifact_consistency_checks():
    est = CarbonEstimator()
    with pytest.raises(ValueError, match="missing required"):
        validate_artifact_consistency({"model_name": "X"}, est.metadata)
    bad_meta = {**est.metadata, "model_name": "WrongModel"}
    with pytest.raises(ValueError, match="Model name mismatch"):
        validate_artifact_consistency(est.bundle, bad_meta)
    bad_aid = {**est.metadata, "artifact_id": "mismatch123456"}
    with pytest.raises(ValueError, match="Artifact ID mismatch"):
        validate_artifact_consistency(est.bundle, bad_aid)


def test_rate_limiter_trusted_proxy_and_429(monkeypatch: pytest.MonkeyPatch):
    class _FakeClient:
        host = "10.0.0.1"

    class _FakeReq:
        client = _FakeClient()
        headers = {"x-forwarded-for": "203.0.113.5, 10.0.0.1"}

    monkeypatch.delenv("TRUST_PROXY_HEADERS", raising=False)
    monkeypatch.delenv("TRUSTED_PROXIES", raising=False)
    assert _resolve_client_ip(_FakeReq()) == "10.0.0.1"  # untrusted spoof ignored

    monkeypatch.setenv("TRUSTED_PROXIES", "10.0.0.1")
    assert _resolve_client_ip(_FakeReq()) == "203.0.113.5"

    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    reset_rate_limiter()
    client = TestClient(app)
    statuses = [
        client.post(
            "/auth/login", json={"email": "nobody@test.local", "password": "wrong"}
        ).status_code
        for _ in range(22)
    ]
    assert 429 in statuses
    assert len(_RATE_BUCKETS) <= 4096
    reset_rate_limiter()


def test_csv_upload_rejects_too_many_columns_and_long_fields():
    client = TestClient(app)
    many_cols = ",".join(f"c{i}" for i in range(55)) + "\n" + ",".join("1" for _ in range(55))
    r_cols = client.post("/audit", files={"file": ("wide.csv", many_cols.encode(), "text/csv")})
    assert r_cols.status_code == 413

    long_val = "x" * 300
    csv_long = f"fuel_type,vehicle_class,make\nPetrol,Compact,{long_val}\n"
    r_long = client.post("/audit", files={"file": ("long.csv", csv_long.encode(), "text/csv")})
    assert r_long.status_code == 422

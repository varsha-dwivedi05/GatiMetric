"""FastAPI endpoint integration tests."""

from api.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_health_and_factors():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    fac = client.get("/factors")
    assert fac.status_code == 200
    assert (
        fac.json()["grid_intensity_gco2_per_kwh"]["presets"]["india_national_fy24_25"][
            "gco2_per_kwh"
        ]
        == 710.0
    )


def test_predict_ml_spec_mode_and_ev_grid_mode():
    ml_res = client.post(
        "/predict",
        json={
            "fuel_type": "Petrol",
            "engine_size": 1.5,
            "cylinders": 4,
            "transmission": "A6",
            "vehicle_class": "SUV - Small",
            "annual_km": 15000,
            "driving_profile": "city_india_traffic",
        },
    )
    assert ml_res.status_code == 200
    data = ml_res.json()
    assert data["estimation_mode"] == "ml_spec"
    assert (
        data["interval_low_g_per_km"]
        <= data["operating_co2_g_per_km"]
        <= data["interval_high_g_per_km"]
    )
    assert data["operating_co2_g_per_km"] >= 0

    ev_res = client.post(
        "/predict",
        json={
            "fuel_type": "Electric",
            "engine_size": 0.0,
            "cylinders": 0,
            "transmission": "AV",
            "vehicle_class": "SUV - Small",
            "kwh_per_100km": 14.5,
            "annual_km": 15000,
            "driving_profile": "city_india_traffic",
        },
    )
    assert ev_res.status_code == 200
    ev = ev_res.json()
    assert ev["estimation_mode"] == "ev_grid"
    assert ev["tailpipe_co2_g_per_km"] == 0.0
    assert ev["operating_co2_g_per_km"] > 0


def test_predict_physics_anomaly_flag():
    res = client.post(
        "/predict",
        json={
            "fuel_type": "Petrol",
            "engine_size": 1.5,
            "cylinders": 4,
            "transmission": "M6",
            "vehicle_class": "Van - Passenger",
            "fuel_consumption": 7.5,
            "reported_co2_g_per_km": 310.0,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["estimation_mode"] == "physics"
    assert body["anomaly_flag"] is True


def test_compare_and_sample_audit():
    cmp_res = client.post("/compare", json={"segment": "SUV", "annual_km": 15000})
    assert cmp_res.status_code == 200
    assert len(cmp_res.json()["vehicles"]) >= 3

    aud_res = client.post("/audit/sample")
    assert aud_res.status_code == 200
    assert aud_res.json()["summary"]["total_vehicles"] == 20

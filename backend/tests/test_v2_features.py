"""Comprehensive tests for GatiMetric v2 features: E20, OOD, 2W/3W/LCV, drift, SHAP, auth & PDF."""

from __future__ import annotations

import io

import pandas as pd
import pytest
from api.main import app
from fastapi.testclient import TestClient

from carbon_predictor import db as db_mod
from carbon_predictor.advisor import audit_fleet_csv, compare_vehicles_india, list_reference_catalog
from carbon_predictor.config import SAMPLE_FLEET_PATH
from carbon_predictor.physics import (
    ev_grid_co2_g_per_km,
    stoichiometry_co2_g_per_km,
)
from carbon_predictor.predict import CarbonEstimator
from carbon_predictor.reports import generate_comparison_pdf, generate_fleet_audit_pdf
from carbon_predictor.schemas import BuyerCompareRequest, VehicleSpecInput

client = TestClient(app)


def test_default_cea_fy25_26_and_td_loss():
    fac = client.get("/factors").json()
    grid = fac["grid_intensity_gco2_per_kwh"]
    assert grid["default_preset"] == "india_national_fy25_26"
    assert grid["presets"]["india_national_fy25_26"]["gco2_per_kwh"] == 675.0
    assert grid["presets"]["india_national_fy25_26"]["operating_margin_gco2"] == 963.0
    assert grid["presets"]["india_national_fy25_26"]["build_margin_gco2"] == 446.0
    assert grid["presets"]["india_national_fy25_26"]["combined_margin_gco2"] == 705.0
    assert "liters_equivalent_to_kg" not in fac["fuel_emission_factors"]["CNG"]

    base = ev_grid_co2_g_per_km(14.5, 675.0, include_td_loss=False)
    with_td = ev_grid_co2_g_per_km(14.5, 675.0, include_td_loss=True)
    assert with_td > base
    assert with_td == pytest.approx(base / 0.85, rel=0.01)


def test_unknown_fuel_does_not_silently_fallback_to_petrol():
    with pytest.raises(ValueError, match="Unsupported fuel_type"):
        stoichiometry_co2_g_per_km(7.0, "LPG")


def test_e20_spec_only_has_no_cost_inversion_and_no_unseen_ood():
    est = CarbonEstimator()
    petrol = est.predict(
        VehicleSpecInput(
            fuel_type="Petrol",
            engine_size=1.5,
            cylinders=4,
            transmission="A6",
            vehicle_class="SUV - Small",
            annual_km=15000,
            driving_profile="city_india_traffic",
        )
    )
    e20 = est.predict(
        VehicleSpecInput(
            fuel_type="Petrol (E20)",
            engine_size=1.5,
            cylinders=4,
            transmission="A6",
            vehicle_class="SUV - Small",
            annual_km=15000,
            driving_profile="city_india_traffic",
        )
    )
    # E20 cost should equal Petrol baseline cost (NO +25% cost inversion bug!).
    assert e20.annual_energy_cost_inr == pytest.approx(petrol.annual_energy_cost_inr, abs=1.0)
    # Net fossil CO2 is scaled by 1.85 / 2.31.
    assert e20.tailpipe_co2_g_per_km == pytest.approx(
        petrol.tailpipe_co2_g_per_km * (1.85 / 2.31), abs=0.5
    )
    assert e20.ood_warning is False
    assert any("biogenic" in c.lower() for c in e20.caveats)


def test_categorical_ood_detection():
    est = CarbonEstimator()
    res = est.predict(
        VehicleSpecInput(
            fuel_type="Petrol",
            engine_size=1.5,
            cylinders=4,
            transmission="M5",
            vehicle_class="AlienHovercar",
        )
    )
    assert res.ood_warning is True
    assert any("vehicle_class" in d and "AlienHovercar" in d for d in res.ood_details)


def test_custom_prices_flow_into_predict():
    est = CarbonEstimator()
    cheap = est.predict(
        VehicleSpecInput(
            fuel_type="Electric",
            engine_size=0.0,
            cylinders=0,
            transmission="AV",
            vehicle_class="SUV - Small",
            kwh_per_100km=14.5,
            electricity_price_inr=5.0,
        )
    )
    expensive = est.predict(
        VehicleSpecInput(
            fuel_type="Electric",
            engine_size=0.0,
            cylinders=0,
            transmission="AV",
            vehicle_class="SUV - Small",
            kwh_per_100km=14.5,
            electricity_price_inr=15.0,
        )
    )
    assert expensive.annual_energy_cost_inr == pytest.approx(
        cheap.annual_energy_cost_inr * 3.0, rel=0.01
    )


def test_shap_grouped_no_inactive_fuel_and_cached_explainer():
    est = CarbonEstimator()
    assert est.explainer is not None
    diesel = est.predict(
        VehicleSpecInput(
            fuel_type="Diesel",
            engine_size=2.0,
            cylinders=4,
            transmission="A6",
            vehicle_class="SUV - Standard",
        )
    )
    assert diesel.top_drivers
    fuel_labels = [d.label for d in diesel.top_drivers if d.label.startswith("Fuel:")]
    assert all("Petrol" not in lbl for lbl in fuel_labels)
    assert est.metadata.get("global_shap_importance")


def test_2w_3w_lcv_factor_lookup_routing():
    est = CarbonEstimator()
    scooter = est.predict(
        VehicleSpecInput(
            fuel_type="Petrol",
            engine_size=0.11,
            cylinders=1,
            transmission="AV",
            vehicle_class="Two-Wheeler (≤100cc)",
            annual_km=8000,
        )
    )
    assert scooter.estimation_mode == "factor_lookup"
    assert scooter.tailpipe_co2_g_per_km == pytest.approx(29.0, abs=0.1)

    e_auto = est.predict(
        VehicleSpecInput(
            fuel_type="Electric",
            engine_size=0.0,
            cylinders=0,
            transmission="AV",
            vehicle_class="Three-Wheeler",
            kwh_per_100km=7.0,
            include_td_loss=True,
        )
    )
    assert e_auto.estimation_mode == "factor_lookup"
    assert e_auto.tailpipe_co2_g_per_km == 0.0
    assert e_auto.operating_co2_g_per_km > 0

    lcv = est.predict(
        VehicleSpecInput(
            fuel_type="Diesel",
            engine_size=2.5,
            cylinders=4,
            transmission="M5",
            vehicle_class="LCV (<3.5T)",
        )
    )
    assert lcv.estimation_mode == "factor_lookup"
    assert lcv.tailpipe_co2_g_per_km == pytest.approx(307.0, abs=0.1)


def test_compare_baseline_is_highest_petrol_and_null_payback():
    res = compare_vehicles_india(BuyerCompareRequest(segment="SUV", horizon_years=10))
    petrols = [v for v in res["vehicles"] if v["fuel_type"] == "Petrol"]
    highest = max(petrols, key=lambda v: v["operating_co2_g_per_km"])
    assert res["baseline_label"] == highest["label"]
    base_row = next(v for v in res["vehicles"] if v["is_baseline"])
    assert base_row["cost_payback_years"] is None
    assert res["horizon_years"] == 10
    assert res["battery_mfg_kg_per_kwh"] == 75.0
    assert res["decision_brief"]["headline"]


def test_catalog_search_and_plots_endpoint():
    cat = list_reference_catalog(q="scooter")
    assert cat["count"] >= 2
    api_cat = client.get("/catalog", params={"segment": "Three-Wheeler"})
    assert api_cat.status_code == 200
    assert api_cat.json()["count"] >= 3

    bad_plot = client.get("/model-plots/../../etc/passwd")
    assert bad_plot.status_code in (404, 400)
    ok_plot = client.get("/model-plots/pred_vs_actual.png")
    assert ok_plot.status_code == 200
    assert ok_plot.headers["content-type"] == "image/png"


def test_fleet_messy_rows_aliases_cylinders_zero_km_inf_and_negative_swap():
    est = CarbonEstimator()
    messy = pd.DataFrame(
        [
            {
                "vehicle_id": "M-01",
                "vehicle_class": "Compact",
                "fuel_type": "petrol",
                "engine_size": 1.2,
                "cylinders": 4,
                "annual_km": 0,
            },
            {
                "vehicle_id": "M-02",
                "vehicle_class": "Two-Wheeler",
                "fuel_type": "Petrol",
                "engine_size": 0.125,
                "cylinders": 1,
                "annual_km": 10000,
            },
            {
                "vehicle_id": "M-03",
                "vehicle_class": "Compact",
                "fuel_type": "BEV",
                "annual_km": 20000,
            },
            {
                "vehicle_id": "M-04",
                "vehicle_class": "Compact",
                "fuel_type": "LPG",
                "annual_km": 15000,
            },
            {
                "vehicle_id": "M-05",
                "vehicle_class": "SUV - Small",
                "fuel_type": "Petrol",
                "engine_size": 10.0,
                "cylinders": 4,
                "annual_km": 15000,
            },
            {
                "vehicle_id": "M-06",
                "vehicle_class": "SUV - Small",
                "fuel_type": "Diesel",
                "engine_size": 1.5,
                "cylinders": 4,
                "annual_km": float("inf"),
            },
            {
                "vehicle_id": "M-07",
                "vehicle_class": "SUV - Small",
                "fuel_type": "Petrol",
                "engine_size": 1.5,
                "cylinders": 4,
                "fuel_consumption": 7.0,
                "reported_co2_g_per_km": -25,
                "annual_km": 15000,
            },
            {
                "vehicle_id": "M-08",
                "vehicle_class": "Compact",
                "fuel_type": "CNG",
                "engine_size": 1.2,
                "cylinders": 4,
                "fuel_consumption": 3.5,
                "annual_km": 25000,
            },
            {
                "vehicle_id": "M-09",
                "vehicle_class": "SUV - Standard",
                "fuel_type": "Hybrid",
                "engine_size": 2.0,
                "cylinders": 4,
                "fuel_consumption": 4.2,
                "annual_km": 20000,
            },
            {
                "vehicle_id": "M-10",
                "vehicle_class": "Mid-size",
                "fuel_type": "diesel",
                "engine_size": 1.5,
                "cylinders": 4,
                "annual_km": 18000,
            },
            {
                "vehicle_id": "M-11",
                "vehicle_class": "SUV - Small",
                "fuel_type": "cng",
                "engine_size": 1.5,
                "cylinders": 4,
                "annual_km": 12000,
            },
        ]
    )
    res = audit_fleet_csv(messy, est, custom_grid_gco2_per_kwh=900.0, include_td_loss=True)
    assert res["summary"]["skipped_rows_count"] == 3  # LPG, engine=10, inf km
    zero_row = next(r for r in res["vehicles"] if r["vehicle_id"] == "M-01")
    assert zero_row["annual_km"] == 0.0
    assert zero_row["annual_co2_tonnes"] == 0.0
    scooter_row = next(r for r in res["vehicles"] if r["vehicle_id"] == "M-02")
    assert scooter_row["estimation_mode"] == "factor_lookup"
    neg_rep = next(r for r in res["vehicles"] if r["vehicle_id"] == "M-07")
    assert neg_rep["anomaly_flag"] is True
    cng_row = next(r for r in res["vehicles"] if r["vehicle_id"] == "M-08")
    # At 900 g/kWh + T&D loss, replacing an efficient CNG hatchback with EV emits MORE CO2!
    assert cng_row["ev_switch_co2_saving_t_yr"] < 0
    assert res["drift_check"]["n_4w_ice_rows_checked"] >= 5


def test_audit_csv_endpoint_with_invalid_rows_returns_200():
    csv_text = (
        "vehicle_id,vehicle_class,fuel_type,engine_size,cylinders,annual_km\n"
        "OK-1,Compact,petrol,1.2,4,15000\n"
        "BAD-1,Compact,LPG,1.2,4,15000\n"
    )
    res = client.post(
        "/audit",
        files={"file": ("fleet.csv", io.BytesIO(csv_text.encode("utf-8")), "text/csv")},
        data={"include_td_loss": "true", "electricity_price_inr": "11.0"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["summary"]["total_vehicles"] == 1
    assert body["summary"]["skipped_rows_count"] == 1


def test_auth_saved_workspace_and_pdf_generation(tmp_path, monkeypatch):
    test_db = tmp_path / "test_gatimetric.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{test_db.as_posix()}")
    db_mod.init_db()

    # Guest access to saved endpoints blocked
    assert client.get("/saved/audits").status_code == 401

    reg = client.post(
        "/auth/register",
        json={"name": "Asha Rao", "email": "asha@example.com", "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    assert client.get("/auth/me").json()["email"] == "asha@example.com"

    # Duplicate email returns 409
    dup = client.post(
        "/auth/register",
        json={"name": "Asha 2", "email": "asha@example.com", "password": "StrongPassword123!"},
    )
    assert dup.status_code == 409

    # Save fleet audit & export PDF
    audit = audit_fleet_csv(pd.read_csv(SAMPLE_FLEET_PATH), CarbonEstimator())
    saved_a = client.post(
        "/saved/audits",
        json={"title": "Mumbai Q4 Fleet", "audit_result": audit},
    )
    assert saved_a.status_code == 201
    audit_id = saved_a.json()["id"]

    pdf_res = client.get(f"/saved/audits/{audit_id}/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-")

    # Trends populated
    trends = client.get("/saved/trends")
    assert trends.status_code == 200
    assert len(trends.json()["items"]) == 1

    # Save comparison & export PDF
    cmp_out = compare_vehicles_india(BuyerCompareRequest(segment="SUV"))
    saved_c = client.post(
        "/saved/comparisons",
        json={
            "title": "SUV Buyer Eval",
            "request_params": {"segment": "SUV"},
            "comparison_result": cmp_out,
        },
    )
    assert saved_c.status_code == 201
    cmp_id = saved_c.json()["id"]
    cmp_pdf = client.get(f"/saved/comparisons/{cmp_id}/pdf")
    assert cmp_pdf.status_code == 200
    assert cmp_pdf.content.startswith(b"%PDF-")

    # Direct PDF helper check
    assert generate_fleet_audit_pdf("Direct", audit).startswith(b"%PDF-")
    assert generate_comparison_pdf("Direct", cmp_out).startswith(b"%PDF-")

    # Delete & logout
    assert client.delete(f"/saved/audits/{audit_id}").status_code == 200
    assert client.delete(f"/saved/comparisons/{cmp_id}").status_code == 200
    assert client.post("/auth/logout").status_code == 200
    assert client.get("/auth/me").status_code == 401

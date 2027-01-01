"""Tests for buyer grid-aware comparison and fleet CSV prioritization."""

import pandas as pd

from carbon_predictor.advisor import audit_fleet_csv, compare_vehicles_india
from carbon_predictor.config import SAMPLE_FLEET_PATH
from carbon_predictor.predict import CarbonEstimator
from carbon_predictor.schemas import BuyerCompareRequest


def test_buyer_compare_shows_cleaner_grid_lowers_ev_emissions():
    coal = compare_vehicles_india(
        BuyerCompareRequest(segment="SUV", custom_grid_gco2_per_kwh=750.0, annual_km=15000)
    )
    solar = compare_vehicles_india(
        BuyerCompareRequest(segment="SUV", custom_grid_gco2_per_kwh=100.0, annual_km=15000)
    )
    ev_coal = next(v for v in coal["vehicles"] if v["fuel_type"] == "Electric")
    ev_solar = next(v for v in solar["vehicles"] if v["fuel_type"] == "Electric")
    assert ev_solar["operating_co2_g_per_km"] < ev_coal["operating_co2_g_per_km"]
    assert ev_coal["operating_co2_g_per_km"] > 0


def test_fleet_audit_imputes_missing_and_flags_anomaly():
    est = CarbonEstimator()
    df = pd.read_csv(SAMPLE_FLEET_PATH)
    result = audit_fleet_csv(df, est)
    summary = result["summary"]
    assert summary["total_vehicles"] == len(df)
    assert summary["missing_consumption_imputed_by_ml"] >= 3
    assert summary["anomalies_flagged"] >= 1
    assert summary["total_annual_co2_low_tonnes"] <= summary["total_annual_co2_tonnes"]
    assert summary["total_annual_co2_tonnes"] <= summary["total_annual_co2_high_tonnes"]

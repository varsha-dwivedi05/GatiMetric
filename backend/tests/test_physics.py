"""Physics, stoichiometry, India grid EV math, and anomaly check unit tests."""

import pytest

from carbon_predictor.physics import (
    check_consumption_anomaly,
    ev_grid_co2_g_per_km,
    operating_co2_g_per_km,
    stoichiometry_co2_g_per_km,
)


def test_diesel_emits_more_than_petrol_per_liter():
    petrol = stoichiometry_co2_g_per_km(10.0, "Petrol")
    diesel = stoichiometry_co2_g_per_km(10.0, "Diesel")
    assert petrol == pytest.approx(231.0, abs=0.5)
    assert diesel == pytest.approx(268.0, abs=0.5)
    assert diesel > petrol


def test_ev_tailpipe_is_zero_but_india_grid_is_positive():
    assert stoichiometry_co2_g_per_km(14.0, "Electric") == 0.0
    # 14 kWh/100km * 710 gCO2/kWh * 1.10 charging loss / 100 = 109.34 gCO2/km
    grid_co2 = ev_grid_co2_g_per_km(14.0, 710.0, charging_loss_fraction=0.10)
    assert grid_co2 == pytest.approx(109.34, abs=0.1)


def test_city_traffic_uplift_increases_operating_co2():
    base = 150.0
    hwy = operating_co2_g_per_km(base, "Petrol", "highway", include_wtt=False)
    city = operating_co2_g_per_km(base, "Petrol", "city_india_traffic", include_wtt=False)
    city_wtt = operating_co2_g_per_km(base, "Petrol", "city_india_traffic", include_wtt=True)
    assert hwy < city < city_wtt


def test_anomaly_detector_flags_bad_fleet_log():
    ok_flag, _ = check_consumption_anomaly(173.0, 7.5, "Petrol")
    bad_flag, msg = check_consumption_anomaly(310.0, 7.5, "Petrol")
    assert ok_flag is False
    assert bad_flag is True
    assert msg is not None and "deviates" in msg

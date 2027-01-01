"""Pydantic schema guardrail tests preventing physically impossible inputs."""

import pytest
from pydantic import ValidationError

from carbon_predictor.schemas import VehicleSpecInput


def test_ev_rejects_engine_and_cylinders():
    with pytest.raises(ValidationError):
        VehicleSpecInput(fuel_type="Electric", engine_size=2.0, cylinders=4)


def test_ev_rejects_liquid_fuel_consumption():
    with pytest.raises(ValidationError):
        VehicleSpecInput(
            fuel_type="Electric",
            engine_size=0.0,
            cylinders=0,
            fuel_consumption=8.0,
        )


def test_valid_ev_passes():
    spec = VehicleSpecInput(
        fuel_type="Electric",
        engine_size=0.0,
        cylinders=0,
        kwh_per_100km=14.5,
        vehicle_class="SUV - Small",
    )
    assert spec.fuel_type == "Electric"


def test_ice_requires_positive_engine_and_cylinders():
    with pytest.raises(ValidationError):
        VehicleSpecInput(fuel_type="Petrol", engine_size=0.0, cylinders=4)
    with pytest.raises(ValidationError):
        VehicleSpecInput(fuel_type="Diesel", engine_size=1.5, cylinders=1)

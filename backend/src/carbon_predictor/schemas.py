"""Pydantic schemas for strict input/output contracts across ML, advisor, auth, and API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from carbon_predictor.physics import allows_single_cylinder, normalize_vehicle_class

FuelType = Literal[
    "Petrol",
    "Premium Petrol",
    "Petrol (E20)",
    "Diesel",
    "CNG",
    "Hybrid",
    "E85",
    "Electric",
]

DrivingProfile = Literal["highway", "mixed", "city_india_traffic"]


class VehicleSpecInput(BaseModel):
    """Single vehicle estimation request."""

    fuel_type: FuelType = "Petrol"
    engine_size: float = Field(
        default=1.5, ge=0.0, le=8.5, description="Engine displacement in liters (0 for EV)"
    )
    cylinders: int = Field(default=4, ge=0, le=16, description="Cylinder count (0 for EV)")
    transmission: str = Field(
        default="A6", min_length=1, max_length=12, description="Code e.g. M5, A6, AM7, AV"
    )
    vehicle_class: str = Field(default="SUV - Small", min_length=1, max_length=60)
    make: str | None = Field(default=None, max_length=60)
    fuel_consumption: float | None = Field(
        default=None,
        gt=0.0,
        le=40.0,
        description="Optional L/100km (or kg/100km for CNG). When omitted, spec-only ML is used.",
    )
    kwh_per_100km: float | None = Field(
        default=None,
        gt=0.0,
        le=80.0,
        description="Optional EV energy consumption in kWh/100km.",
    )
    reported_co2_g_per_km: float | None = Field(
        default=None,
        ge=0.0,
        le=1200.0,
        description="Optional reported CO2 value to check for anomalies vs. physics.",
    )
    annual_km: float = Field(default=15000.0, ge=0.0, le=250000.0)
    driving_profile: DrivingProfile = "mixed"
    grid_preset: str | None = "india_national_fy25_26"
    custom_grid_gco2_per_kwh: float | None = Field(default=None, ge=10.0, le=1200.0)
    include_wtt: bool = False
    include_td_loss: bool = False
    petrol_price_inr: float | None = Field(default=None, gt=10.0, le=300.0)
    diesel_price_inr: float | None = Field(default=None, gt=10.0, le=300.0)
    cng_price_inr: float | None = Field(default=None, gt=10.0, le=300.0)
    electricity_price_inr: float | None = Field(default=None, gt=0.5, le=50.0)

    @model_validator(mode="after")
    def validate_powertrain_physics(self) -> VehicleSpecInput:
        if self.fuel_type == "Electric":
            if self.engine_size > 0 or self.cylinders > 0:
                raise ValueError("Electric vehicles must have engine_size=0 and cylinders=0.")
            if self.fuel_consumption is not None:
                raise ValueError("Use kwh_per_100km (not fuel_consumption) for Electric vehicles.")
        else:
            if self.engine_size <= 0:
                raise ValueError("Combustion/hybrid vehicles require engine_size > 0.")
            min_cyl = 1 if allows_single_cylinder(self.vehicle_class) else 2
            if self.cylinders < min_cyl:
                canon_cls = normalize_vehicle_class(self.vehicle_class)
                raise ValueError(
                    f"Combustion/hybrid {canon_cls} vehicles require cylinders >= {min_cyl}."
                )
        return self


class DriverContribution(BaseModel):
    feature: str
    label: str
    impact_g_per_km: float
    direction: Literal["increases", "decreases"]


class PredictionResponse(BaseModel):
    estimation_mode: Literal["physics", "ml_spec", "ev_grid", "factor_lookup"]
    estimation_explanation: str
    tailpipe_co2_g_per_km: float
    operating_co2_g_per_km: float
    interval_low_g_per_km: float
    interval_high_g_per_km: float
    annual_co2_tonnes: float
    annual_co2_low_tonnes: float
    annual_co2_high_tonnes: float
    annual_energy_cost_inr: float
    tree_equivalents_per_year: float
    grid_gco2_per_kwh_used: float | None = None
    grid_source: str | None = None
    charging_loss_fraction: float | None = None
    include_td_loss: bool = False
    td_loss_fraction: float | None = None
    real_world_uplift_factor: float
    include_wtt: bool
    anomaly_flag: bool
    anomaly_message: str | None = None
    ood_warning: bool
    ood_details: list[str] = Field(default_factory=list)
    slice_reliability_level: Literal["ok", "caution", "low"] | None = None
    slice_reliability_note: str | None = None
    slice_fuel_sample_size: int | None = None
    slice_class_sample_size: int | None = None
    caveats: list[str] = Field(default_factory=list)
    factor_source: str | None = None
    top_drivers: list[DriverContribution] = Field(default_factory=list)
    model_used: str
    data_source: str


class BuyerCompareRequest(BaseModel):
    segment: str | None = None
    annual_km: float = Field(default=15000.0, gt=500.0, le=200000.0)
    driving_profile: DrivingProfile = "city_india_traffic"
    grid_preset: str | None = "india_national_fy25_26"
    custom_grid_gco2_per_kwh: float | None = Field(default=None, ge=10.0, le=1200.0)
    include_wtt: bool = True
    include_td_loss: bool = False
    petrol_price_inr: float = Field(default=103.0, gt=10.0, le=300.0)
    diesel_price_inr: float = Field(default=90.0, gt=10.0, le=300.0)
    cng_price_inr: float = Field(default=80.0, gt=10.0, le=300.0)
    electricity_price_inr: float = Field(default=8.5, gt=0.5, le=50.0)
    battery_mfg_kg_per_kwh: float = Field(default=75.0, ge=20.0, le=180.0)
    horizon_years: int = Field(default=8, ge=1, le=20)
    baseline_label: str | None = None


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=5, max_length=160)
    password: str = Field(min_length=8, max_length=72)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=160)
    password: str = Field(min_length=1, max_length=72)


class UserPublic(BaseModel):
    id: int
    name: str
    email: str
    created_at: str


class SaveAuditRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    audit_result: dict[str, Any]


class SaveComparisonRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    request_params: dict[str, Any] = Field(default_factory=dict)
    comparison_result: dict[str, Any]

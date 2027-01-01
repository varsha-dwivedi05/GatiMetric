"""First-principles vehicle emissions physics, India WTW accounting, and anomaly checks."""

from __future__ import annotations

from typing import Any

from carbon_predictor.config import load_india_factors

FUEL_ALIASES: dict[str, str] = {
    "petrol": "Petrol",
    "gasoline": "Petrol",
    "unleaded": "Petrol",
    "p": "Petrol",
    "x": "Petrol",
    "premium petrol": "Premium Petrol",
    "premium": "Premium Petrol",
    "xp95": "Premium Petrol",
    "z": "Premium Petrol",
    "petrol (e20)": "Petrol (E20)",
    "petrol e20": "Petrol (E20)",
    "e20": "Petrol (E20)",
    "diesel": "Diesel",
    "hsd": "Diesel",
    "d": "Diesel",
    "cng": "CNG",
    "compressed natural gas": "CNG",
    "n": "CNG",
    "hybrid": "Hybrid",
    "strong hybrid": "Hybrid",
    "hev": "Hybrid",
    "petrol hybrid": "Hybrid",
    "e85": "E85",
    "e": "E85",
    "electric": "Electric",
    "ev": "Electric",
    "bev": "Electric",
    "battery electric": "Electric",
}

VEHICLE_CLASS_ALIASES: dict[str, str] = {
    "2w": "Two-Wheeler",
    "two-wheeler": "Two-Wheeler",
    "two wheeler": "Two-Wheeler",
    "motorcycle": "Two-Wheeler (100–150cc)",
    "bike": "Two-Wheeler (100–150cc)",
    "scooter": "Two-Wheeler (≤100cc)",
    "e-scooter": "Two-Wheeler (≤100cc)",
    "e-2w": "Two-Wheeler",
    "two-wheeler (<=100cc)": "Two-Wheeler (≤100cc)",
    "two-wheeler (≤100cc)": "Two-Wheeler (≤100cc)",
    "two-wheeler (100-150cc)": "Two-Wheeler (100–150cc)",
    "two-wheeler (100–150cc)": "Two-Wheeler (100–150cc)",
    "two-wheeler (>150cc)": "Two-Wheeler (>150cc)",
    "3w": "Three-Wheeler",
    "three-wheeler": "Three-Wheeler",
    "three wheeler": "Three-Wheeler",
    "auto": "Three-Wheeler",
    "auto-rickshaw": "Three-Wheeler",
    "autorickshaw": "Three-Wheeler",
    "e-auto": "Three-Wheeler",
    "e-rickshaw": "Three-Wheeler",
    "e-3w": "Three-Wheeler",
    "lcv": "LCV (<3.5T)",
    "ldv": "LCV (<3.5T)",
    "lcv (<3.5t)": "LCV (<3.5T)",
    "ldv/lcv": "LCV (<3.5T)",
    "light commercial vehicle": "LCV (<3.5T)",
    "e-lcv": "LCV (<3.5T)",
}

NON_4W_CLASSES: tuple[str, ...] = (
    "Two-Wheeler (≤100cc)",
    "Two-Wheeler (100–150cc)",
    "Two-Wheeler (>150cc)",
    "Two-Wheeler",
    "Three-Wheeler",
    "LCV (<3.5T)",
)

SINGLE_CYLINDER_ALLOWED_CLASSES: tuple[str, ...] = (
    "Two-Wheeler (≤100cc)",
    "Two-Wheeler (100–150cc)",
    "Two-Wheeler (>150cc)",
    "Two-Wheeler",
    "Three-Wheeler",
)


def normalize_fuel_type(raw: object) -> str:
    """Normalize fuel type aliases/case to canonical FuelType or raise ValueError."""
    if raw is None:
        raise ValueError("Missing fuel_type.")
    text = str(raw).strip()
    if not text:
        raise ValueError("Empty fuel_type.")
    factors = load_india_factors()["fuel_emission_factors"]
    if text in factors:
        return text
    mapped = FUEL_ALIASES.get(text.lower())
    if mapped and mapped in factors:
        return mapped
    raise ValueError(f"Unsupported fuel_type: '{text}'.")


def normalize_vehicle_class(raw: object) -> str:
    """Normalize 2W/3W/LCV shorthand aliases while preserving canonical 4W classes."""
    if raw is None:
        raise ValueError("Missing vehicle_class.")
    text = str(raw).strip()
    if not text:
        raise ValueError("Empty vehicle_class.")
    return VEHICLE_CLASS_ALIASES.get(text.lower(), text)


def is_non_4w_class(vehicle_class: str) -> bool:
    """Return True if vehicle_class belongs to 2W / 3W / LCV factor_lookup domain."""
    return normalize_vehicle_class(vehicle_class) in NON_4W_CLASSES


def allows_single_cylinder(vehicle_class: str) -> bool:
    """Return True if ICE single-cylinder engines are physically valid (2W/3W)."""
    return normalize_vehicle_class(vehicle_class) in SINGLE_CYLINDER_ALLOWED_CLASSES


def get_non_4w_reference(vehicle_class: str, fuel_type: str) -> dict[str, Any]:
    """Return India GHG Program (2015) reference factor metadata for 2W/3W/LCV."""
    cfg = load_india_factors()["non_4w_reference_factors"]
    canon_cls = normalize_vehicle_class(vehicle_class)
    if canon_cls not in cfg["classes"]:
        raise ValueError(f"No non-4W reference factor for vehicle_class '{vehicle_class}'.")
    cls_cfg = cfg["classes"][canon_cls]
    canon_fuel = normalize_fuel_type(fuel_type)
    result: dict[str, Any] = {
        "vehicle_class": canon_cls,
        "display_label": cls_cfg["display_label"],
        "source": cfg["source"],
        "default_ev_kwh_per_100km": float(cls_cfg["default_ev_kwh_per_100km"]),
        "default_ev_battery_kwh": float(cls_cfg["default_ev_battery_kwh"]),
    }
    if canon_fuel == "Electric":
        result["base_co2_g_per_km"] = 0.0
        result["default_fuel_consumption"] = None
        return result
    fuel_map = cls_cfg["fuel_factors_g_per_km"]
    if canon_fuel not in fuel_map:
        supported = ", ".join(fuel_map.keys())
        raise ValueError(
            f"Fuel '{canon_fuel}' is not supported in 2015 reference table for "
            f"{canon_cls} (supported: {supported}, Electric)."
        )
    result["base_co2_g_per_km"] = float(fuel_map[canon_fuel])
    result["default_fuel_consumption"] = float(cls_cfg["default_fuel_consumption"][canon_fuel])
    return result


def get_ev_benchmark_kwh(vehicle_class: str) -> float:
    """Return class-matched EV consumption benchmark (kWh/100km) for fleet swap ranking."""
    cfg = load_india_factors()["ev_defaults"]
    canon_cls = normalize_vehicle_class(vehicle_class)
    benchmarks = cfg.get("class_ev_benchmarks_kwh_per_100km", {})
    return float(benchmarks.get(canon_cls, cfg["default_kwh_per_100km"]))


def _get_fuel_cfg(fuel_type: str) -> dict[str, Any]:
    factors = load_india_factors()["fuel_emission_factors"]
    if fuel_type not in factors:
        raise ValueError(f"Unsupported fuel_type: '{fuel_type}'.")
    return factors[fuel_type]


def stoichiometry_co2_g_per_km(fuel_consumption: float, fuel_type: str) -> float:
    """Calculate exact tank-to-wheel tailpipe CO2 (g/km).

    Units:
      - Liquid fuels (Petrol, Diesel, Hybrid, E85): fuel_consumption is L/100km
      - CNG: fuel_consumption is kg/100km
      - Electric: tailpipe is 0.0 g/km (upstream power is modeled via ev_grid_co2_g_per_km)
    Conversion: (unit/100km) * (kg CO2/unit) * 1000 g/kg / 100 km = factor * 10 g/km.
    """
    if fuel_type == "Electric":
        return 0.0
    cfg = _get_fuel_cfg(fuel_type)
    return round(max(0.0, fuel_consumption * float(cfg["kg_co2_per_unit"]) * 10.0), 2)


def ev_grid_co2_g_per_km(
    kwh_per_100km: float,
    grid_gco2_per_kwh: float,
    charging_loss_fraction: float | None = None,
    include_td_loss: bool = False,
    td_loss_fraction: float | None = None,
) -> float:
    """Compute upstream electricity CO2 (g/km) for an EV under a given grid intensity.

    If include_td_loss is True, scales wall-meter electricity by 1 / (1 - td_loss_fraction)
    to reflect Indian AT&C / T&D distribution losses between power-plant busbar and socket.
    """
    ev_cfg = load_india_factors()["ev_defaults"]
    if charging_loss_fraction is None:
        charging_loss_fraction = float(ev_cfg["charging_loss_fraction"])
    if td_loss_fraction is None:
        td_loss_fraction = float(ev_cfg["td_loss_fraction"])

    wall_kwh_per_km = (kwh_per_100km / 100.0) * (1.0 + charging_loss_fraction)
    if include_td_loss:
        denom = max(0.05, 1.0 - td_loss_fraction)
        gen_kwh_per_km = wall_kwh_per_km / denom
    else:
        gen_kwh_per_km = wall_kwh_per_km
    return round(max(0.0, gen_kwh_per_km * grid_gco2_per_kwh), 2)


def get_wtt_multiplier(fuel_type: str) -> float:
    return float(_get_fuel_cfg(fuel_type)["wtt_multiplier"])


def get_uplift_factor(driving_profile: str) -> float:
    uplifts = load_india_factors()["real_world_uplift"]
    if driving_profile not in uplifts:
        return float(uplifts["mixed"])
    return float(uplifts[driving_profile])


def operating_co2_g_per_km(
    base_co2_g_per_km: float,
    fuel_type: str,
    driving_profile: str,
    include_wtt: bool = False,
) -> float:
    """Adjust base cycle/grid CO2 for real-world Indian driving and optional upstream WTT."""
    uplift = get_uplift_factor(driving_profile)
    wtt = get_wtt_multiplier(fuel_type) if (include_wtt and fuel_type != "Electric") else 1.0
    return round(max(0.0, base_co2_g_per_km * uplift * wtt), 2)


def estimate_annual_energy_cost_inr(
    annual_km: float,
    fuel_type: str,
    driving_profile: str,
    fuel_consumption: float | None = None,
    kwh_per_100km: float | None = None,
    tailpipe_co2_g_per_km: float | None = None,
    baseline_petrol_co2_g_per_km: float | None = None,
    prices: dict[str, float] | None = None,
) -> float:
    """Estimate annual fuel or electricity bill in INR (uses wall-meter kWh for EVs)."""
    cfg = load_india_factors()
    default_prices = cfg["default_prices_inr"]
    supplied = prices or {}
    p = {
        "petrol": float(supplied.get("petrol_per_l") or default_prices["petrol_per_l"]),
        "diesel": float(supplied.get("diesel_per_l") or default_prices["diesel_per_l"]),
        "cng": float(supplied.get("cng_per_kg") or default_prices["cng_per_kg"]),
        "electricity": float(
            supplied.get("electricity_per_kwh") or default_prices["electricity_per_kwh"]
        ),
    }
    uplift = get_uplift_factor(driving_profile)

    if fuel_type == "Electric":
        kwh_100 = (
            kwh_per_100km
            if kwh_per_100km is not None
            else float(cfg["ev_defaults"]["default_kwh_per_100km"])
        )
        loss = float(cfg["ev_defaults"]["charging_loss_fraction"])
        total_kwh = (annual_km / 100.0) * kwh_100 * uplift * (1.0 + loss)
        return round(total_kwh * p["electricity"], 0)

    fuel_cfg = _get_fuel_cfg(fuel_type)

    # Back-solve consumption from stoichiometry when spec-only ML estimated CO2.
    # For Petrol (E20), back-solve from the Petrol baseline CO2 using Petrol's 2.31 kg/L
    # factor to prevent inflating L/100km and fuel cost by 2.31/1.85 (+25%).
    if fuel_consumption is None:
        if fuel_type == "Petrol (E20)" and baseline_petrol_co2_g_per_km is not None:
            petrol_ef = float(_get_fuel_cfg("Petrol")["kg_co2_per_unit"])
            fuel_consumption = baseline_petrol_co2_g_per_km / (petrol_ef * 10.0)
        else:
            ef = float(fuel_cfg["kg_co2_per_unit"])
            base_co2 = tailpipe_co2_g_per_km or 0.0
            fuel_consumption = base_co2 / (ef * 10.0) if ef > 0 else 0.0

    total_units = (annual_km / 100.0) * fuel_consumption * uplift
    if fuel_type == "Diesel":
        return round(total_units * p["diesel"], 0)
    if fuel_type == "CNG":
        return round(total_units * p["cng"], 0)
    return round(total_units * p["petrol"], 0)


def check_consumption_anomaly(
    reported_co2: float | None,
    fuel_consumption: float | None,
    fuel_type: str,
    tolerance: float | None = None,
) -> tuple[bool, str | None]:
    """Flag rows whose reported CO2 disagrees sharply with stoichiometry chemistry."""
    if reported_co2 is None:
        return False, None
    if reported_co2 < 0:
        return (
            True,
            f"Reported CO2 ({reported_co2:.1f} g/km) is negative and physically invalid.",
        )
    if fuel_consumption is None or fuel_type == "Electric":
        return False, None
    if tolerance is None:
        tolerance = float(load_india_factors()["context"]["anomaly_tolerance_fraction"])
    expected = stoichiometry_co2_g_per_km(fuel_consumption, fuel_type)
    if expected <= 0:
        return False, None
    rel_err = abs(reported_co2 - expected) / expected
    if rel_err > tolerance:
        pct = rel_err * 100
        return (
            True,
            (
                f"Reported CO₂ ({reported_co2:.0f} g/km) deviates {pct:.0f}% from "
                f"stoichiometry expected ({expected:.0f} g/km) for {fuel_type} at "
                f"{fuel_consumption:.1f} {'kg' if fuel_type == 'CNG' else 'L'}/100km."
            ),
        )
    return False, None

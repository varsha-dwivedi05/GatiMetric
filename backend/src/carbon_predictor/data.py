"""Data ingestion, NRCan schema adapter, transmission parser, and physics-consistent fallback."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import numpy as np
import pandas as pd

from carbon_predictor.config import RANDOM_STATE, RAW_DATA_PATH
from carbon_predictor.physics import stoichiometry_co2_g_per_km

NRCAN_FUEL_MAP = {
    "X": "Petrol",
    "Z": "Premium Petrol",
    "D": "Diesel",
    "E": "E85",
    "N": "CNG",
}

TRANSMISSION_MAP = {
    "AM": "Automated Manual",
    "AS": "Auto Select-Shift",
    "AV": "CVT",
    "A": "Automatic",
    "M": "Manual",
}


def parse_transmission(code: object) -> tuple[str, int]:
    """Parse NRCan-style transmission code (e.g., 'AS6', 'M5', 'AV') into (type, gears)."""
    if not isinstance(code, str) or not code.strip():
        return "Automatic", 6
    text = code.strip().upper()
    match = re.match(r"^([A-Z]+)(\d*)$", text)
    if not match:
        return "Automatic", 6
    prefix, digits = match.groups()
    tx_type = TRANSMISSION_MAP.get(prefix, "Automatic")
    if digits:
        gears = int(digits)
    elif prefix == "AV":
        gears = 0  # Continuously variable
    else:
        gears = 6
    return tx_type, gears


def derive_size_tier(vehicle_class: object) -> str:
    """Group granular vehicle classes into broader aerodynamic/mass tiers."""
    if not isinstance(vehicle_class, str):
        return "Mid"
    v = vehicle_class.upper()
    if any(
        k in v
        for k in [
            "SUBCOMPACT",
            "MINICOMPACT",
            "TWO-SEATER",
            "COMPACT",
            "STATION WAGON - SMALL",
            "STATION WAGON: SMALL",
        ]
    ):
        return "Small"
    if any(
        k in v
        for k in [
            "SUV - STANDARD",
            "SPORT UTILITY VEHICLE: STANDARD",
            "VAN",
            "PICKUP",
            "FULL-SIZE",
            "SPECIAL PURPOSE",
        ]
    ):
        return "Large"
    return "Mid"


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _normalize_nrcan_class(raw_cls: object) -> str:
    text = str(raw_cls).strip()
    replacements = {
        "Sport utility vehicle: Small": "SUV - Small",
        "Sport utility vehicle: Standard": "SUV - Standard",
        "Pickup truck: Small": "Pickup Truck - Small",
        "Pickup truck: Standard": "Pickup Truck - Standard",
        "Station wagon: Small": "Station wagon - Small",
        "Station wagon: Mid-size": "Station wagon - Mid-size",
        "Van: Passenger": "Van - Passenger",
        "Van: Cargo": "Van - Cargo",
        "Special purpose vehicle": "Special Purpose Vehicle",
    }
    return replacements.get(text, text)


def load_nrcan_dataset(path: Path) -> pd.DataFrame:
    """Adapt official Open Canada NRCan or Kaggle 'CO2 Emissions Canada' CSV to canonical schema."""
    raw = pd.read_csv(path, encoding="utf-8-sig")
    col_lookup = {c.strip().lower(): c for c in raw.columns}
    canonical_aliases: dict[str, list[str]] = {
        "make": ["make"],
        "model": ["model"],
        "vehicle_class": ["vehicle class"],
        "engine_size": ["engine size (l)", "engine size(l)"],
        "cylinders": ["cylinders"],
        "transmission": ["transmission"],
        "fuel_type": ["fuel type"],
        "fuel_consumption": ["combined (l/100 km)", "fuel consumption comb (l/100 km)"],
        "co2_emissions": ["co2 emissions (g/km)", "co2 emissions(g/km)"],
    }
    selected: dict[str, str] = {}
    missing: list[str] = []
    for target, aliases in canonical_aliases.items():
        matched = next((col_lookup[a] for a in aliases if a in col_lookup), None)
        if matched is None:
            missing.append(target)
        else:
            selected[matched] = target
    if missing:
        raise ValueError(f"NRCan CSV missing expected columns: {missing}")

    df = raw[list(selected.keys())].rename(columns=selected).copy()
    df["vehicle_class"] = df["vehicle_class"].apply(_normalize_nrcan_class)
    df["fuel_type"] = (
        df["fuel_type"].astype(str).str.strip().str.upper().map(NRCAN_FUEL_MAP).fillna("Petrol")
    )
    df["model_group"] = (
        df["make"].astype(str).str.strip() + " " + df["model"].astype(str).str.strip()
    )
    df["engine_size"] = pd.to_numeric(df["engine_size"], errors="coerce")
    df["cylinders"] = pd.to_numeric(df["cylinders"], errors="coerce")
    df["fuel_consumption"] = pd.to_numeric(df["fuel_consumption"], errors="coerce")
    df["co2_emissions"] = pd.to_numeric(df["co2_emissions"], errors="coerce")
    df = df.dropna(subset=["co2_emissions"]).reset_index(drop=True)
    return add_parsed_spec_columns(df)


def add_parsed_spec_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    parsed = out["transmission"].apply(parse_transmission)
    out["transmission_type"] = parsed.apply(lambda t: t[0])
    out["gear_count"] = parsed.apply(lambda t: t[1]).astype(float)
    out["vehicle_size_tier"] = out["vehicle_class"].apply(derive_size_tier)
    safe_cyl = out["cylinders"].replace(0, np.nan)
    out["displacement_per_cylinder"] = (out["engine_size"] / safe_cyl).fillna(0.0)
    return out


def generate_physics_synthetic_dataset(
    n_rows: int = 3500, seed: int = RANDOM_STATE
) -> pd.DataFrame:
    """Generate a deterministic, physics-consistent vehicle dataset for offline/CI runs.

    Unlike the original script:
    - Uses np.random.default_rng (no global RNG mutation)
    - Diesel emits MORE CO2 per liter than Petrol (2.68 vs 2.31 kg/L)
    - Models realistic vehicle class, transmission, engine size, and make-model groups
    - Includes small natural noise + realistic missingness (NO fake EV cylinders!)
    - Explicitly labeled as synthetic_fallback in metadata & UI
    """
    rng = np.random.default_rng(seed)

    classes = [
        "Compact",
        "Subcompact",
        "Mid-size",
        "SUV - Small",
        "SUV - Standard",
        "Van - Passenger",
        "Pickup Truck - Standard",
    ]
    class_base_consumption = {
        "Subcompact": 5.4,
        "Compact": 6.1,
        "Mid-size": 7.1,
        "SUV - Small": 7.6,
        "SUV - Standard": 9.8,
        "Van - Passenger": 9.2,
        "Pickup Truck - Standard": 10.6,
    }
    class_engine_mean = {
        "Subcompact": 1.2,
        "Compact": 1.5,
        "Mid-size": 2.0,
        "SUV - Small": 1.8,
        "SUV - Standard": 2.8,
        "Van - Passenger": 2.5,
        "Pickup Truck - Standard": 3.2,
    }
    class_probs = [0.20, 0.12, 0.18, 0.22, 0.13, 0.08, 0.07]

    fuels = ["Petrol", "Premium Petrol", "Diesel", "CNG", "Hybrid", "E85"]
    fuel_probs = [0.42, 0.14, 0.20, 0.10, 0.09, 0.05]

    tx_codes = ["M5", "M6", "A6", "A8", "AM7", "AS6", "AV"]
    tx_probs = [0.14, 0.14, 0.22, 0.12, 0.10, 0.13, 0.15]
    tx_efficiency_mult = {
        "M5": 0.98,
        "M6": 0.95,
        "A6": 1.04,
        "A8": 0.99,
        "AM7": 0.97,
        "AS6": 1.03,
        "AV": 0.91,
    }
    fuel_consumption_mult = {
        "Petrol": 1.00,
        "Premium Petrol": 1.05,
        "Diesel": 0.80,  # Higher energy density / thermal efficiency => fewer L/100km
        "CNG": 0.70,  # kg/100km (CNG carries more MJ/kg than liquid petrol/L)
        "Hybrid": 0.66,  # Strong hybrid urban/mixed efficiency gain
        "E85": 1.28,  # Ethanol lower energy content => higher L/100km
    }

    makes = [
        "Maruti",
        "Hyundai",
        "Tata",
        "Toyota",
        "Honda",
        "Mahindra",
        "Kia",
        "Skoda",
        "Volkswagen",
        "MG",
    ]

    # Create repeatable vehicle models so GroupKFold mirrors real multi-trim datasets.
    n_models = max(120, n_rows // 10)
    rows = []
    model_specs = []
    for m_idx in range(n_models):
        vclass = str(rng.choice(classes, p=class_probs))
        make = str(rng.choice(makes))
        base_eng = float(np.clip(rng.normal(class_engine_mean[vclass], 0.45), 0.9, 5.5))
        base_eng = round(base_eng, 1)
        cyl = int(np.clip(round(base_eng * 2.1 + rng.normal(0, 0.4)), 3, 8))
        model_name = f"Model-{m_idx + 1:03d}"
        model_specs.append((make, model_name, vclass, base_eng, cyl))

    for _i in range(n_rows):
        make, model_name, vclass, base_eng, cyl = model_specs[int(rng.integers(0, n_models))]
        fuel = str(rng.choice(fuels, p=fuel_probs))
        tx = str(rng.choice(tx_codes, p=tx_probs))
        eng = round(float(np.clip(base_eng + rng.normal(0, 0.15), 0.9, 6.0)), 1)

        # Realistic nonlinear relationship across engine, class, transmission, and fuel
        nonlin_drag = 0.08 * (eng**1.45)
        fc = (
            class_base_consumption[vclass] + 1.35 * (eng - class_engine_mean[vclass]) + nonlin_drag
        ) * fuel_consumption_mult[fuel] * tx_efficiency_mult[tx] + rng.normal(0, 0.45)
        fc = round(float(np.clip(fc, 2.8, 22.0)), 2)

        # True CO2 closely tracks stoichiometry with small real-world test variation
        co2 = stoichiometry_co2_g_per_km(fc, fuel) + float(rng.normal(0, 3.0))
        co2 = round(max(45.0, co2), 1)

        # Inject ~2% missing values in engine_size or cylinders to test pipeline imputation
        if rng.random() < 0.015:
            eng_val = np.nan
        else:
            eng_val = eng
        if rng.random() < 0.015:
            cyl_val = np.nan
        else:
            cyl_val = float(cyl)

        rows.append(
            {
                "make": make,
                "model": model_name,
                "model_group": f"{make} {model_name}",
                "vehicle_class": vclass,
                "engine_size": eng_val,
                "cylinders": cyl_val,
                "transmission": tx,
                "fuel_type": fuel,
                "fuel_consumption": fc,
                "co2_emissions": co2,
            }
        )

    df = pd.DataFrame(rows)
    return add_parsed_spec_columns(df)


def load_training_data(raw_path: Path = RAW_DATA_PATH) -> tuple[pd.DataFrame, str, str]:
    """Load real NRCan dataset if present, otherwise fall back to physics-consistent synthetic data.

    Returns (dataframe, data_source_key, data_hash).
    """
    if raw_path.exists():
        df = load_nrcan_dataset(raw_path)
        return df, "nrcan_co2_canada", file_sha256(raw_path)
    df = generate_physics_synthetic_dataset()
    digest = hashlib.sha256(
        pd.util.hash_pandas_object(df.fillna(-1), index=False).values.tobytes()
    ).hexdigest()[:16]
    return df, "synthetic_fallback", digest

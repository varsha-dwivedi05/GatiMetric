"""India Reference Catalog, Buyer Break-Even Advisor, Drift Check & Fleet CSV ESG Auditor."""

from __future__ import annotations

import math
from typing import Any

import pandas as pd
from pydantic import ValidationError

from carbon_predictor.config import (
    REFERENCE_VEHICLES_PATH,
    get_grid_intensity,
    load_india_factors,
)
from carbon_predictor.data import derive_size_tier, parse_transmission
from carbon_predictor.drift import compute_fleet_drift
from carbon_predictor.physics import (
    estimate_annual_energy_cost_inr as _calc_energy_cost_inr,
)
from carbon_predictor.physics import (
    ev_grid_co2_g_per_km,
    get_ev_benchmark_kwh,
    get_non_4w_reference,
    get_uplift_factor,
    is_non_4w_class,
    normalize_fuel_type,
    normalize_vehicle_class,
    operating_co2_g_per_km,
    stoichiometry_co2_g_per_km,
)
from carbon_predictor.predict import CarbonEstimator
from carbon_predictor.schemas import BuyerCompareRequest, VehicleSpecInput

CATALOG_DISCLAIMER = (
    "Curated reference profiles — editable starting points reflecting representative Indian "
    "segments (not live VAHAN/OEM feeds). Adjust prices, efficiency, and grid assumptions to match "
    "your exact vehicle."
)


def load_reference_vehicles(segment: str | None = None) -> pd.DataFrame:
    df = pd.read_csv(REFERENCE_VEHICLES_PATH)
    if segment and segment.lower() != "all":
        df = df[df["segment"].str.lower() == segment.lower()].reset_index(drop=True)
    return df


def list_reference_catalog(
    segment: str | None = None,
    fuel_type: str | None = None,
    q: str | None = None,
) -> dict[str, Any]:
    """Return searchable Indian reference catalog clearly flagged as editable."""
    df = load_reference_vehicles(segment)
    if fuel_type and fuel_type.lower() != "all":
        df = df[df["fuel_type"].str.lower() == fuel_type.lower()]
    if q and q.strip():
        needle = q.strip().lower()
        mask = (
            df["label"].astype(str).str.lower().str.contains(needle, regex=False)
            | df["segment"].astype(str).str.lower().str.contains(needle, regex=False)
            | df["fuel_type"].astype(str).str.lower().str.contains(needle, regex=False)
            | df["vehicle_class"].astype(str).str.lower().str.contains(needle, regex=False)
            | df["notes"].astype(str).str.lower().str.contains(needle, regex=False)
        )
        df = df[mask]

    items: list[dict[str, Any]] = []
    for _, r in df.reset_index(drop=True).iterrows():
        vclass = str(r["vehicle_class"])
        non_4w = is_non_4w_class(vclass)
        items.append(
            {
                "label": str(r["label"]),
                "segment": str(r["segment"]),
                "fuel_type": str(r["fuel_type"]),
                "engine_size": float(r["engine_size"]),
                "cylinders": int(r["cylinders"]),
                "transmission": str(r["transmission"]),
                "vehicle_class": vclass,
                "fuel_consumption": float(r["fuel_consumption"])
                if pd.notna(r["fuel_consumption"]) and float(r["fuel_consumption"]) > 0
                else None,
                "kwh_per_100km": float(r["kwh_per_100km"])
                if pd.notna(r["kwh_per_100km"]) and float(r["kwh_per_100km"]) > 0
                else None,
                "battery_kwh": float(r["battery_kwh"]) if pd.notna(r["battery_kwh"]) else 0.0,
                "indicative_price_inr": float(r["indicative_price_inr"]),
                "estimation_domain": "factor_lookup" if non_4w else "4w_ml_or_physics",
                "notes": str(r["notes"]),
            }
        )

    full_df = load_reference_vehicles(None)
    return {
        "disclaimer": CATALOG_DISCLAIMER,
        "count": len(items),
        "segments": sorted(full_df["segment"].astype(str).unique().tolist()),
        "fuel_types": sorted(full_df["fuel_type"].astype(str).unique().tolist()),
        "items": items,
    }


def _build_compare_decision_brief(
    rows: list[dict[str, Any]],
    baseline: dict[str, Any],
    req: BuyerCompareRequest,
    grid_val: float,
    grid_label: str,
) -> dict[str, Any]:
    """Deterministic rule-based Decision Brief grounded strictly in /compare numbers."""
    sorted_co2 = sorted(rows, key=lambda r: r["operating_co2_g_per_km"])
    lowest_co2 = sorted_co2[0]
    horizon = req.horizon_years
    lowest_tco = min(
        rows,
        key=lambda r: r["indicative_price_inr"] + r["annual_energy_cost_inr"] * horizon,
    )
    tco_lakhs = (
        lowest_tco["indicative_price_inr"] + lowest_tco["annual_energy_cost_inr"] * horizon
    ) / 100_000.0

    bullets: list[str] = [
        (
            f"Lowest operating emissions: {lowest_co2['label']} at "
            f"{lowest_co2['operating_co2_g_per_km']:.0f} gCO₂/km "
            f"({lowest_co2['annual_co2_tonnes']:.2f} tCO₂/yr)."
        ),
        (
            f"Lowest {horizon}-year TCO (purchase + energy): {lowest_tco['label']} at "
            f"₹{tco_lakhs:.2f} Lakhs for {req.annual_km:,.0f} km/yr."
        ),
    ]

    ev_rows = [r for r in rows if r["fuel_type"] == "Electric"]
    if ev_rows:
        best_ev = min(ev_rows, key=lambda r: r["operating_co2_g_per_km"])
        if best_ev["carbon_breakeven_km"] is not None:
            be_km = best_ev["carbon_breakeven_km"]
            be_yrs = be_km / req.annual_km if req.annual_km > 0 else 0
            bullets.append(
                f"EV carbon payback: {best_ev['label']} offsets its "
                f"{best_ev['battery_mfg_debt_tonnes']:.2f} t battery debt vs. "
                f"{baseline['label']} after ~{be_km:,.0f} km (~{be_yrs:.1f} yrs) on "
                f"{grid_label} ({grid_val:.0f} gCO₂/kWh"
                f"{' + T&D loss' if req.include_td_loss else ''})."
            )
        else:
            bullets.append(
                f"At {grid_val:.0f} gCO₂/kWh"
                f"{' with T&D loss' if req.include_td_loss else ''}, "
                f"{best_ev['label']} does not emit less CO₂ per km than {baseline['label']} — "
                "solar-assisted or renewable charging reverses this advantage."
            )

    if any(r["fuel_type"] == "Hybrid" for r in rows) and ev_rows:
        best_hyb = min(
            [r for r in rows if r["fuel_type"] == "Hybrid"],
            key=lambda r: r["operating_co2_g_per_km"],
        )
        best_ev = min(ev_rows, key=lambda r: r["operating_co2_g_per_km"])
        if best_hyb["annual_co2_tonnes"] < best_ev["annual_co2_tonnes"]:
            bullets.append(
                f"On the current grid mix, {best_hyb['label']} emits less annually than "
                f"{best_ev['label']} (no battery debt included for smaller HEV pack)."
            )

    caveat = (
        "CEA v22.0 covers power-plant busbar emissions and excludes upstream coal mining WTT; "
        "fuel prices and traffic uplift are editable assumptions."
    )
    if any(r["estimation_domain"] == "factor_lookup" for r in rows):
        caveat += " Non-4W ICE profiles use India GHG Program (2015) reference factors."

    return {
        "headline": (
            f"For {req.annual_km:,.0f} km/yr ({req.driving_profile.replace('_', ' ')}), "
            f"{lowest_co2['label']} leads on emissions while {lowest_tco['label']} leads on "
            f"{horizon}-year TCO."
        ),
        "bullets": bullets,
        "caveat": caveat,
    }


def compare_vehicles_india(req: BuyerCompareRequest) -> dict[str, Any]:
    """Compare ICE, CNG, Hybrid, E20, and EV vehicles fairly on India grid & driving context."""
    df = load_reference_vehicles(req.segment)
    if df.empty:
        df = load_reference_vehicles(None)

    factors = load_india_factors()
    ev_cfg = factors["ev_defaults"]
    charging_loss = float(ev_cfg["charging_loss_fraction"])
    td_loss = float(ev_cfg["td_loss_fraction"])

    grid_val, grid_label, grid_source = get_grid_intensity(
        req.grid_preset, req.custom_grid_gco2_per_kwh
    )
    uplift = get_uplift_factor(req.driving_profile)
    prices = {
        "petrol_per_l": req.petrol_price_inr,
        "diesel_per_l": req.diesel_price_inr,
        "cng_per_kg": req.cng_price_inr,
        "electricity_per_kwh": req.electricity_price_inr,
    }

    rows: list[dict[str, Any]] = []
    for _, v in df.iterrows():
        fuel = str(v["fuel_type"])
        vclass = str(v["vehicle_class"])
        non_4w = is_non_4w_class(vclass)
        fc = (
            float(v["fuel_consumption"])
            if pd.notna(v["fuel_consumption"]) and float(v["fuel_consumption"]) > 0
            else None
        )
        kwh = (
            float(v["kwh_per_100km"])
            if pd.notna(v["kwh_per_100km"]) and float(v["kwh_per_100km"]) > 0
            else None
        )
        battery_kwh = float(v["battery_kwh"]) if pd.notna(v["battery_kwh"]) else 0.0
        price_inr = float(v["indicative_price_inr"])

        if fuel == "Electric":
            eff_kwh = kwh if kwh is not None else get_ev_benchmark_kwh(vclass)
            base_co2 = ev_grid_co2_g_per_km(
                eff_kwh,
                grid_val,
                charging_loss_fraction=charging_loss,
                include_td_loss=req.include_td_loss,
                td_loss_fraction=td_loss,
            )
            tailpipe_co2 = 0.0
            op_co2 = operating_co2_g_per_km(base_co2, fuel, req.driving_profile, include_wtt=False)
            mfg_debt_t = (battery_kwh * req.battery_mfg_kg_per_kwh) / 1000.0
            energy_cost_kwh = eff_kwh
        elif non_4w and fc is None:
            ref = get_non_4w_reference(vclass, fuel)
            tailpipe_co2 = float(ref["base_co2_g_per_km"])
            op_co2 = operating_co2_g_per_km(
                tailpipe_co2, fuel, req.driving_profile, include_wtt=req.include_wtt
            )
            mfg_debt_t = 0.0
            fc = float(ref["default_fuel_consumption"])
            energy_cost_kwh = None
        else:
            tailpipe_co2 = stoichiometry_co2_g_per_km(fc or 0.0, fuel)
            op_co2 = operating_co2_g_per_km(
                tailpipe_co2, fuel, req.driving_profile, include_wtt=req.include_wtt
            )
            mfg_debt_t = 0.0
            energy_cost_kwh = None

        annual_co2_t = round((op_co2 * req.annual_km) / 1_000_000.0, 3)
        annual_cost_inr = _calc_energy_cost_inr(
            annual_km=req.annual_km,
            fuel_type=fuel,
            driving_profile=req.driving_profile,
            fuel_consumption=fc,
            kwh_per_100km=energy_cost_kwh,
            tailpipe_co2_g_per_km=tailpipe_co2,
            prices=prices,
        )

        rows.append(
            {
                "label": str(v["label"]),
                "segment": str(v["segment"]),
                "vehicle_class": vclass,
                "fuel_type": fuel,
                "estimation_domain": "factor_lookup" if non_4w else "physics",
                "indicative_price_inr": price_inr,
                "tailpipe_co2_g_per_km": tailpipe_co2,
                "operating_co2_g_per_km": op_co2,
                "annual_co2_tonnes": annual_co2_t,
                "annual_energy_cost_inr": annual_cost_inr,
                "battery_mfg_debt_tonnes": round(mfg_debt_t, 2),
                "notes": str(v["notes"]),
            }
        )

    # Pick baseline (user-selected or highest-emission Petrol vehicle in slice)
    baseline = None
    if req.baseline_label:
        for r in rows:
            if r["label"] == req.baseline_label:
                baseline = r
                break
    if baseline is None:
        petrol_rows = [r for r in rows if r["fuel_type"] == "Petrol"]
        if petrol_rows:
            baseline = max(petrol_rows, key=lambda r: r["operating_co2_g_per_km"])
        else:
            baseline = max(rows, key=lambda r: r["operating_co2_g_per_km"])

    # Compute savings, cost payback, and carbon break-even relative to baseline
    for r in rows:
        is_base = r["label"] == baseline["label"]
        co2_saved_per_yr = round(baseline["annual_co2_tonnes"] - r["annual_co2_tonnes"], 3)
        cost_saved_per_yr = round(
            baseline["annual_energy_cost_inr"] - r["annual_energy_cost_inr"], 0
        )
        upfront_diff = r["indicative_price_inr"] - baseline["indicative_price_inr"]

        if is_base:
            cost_payback_yr: float | None = None
        elif upfront_diff <= 0 and cost_saved_per_yr >= 0:
            cost_payback_yr = 0.0
        elif upfront_diff > 0 and cost_saved_per_yr > 0:
            cost_payback_yr = round(upfront_diff / cost_saved_per_yr, 1)
        else:
            cost_payback_yr = None

        debt_t = r["battery_mfg_debt_tonnes"]
        if is_base:
            carbon_breakeven_km: float | None = 0.0
        elif debt_t <= 0:
            carbon_breakeven_km = 0.0 if co2_saved_per_yr >= 0 else None
        elif co2_saved_per_yr > 0:
            g_saved_per_km = baseline["operating_co2_g_per_km"] - r["operating_co2_g_per_km"]
            carbon_breakeven_km = (
                round((debt_t * 1_000_000.0) / g_saved_per_km, 0) if g_saved_per_km > 0 else None
            )
        else:
            carbon_breakeven_km = None

        r["is_baseline"] = is_base
        r["co2_saved_vs_baseline_t_yr"] = co2_saved_per_yr
        r["cost_saved_vs_baseline_inr_yr"] = cost_saved_per_yr
        r["cost_payback_years"] = cost_payback_yr
        r["carbon_breakeven_km"] = carbon_breakeven_km

    yearly_curves = []
    for yr in range(0, req.horizon_years + 1):
        point: dict[str, Any] = {"year": yr}
        for r in rows:
            key = r["label"]
            point[f"{key}__co2"] = round(
                r["battery_mfg_debt_tonnes"] + r["annual_co2_tonnes"] * yr, 2
            )
            point[f"{key}__cost"] = round(
                (r["indicative_price_inr"] + r["annual_energy_cost_inr"] * yr) / 100_000.0, 2
            )
        yearly_curves.append(point)

    decision_brief = _build_compare_decision_brief(rows, baseline, req, grid_val, grid_label)

    return {
        "baseline_label": baseline["label"],
        "segment": req.segment or "All",
        "annual_km": req.annual_km,
        "driving_profile": req.driving_profile,
        "horizon_years": req.horizon_years,
        "battery_mfg_kg_per_kwh": req.battery_mfg_kg_per_kwh,
        "grid_preset": req.grid_preset,
        "grid_gco2_per_kwh": grid_val,
        "grid_label": grid_label,
        "grid_source": grid_source,
        "real_world_uplift": uplift,
        "include_wtt": req.include_wtt,
        "include_td_loss": req.include_td_loss,
        "td_loss_fraction": td_loss if req.include_td_loss else None,
        "charging_loss_fraction": charging_loss,
        "prices_inr": prices,
        "catalog_disclaimer": CATALOG_DISCLAIMER,
        "coal_wtt_asymmetry_note": str(ev_cfg["coal_wtt_asymmetry_note"]).strip(),
        "decision_brief": decision_brief,
        "vehicles": sorted(rows, key=lambda x: x["operating_co2_g_per_km"]),
        "yearly_curves": yearly_curves,
    }


def _parse_optional_float(val: object) -> tuple[float | None, str | None]:
    """Parse optional float strictly; preserves negatives and flags non-finite values."""
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return None, None
    try:
        if pd.isna(val):
            return None, None
    except Exception:
        pass
    text = str(val).strip()
    if text == "":
        return None, None
    try:
        num = float(text)
    except ValueError:
        return None, f"Invalid number '{text}'"
    if not math.isfinite(num):
        return None, f"Non-finite number '{text}'"
    return num, None


def _fmt_inr(amount: float) -> str:
    """Format INR with Indian lakh/crore grouping (e.g. ₹53,75,963)."""
    neg = amount < 0
    s = str(int(round(abs(amount))))
    if len(s) > 3:
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        formatted = ",".join(groups) + "," + last3
    else:
        formatted = s
    return f"{'-' if neg else ''}₹{formatted}"


def _build_fleet_decision_brief(
    summary: dict[str, Any],
    audited_rows: list[dict[str, Any]],
    skipped_rows: list[dict[str, Any]],
    drift: dict[str, Any],
) -> dict[str, Any]:
    total_t = summary["total_annual_co2_tonnes"]
    top5_t = summary["top_5_switch_saving_t_yr"]
    share_pct = (top5_t / total_t * 100.0) if total_t > 0 else 0.0
    neg_co2_swaps = [r for r in audited_rows if r["ev_switch_co2_saving_t_yr"] < 0]

    bullets: list[str] = [
        (
            f"Audited {summary['total_vehicles']} vehicles totaling {total_t:.2f} tCO₂/yr "
            f"(band {summary['total_annual_co2_low_tonnes']:.1f}–"
            f"{summary['total_annual_co2_high_tonnes']:.1f} tCO₂/yr) and "
            f"{_fmt_inr(summary['total_annual_energy_cost_inr'])}/yr energy spend."
        ),
        (
            f"Electrifying the top 5 candidates cuts {top5_t:.2f} tCO₂/yr "
            f"({share_pct:.0f}% of total fleet emissions) against class-matched EVs on "
            f"{summary['grid_label']} ({summary['grid_gco2_per_kwh']:.0f} gCO₂/kWh"
            f"{' + T&D loss' if summary['include_td_loss'] else ''})."
        ),
    ]

    if summary["missing_consumption_imputed_by_ml"] > 0:
        bullets.append(
            f"{summary['missing_consumption_imputed_by_ml']} row(s) lacked fuel consumption and "
            "were estimated via spec-only ML with 90% CQR intervals."
        )
    if summary["anomalies_flagged"] > 0 or summary["ood_warnings"] > 0:
        bullets.append(
            f"Data quality flags: {summary['anomalies_flagged']} physics/reporting anomaly "
            f"flag(s), {summary['ood_warnings']} out-of-domain warning(s)."
        )
    if skipped_rows:
        bullets.append(
            f"{len(skipped_rows)} invalid or unsupported row(s) were skipped cleanly without "
            "blocking the batch — review the skipped-rows log below."
        )
    if neg_co2_swaps:
        bullets.append(
            f"{len(neg_co2_swaps)} vehicle(s) would emit MORE CO₂ if swapped to an EV on the "
            "selected grid mix (preserved honestly as negative savings)."
        )
    if drift["overall_status"] in ("moderate_shift", "significant_shift"):
        bullets.append(f"Domain check: {drift['summary']}")

    return {
        "headline": (
            f"Replacing the top 5 emitters addresses {top5_t:.2f} tCO₂/yr "
            f"({share_pct:.0f}% of fleet footprint) and estimates "
            f"{_fmt_inr(summary['total_ev_switch_saving_inr_yr'])}/yr net energy-cost delta "
            "across the fleet."
        ),
        "bullets": bullets,
        "caveat": str(load_india_factors()["ev_defaults"]["coal_wtt_asymmetry_note"]).strip(),
    }


def audit_fleet_csv(
    df_fleet: pd.DataFrame,
    estimator: CarbonEstimator,
    driving_profile: str = "city_india_traffic",
    grid_preset: str | None = "india_national_fy25_26",
    custom_grid_gco2_per_kwh: float | None = None,
    include_wtt: bool = True,
    include_td_loss: bool = False,
    prices: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Audit a messy fleet CSV: normalize aliases, skip bad rows, impute transparently, rank EVs."""
    required = {"fuel_type", "vehicle_class"}
    missing_cols = [c for c in required if c not in df_fleet.columns]
    if missing_cols:
        raise ValueError(f"Fleet CSV missing required columns: {missing_cols}")

    factors = load_india_factors()
    ev_cfg = factors["ev_defaults"]
    charging_loss = float(ev_cfg["charging_loss_fraction"])
    td_loss = float(ev_cfg["td_loss_fraction"])
    default_prices = factors["default_prices_inr"]
    supplied_prices = prices or {}
    eff_prices = {
        "petrol_per_l": float(
            supplied_prices.get("petrol_per_l") or default_prices["petrol_per_l"]
        ),
        "diesel_per_l": float(
            supplied_prices.get("diesel_per_l") or default_prices["diesel_per_l"]
        ),
        "cng_per_kg": float(supplied_prices.get("cng_per_kg") or default_prices["cng_per_kg"]),
        "electricity_per_kwh": float(
            supplied_prices.get("electricity_per_kwh") or default_prices["electricity_per_kwh"]
        ),
    }

    grid_val, grid_label, _ = get_grid_intensity(grid_preset, custom_grid_gco2_per_kwh)
    uplift = get_uplift_factor(driving_profile)

    audited_rows: list[dict[str, Any]] = []
    skipped_rows: list[dict[str, Any]] = []
    drift_rows: list[dict[str, Any]] = []

    total_t = 0.0
    total_lo_t = 0.0
    total_hi_t = 0.0
    total_cost = 0.0
    missing_fc_count = 0
    imputed_eng_count = 0
    imputed_cyl_count = 0
    imputed_kwh_count = 0
    imputed_annual_km_count = 0
    anomaly_count = 0
    ood_count = 0

    for idx, row in df_fleet.iterrows():
        row_num = int(idx) + 2  # CSV header is row 1
        raw_vid = row.get("vehicle_id", f"VEH-{int(idx) + 1:03d}")
        vid = (
            f"VEH-{int(idx) + 1:03d}"
            if pd.isna(raw_vid) or str(raw_vid).strip() == ""
            else str(raw_vid).strip()
        )
        make_raw = row.get("make", "")
        model_raw = row.get("model", "")
        make = (
            "Unknown" if pd.isna(make_raw) or str(make_raw).strip() == "" else str(make_raw).strip()
        )
        model = (
            "Unknown"
            if pd.isna(model_raw) or str(model_raw).strip() == ""
            else str(model_raw).strip()
        )
        tx_raw = row.get("transmission", "A6")
        tx = "A6" if pd.isna(tx_raw) or str(tx_raw).strip() == "" else str(tx_raw).strip()

        # Normalize fuel & vehicle class aliases strictly
        try:
            fuel = normalize_fuel_type(row.get("fuel_type"))
            vclass = normalize_vehicle_class(row.get("vehicle_class"))
        except ValueError as exc:
            skipped_rows.append({"row_number": row_num, "vehicle_id": vid, "reason": str(exc)})
            continue

        annual_km_raw, km_err = _parse_optional_float(row.get("annual_km"))
        if km_err:
            skipped_rows.append(
                {"row_number": row_num, "vehicle_id": vid, "reason": f"annual_km: {km_err}"}
            )
            continue
        if annual_km_raw is None:
            annual_km = 15000.0
            imputed_annual_km_count += 1
        elif annual_km_raw < 0 or annual_km_raw > 250000.0:
            skipped_rows.append(
                {
                    "row_number": row_num,
                    "vehicle_id": vid,
                    "reason": f"annual_km={annual_km_raw} out of valid range (0–250000).",
                }
            )
            continue
        else:
            annual_km = annual_km_raw

        eng_raw, eng_err = _parse_optional_float(row.get("engine_size"))
        cyl_raw, cyl_err = _parse_optional_float(row.get("cylinders"))
        fc_raw, fc_err = _parse_optional_float(row.get("fuel_consumption"))
        kwh_raw, kwh_err = _parse_optional_float(row.get("kwh_per_100km"))
        rep_raw, rep_err = _parse_optional_float(row.get("reported_co2_g_per_km"))

        for field_name, err in [
            ("engine_size", eng_err),
            ("cylinders", cyl_err),
            ("fuel_consumption", fc_err),
            ("kwh_per_100km", kwh_err),
            ("reported_co2_g_per_km", rep_err),
        ]:
            if err:
                skipped_rows.append(
                    {"row_number": row_num, "vehicle_id": vid, "reason": f"{field_name}: {err}"}
                )
                break
        else:
            err = None
        if err:
            continue

        non_4w = is_non_4w_class(vclass)
        row_notes: list[str] = []
        negative_reported_flag = False
        negative_reported_msg: str | None = None

        if rep_raw is not None and rep_raw < 0:
            negative_reported_flag = True
            negative_reported_msg = (
                f"Reported CO₂ ({rep_raw:.1f} g/km) is negative and physically invalid."
            )
            reported_co2 = None
        else:
            reported_co2 = rep_raw

        if annual_km == 0.0:
            row_notes.append("Zero annual km reported — verify odometer log.")

        if fuel == "Electric":
            eng_val, cyl_val, fc_val = 0.0, 0, None
            if kwh_raw is None or kwh_raw <= 0:
                kwh_val = get_ev_benchmark_kwh(vclass)
                imputed_kwh_count += 1
            else:
                kwh_val = kwh_raw
        else:
            if eng_raw is None:
                eng_val = 0.15 if non_4w and "LCV" not in vclass else 1.5
                imputed_eng_count += 1
            else:
                eng_val = eng_raw

            if cyl_raw is None:
                cyl_val = 1 if non_4w and "LCV" not in vclass else 4
                imputed_cyl_count += 1
            else:
                # Preserve exact cylinder count (e.g. cylinders=1 is NOT coerced to 4!)
                cyl_val = int(round(cyl_raw))

            if fc_raw is not None and fc_raw <= 0:
                skipped_rows.append(
                    {
                        "row_number": row_num,
                        "vehicle_id": vid,
                        "reason": f"fuel_consumption={fc_raw} must be > 0 when provided.",
                    }
                )
                continue
            fc_val = fc_raw
            kwh_val = None
            if fc_val is None and not non_4w:
                missing_fc_count += 1

        try:
            spec = VehicleSpecInput(
                fuel_type=fuel,  # type: ignore[arg-type]
                engine_size=eng_val,
                cylinders=cyl_val,
                transmission=tx,
                vehicle_class=vclass,
                make=make,
                fuel_consumption=fc_val,
                kwh_per_100km=kwh_val,
                reported_co2_g_per_km=reported_co2,
                annual_km=annual_km,
                driving_profile=driving_profile,  # type: ignore[arg-type]
                grid_preset=grid_preset,
                custom_grid_gco2_per_kwh=custom_grid_gco2_per_kwh,
                include_wtt=include_wtt,
                include_td_loss=include_td_loss,
                petrol_price_inr=eff_prices["petrol_per_l"],
                diesel_price_inr=eff_prices["diesel_per_l"],
                cng_price_inr=eff_prices["cng_per_kg"],
                electricity_price_inr=eff_prices["electricity_per_kwh"],
            )
            pred = estimator.predict(spec, include_explanations=False)
        except ValidationError as exc:
            msgs = [
                str(err.get("msg", "Invalid value.")).removeprefix("Value error, ").strip()
                for err in exc.errors()
            ]
            skipped_rows.append(
                {
                    "row_number": row_num,
                    "vehicle_id": vid,
                    "reason": "; ".join(msgs) or "Invalid vehicle specification.",
                }
            )
            continue
        except Exception as exc:
            skipped_rows.append({"row_number": row_num, "vehicle_id": vid, "reason": str(exc)})
            continue

        # Collect 4W ICE rows for training-domain drift check
        if fuel != "Electric" and not non_4w:
            tx_type, gears = parse_transmission(tx)
            disp_per_cyl = eng_val / cyl_val if cyl_val > 0 else 0.0
            drift_rows.append(
                {
                    "engine_size": eng_val,
                    "cylinders": float(cyl_val),
                    "gear_count": float(gears),
                    "displacement_per_cylinder": disp_per_cyl,
                    "fuel_type": "Petrol" if fuel == "Petrol (E20)" else fuel,
                    "vehicle_class": vclass,
                    "transmission_type": tx_type,
                    "vehicle_size_tier": derive_size_tier(vclass),
                }
            )

        anomaly_flag = bool(pred.anomaly_flag or negative_reported_flag)
        anomaly_message = negative_reported_msg or pred.anomaly_message
        if anomaly_flag:
            anomaly_count += 1
        if pred.ood_warning:
            ood_count += 1

        total_t += pred.annual_co2_tonnes
        total_lo_t += pred.annual_co2_low_tonnes
        total_hi_t += pred.annual_co2_high_tonnes
        total_cost += pred.annual_energy_cost_inr

        # Class-matched EV replacement benchmark (preserves negative savings honestly!)
        bench_kwh = get_ev_benchmark_kwh(vclass)
        if fuel == "Electric":
            savable_co2_t = 0.0
            savable_inr = 0.0
        else:
            ev_bench_op = operating_co2_g_per_km(
                ev_grid_co2_g_per_km(
                    bench_kwh,
                    grid_val,
                    charging_loss_fraction=charging_loss,
                    include_td_loss=include_td_loss,
                    td_loss_fraction=td_loss,
                ),
                "Electric",
                driving_profile,
                include_wtt=False,
            )
            ev_annual_t = (ev_bench_op * annual_km) / 1_000_000.0
            savable_co2_t = round(pred.annual_co2_tonnes - ev_annual_t, 3)

            ev_annual_cost = (
                (annual_km / 100.0)
                * bench_kwh
                * uplift
                * (1.0 + charging_loss)
                * eff_prices["electricity_per_kwh"]
            )
            savable_inr = round(pred.annual_energy_cost_inr - ev_annual_cost, 0)

        audited_rows.append(
            {
                "vehicle_id": vid,
                "make": make,
                "model": model,
                "vehicle_class": vclass,
                "fuel_type": fuel,
                "annual_km": round(annual_km, 0),
                "estimation_mode": pred.estimation_mode,
                "operating_co2_g_per_km": pred.operating_co2_g_per_km,
                "interval_low_g_per_km": pred.interval_low_g_per_km,
                "interval_high_g_per_km": pred.interval_high_g_per_km,
                "annual_co2_tonnes": pred.annual_co2_tonnes,
                "annual_energy_cost_inr": pred.annual_energy_cost_inr,
                "ev_benchmark_kwh_per_100km": bench_kwh,
                "ev_switch_co2_saving_t_yr": savable_co2_t,
                "ev_switch_cost_saving_inr_yr": savable_inr,
                "anomaly_flag": anomaly_flag,
                "anomaly_message": anomaly_message,
                "ood_warning": pred.ood_warning,
                "ood_details": pred.ood_details,
                "notes": "; ".join(row_notes) if row_notes else None,
            }
        )

    if not audited_rows:
        reasons = "; ".join(f"row {s['row_number']}: {s['reason']}" for s in skipped_rows[:5])
        raise ValueError(f"No valid fleet rows remained after validation. {reasons}")

    audited_rows.sort(key=lambda r: r["ev_switch_co2_saving_t_yr"], reverse=True)
    for rank, r in enumerate(audited_rows, start=1):
        r["replacement_priority_rank"] = rank if r["ev_switch_co2_saving_t_yr"] > 0 else None

    positive_swaps = [
        r["ev_switch_co2_saving_t_yr"] for r in audited_rows if r["ev_switch_co2_saving_t_yr"] > 0
    ]
    top_5_saving_t = round(sum(positive_swaps[:5]), 2)
    total_savable_t = round(sum(r["ev_switch_co2_saving_t_yr"] for r in audited_rows), 2)
    total_savable_inr = round(sum(r["ev_switch_cost_saving_inr_yr"] for r in audited_rows), 0)

    drift = compute_fleet_drift(
        pd.DataFrame(drift_rows),
        estimator.metadata,
        reference_df=estimator.drift_reference,
    )

    summary = {
        "total_vehicles": len(audited_rows),
        "skipped_rows_count": len(skipped_rows),
        "missing_consumption_imputed_by_ml": missing_fc_count,
        "imputed_engine_size_count": imputed_eng_count,
        "imputed_cylinders_count": imputed_cyl_count,
        "imputed_kwh_count": imputed_kwh_count,
        "imputed_annual_km_count": imputed_annual_km_count,
        "anomalies_flagged": anomaly_count,
        "ood_warnings": ood_count,
        "total_annual_co2_tonnes": round(total_t, 2),
        "total_annual_co2_low_tonnes": round(total_lo_t, 2),
        "total_annual_co2_high_tonnes": round(total_hi_t, 2),
        "total_annual_energy_cost_inr": round(total_cost, 0),
        "total_ev_switch_saving_t_yr": total_savable_t,
        "total_ev_switch_saving_inr_yr": total_savable_inr,
        "top_5_switch_saving_t_yr": top_5_saving_t,
        "grid_label": grid_label,
        "grid_gco2_per_kwh": grid_val,
        "include_wtt": include_wtt,
        "include_td_loss": include_td_loss,
        "driving_profile": driving_profile,
        "prices_inr": eff_prices,
    }
    decision_brief = _build_fleet_decision_brief(summary, audited_rows, skipped_rows, drift)

    return {
        "summary": summary,
        "decision_brief": decision_brief,
        "drift_check": drift,
        "skipped_rows": skipped_rows,
        "vehicles": audited_rows,
    }

"""Unified inference engine routing physics, factor_lookup, EV grid, and spec-only ML."""

from __future__ import annotations

import json
from typing import Any

import joblib
import pandas as pd
import sklearn

from carbon_predictor.config import (
    DRIFT_REFERENCE_PATH,
    METADATA_PATH,
    MODEL_BUNDLE_PATH,
    get_grid_intensity,
    load_india_factors,
)
from carbon_predictor.data import derive_size_tier, parse_transmission
from carbon_predictor.explain import build_tree_explainer, explain_single_prediction
from carbon_predictor.features import RAW_SPEC_INPUT_COLS
from carbon_predictor.physics import (
    check_consumption_anomaly,
    estimate_annual_energy_cost_inr,
    ev_grid_co2_g_per_km,
    get_ev_benchmark_kwh,
    get_non_4w_reference,
    get_uplift_factor,
    is_non_4w_class,
    normalize_vehicle_class,
    operating_co2_g_per_km,
    stoichiometry_co2_g_per_km,
)
from carbon_predictor.schemas import PredictionResponse, VehicleSpecInput

REQUIRED_BUNDLE_KEYS = {
    "point_model",
    "q_low_model",
    "q_high_model",
    "cqr_q_hat",
    "model_name",
    "feature_cols",
}


def validate_artifact_consistency(bundle: dict[str, Any], metadata: dict[str, Any]) -> None:
    """Verify model bundle and metadata match before serving predictions."""
    missing = REQUIRED_BUNDLE_KEYS - set(bundle.keys())
    if missing:
        raise ValueError(f"Model bundle missing required components: {sorted(missing)}")
    if str(bundle["model_name"]) != str(metadata.get("model_name")):
        raise ValueError(
            f"Model name mismatch: bundle={bundle['model_name']} "
            f"vs metadata={metadata.get('model_name')}"
        )
    if list(bundle["feature_cols"]) != list(RAW_SPEC_INPUT_COLS):
        raise ValueError("Model bundle feature schema does not match expected RAW_SPEC_INPUT_COLS.")
    bundle_aid = bundle.get("artifact_id")
    meta_aid = metadata.get("artifact_id")
    if (bundle_aid or meta_aid) and bundle_aid != meta_aid:
        raise ValueError(
            f"Artifact ID mismatch: bundle={bundle_aid} vs metadata={meta_aid}. "
            "Retrain so both files are generated together."
        )
    meta_sk = metadata.get("sklearn_version")
    bundle_sk = bundle.get("sklearn_version")
    if bundle_sk and meta_sk and bundle_sk != meta_sk:
        raise ValueError(f"sklearn version mismatch: bundle={bundle_sk} vs metadata={meta_sk}")
    if meta_sk and meta_sk != sklearn.__version__:
        raise ValueError(
            f"Runtime sklearn {sklearn.__version__} does not match trained artifact {meta_sk}."
        )


class CarbonEstimator:
    """Single-responsibility estimator shared by FastAPI, tests, and CLI."""

    def __init__(self, bundle_path=MODEL_BUNDLE_PATH, metadata_path=METADATA_PATH) -> None:
        if not bundle_path.exists() or not metadata_path.exists():
            raise FileNotFoundError(
                "Trained artifacts not found. Run `python -m carbon_predictor.train` first."
            )
        self.bundle: dict[str, Any] = joblib.load(bundle_path)
        self.metadata: dict[str, Any] = json.loads(metadata_path.read_text(encoding="utf-8"))
        validate_artifact_consistency(self.bundle, self.metadata)
        self.point_model = self.bundle["point_model"]
        self.q_low_model = self.bundle["q_low_model"]
        self.q_high_model = self.bundle["q_high_model"]
        self.cqr_q_hat = float(self.bundle["cqr_q_hat"])
        self.model_name = str(self.bundle["model_name"])
        self.feature_cols = list(self.bundle["feature_cols"])
        # Cache SHAP TreeExplainer once to avoid ~360ms rebuild on every request.
        self.explainer = build_tree_explainer(self.point_model)
        self.drift_reference: pd.DataFrame | None = (
            pd.read_csv(DRIFT_REFERENCE_PATH) if DRIFT_REFERENCE_PATH.exists() else None
        )

    def _build_spec_df(
        self, spec: VehicleSpecInput, fuel_override: str | None = None
    ) -> pd.DataFrame:
        tx_type, gears = parse_transmission(spec.transmission)
        size_tier = derive_size_tier(spec.vehicle_class)
        disp_per_cyl = spec.engine_size / spec.cylinders if spec.cylinders > 0 else 0.0
        row = {
            "engine_size": float(spec.engine_size),
            "cylinders": float(spec.cylinders),
            "gear_count": float(gears),
            "displacement_per_cylinder": float(disp_per_cyl),
            "fuel_type": fuel_override or spec.fuel_type,
            "vehicle_class": spec.vehicle_class,
            "transmission_type": tx_type,
            "vehicle_size_tier": size_tier,
        }
        return pd.DataFrame([row])[self.feature_cols]

    def _check_ood(
        self, row_df: pd.DataFrame, display_fuel_type: str | None = None
    ) -> tuple[bool, list[str]]:
        details: list[str] = []
        quantiles = self.metadata.get("training_quantiles", {})
        for col, q in quantiles.items():
            if col not in row_df.columns:
                continue
            val = float(row_df[col].iloc[0])
            if val < q["p01"] or val > q["p99"]:
                details.append(
                    f"{col}={val:.2f} is outside 1st–99th training percentiles "
                    f"({q['p01']:.2f}–{q['p99']:.2f})."
                )

        known_cats = self.metadata.get("known_categories", {})
        for col in ("fuel_type", "vehicle_class", "transmission_type"):
            if col not in row_df.columns:
                continue
            known = set(known_cats.get(col, []))
            if not known:
                continue
            val = str(row_df[col].iloc[0])
            if val not in known:
                shown_val = display_fuel_type if col == "fuel_type" and display_fuel_type else val
                details.append(
                    f"Category {col}='{shown_val}' was not seen in the ML training split."
                )

        return len(details) > 0, details

    def _build_prices(self, spec: VehicleSpecInput, factors: dict[str, Any]) -> dict[str, float]:
        defaults = factors["default_prices_inr"]
        return {
            "petrol_per_l": float(spec.petrol_price_inr or defaults["petrol_per_l"]),
            "diesel_per_l": float(spec.diesel_price_inr or defaults["diesel_per_l"]),
            "cng_per_kg": float(spec.cng_price_inr or defaults["cng_per_kg"]),
            "electricity_per_kwh": float(
                spec.electricity_price_inr or defaults["electricity_per_kwh"]
            ),
        }

    def _assess_slice_reliability(
        self, fuel_type: str, vehicle_class: str
    ) -> tuple[str | None, str | None, int | None, int | None]:
        """Return honest per-fuel/class reliability rating and sample counts from test slices."""
        lookup_fuel = "Petrol" if fuel_type == "Petrol (E20)" else fuel_type
        fuel_map = {row["group"]: row for row in self.metadata.get("slice_metrics_by_fuel", [])}
        class_map = {row["group"]: row for row in self.metadata.get("slice_metrics_by_class", [])}
        notes: list[str] = []
        level = "ok"
        fuel_n: int | None = None
        class_n: int | None = None

        f_slice = fuel_map.get(lookup_fuel)
        if f_slice:
            r2, rmse, n = float(f_slice["r2"]), float(f_slice["rmse"]), int(f_slice["count"])
            fuel_n = n
            if r2 < 0.65 or n < 60:
                level = "low"
                notes.append(
                    f"Lower reliability on {lookup_fuel} (test n={n}, R²={r2:.2f}, "
                    f"RMSE={rmse:.1f} g/km) — enter measured mileage if available."
                )
            elif r2 < 0.80 or rmse > 25.0:
                level = "caution"
                notes.append(
                    f"Moderate reliability on {lookup_fuel} (test n={n}, R²={r2:.2f}, "
                    f"RMSE={rmse:.1f} g/km)."
                )

        c_slice = class_map.get(vehicle_class)
        if c_slice:
            r2, rmse, n = float(c_slice["r2"]), float(c_slice["rmse"]), int(c_slice["count"])
            class_n = n
            if r2 < 0.60 or rmse > 35.0:
                level = "low"
                notes.append(
                    f"High error variance on {vehicle_class} (test n={n}, R²={r2:.2f}, "
                    f"RMSE={rmse:.1f} g/km)."
                )
            elif r2 < 0.72 or rmse > 28.0:
                if level == "ok":
                    level = "caution"
                notes.append(
                    f"Higher variance on {vehicle_class} (test n={n}, R²={r2:.2f}, "
                    f"RMSE={rmse:.1f} g/km)."
                )

        if not notes:
            return "ok", None, fuel_n, class_n
        return level, " ".join(notes), fuel_n, class_n

    def predict(
        self,
        spec: VehicleSpecInput,
        include_explanations: bool = True,
    ) -> PredictionResponse:
        factors = load_india_factors()
        ev_cfg = factors["ev_defaults"]
        charging_loss = float(ev_cfg["charging_loss_fraction"])
        td_loss = float(ev_cfg["td_loss_fraction"])
        uplift = get_uplift_factor(spec.driving_profile)
        tree_kg = float(factors["context"]["annual_tree_absorption_kg_co2"])
        grid_val, grid_label, grid_source = get_grid_intensity(
            spec.grid_preset, spec.custom_grid_gco2_per_kwh
        )
        prices = self._build_prices(spec, factors)
        canon_class = normalize_vehicle_class(spec.vehicle_class)

        anomaly_flag, anomaly_msg = check_consumption_anomaly(
            spec.reported_co2_g_per_km, spec.fuel_consumption, spec.fuel_type
        )
        ood_flag = False
        ood_details: list[str] = []
        slice_level: str | None = None
        slice_note: str | None = None
        slice_fuel_n: int | None = None
        slice_class_n: int | None = None
        caveats: list[str] = []
        factor_source: str | None = None
        drivers = []
        used_td_loss = False

        if is_non_4w_class(canon_class):
            ref = get_non_4w_reference(canon_class, spec.fuel_type)
            factor_source = ref["source"]
            mode = "factor_lookup"
            caveats.append(
                "2W / 3W / LCV vehicles are outside the 4W ML model domain and use India GHG "
                "Program (2015) reference factors."
            )
            if spec.fuel_type == "Electric":
                kwh = (
                    spec.kwh_per_100km
                    if spec.kwh_per_100km is not None
                    else float(ref["default_ev_kwh_per_100km"])
                )
                used_td_loss = bool(spec.include_td_loss)
                base_co2 = ev_grid_co2_g_per_km(
                    kwh,
                    grid_val,
                    charging_loss_fraction=charging_loss,
                    include_td_loss=used_td_loss,
                    td_loss_fraction=td_loss,
                )
                tailpipe_co2 = 0.0
                op_co2 = operating_co2_g_per_km(
                    base_co2, "Electric", spec.driving_profile, include_wtt=False
                )
                lo_op = round(op_co2 * 0.90, 2)
                hi_op = round(op_co2 * 1.10, 2)
                td_clause = f" plus {td_loss * 100:.0f}% AT&C/T&D grid loss" if used_td_loss else ""
                explanation = (
                    f"Electric {ref['display_label']} uses factor_lookup grid math: 0 g/km "
                    f"tailpipe; {kwh:.1f} kWh/100km × {grid_label} ({grid_val:.0f} gCO₂/kWh), "
                    f"{charging_loss * 100:.0f}% charging loss{td_clause}."
                )
                caveats.append(str(ev_cfg["coal_wtt_asymmetry_note"]).strip())
                energy_cost = estimate_annual_energy_cost_inr(
                    spec.annual_km,
                    "Electric",
                    spec.driving_profile,
                    kwh_per_100km=kwh,
                    prices=prices,
                )
            elif spec.fuel_consumption is not None:
                tailpipe_co2 = stoichiometry_co2_g_per_km(spec.fuel_consumption, spec.fuel_type)
                op_co2 = operating_co2_g_per_km(
                    tailpipe_co2, spec.fuel_type, spec.driving_profile, include_wtt=spec.include_wtt
                )
                lo_op = round(op_co2 * 0.95, 2)
                hi_op = round(op_co2 * 1.05, 2)
                explanation = (
                    f"{ref['display_label']} routed via factor_lookup domain with supplied fuel "
                    "consumption, applying exact stoichiometry (±5% blend tolerance)."
                )
                if spec.fuel_type == "Petrol (E20)":
                    caveats.append(
                        str(
                            factors["fuel_emission_factors"]["Petrol (E20)"]["biogenic_note"]
                        ).strip()
                    )
                energy_cost = estimate_annual_energy_cost_inr(
                    spec.annual_km,
                    spec.fuel_type,
                    spec.driving_profile,
                    fuel_consumption=spec.fuel_consumption,
                    prices=prices,
                )
            else:
                tailpipe_co2 = float(ref["base_co2_g_per_km"])
                op_co2 = operating_co2_g_per_km(
                    tailpipe_co2, spec.fuel_type, spec.driving_profile, include_wtt=spec.include_wtt
                )
                lo_op = round(op_co2 * 0.85, 2)
                hi_op = round(op_co2 * 1.15, 2)
                explanation = (
                    f"{ref['display_label']} ({spec.fuel_type}) routed to India GHG Program (2015) "
                    f"reference factor ({tailpipe_co2:.1f} gCO₂/km base, ±15% band) rather than "
                    "the 4W passenger-car ML model."
                )
                if spec.fuel_type == "Petrol (E20)":
                    caveats.append(
                        str(
                            factors["fuel_emission_factors"]["Petrol (E20)"]["biogenic_note"]
                        ).strip()
                    )
                energy_cost = estimate_annual_energy_cost_inr(
                    spec.annual_km,
                    spec.fuel_type,
                    spec.driving_profile,
                    fuel_consumption=float(ref["default_fuel_consumption"]),
                    prices=prices,
                )
        elif spec.fuel_type == "Electric":
            kwh = (
                spec.kwh_per_100km
                if spec.kwh_per_100km is not None
                else get_ev_benchmark_kwh(canon_class)
            )
            used_td_loss = bool(spec.include_td_loss)
            base_co2 = ev_grid_co2_g_per_km(
                kwh,
                grid_val,
                charging_loss_fraction=charging_loss,
                include_td_loss=used_td_loss,
                td_loss_fraction=td_loss,
            )
            tailpipe_co2 = 0.0
            op_co2 = operating_co2_g_per_km(
                base_co2, "Electric", spec.driving_profile, include_wtt=False
            )
            # Uncertainty reflects real-world charging/HVAC variation (±10%).
            lo_op = round(op_co2 * 0.90, 2)
            hi_op = round(op_co2 * 1.10, 2)
            mode = "ev_grid"
            td_clause = (
                f" plus {td_loss * 100:.0f}% AT&C/T&D grid loss "
                f"(busbar factor 1 / {1.0 - td_loss:.2f})"
                if used_td_loss
                else ""
            )
            explanation = (
                f"Electric vehicle has 0 g/km tailpipe CO₂; operating emissions reflect "
                f"electricity generation using {grid_label} ({grid_val:.0f} gCO₂/kWh), "
                f"{charging_loss * 100:.0f}% charging loss{td_clause}."
            )
            caveats.append(str(ev_cfg["coal_wtt_asymmetry_note"]).strip())
            energy_cost = estimate_annual_energy_cost_inr(
                spec.annual_km,
                "Electric",
                spec.driving_profile,
                kwh_per_100km=kwh,
                prices=prices,
            )
        elif spec.fuel_consumption is not None:
            tailpipe_co2 = stoichiometry_co2_g_per_km(spec.fuel_consumption, spec.fuel_type)
            op_co2 = operating_co2_g_per_km(
                tailpipe_co2, spec.fuel_type, spec.driving_profile, include_wtt=spec.include_wtt
            )
            lo_op = round(op_co2 * 0.96, 2)
            hi_op = round(op_co2 * 1.04, 2)
            mode = "physics"
            explanation = (
                "Fuel consumption was provided, so exact stoichiometry chemistry is used "
                "instead of ML (±4% reflects fuel-blend tolerance)."
            )
            if spec.fuel_type == "Petrol (E20)":
                caveats.append(
                    str(factors["fuel_emission_factors"]["Petrol (E20)"]["biogenic_note"]).strip()
                )
            energy_cost = estimate_annual_energy_cost_inr(
                spec.annual_km,
                spec.fuel_type,
                spec.driving_profile,
                fuel_consumption=spec.fuel_consumption,
                prices=prices,
            )
        else:
            is_e20 = spec.fuel_type == "Petrol (E20)"
            ml_fuel = "Petrol" if is_e20 else spec.fuel_type
            row_df = self._build_spec_df(spec, fuel_override=ml_fuel)
            ood_flag, ood_details = self._check_ood(row_df, display_fuel_type=spec.fuel_type)

            petrol_pred = max(0.0, float(self.point_model.predict(row_df)[0]))
            raw_lo = max(0.0, float(self.q_low_model.predict(row_df)[0]) - self.cqr_q_hat)
            raw_hi = max(raw_lo, float(self.q_high_model.predict(row_df)[0]) + self.cqr_q_hat)
            raw_lo = min(raw_lo, petrol_pred)
            raw_hi = max(raw_hi, petrol_pred)

            if is_e20:
                ef_e20 = float(factors["fuel_emission_factors"]["Petrol (E20)"]["kg_co2_per_unit"])
                ef_petrol = float(factors["fuel_emission_factors"]["Petrol"]["kg_co2_per_unit"])
                scale = ef_e20 / ef_petrol
                point_scaled = petrol_pred * scale
                lo_scaled = raw_lo * scale
                hi_scaled = raw_hi * scale
                tailpipe_co2 = round(point_scaled, 2)
                op_co2 = operating_co2_g_per_km(
                    tailpipe_co2, spec.fuel_type, spec.driving_profile, include_wtt=spec.include_wtt
                )
                lo_op = operating_co2_g_per_km(
                    lo_scaled, spec.fuel_type, spec.driving_profile, include_wtt=spec.include_wtt
                )
                hi_op = operating_co2_g_per_km(
                    hi_scaled, spec.fuel_type, spec.driving_profile, include_wtt=spec.include_wtt
                )
                explanation = (
                    f"Spec-only {self.model_name} predicts the Petrol baseline "
                    f"({petrol_pred:.1f} g/km) and applies the IPCC net fossil E20 factor "
                    f"({ef_e20:.2f}/{ef_petrol:.2f} = {scale:.3f}). Fuel volume and ₹ cost "
                    "are computed from the Petrol baseline to avoid E20 cost inversion."
                )
                caveats.append(
                    str(factors["fuel_emission_factors"]["Petrol (E20)"]["biogenic_note"]).strip()
                )
                energy_cost = estimate_annual_energy_cost_inr(
                    spec.annual_km,
                    spec.fuel_type,
                    spec.driving_profile,
                    baseline_petrol_co2_g_per_km=round(petrol_pred, 2),
                    prices=prices,
                )
            else:
                tailpipe_co2 = round(petrol_pred, 2)
                op_co2 = operating_co2_g_per_km(
                    tailpipe_co2, spec.fuel_type, spec.driving_profile, include_wtt=spec.include_wtt
                )
                lo_op = operating_co2_g_per_km(
                    raw_lo, spec.fuel_type, spec.driving_profile, include_wtt=spec.include_wtt
                )
                hi_op = operating_co2_g_per_km(
                    raw_hi, spec.fuel_type, spec.driving_profile, include_wtt=spec.include_wtt
                )
                explanation = (
                    f"Fuel consumption is missing, so our spec-only {self.model_name} pipeline "
                    "predicted baseline tailpipe CO₂ with a conformalized ~90% interval "
                    "(before real-world traffic uplift and optional WTT)."
                )
                energy_cost = estimate_annual_energy_cost_inr(
                    spec.annual_km,
                    spec.fuel_type,
                    spec.driving_profile,
                    tailpipe_co2_g_per_km=tailpipe_co2,
                    prices=prices,
                )

            mode = "ml_spec"
            slice_level, slice_note, slice_fuel_n, slice_class_n = self._assess_slice_reliability(
                spec.fuel_type, canon_class
            )
            if include_explanations:
                drivers = explain_single_prediction(
                    self.point_model,
                    row_df,
                    top_k=6,
                    explainer=self.explainer,
                )

        annual_t = round((op_co2 * spec.annual_km) / 1_000_000.0, 3)
        annual_lo_t = round((lo_op * spec.annual_km) / 1_000_000.0, 3)
        annual_hi_t = round((hi_op * spec.annual_km) / 1_000_000.0, 3)
        trees = round((annual_t * 1000.0) / tree_kg, 1)
        is_ev_like = spec.fuel_type == "Electric"

        return PredictionResponse(
            estimation_mode=mode,
            estimation_explanation=explanation,
            tailpipe_co2_g_per_km=tailpipe_co2,
            operating_co2_g_per_km=op_co2,
            interval_low_g_per_km=lo_op,
            interval_high_g_per_km=hi_op,
            annual_co2_tonnes=annual_t,
            annual_co2_low_tonnes=annual_lo_t,
            annual_co2_high_tonnes=annual_hi_t,
            annual_energy_cost_inr=energy_cost,
            tree_equivalents_per_year=trees,
            grid_gco2_per_kwh_used=grid_val if is_ev_like else None,
            grid_source=grid_source if is_ev_like else None,
            charging_loss_fraction=charging_loss if is_ev_like else None,
            include_td_loss=used_td_loss,
            td_loss_fraction=td_loss if used_td_loss else None,
            real_world_uplift_factor=uplift,
            include_wtt=spec.include_wtt and not is_ev_like,
            anomaly_flag=anomaly_flag,
            anomaly_message=anomaly_msg,
            ood_warning=ood_flag,
            ood_details=ood_details,
            slice_reliability_level=slice_level,  # type: ignore[arg-type]
            slice_reliability_note=slice_note,
            slice_fuel_sample_size=slice_fuel_n,
            slice_class_sample_size=slice_class_n,
            caveats=caveats,
            factor_source=factor_source,
            top_drivers=drivers,
            model_used=self.model_name if mode == "ml_spec" else mode,
            data_source=self.metadata.get("data_source", "unknown"),
        )

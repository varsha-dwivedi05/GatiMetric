"""Directional cross-market sanity check: NRCan spec-only ML vs. curated Indian 4W presets.

Read-only script — does NOT modify the trained model bundle.
IMPORTANT: Curated Indian presets are editable reference estimates (not certified ARAI lab logs),
so treat this output as a *directional domain-shift diagnostic*, never a formal Indian benchmark.

Run from backend/:
    $env:PYTHONPATH = "src;."
    ..\\.venv\\Scripts\\python.exe scripts\\indian_sanity_check.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from carbon_predictor.config import ARTIFACTS_DIR, REFERENCE_VEHICLES_PATH
from carbon_predictor.physics import is_non_4w_class, stoichiometry_co2_g_per_km
from carbon_predictor.predict import CarbonEstimator
from carbon_predictor.schemas import VehicleSpecInput

OUTPUT_PATH = ARTIFACTS_DIR / "indian_sanity_check.json"


def run_sanity_check(
    catalog_path: Path = REFERENCE_VEHICLES_PATH,
    estimator: CarbonEstimator | None = None,
) -> dict[str, Any]:
    est = estimator or CarbonEstimator()
    df = pd.read_csv(catalog_path)

    rows: list[dict[str, Any]] = []
    for _, v in df.iterrows():
        fuel = str(v["fuel_type"]).strip()
        vclass = str(v["vehicle_class"]).strip()
        fc = float(v["fuel_consumption"]) if pd.notna(v["fuel_consumption"]) else 0.0
        eng = float(v["engine_size"]) if pd.notna(v["engine_size"]) else 0.0
        cyl = int(v["cylinders"]) if pd.notna(v["cylinders"]) else 0

        # Evaluate ONLY 4W ICE/CNG/Hybrid rows with published mileage (the 4W ML domain).
        if fuel == "Electric" or is_non_4w_class(vclass) or fc <= 0 or eng <= 0 or cyl < 2:
            continue

        ref_tailpipe = stoichiometry_co2_g_per_km(fc, fuel)
        spec = VehicleSpecInput(
            fuel_type=fuel,  # type: ignore[arg-type]
            engine_size=eng,
            cylinders=cyl,
            transmission=str(v["transmission"]).strip(),
            vehicle_class=vclass,
            fuel_consumption=None,  # Hide mileage to test spec-only ML
            driving_profile="mixed",
        )
        pred = est.predict(spec, include_explanations=False)
        pred_tp = pred.tailpipe_co2_g_per_km
        # Convert operating interval back to baseline tailpipe scale for fair apples-to-apples check
        uplift = pred.real_world_uplift_factor or 1.0
        lo_tp = pred.interval_low_g_per_km / uplift
        hi_tp = pred.interval_high_g_per_km / uplift
        err = pred_tp - ref_tailpipe
        covered = lo_tp <= ref_tailpipe <= hi_tp

        rows.append(
            {
                "label": str(v["label"]),
                "fuel_type": fuel,
                "vehicle_class": vclass,
                "engine_size": eng,
                "ref_tailpipe_g_per_km": round(ref_tailpipe, 1),
                "ml_pred_tailpipe_g_per_km": round(pred_tp, 1),
                "interval_low_tp": round(lo_tp, 1),
                "interval_high_tp": round(hi_tp, 1),
                "bias_pred_minus_ref": round(err, 1),
                "covered_by_90_band": bool(covered),
                "ood_warning": bool(pred.ood_warning),
            }
        )

    res_df = pd.DataFrame(rows)
    errs = res_df["bias_pred_minus_ref"].to_numpy()
    by_fuel: list[dict[str, Any]] = []
    for fuel, grp in res_df.groupby("fuel_type"):
        ge = grp["bias_pred_minus_ref"].to_numpy()
        by_fuel.append(
            {
                "fuel_type": str(fuel),
                "count": int(len(grp)),
                "mean_bias_g_per_km": round(float(np.mean(ge)), 1),
                "mae_g_per_km": round(float(np.mean(np.abs(ge))), 1),
                "interval_hit_rate": round(float(grp["covered_by_90_band"].mean()), 3),
                "ood_count": int(grp["ood_warning"].sum()),
            }
        )
    by_fuel.sort(key=lambda r: r["count"], reverse=True)

    summary = {
        "disclaimer": (
            "Directional cross-market sanity check comparing NRCan spec-only ML predictions "
            "against curated Indian 4W reference specs (stoichiometry from published mileage). "
            "NOT a formal ARAI certification or independent Indian test benchmark."
        ),
        "model_data_source": est.metadata.get("data_source"),
        "model_name": est.model_name,
        "n_vehicles_checked": int(len(res_df)),
        "mean_bias_g_per_km": round(float(np.mean(errs)), 1),
        "mae_g_per_km": round(float(np.mean(np.abs(errs))), 1),
        "rmse_g_per_km": round(float(np.sqrt(np.mean(errs**2))), 1),
        "interval_hit_rate": round(float(res_df["covered_by_90_band"].mean()), 3),
        "by_fuel": by_fuel,
        "vehicles": rows,
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    s = run_sanity_check()
    print(f"Indian 4W Directional Sanity Check (n={s['n_vehicles_checked']})")
    print(f"  Model: {s['model_name']} ({s['model_data_source']})")
    print(
        f"  Mean bias (pred - ref): {s['mean_bias_g_per_km']:+.1f} g/km | "
        f"MAE: {s['mae_g_per_km']:.1f} | RMSE: {s['rmse_g_per_km']:.1f} | "
        f"90% band hit: {s['interval_hit_rate']*100:.1f}%"
    )
    print("  By fuel:")
    for r in s["by_fuel"]:
        print(
            f"    {r['fuel_type']:10s} n={r['count']:2d}  "
            f"bias={r['mean_bias_g_per_km']:+6.1f}  MAE={r['mae_g_per_km']:5.1f}  "
            f"hit={r['interval_hit_rate']*100:5.1f}%  ood={r['ood_count']}"
        )
    print(f"Saved -> {OUTPUT_PATH}")


if __name__ == "__main__":
    main()

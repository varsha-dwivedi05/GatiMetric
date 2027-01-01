"""Generate diagnostic plots and evaluation summary JSON from saved artifacts."""

from __future__ import annotations

import json
from typing import Any

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd

from carbon_predictor.config import ARTIFACTS_DIR, EVAL_SUMMARY_PATH, METADATA_PATH, PLOTS_DIR

matplotlib.use("Agg")


def generate_evaluation_report() -> dict[str, Any]:
    if not METADATA_PATH.exists():
        raise FileNotFoundError(
            "metadata.json missing. Run `python -m carbon_predictor.train` first."
        )

    PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    preds_path = ARTIFACTS_DIR / "test_predictions.csv"
    df_preds = pd.read_csv(preds_path)

    # 1. Predicted vs Actual with 90% CQR intervals
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.scatter(
        df_preds["y_true"], df_preds["y_pred"], alpha=0.45, s=18, color="#0f766e", edgecolors="none"
    )
    lo_val = float(min(df_preds["y_true"].min(), df_preds["y_pred"].min()))
    hi_val = float(max(df_preds["y_true"].max(), df_preds["y_pred"].max()))
    ax.plot(
        [lo_val, hi_val],
        [lo_val, hi_val],
        "--",
        color="#1f2937",
        linewidth=1.2,
        label="Ideal y = x",
    )
    ax.set_xlabel("Actual CO₂ (g/km)")
    ax.set_ylabel("Predicted CO₂ (g/km) — Spec-Only ML")
    ax.set_title(f"Spec-Only ML: Predicted vs Actual ({metadata['model_name']})")
    ax.legend()
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "pred_vs_actual.png", dpi=140)
    plt.close(fig)

    # 2. Residuals by Fuel Type
    df_preds["residual"] = df_preds["y_pred"] - df_preds["y_true"]
    fuels = df_preds["fuel_type"].value_counts().index.tolist()
    data_by_fuel = [df_preds.loc[df_preds["fuel_type"] == f, "residual"].values for f in fuels]
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    ax.boxplot(data_by_fuel, tick_labels=fuels, showfliers=False)
    ax.axhline(0, color="#dc2626", linestyle="--", linewidth=1)
    ax.set_ylabel("Residual (Pred − Actual, g/km)")
    ax.set_title("Residuals by Fuel Type (Slice Diagnostic)")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "residuals_by_fuel.png", dpi=140)
    plt.close(fig)

    # 3. CV Model Comparison RMSE Bar Chart
    cv_df = pd.DataFrame(metadata["cv_results"]).sort_values("cv_rmse_mean", ascending=True)
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    colors = ["#0f766e" if i == 0 else "#94a3b8" for i in range(len(cv_df))]
    ax.barh(
        cv_df["name"], cv_df["cv_rmse_mean"], xerr=cv_df["cv_rmse_std"], color=colors, capsize=3
    )
    ax.invert_yaxis()
    ax.set_xlabel("5-Fold GroupKFold CV RMSE (g/km) — lower is better")
    ax.set_title("Spec-Only ML Benchmark (mean ± std across folds)")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "model_comparison_cv.png", dpi=140)
    plt.close(fig)

    summary = {
        "model_name": metadata["model_name"],
        "data_source": metadata["data_source"],
        "physics_benchmark": metadata["physics_benchmark"],
        "best_model_test_metrics": metadata["best_model_test_metrics"],
        "interval_calibration": metadata["interval_calibration"],
        "plots": [
            str((PLOTS_DIR / "pred_vs_actual.png").name),
            str((PLOTS_DIR / "residuals_by_fuel.png").name),
            str((PLOTS_DIR / "model_comparison_cv.png").name),
        ],
    }
    EVAL_SUMMARY_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Generated diagnostic plots in {PLOTS_DIR}")
    return summary


if __name__ == "__main__":
    generate_evaluation_report()

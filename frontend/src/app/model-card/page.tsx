"use client";

import { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Cpu, Info, Loader2 } from "lucide-react";
import {
  Bar,
  BarChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { InfoTooltip } from "@/components/InfoTooltip";
import { API_BASE, ModelInfoResponse, fetchModelInfo } from "@/lib/api";

const DIAGNOSTIC_PLOTS = [
  {
    name: "pred_vs_actual.png",
    title: "Predicted vs. Actual CO₂ (Test Split)",
    caption: "Spec-only ML predictions compared against held-out vehicle emissions (g/km).",
  },
  {
    name: "residuals_by_fuel.png",
    title: "Residuals by Fuel Type",
    caption: "Slice error distribution verifying no fuel type hides major systematic bias.",
  },
  {
    name: "model_comparison_cv.png",
    title: "5-Fold GroupKFold CV Benchmark",
    caption: "Mean ± std RMSE across baseline linear, ensemble, and gradient-boosted models.",
  },
];

export default function ModelCardPage() {
  const [info, setInfo] = useState<ModelInfoResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchModelInfo()
      .then(setInfo)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load model card."));
  }, []);

  if (error) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12">
        <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
          {error} — confirm the FastAPI backend is running and trained.
        </div>
      </div>
    );
  }

  if (!info) {
    return (
      <div className="flex items-center justify-center py-24 text-slate-500 gap-2 text-sm">
        <Loader2 className="h-4 w-4 animate-spin" /> Loading live model card...
      </div>
    );
  }

  const isSynthetic = info.data_source === "synthetic_fallback";

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 space-y-8">
      <div className="space-y-2">
        <div className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700">
          <Cpu className="h-3.5 w-3.5" /> Live artifact metadata · hash {info.data_hash} ·
          sklearn {info.sklearn_version}
        </div>
        <h1 className="text-3xl font-bold tracking-tight text-slate-900">
          Model Card &amp; Validation Benchmarks
        </h1>
        <p className="text-sm text-slate-600 max-w-3xl">
          Data source:{" "}
          <span className="font-medium text-slate-900">{info.data_source_label}</span> (
          <span className="font-mono font-medium text-slate-900">
            {info.total_rows.toLocaleString("en-IN")}
          </span>{" "}
          rows · {info.train_rows.toLocaleString("en-IN")} train /{" "}
          {info.test_rows.toLocaleString("en-IN")} test) · Split:{" "}
          <span className="font-medium text-slate-900">{info.split_strategy}</span>
        </p>
      </div>

      {/* Honest Data-Source Notice */}
      {isSynthetic && (
        <div className="rounded-2xl border border-amber-300 bg-amber-50/70 p-4 flex gap-3 text-xs text-amber-950">
          <Info className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
          <p className="leading-relaxed">
            <span className="font-semibold">Synthetic Fallback Disclosure:</span> This running
            model bundle was trained on GatiMetric&apos;s deterministic, physics-consistent
            synthetic fallback dataset ({info.total_rows.toLocaleString("en-IN")} rows) so every
            workflow verifies cleanly offline. Drop the real NRCan <em>CO₂ Emissions Canada</em>{" "}
            CSV into <code className="font-mono">backend/data/raw/co2_emissions_canada.csv</code>{" "}
            and re-run <code className="font-mono">python -m carbon_predictor.train</code> to
            refresh all metrics and plots on real records.
          </p>
        </div>
      )}

      {/* Physics vs ML Comparison */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="card p-5">
          <p className="text-xs text-slate-500">Physics Baseline (FC Known)</p>
          <p className="mt-1 font-mono text-2xl font-bold text-slate-900 tabular-nums">
            {info.physics_benchmark.rmse.toFixed(2)}
            <span className="ml-1 text-xs font-normal text-slate-500">RMSE</span>
          </p>
          <p className="text-[11px] text-slate-500 tabular-nums">
            R² {info.physics_benchmark.r2.toFixed(4)} · MAE {info.physics_benchmark.mae.toFixed(2)}{" "}
            g/km
          </p>
        </div>

        <div className="card p-5 ring-1 ring-forest/20 bg-emerald-50/20">
          <p className="text-xs text-forest font-medium">Best Spec-Only ML ({info.model_name})</p>
          <p className="mt-1 font-mono text-2xl font-bold text-slate-900 tabular-nums">
            {info.best_model_test_metrics.rmse.toFixed(2)}
            <span className="ml-1 text-xs font-normal text-slate-500">RMSE</span>
          </p>
          <p className="text-[11px] text-slate-600 tabular-nums">
            R² {info.best_model_test_metrics.r2.toFixed(4)} · MAE{" "}
            {info.best_model_test_metrics.mae.toFixed(2)} g/km
          </p>
        </div>

        <div className="card p-5">
          <p className="text-xs text-slate-500 flex items-center gap-1">
            90% CQR Coverage (NRCan)
            <InfoTooltip
              label="About CQR coverage"
              text="Share of untouched NRCan (Canadian) test vehicles whose actual CO₂ fell inside the conformalized 90% band. This is NOT guaranteed coverage on Indian-market vehicles."
            />
          </p>
          <p className="mt-1 font-mono text-2xl font-bold text-tealbrand tabular-nums">
            {(info.interval_calibration.empirical_test_coverage * 100).toFixed(1)}%
          </p>
          <p className="text-[11px] text-slate-500 tabular-nums">
            Width: {info.interval_calibration.avg_interval_width_g_per_km.toFixed(1)} g/km · NRCan split only
          </p>
        </div>

        <div className="card p-5">
          <p className="text-xs text-slate-500">Inference Throughput</p>
          <p className="mt-1 font-mono text-2xl font-bold text-slate-900 tabular-nums">
            {info.efficiency.inference_ms_per_row.toFixed(3)}
            <span className="ml-1 text-xs font-normal text-slate-500">ms/row</span>
          </p>
          <p className="text-[11px] text-slate-500">
            CPU-only · Fit {info.efficiency.fit_time_ms.toFixed(0)} ms
          </p>
        </div>
      </div>

      {/* CV Chart + Global SHAP Chart */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="card p-6 space-y-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              5-Fold GroupKFold CV Leaderboard
            </h2>
            <p className="text-xs text-slate-500">
              Winner is selected strictly by CV RMSE before evaluating once on the untouched test
              split.
            </p>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={info.cv_results}
                layout="vertical"
                margin={{ left: 10, right: 20, top: 4, bottom: 4 }}
              >
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="name" width={140} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v: number) => [`${v.toFixed(2)} g/km`, "CV RMSE"]} />
                <Bar dataKey="cv_rmse_mean" radius={[0, 4, 4, 0]} isAnimationActive={false}>
                  {info.cv_results.map((r, i) => (
                    <Cell key={r.name} fill={i === 0 ? "#0f766e" : "#94a3b8"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-6 space-y-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Global SHAP Feature Importance
            </h2>
            <p className="text-xs text-slate-500">
              Mean absolute grouped SHAP contribution (gCO₂/km) across up to 500 training-split
              vehicles.
            </p>
          </div>
          {info.global_shap_importance && info.global_shap_importance.length > 0 ? (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={info.global_shap_importance}
                  layout="vertical"
                  margin={{ left: 10, right: 20, top: 4, bottom: 4 }}
                >
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="label" width={155} tick={{ fontSize: 11 }} />
                  <Tooltip
                    formatter={(v: number) => [`${v.toFixed(2)} g/km`, "Mean |SHAP|"]}
                  />
                  <Bar
                    dataKey="mean_abs_shap_g_per_km"
                    fill="#0f5132"
                    radius={[0, 4, 4, 0]}
                    isAnimationActive={false}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="text-xs text-slate-500 py-10 text-center">
              Global SHAP summary unavailable — re-run training to compute.
            </p>
          )}
        </div>
      </div>

      {/* CV Table + Slice by Fuel + Slice by Class */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="card overflow-hidden">
          <div className="border-b border-line px-5 py-3.5">
            <h3 className="text-sm font-semibold text-slate-900">CV Metrics (Mean ± Std)</h3>
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-line text-xs">
              <thead className="bg-slate-50 text-[10px] font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-2.5 text-left">Model</th>
                  <th className="px-3 py-2.5 text-right">RMSE</th>
                  <th className="px-3 py-2.5 text-right">R²</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line font-mono tabular-nums">
                {info.cv_results.map((r, i) => (
                  <tr key={r.name} className={i === 0 ? "bg-emerald-50/40" : ""}>
                    <td className="px-3 py-2.5 font-sans font-medium text-slate-900">
                      <span className="inline-flex items-center gap-1.5">
                        {i === 0 && <CheckCircle2 className="h-3.5 w-3.5 text-forest shrink-0" />}
                        {r.name}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 text-right whitespace-nowrap">
                      {r.cv_rmse_mean.toFixed(1)} ± {r.cv_rmse_std.toFixed(1)}
                    </td>
                    <td className="px-3 py-2.5 text-right">{r.cv_r2_mean.toFixed(3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card overflow-hidden">
          <div className="border-b border-line px-5 py-3.5">
            <h3 className="text-sm font-semibold text-slate-900">Slice Errors by Fuel (Test)</h3>
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-line text-xs">
              <thead className="bg-slate-50 text-[10px] font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-2.5 text-left">Fuel</th>
                  <th className="px-3 py-2.5 text-right">n</th>
                  <th className="px-3 py-2.5 text-right">RMSE</th>
                  <th className="px-3 py-2.5 text-right">R²</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line font-mono tabular-nums">
                {info.slice_metrics_by_fuel.map((s) => {
                  const low = s.r2 < 0.65 || s.count < 60;
                  const caution = !low && (s.r2 < 0.8 || s.rmse > 25);
                  return (
                    <tr key={s.group} className={low ? "bg-orange-50/60" : ""}>
                      <td className="px-3 py-2.5 font-sans font-medium text-slate-900">
                        {s.group}
                        {low && (
                          <span className="ml-1.5 rounded bg-orange-100 px-1.5 py-0.5 text-[9px] font-semibold text-orange-800">
                            Limited
                          </span>
                        )}
                        {caution && (
                          <span className="ml-1.5 rounded bg-amber-100 px-1.5 py-0.5 text-[9px] font-semibold text-amber-800">
                            Caution
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2.5 text-right text-slate-500">{s.count}</td>
                      <td className="px-3 py-2.5 text-right">{s.rmse.toFixed(1)}</td>
                      <td className="px-3 py-2.5 text-right">{s.r2.toFixed(2)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card overflow-hidden">
          <div className="border-b border-line px-5 py-3.5">
            <h3 className="text-sm font-semibold text-slate-900">Slice Errors by Class (Test)</h3>
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-line text-xs">
              <thead className="bg-slate-50 text-[10px] font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-2.5 text-left">Class</th>
                  <th className="px-3 py-2.5 text-right">n</th>
                  <th className="px-3 py-2.5 text-right">RMSE</th>
                  <th className="px-3 py-2.5 text-right">R²</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line font-mono tabular-nums">
                {(info.slice_metrics_by_class ?? []).map((s) => {
                  const low = s.r2 < 0.6 || s.rmse > 35;
                  return (
                    <tr key={s.group} className={low ? "bg-orange-50/60" : ""}>
                      <td className="px-3 py-2.5 font-sans font-medium text-slate-900">
                        {s.group}
                        {low && (
                          <span className="ml-1.5 rounded bg-orange-100 px-1.5 py-0.5 text-[9px] font-semibold text-orange-800">
                            Limited
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2.5 text-right text-slate-500">{s.count}</td>
                      <td className="px-3 py-2.5 text-right">{s.rmse.toFixed(1)}</td>
                      <td className="px-3 py-2.5 text-right">{s.r2.toFixed(2)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Diagnostic Plots served live from backend */}
      <div className="space-y-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Evaluation Diagnostic Plots</h2>
          <p className="text-xs text-slate-500">
            Generated by <code className="font-mono">python -m carbon_predictor.evaluate</code> and
            served live from the FastAPI backend.
          </p>
        </div>
        <div className="grid gap-5 md:grid-cols-3">
          {DIAGNOSTIC_PLOTS.map((plot) => (
            <div key={plot.name} className="card overflow-hidden flex flex-col">
              <div className="bg-white p-2 border-b border-line">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={`${API_BASE}/model-plots/${plot.name}`}
                  alt={plot.title}
                  className="w-full h-auto rounded-lg"
                />
              </div>
              <div className="p-4 space-y-1">
                <h3 className="text-xs font-semibold text-slate-900">{plot.title}</h3>
                <p className="text-[11px] text-slate-500 leading-relaxed">{plot.caption}</p>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Honest Limitations */}
      <div className="card p-6 space-y-3 border-amber-200 bg-amber-50/30">
        <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
          <AlertCircle className="h-4 w-4 text-amber-600" />
          Known Limitations &amp; Domain-Shift Disclosure
        </h3>
        <ul className="list-disc pl-5 space-y-1.5 text-xs text-slate-700 leading-relaxed">
          {info.limitations.map((lim, i) => (
            <li key={i}>{lim}</li>
          ))}
        </ul>
      </div>
    </div>
  );
}

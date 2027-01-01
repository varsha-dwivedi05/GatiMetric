"use client";

import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bookmark,
  CheckCircle2,
  Download,
  FileDown,
  FileSpreadsheet,
  Loader2,
  ShieldAlert,
  Sparkles,
  Upload,
} from "lucide-react";
import {
  Bar,
  BarChart,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useApp } from "@/components/AuthContext";
import { InfoTooltip } from "@/components/InfoTooltip";
import {
  DrivingProfile,
  FALLBACK_GRID_PRESETS,
  FleetAuditResponse,
  MODE_LABELS,
  downloadAuthenticatedPdf,
  fetchFactors,
  formatINR,
  postAuditCsv,
  postAuditSample,
  saveFleetAudit,
} from "@/lib/api";

const TEMPLATE_CSV = [
  "vehicle_id,make,model,vehicle_class,fuel_type,engine_size,cylinders,transmission,fuel_consumption,kwh_per_100km,reported_co2_g_per_km,annual_km",
  "DEMO-01,Maruti,Dzire CNG,Compact,CNG,1.2,4,M5,4.1,,110,40000",
  "DEMO-02,Tata,Nexon EV,SUV - Small,Electric,0.0,0,AV,,14.5,,35000",
  "DEMO-03,Hyundai,Creta,SUV - Small,Petrol,1.5,4,A6,,,,28000",
  "DEMO-04,Honda,Activa,Two-Wheeler (≤100cc),Petrol,0.11,1,AV,,, ,12000",
].join("\n");

export default function FleetPage() {
  const { user, openAuthModal } = useApp();

  const [drivingProfile, setDrivingProfile] = useState<DrivingProfile>("city_india_traffic");
  const [gridPreset, setGridPreset] = useState("india_national_fy25_26");
  const [customGrid, setCustomGrid] = useState<number>(675);
  const [useCustomGrid, setUseCustomGrid] = useState(false);
  const [includeWtt, setIncludeWtt] = useState(true);
  const [includeTdLoss, setIncludeTdLoss] = useState(false);
  const [elecPrice, setElecPrice] = useState(8.5);
  const [gridPresets, setGridPresets] = useState(FALLBACK_GRID_PRESETS);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<FleetAuditResponse | null>(null);
  const [lastSig, setLastSig] = useState<string | null>(null);
  const [lastSource, setLastSource] = useState<"sample" | File | null>(null);
  const [auditTitle, setAuditTitle] = useState("Fleet ESG Audit");
  const [saving, setSaving] = useState(false);
  const [savedId, setSavedId] = useState<number | null>(null);
  const [saveMsg, setSaveMsg] = useState<string | null>(null);
  const [showSkipped, setShowSkipped] = useState(false);

  const currentSig = JSON.stringify({
    drivingProfile,
    gridPreset,
    customGrid,
    useCustomGrid,
    includeWtt,
    includeTdLoss,
    elecPrice,
  });
  const isStale = result !== null && lastSig !== null && currentSig !== lastSig;

  useEffect(() => {
    fetchFactors()
      .then((fac) => {
        const entries = Object.entries(fac.grid_intensity_gco2_per_kwh.presets).map(
          ([key, p]) => ({
            key,
            label: `${p.short_label || p.label} (${p.gco2_per_kwh} g/kWh)`,
            value: p.gco2_per_kwh,
          })
        );
        if (entries.length > 0) setGridPresets(entries);
        const def = fac.grid_intensity_gco2_per_kwh.default_preset;
        if (def) {
          setGridPreset(def);
          setCustomGrid(fac.grid_intensity_gco2_per_kwh.presets[def]?.gco2_per_kwh ?? 675);
        }
      })
      .catch(() => {
        // retain fallback
      });
  }, []);

  function getAuditParams() {
    return {
      driving_profile: drivingProfile,
      grid_preset: gridPreset,
      custom_grid_gco2_per_kwh: useCustomGrid ? customGrid : null,
      include_wtt: includeWtt,
      include_td_loss: includeTdLoss,
      electricity_price_inr: elecPrice,
    };
  }

  async function handleLoadSample() {
    setLoading(true);
    setError(null);
    setSaveMsg(null);
    setSavedId(null);
    try {
      const res = await postAuditSample(getAuditParams());
      setResult(res);
      setLastSig(currentSig);
      setLastSource("sample");
      setAuditTitle("20-Vehicle Demo Fleet");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sample audit failed.");
    } finally {
      setLoading(false);
    }
  }

  async function handleUpload(file: File | null) {
    if (!file) return;
    setLoading(true);
    setError(null);
    setSaveMsg(null);
    setSavedId(null);
    try {
      const res = await postAuditCsv(file, getAuditParams());
      setResult(res);
      setLastSig(currentSig);
      setLastSource(file);
      setAuditTitle(file.name.replace(/\.csv$/i, ""));
    } catch (err) {
      setError(err instanceof Error ? err.message : "CSV upload audit failed.");
    } finally {
      setLoading(false);
    }
  }

  async function handleRerun() {
    if (lastSource === "sample") {
      await handleLoadSample();
    } else if (lastSource instanceof File) {
      await handleUpload(lastSource);
    }
  }

  function downloadTemplateCsv() {
    const blob = new Blob([TEMPLATE_CSV], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "gatimetric_fleet_template.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  function downloadCsv() {
    if (!result) return;
    const headers = [
      "replacement_priority_rank",
      "vehicle_id",
      "make",
      "model",
      "fuel_type",
      "vehicle_class",
      "annual_km",
      "estimation_mode",
      "operating_co2_g_per_km",
      "interval_low_g_per_km",
      "interval_high_g_per_km",
      "annual_co2_tonnes",
      "annual_energy_cost_inr",
      "ev_benchmark_kwh_per_100km",
      "ev_switch_co2_saving_t_yr",
      "ev_switch_cost_saving_inr_yr",
      "anomaly_flag",
      "anomaly_message",
      "ood_warning",
      "notes",
    ] as const;

    const lines = [
      headers.join(","),
      ...result.vehicles.map((r) =>
        headers
          .map((h) => {
            const val = r[h] ?? "";
            return `"${String(val).replace(/"/g, '""')}"`;
          })
          .join(",")
      ),
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "gatimetric_fleet_audit.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  async function handleSaveAudit() {
    if (!result) return;
    if (!user) {
      openAuthModal("login", "Sign in to save fleet audits and download ESG PDF reports.");
      return;
    }
    setSaving(true);
    setSaveMsg(null);
    setError(null);
    try {
      const saved = await saveFleetAudit(auditTitle.trim() || "Fleet ESG Audit", result);
      setSavedId(saved.id);
      setSaveMsg("Audit saved to Workspace. PDF report is ready.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save audit.");
    } finally {
      setSaving(false);
    }
  }

  const topChart = result
    ? result.vehicles
        .filter((v) => v.ev_switch_co2_saving_t_yr !== 0)
        .slice(0, 10)
        .map((v) => ({
          name: `${v.vehicle_id} (${v.model})`,
          saving: v.ev_switch_co2_saving_t_yr,
        }))
    : [];

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
        <div className="max-w-2xl">
          <p className="font-mono text-xs font-semibold uppercase tracking-widest text-tealbrand">
            Fleet Decarbonization &amp; ESG
          </p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-900">
            Fleet / ESG CSV Auditor
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Upload real-world fleet spreadsheets with missing mileage or mixed fuel aliases. Invalid
            rows are skipped cleanly, 4W specs are drift-checked against the training domain, and EV
            replacements are matched by vehicle class.
          </p>
        </div>
        <button type="button" onClick={downloadTemplateCsv} className="btn-secondary shrink-0">
          <Download className="h-4 w-4" />
          Download CSV Template
        </button>
      </div>

      {/* Upload & Config */}
      <div className="card p-6 space-y-5">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="label-sm">Driving Profile</label>
            <select
              className="input-field"
              value={drivingProfile}
              onChange={(e) => setDrivingProfile(e.target.value as DrivingProfile)}
            >
              <option value="city_india_traffic">India City Traffic (×1.32)</option>
              <option value="mixed">Mixed (×1.18)</option>
              <option value="highway">Highway (×1.05)</option>
            </select>
          </div>
          <div>
            <label className="label-sm">EV Grid Preset</label>
            <select
              className="input-field"
              value={gridPreset}
              onChange={(e) => {
                const key = e.target.value;
                setGridPreset(key);
                setUseCustomGrid(false);
                const found = gridPresets.find((p) => p.key === key);
                if (found) setCustomGrid(found.value);
              }}
            >
              {gridPresets.map((p) => (
                <option key={p.key} value={p.key}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label-sm">Electricity Price (₹/kWh)</label>
            <input
              type="number"
              step="0.5"
              min={1}
              max={40}
              value={elecPrice}
              onChange={(e) => setElecPrice(Number(e.target.value))}
              className="input-field"
            />
          </div>
          <div className="flex flex-col justify-end gap-1.5 pb-1">
            <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={includeWtt}
                onChange={(e) => setIncludeWtt(e.target.checked)}
                className="h-3.5 w-3.5 rounded border-slate-300 text-forest"
              />
              Include fuel WTW
            </label>
            <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={includeTdLoss}
                onChange={(e) => setIncludeTdLoss(e.target.checked)}
                className="h-3.5 w-3.5 rounded border-slate-300 text-forest"
              />
              EV AT&amp;C / T&amp;D loss (~15%)
            </label>
          </div>
        </div>

        {/* Custom Grid Intensity Slider */}
        <div className="rounded-xl border border-line bg-canvas p-3.5 space-y-1.5">
          <div className="flex items-center justify-between text-xs">
            <label className="flex items-center gap-2 font-medium text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={useCustomGrid}
                onChange={(e) => setUseCustomGrid(e.target.checked)}
                className="h-3.5 w-3.5 rounded border-slate-300 text-forest"
              />
              Override with custom grid intensity
            </label>
            <span className="font-mono font-semibold text-forest tabular-nums">
              {useCustomGrid
                ? `${customGrid} gCO₂/kWh`
                : `Preset: ${
                    gridPresets.find((p) => p.key === gridPreset)?.value ?? 675
                  } gCO₂/kWh`}
            </span>
          </div>
          <input
            type="range"
            min={30}
            max={1000}
            step={5}
            value={customGrid}
            onChange={(e) => {
              setUseCustomGrid(true);
              setCustomGrid(Number(e.target.value));
            }}
            className="w-full accent-forest"
          />
        </div>

        <div className="flex flex-wrap items-center gap-3 pt-1">
          <label className="btn-primary cursor-pointer">
            <Upload className="h-4 w-4" />
            Upload Fleet CSV
            <input
              type="file"
              accept=".csv"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0] ?? null;
                e.target.value = ""; // Allow re-uploading same filename
                void handleUpload(file);
              }}
            />
          </label>
          <button
            type="button"
            onClick={() => void handleLoadSample()}
            disabled={loading}
            className="btn-secondary"
          >
            {loading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <FileSpreadsheet className="h-4 w-4" />
            )}
            Load 20-Vehicle Demo Fleet
          </button>

          {result && (
            <div className="ml-auto flex flex-wrap items-center gap-2">
              <button type="button" onClick={downloadCsv} className="btn-secondary">
                <Download className="h-4 w-4" />
                Export CSV
              </button>
              <button
                type="button"
                onClick={() => void handleSaveAudit()}
                disabled={saving}
                className="btn-secondary"
              >
                {saving ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Bookmark className="h-4 w-4" />
                )}
                {user ? "Save Audit" : "Sign in for PDF"}
              </button>
              {savedId !== null && (
                <button
                  type="button"
                  onClick={() =>
                    void downloadAuthenticatedPdf(
                      `/api/saved/audits/${savedId}/pdf`,
                      `gatimetric_audit_${savedId}.pdf`
                    )
                  }
                  className="btn-primary"
                >
                  <FileDown className="h-4 w-4" />
                  Download ESG PDF
                </button>
              )}
            </div>
          )}
        </div>
        <p className="text-[11px] text-slate-500">
          Required columns: <code className="font-mono">fuel_type</code>,{" "}
          <code className="font-mono">vehicle_class</code>. Supports aliases (e.g.{" "}
          <code className="font-mono">BEV, EV, petrol, cng, 2W, 3W, LCV</code>) and skips invalid
          rows individually.
        </p>
      </div>

      {saveMsg && (
        <div className="rounded-lg border border-emerald-200 bg-forest-soft px-4 py-2 text-xs font-medium text-forest flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4" />
          {saveMsg}
        </div>
      )}

      {isStale && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs font-medium text-amber-900 flex items-center justify-between gap-2">
          <span>Audit settings changed — showing previous run. Re-run to update metrics.</span>
          <button
            type="button"
            onClick={() => void handleRerun()}
            className="underline font-semibold"
          >
            Re-run audit
          </button>
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {result && (
        <div className={`space-y-6 transition ${isStale ? "opacity-75" : "opacity-100"}`}>
          {/* Decision Brief */}
          <div className="rounded-2xl border border-emerald-200 bg-gradient-to-br from-emerald-50/70 to-white p-5 space-y-2">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-forest">
              <Sparkles className="h-3.5 w-3.5" />
              Fleet Decision Brief · Rule-Based Grounded Summary
            </div>
            <p className="text-sm font-semibold text-slate-900">
              {result.decision_brief.headline}
            </p>
            <ul className="list-disc pl-5 space-y-1 text-xs text-slate-700">
              {result.decision_brief.bullets.map((b, i) => (
                <li key={i}>{b}</li>
              ))}
            </ul>
            <p className="text-[11px] text-slate-500 pt-1">{result.decision_brief.caveat}</p>
          </div>

          {/* Summary KPIs */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="card p-5">
              <p className="text-xs text-slate-500">Total Fleet Emissions</p>
              <p className="mt-1 font-mono text-2xl font-bold text-slate-900 tabular-nums">
                {result.summary.total_annual_co2_tonnes.toFixed(1)} t
              </p>
              <p className="text-[11px] text-slate-500 tabular-nums">
                Band: {result.summary.total_annual_co2_low_tonnes.toFixed(1)}–
                {result.summary.total_annual_co2_high_tonnes.toFixed(1)} tCO₂/yr
              </p>
            </div>
            <div className="card p-5">
              <p className="text-xs text-slate-500">Annual Energy Spend</p>
              <p className="mt-1 font-mono text-2xl font-bold text-slate-900 tabular-nums">
                {formatINR(result.summary.total_annual_energy_cost_inr)}
              </p>
              <p className="text-[11px] text-slate-500">
                {result.summary.total_vehicles} audited
                {result.summary.skipped_rows_count > 0
                  ? ` · ${result.summary.skipped_rows_count} skipped`
                  : ""}
              </p>
            </div>
            <div className="card p-5">
              <p className="text-xs text-slate-500">EV Replacement Potential</p>
              <p
                className={`mt-1 font-mono text-2xl font-bold tabular-nums ${
                  result.summary.total_ev_switch_saving_t_yr >= 0 ? "text-forest" : "text-red-600"
                }`}
              >
                {result.summary.total_ev_switch_saving_t_yr >= 0 ? "−" : "+"}
                {Math.abs(result.summary.total_ev_switch_saving_t_yr).toFixed(1)} t/yr
              </p>
              <p className="text-[11px] text-slate-500 tabular-nums">
                Net energy Δ:{" "}
                <span className="font-mono font-medium text-slate-700">
                  {formatINR(result.summary.total_ev_switch_saving_inr_yr)}/yr
                </span>
              </p>
            </div>
            <div className="card p-5">
              <p className="text-xs text-slate-500">Data Quality &amp; Imputation</p>
              <p className="mt-1 font-mono text-2xl font-bold text-amber-600 tabular-nums">
                {result.summary.anomalies_flagged} anom · {result.summary.ood_warnings} OOD
              </p>
              <p className="text-[11px] text-slate-500">
                {result.summary.missing_consumption_imputed_by_ml} ML-imp ·{" "}
                {result.summary.imputed_annual_km_count} km-imp
              </p>
            </div>
          </div>

          {/* Transparent Imputation + Skipped Rows Strip */}
          {(result.summary.imputed_engine_size_count > 0 ||
            result.summary.imputed_cylinders_count > 0 ||
            result.summary.imputed_kwh_count > 0 ||
            result.skipped_rows.length > 0) && (
            <div className="card p-4 space-y-2 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="text-slate-600">
                  <span className="font-semibold text-slate-900">Imputation log: </span>
                  {result.summary.missing_consumption_imputed_by_ml} missing fuel consumption,{" "}
                  {result.summary.imputed_engine_size_count} engine size,{" "}
                  {result.summary.imputed_cylinders_count} cylinders,{" "}
                  {result.summary.imputed_kwh_count} EV kWh/100km,{" "}
                  {result.summary.imputed_annual_km_count} annual km.
                </div>
                {result.skipped_rows.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setShowSkipped((s) => !s)}
                    className="font-semibold text-amber-700 hover:underline"
                  >
                    {showSkipped ? "Hide" : "Show"} {result.skipped_rows.length} skipped row(s)
                  </button>
                )}
              </div>
              {showSkipped && result.skipped_rows.length > 0 && (
                <ul className="rounded-lg border border-amber-200 bg-amber-50/70 p-3 space-y-1 text-[11px] text-amber-950 font-mono">
                  {result.skipped_rows.map((s) => (
                    <li key={`${s.row_number}-${s.vehicle_id}`}>
                      Row {s.row_number} ({s.vehicle_id}): {s.reason}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {/* Priority Chart */}
          {topChart.length > 0 && (
            <div className="card p-6 space-y-4">
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  EV Replacement Impact by Vehicle (tCO₂ saved / year)
                </h2>
                <p className="text-xs text-slate-500">
                  Matched by vehicle class EV benchmark on {result.summary.grid_label} (
                  {result.summary.grid_gco2_per_kwh} gCO₂/kWh
                  {result.summary.include_td_loss ? " + ~15% T&D loss" : ""}). Negative bars mean
                  swapping increases CO₂ at the current grid mix.
                </p>
              </div>
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={topChart}
                    layout="vertical"
                    margin={{ left: 20, right: 20, top: 4, bottom: 4 }}
                  >
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="name" width={190} tick={{ fontSize: 11 }} />
                    <Tooltip
                      formatter={(v: number) => [
                        `${v >= 0 ? "−" : "+"}${Math.abs(v).toFixed(2)} tCO₂/yr`,
                        v >= 0 ? "CO₂ Saved" : "CO₂ Increase",
                      ]}
                    />
                    <ReferenceLine x={0} stroke="#64748b" />
                    <Bar dataKey="saving" radius={[4, 4, 4, 4]} isAnimationActive={false}>
                      {topChart.map((d, i) => (
                        <Cell key={i} fill={d.saving >= 0 ? "#0f766e" : "#dc2626"} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {/* Data Drift Check Card */}
          <div className="card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-tealbrand" />
                <h2 className="text-base font-semibold text-slate-900">
                  {result.drift_check.label}
                </h2>
                <InfoTooltip
                  label="About drift check"
                  text="Runs two-sample Kolmogorov-Smirnov (KS) tests and Population Stability Index (PSI) via scipy on uploaded 4W ICE specs versus the model's training split, plus unseen-category rates."
                />
              </div>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                  result.drift_check.overall_status === "in_domain"
                    ? "bg-emerald-50 text-emerald-700"
                    : result.drift_check.overall_status === "moderate_shift"
                    ? "bg-amber-50 text-amber-800"
                    : result.drift_check.overall_status === "significant_shift"
                    ? "bg-red-50 text-red-700"
                    : "bg-slate-100 text-slate-600"
                }`}
              >
                {result.drift_check.overall_status.replace(/_/g, " ").toUpperCase()}
              </span>
            </div>
            <p className="text-xs text-slate-600">{result.drift_check.summary}</p>
            {result.drift_check.numeric_checks.length > 0 && (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-line text-xs">
                  <thead className="bg-slate-50 text-[10px] font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-2 text-left">Numeric Feature</th>
                      <th className="px-3 py-2 text-right">Ref Median</th>
                      <th className="px-3 py-2 text-right">Fleet Median</th>
                      <th className="px-3 py-2 text-right">KS Stat</th>
                      <th className="px-3 py-2 text-right">p-value</th>
                      <th className="px-3 py-2 text-right">PSI</th>
                      <th className="px-3 py-2 text-left">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line font-mono tabular-nums">
                    {result.drift_check.numeric_checks.map((c) => (
                      <tr key={c.feature}>
                        <td className="px-3 py-2 font-sans font-medium text-slate-800">
                          {c.feature}
                        </td>
                        <td className="px-3 py-2 text-right">{c.ref_median}</td>
                        <td className="px-3 py-2 text-right">{c.fleet_median}</td>
                        <td className="px-3 py-2 text-right">{c.ks_stat.toFixed(3)}</td>
                        <td className="px-3 py-2 text-right">{c.ks_pvalue.toFixed(4)}</td>
                        <td className="px-3 py-2 text-right">{c.psi.toFixed(3)}</td>
                        <td className="px-3 py-2 font-sans">
                          {c.status.replace(/_/g, " ")}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <p className="text-[11px] text-slate-500">{result.drift_check.note}</p>
          </div>

          {/* Audited Table */}
          <div className="card overflow-hidden">
            <div className="border-b border-line px-6 py-4 flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-semibold text-slate-900">Audited Fleet Register</h2>
              <input
                type="text"
                value={auditTitle}
                onChange={(e) => setAuditTitle(e.target.value)}
                aria-label="Audit title for saving"
                placeholder="Audit name (for saving)"
                className="rounded-lg border border-slate-200 px-3 py-1 text-xs text-slate-700 w-56 focus:border-tealbrand focus:outline-none"
              />
            </div>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-line text-xs">
                <thead className="bg-slate-50 text-left text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Rank</th>
                    <th className="px-4 py-3">Vehicle</th>
                    <th className="px-4 py-3">Fuel</th>
                    <th className="px-4 py-3">Method</th>
                    <th className="px-4 py-3 text-right">g/km (90% band)</th>
                    <th className="px-4 py-3 text-right">tCO₂/yr</th>
                    <th className="px-4 py-3 text-right">EV Swap (CO₂ Δ / ₹ Saved)</th>
                    <th className="px-4 py-3">Flags</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line bg-white">
                  {result.vehicles.map((v, idx) => (
                    <tr key={`${v.vehicle_id}-${idx}`} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3 font-mono text-slate-500">
                        {v.replacement_priority_rank ? `#${v.replacement_priority_rank}` : "—"}
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-900">
                          {v.make} {v.model}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          {v.vehicle_id} · {v.vehicle_class} ·{" "}
                          {v.annual_km.toLocaleString("en-IN")} km/yr
                        </div>
                      </td>
                      <td className="px-4 py-3">{v.fuel_type}</td>
                      <td className="px-4 py-3">
                        <span
                          className={`whitespace-nowrap rounded-md px-2 py-0.5 text-[10px] font-semibold ${
                            v.estimation_mode === "ml_spec"
                              ? "bg-tealbrand-soft text-tealbrand"
                              : v.estimation_mode === "ev_grid"
                              ? "bg-emerald-50 text-emerald-700"
                              : v.estimation_mode === "factor_lookup"
                              ? "bg-sky-50 text-sky-700"
                              : "bg-slate-100 text-slate-700"
                          }`}
                        >
                          {MODE_LABELS[v.estimation_mode] || v.estimation_mode}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right font-mono tabular-nums whitespace-nowrap">
                        {v.operating_co2_g_per_km.toFixed(0)}
                        <span className="text-slate-400">
                          {" "}
                          ({v.interval_low_g_per_km.toFixed(0)}–{v.interval_high_g_per_km.toFixed(0)})
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right font-mono font-medium tabular-nums">
                        {v.annual_co2_tonnes.toFixed(2)}
                      </td>
                      <td className="px-4 py-3 text-right font-mono tabular-nums whitespace-nowrap">
                        {v.fuel_type === "Electric" ? (
                          <span className="text-slate-400">EV</span>
                        ) : (
                          <div>
                            <div
                              className={
                                v.ev_switch_co2_saving_t_yr >= 0 ? "text-forest" : "text-red-600"
                              }
                            >
                              {v.ev_switch_co2_saving_t_yr >= 0 ? "−" : "+"}
                              {Math.abs(v.ev_switch_co2_saving_t_yr).toFixed(2)} t
                            </div>
                            <div className="text-[10px] text-slate-500">
                              {v.ev_switch_cost_saving_inr_yr >= 0 ? "+" : "−"}
                              {formatINR(Math.abs(v.ev_switch_cost_saving_inr_yr))}
                            </div>
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        {v.anomaly_flag ? (
                          <span
                            title={v.anomaly_message ?? ""}
                            className="inline-flex items-center gap-1 rounded-md bg-red-50 px-2 py-0.5 text-[10px] font-semibold text-red-700"
                          >
                            <ShieldAlert className="h-3 w-3" /> Anomaly
                          </span>
                        ) : v.ood_warning ? (
                          <span
                            title={v.ood_details.join(" ")}
                            className="inline-flex items-center gap-1 rounded-md bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-700"
                          >
                            <AlertTriangle className="h-3 w-3" /> OOD
                          </span>
                        ) : v.notes ? (
                          <span
                            title={v.notes}
                            className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600"
                          >
                            Note
                          </span>
                        ) : (
                          <span className="text-slate-400">OK</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

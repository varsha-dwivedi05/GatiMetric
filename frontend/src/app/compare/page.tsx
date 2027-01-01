"use client";

import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Bookmark, CheckCircle2, FileDown, Loader2, Sparkles, Zap } from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useApp } from "@/components/AuthContext";
import { InfoTooltip } from "@/components/InfoTooltip";
import {
  CompareResponse,
  DrivingProfile,
  FALLBACK_GRID_PRESETS,
  FUEL_COLORS,
  downloadAuthenticatedPdf,
  fetchFactors,
  formatINR,
  postCompare,
  saveComparisonRecord,
} from "@/lib/api";

const SEGMENTS = [
  { value: "SUV", label: "Compact & Full-Size SUV" },
  { value: "Sedan", label: "Mid-Size & Fleet Sedan" },
  { value: "Hatchback", label: "Hatchback (Petrol / E20 / CNG / EV)" },
  { value: "Two-Wheeler", label: "Two-Wheeler (2W · 2015 Ref)" },
  { value: "Three-Wheeler", label: "Three-Wheeler (3W · 2015 Ref)" },
  { value: "LCV", label: "Light Commercial Vehicle (<3.5T)" },
];

function CompareContent() {
  const searchParams = useSearchParams();
  const { user, openAuthModal } = useApp();

  const initialSegment = searchParams.get("segment");
  const initialProfile = searchParams.get("profile") as DrivingProfile | null;
  const initialGrid = searchParams.get("grid");
  const initialWtt = searchParams.get("wtt");
  const initialTd = searchParams.get("td");
  const initialKm = searchParams.get("annualKm");

  const [segment, setSegment] = useState(
    initialSegment && SEGMENTS.some((s) => s.value === initialSegment) ? initialSegment : "SUV"
  );
  const [annualKm, setAnnualKm] = useState(
    initialKm && Number(initialKm) >= 1000 ? Number(initialKm) : 15000
  );
  const [drivingProfile, setDrivingProfile] = useState<DrivingProfile>(
    initialProfile === "highway" ||
      initialProfile === "mixed" ||
      initialProfile === "city_india_traffic"
      ? initialProfile
      : "city_india_traffic"
  );
  const [gridGco2, setGridGco2] = useState(
    initialGrid && Number(initialGrid) >= 30 && Number(initialGrid) <= 1000
      ? Number(initialGrid)
      : 675
  );
  const [includeWtt, setIncludeWtt] = useState(initialWtt !== null ? initialWtt === "1" : true);
  const [includeTdLoss, setIncludeTdLoss] = useState(initialTd === "1");
  const [horizonYears, setHorizonYears] = useState(8);
  const [batteryMfg, setBatteryMfg] = useState(75);
  const [baselineLabel, setBaselineLabel] = useState<string>("");
  const [petrolPrice, setPetrolPrice] = useState(103);
  const [dieselPrice, setDieselPrice] = useState(90);
  const [cngPrice, setCngPrice] = useState(80);
  const [elecPrice, setElecPrice] = useState(8.5);
  const [chartMetric, setChartMetric] = useState<"co2" | "cost">("co2");

  const [gridPresets, setGridPresets] = useState(FALLBACK_GRID_PRESETS);
  const [data, setData] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [savedInfo, setSavedInfo] = useState<{ id: number; title: string } | null>(null);
  const [saveMsg, setSaveMsg] = useState<string | null>(null);

  const reqSeqRef = useRef(0);
  const gridPresetsRef = useRef(FALLBACK_GRID_PRESETS);

  useEffect(() => {
    fetchFactors()
      .then((fac) => {
        const entries = Object.entries(fac.grid_intensity_gco2_per_kwh.presets).map(
          ([key, p]) => ({
            key,
            label: `${p.short_label || p.label} (${p.gco2_per_kwh})`,
            value: p.gco2_per_kwh,
          })
        );
        if (entries.length > 0) {
          gridPresetsRef.current = entries;
          setGridPresets(entries);
        }
      })
      .catch(() => {
        // retain fallback
      });
  }, []);

  const runCompare = useCallback(async () => {
    const seq = ++reqSeqRef.current;
    setLoading(true);
    setError(null);
    setSaveMsg(null);
    try {
      const matchedPreset = gridPresetsRef.current.find((p) => p.value === gridGco2);
      const payload: Record<string, unknown> = {
        segment,
        annual_km: Math.max(600, Math.min(200000, annualKm || 15000)),
        driving_profile: drivingProfile,
        include_wtt: includeWtt,
        include_td_loss: includeTdLoss,
        petrol_price_inr: petrolPrice,
        diesel_price_inr: dieselPrice,
        cng_price_inr: cngPrice,
        electricity_price_inr: elecPrice,
        horizon_years: horizonYears,
        battery_mfg_kg_per_kwh: batteryMfg,
      };
      if (matchedPreset) {
        payload.grid_preset = matchedPreset.key;
      } else {
        payload.custom_grid_gco2_per_kwh = gridGco2;
      }
      if (baselineLabel) {
        payload.baseline_label = baselineLabel;
      }
      const res = await postCompare(payload);
      if (seq === reqSeqRef.current) {
        setData(res);
      }
    } catch (err) {
      if (seq === reqSeqRef.current) {
        setError(err instanceof Error ? err.message : "Failed to run comparison.");
      }
    } finally {
      if (seq === reqSeqRef.current) {
        setLoading(false);
      }
    }
  }, [
    segment,
    annualKm,
    drivingProfile,
    gridGco2,
    includeWtt,
    includeTdLoss,
    petrolPrice,
    dieselPrice,
    cngPrice,
    elecPrice,
    horizonYears,
    batteryMfg,
    baselineLabel,
  ]);

  // Reset baseline override when switching segments so default highest-emission Petrol picks cleanly.
  useEffect(() => {
    setBaselineLabel("");
  }, [segment]);

  // Debounced auto-update on ALL controls (250ms).
  useEffect(() => {
    const t = window.setTimeout(() => {
      void runCompare();
    }, 250);
    return () => window.clearTimeout(t);
  }, [runCompare]);

  const seriesNameMap = useMemo(() => {
    const map: Record<string, string> = {};
    if (data) {
      for (const v of data.vehicles) {
        map[`${v.label}__co2`] = v.label;
        map[`${v.label}__cost`] = v.label;
      }
    }
    return map;
  }, [data]);

  async function handleSaveComparison() {
    if (!data) return;
    if (!user) {
      openAuthModal("login", "Sign in to save comparisons and download PDF reports.");
      return;
    }
    setSaving(true);
    setSaveMsg(null);
    try {
      const title = `${segment} · ${Math.round(gridGco2)} g/kWh · ${horizonYears}yr`;
      const saved = await saveComparisonRecord(
        title,
        {
          segment,
          annual_km: annualKm,
          driving_profile: drivingProfile,
          grid_gco2_per_kwh: gridGco2,
          include_wtt: includeWtt,
          include_td_loss: includeTdLoss,
          horizon_years: horizonYears,
          battery_mfg_kg_per_kwh: batteryMfg,
          baseline_label: data.baseline_label,
        },
        data
      );
      setSavedInfo(saved);
      setSaveMsg("Saved to Workspace.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save comparison.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
        <div className="max-w-2xl">
          <p className="font-mono text-xs font-semibold uppercase tracking-widest text-tealbrand">
            Lifecycle Trade-Off Engine
          </p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-900">
            India Buyer Advisor
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Compare Petrol, E20, Diesel, CNG, Strong Hybrid, and EV honestly across 4W cars, 2W,
            3W, and LCVs — including battery manufacturing debt, AT&amp;C/T&amp;D loss, and ₹
            payback.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {data && (
            <button
              type="button"
              onClick={handleSaveComparison}
              disabled={saving}
              className="btn-secondary"
            >
              {saving ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Bookmark className="h-4 w-4" />
              )}
              Save Comparison
            </button>
          )}
          {savedInfo && (
            <button
              type="button"
              onClick={() =>
                void downloadAuthenticatedPdf(
                  `/api/saved/comparisons/${savedInfo.id}/pdf`,
                  `gatimetric_compare_${savedInfo.id}.pdf`
                )
              }
              className="btn-primary"
            >
              <FileDown className="h-4 w-4" />
              Download PDF
            </button>
          )}
        </div>
      </div>

      {saveMsg && (
        <div className="rounded-lg border border-emerald-200 bg-forest-soft px-4 py-2 text-xs font-medium text-forest flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4" />
          {saveMsg}
        </div>
      )}

      {/* Controls Bar */}
      <div className="card p-5 space-y-5">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="label-sm">Vehicle Segment</label>
            <select
              className="input-field"
              value={segment}
              onChange={(e) => setSegment(e.target.value)}
            >
              {SEGMENTS.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label-sm">Annual Distance (km)</label>
            <input
              type="number"
              step={1000}
              min={1000}
              max={200000}
              value={annualKm}
              onChange={(e) => setAnnualKm(Number(e.target.value))}
              className="input-field"
            />
          </div>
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
            <label className="label-sm">Baseline Vehicle</label>
            <select
              className="input-field"
              value={baselineLabel || data?.baseline_label || ""}
              onChange={(e) => setBaselineLabel(e.target.value)}
            >
              {(data?.vehicles || []).map((v) => (
                <option key={v.label} value={v.label}>
                  {v.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Grid slider */}
        <div className="rounded-xl bg-forest-soft/50 border border-emerald-200/70 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-semibold text-forest flex items-center gap-1.5">
              <Zap className="h-3.5 w-3.5" />
              India Grid Intensity:{" "}
              <span className="font-mono text-sm tabular-nums">{gridGco2} gCO₂/kWh</span>
              <InfoTooltip
                label="About grid presets"
                text="India has one unified national synchronous grid. CEA v22.0 FY 2025–26 weighted average is 675 gCO₂/kWh (OM 963, BM 446, CM 705)."
              />
              {loading && <Loader2 className="h-3.5 w-3.5 animate-spin text-tealbrand ml-1" />}
            </span>
            <div className="flex flex-wrap gap-1.5">
              {gridPresets.map((p) => (
                <button
                  key={p.key}
                  type="button"
                  onClick={() => setGridGco2(p.value)}
                  className={`rounded-md px-2 py-1 text-[11px] font-medium transition ${
                    gridGco2 === p.value
                      ? "bg-forest text-white"
                      : "bg-white text-slate-700 border border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  {p.label}
                </button>
              ))}
              <button
                type="button"
                onClick={() => setGridGco2(850)}
                className={`rounded-md px-2 py-1 text-[11px] font-medium transition ${
                  gridGco2 === 850
                    ? "bg-forest text-white"
                    : "bg-white text-slate-700 border border-slate-200 hover:bg-slate-50"
                }`}
              >
                Coal Heavy (850)
              </button>
            </div>
          </div>
          <input
            type="range"
            min={30}
            max={1000}
            step={5}
            value={gridGco2}
            onChange={(e) => setGridGco2(Number(e.target.value))}
            className="w-full accent-forest"
          />
          <div className="flex flex-wrap items-center gap-5 pt-1 text-xs text-slate-700">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={includeWtt}
                onChange={(e) => setIncludeWtt(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-forest"
              />
              Fuel Well-to-Tank (WTW)
              <InfoTooltip
                label="About WTW"
                text="Adds refining and fuel transport upstream emissions to ICE/CNG/Hybrid vehicles."
              />
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={includeTdLoss}
                onChange={(e) => setIncludeTdLoss(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-forest"
              />
              EV AT&amp;C / T&amp;D grid loss (~15%)
              <InfoTooltip
                label="About T&D loss"
                text="Scales EV upstream electricity generation by 1 / (1 − 0.15) = ×1.176 to reflect Indian distribution losses."
              />
            </label>
          </div>
        </div>

        {/* Editable INR prices & lifecycle parameters */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          <div>
            <label className="label-sm">Petrol (₹/L)</label>
            <input
              type="number"
              step="1"
              min={20}
              max={250}
              value={petrolPrice}
              onChange={(e) => setPetrolPrice(Number(e.target.value))}
              className="input-field"
            />
          </div>
          <div>
            <label className="label-sm">Diesel (₹/L)</label>
            <input
              type="number"
              step="1"
              min={20}
              max={250}
              value={dieselPrice}
              onChange={(e) => setDieselPrice(Number(e.target.value))}
              className="input-field"
            />
          </div>
          <div>
            <label className="label-sm">CNG (₹/kg)</label>
            <input
              type="number"
              step="1"
              min={20}
              max={250}
              value={cngPrice}
              onChange={(e) => setCngPrice(Number(e.target.value))}
              className="input-field"
            />
          </div>
          <div>
            <label className="label-sm">Electricity (₹/kWh)</label>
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
          <div>
            <label className="label-sm">Horizon (Years)</label>
            <input
              type="number"
              min={1}
              max={20}
              value={horizonYears}
              onChange={(e) => setHorizonYears(Math.max(1, Math.min(20, Number(e.target.value))))}
              className="input-field"
            />
          </div>
          <div>
            <label className="label-sm">Pack kg/kWh</label>
            <input
              type="number"
              min={20}
              max={180}
              step={5}
              value={batteryMfg}
              onChange={(e) => setBatteryMfg(Math.max(20, Math.min(180, Number(e.target.value))))}
              className="input-field"
            />
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {data && (
        <>
          {/* Deterministic Decision Brief */}
          <div className="rounded-2xl border border-emerald-200 bg-gradient-to-br from-emerald-50/70 to-white p-5 space-y-2.5">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-forest">
              <Sparkles className="h-3.5 w-3.5" />
              Decision Brief · Rule-Based Grounded Summary
            </div>
            <p className="text-sm font-semibold text-slate-900">
              {data.decision_brief.headline}
            </p>
            <ul className="space-y-1 text-xs text-slate-700 list-disc pl-5">
              {data.decision_brief.bullets.map((b, i) => (
                <li key={i}>{b}</li>
              ))}
            </ul>
            <p className="text-[11px] text-slate-500 pt-1">
              {data.decision_brief.caveat}
            </p>
          </div>

          {/* Cards */}
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {data.vehicles.map((v, idx) => {
              const delta = v.co2_saved_vs_baseline_t_yr;
              return (
                <div
                  key={v.label}
                  className={`card p-5 space-y-3 ${
                    idx === 0 ? "ring-2 ring-forest/30 bg-emerald-50/20" : ""
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span
                          className="inline-block rounded-full px-2 py-0.5 text-[10px] font-semibold text-white"
                          style={{ backgroundColor: FUEL_COLORS[v.fuel_type] || "#475569" }}
                        >
                          {v.fuel_type}
                        </span>
                        {v.estimation_domain === "factor_lookup" && (
                          <span className="rounded-full bg-sky-50 px-2 py-0.5 text-[10px] font-medium text-sky-700">
                            2015 Ref
                          </span>
                        )}
                        {v.is_baseline && (
                          <span className="rounded-full bg-slate-200 px-2 py-0.5 text-[10px] font-medium text-slate-700">
                            Baseline
                          </span>
                        )}
                      </div>
                      <h3 className="mt-1.5 text-sm font-semibold text-slate-900">
                        {v.label}
                      </h3>
                    </div>
                    {idx === 0 && (
                      <span className="shrink-0 rounded-md bg-forest-soft px-2 py-0.5 text-[10px] font-semibold text-forest">
                        Lowest CO₂
                      </span>
                    )}
                  </div>

                  <div>
                    <p className="font-mono text-2xl font-bold text-slate-900 tabular-nums">
                      {v.operating_co2_g_per_km.toFixed(0)}
                      <span className="ml-1 text-xs font-normal text-slate-500">g/km</span>
                    </p>
                    <p className="text-xs text-slate-500 tabular-nums">
                      {v.annual_co2_tonnes.toFixed(2)} tCO₂/yr ·{" "}
                      {formatINR(v.annual_energy_cost_inr)}/yr
                    </p>
                  </div>

                  <div className="border-t border-line pt-2.5 text-xs space-y-1 text-slate-600 tabular-nums">
                    <div className="flex justify-between gap-2">
                      <span className="truncate">vs Baseline</span>
                      <span
                        className={`font-mono font-medium shrink-0 ${
                          v.is_baseline
                            ? "text-slate-500"
                            : delta > 0
                            ? "text-forest"
                            : delta < 0
                            ? "text-red-600"
                            : "text-slate-500"
                        }`}
                      >
                        {v.is_baseline
                          ? "Baseline"
                          : delta > 0
                          ? `−${delta.toFixed(2)} t/yr`
                          : delta < 0
                          ? `+${Math.abs(delta).toFixed(2)} t/yr`
                          : "0.00 t/yr"}
                      </span>
                    </div>
                    {v.battery_mfg_debt_tonnes > 0 && (
                      <div className="flex justify-between">
                        <span>Carbon break-even</span>
                        <span className="font-mono font-medium text-slate-800">
                          {v.carbon_breakeven_km !== null
                            ? `${Math.round(v.carbon_breakeven_km).toLocaleString("en-IN")} km`
                            : "Never at grid"}
                        </span>
                      </div>
                    )}
                    <div className="flex justify-between">
                      <span>Cost payback</span>
                      <span className="font-mono font-medium text-slate-800">
                        {v.is_baseline
                          ? "Baseline"
                          : v.cost_payback_years === null
                          ? "—"
                          : v.cost_payback_years === 0
                          ? "Immediate"
                          : `${v.cost_payback_years} yrs`}
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Break-even Chart */}
          <div className="card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  {chartMetric === "co2"
                    ? `${data.horizon_years}-Year Cumulative Lifecycle CO₂ (incl. ${data.battery_mfg_kg_per_kwh} kg/kWh battery debt)`
                    : `${data.horizon_years}-Year Total Cost of Ownership (Purchase + Energy, ₹ Lakhs)`}
                </h2>
                <p className="text-xs text-slate-500">{data.catalog_disclaimer}</p>
              </div>
              <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs font-medium">
                <button
                  type="button"
                  onClick={() => setChartMetric("co2")}
                  className={`rounded-md px-3 py-1 transition ${
                    chartMetric === "co2" ? "bg-white text-forest shadow-sm" : "text-slate-600"
                  }`}
                >
                  CO₂ (tonnes)
                </button>
                <button
                  type="button"
                  onClick={() => setChartMetric("cost")}
                  className={`rounded-md px-3 py-1 transition ${
                    chartMetric === "cost" ? "bg-white text-forest shadow-sm" : "text-slate-600"
                  }`}
                >
                  Cost (₹ Lakhs)
                </button>
              </div>
            </div>

            <div className="w-full" style={{ height: 340 }}>
              <ResponsiveContainer width="100%" height={340}>
                <LineChart
                  data={data.yearly_curves}
                  margin={{ top: 10, right: 20, left: 4, bottom: 5 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="year" tickFormatter={(y) => `Yr ${y}`} tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip
                    labelFormatter={(yr) => `Ownership Year ${yr}`}
                    formatter={(val: number, name: string) => [
                      chartMetric === "co2"
                        ? `${Number(val).toFixed(2)} tCO₂`
                        : `₹${Number(val).toFixed(2)} Lakhs`,
                      seriesNameMap[name] || name.replace(/__(co2|cost)$/, ""),
                    ]}
                  />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  {data.vehicles.map((v) => (
                    <Line
                      key={v.label}
                      type="monotone"
                      dataKey={`${v.label}__${chartMetric}`}
                      name={v.label}
                      stroke={FUEL_COLORS[v.fuel_type] || "#475569"}
                      strokeWidth={2.5}
                      dot={{ r: 3 }}
                      isAnimationActive={false}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

export default function ComparePage() {
  return (
    <Suspense
      fallback={
        <div className="flex items-center justify-center py-24 text-slate-500 gap-2 text-sm">
          <Loader2 className="h-4 w-4 animate-spin" /> Loading advisor...
        </div>
      }
    >
      <CompareContent />
    </Suspense>
  );
}

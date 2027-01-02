"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Cpu,
  Info,
  Loader2,
  Search,
  ShieldAlert,
  Trees,
  Zap,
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
import { InfoTooltip } from "@/components/InfoTooltip";
import {
  CatalogItem,
  DrivingProfile,
  FALLBACK_GRID_PRESETS,
  FuelType,
  MODE_LABELS,
  PredictionResponse,
  fetchCatalog,
  fetchFactors,
  formatINR,
  postPredict,
} from "@/lib/api";

const FUEL_OPTIONS: FuelType[] = [
  "Petrol",
  "Premium Petrol",
  "Petrol (E20)",
  "Diesel",
  "CNG",
  "Hybrid",
  "E85",
  "Electric",
];

const VEHICLE_CLASSES = [
  { group: "4W Passenger (ML / Physics / EV)", items: ["Subcompact", "Compact", "Mid-size", "SUV - Small", "SUV - Standard", "Van - Passenger", "Pickup Truck - Standard"] },
  { group: "2W / 3W / LCV (2015 India GHG Ref)", items: ["Two-Wheeler (≤100cc)", "Two-Wheeler (100–150cc)", "Two-Wheeler (>150cc)", "Three-Wheeler", "LCV (<3.5T)"] },
];

const NON_4W_SET = new Set([
  "Two-Wheeler (≤100cc)",
  "Two-Wheeler (100–150cc)",
  "Two-Wheeler (>150cc)",
  "Two-Wheeler",
  "Three-Wheeler",
  "LCV (<3.5T)",
]);

const SINGLE_CYL_SET = new Set([
  "Two-Wheeler (≤100cc)",
  "Two-Wheeler (100–150cc)",
  "Two-Wheeler (>150cc)",
  "Two-Wheeler",
  "Three-Wheeler",
]);

const TRANSMISSIONS = [
  { code: "M4", label: "M4 (4-speed Manual)" },
  { code: "M5", label: "M5 (5-speed Manual)" },
  { code: "M6", label: "M6 (6-speed Manual)" },
  { code: "A6", label: "A6 (6-speed Automatic)" },
  { code: "A8", label: "A8 (8-speed Automatic)" },
  { code: "AM5", label: "AM5 (5-speed AMT)" },
  { code: "AM7", label: "AM7 (7-speed DCT/AMT)" },
  { code: "AS6", label: "AS6 (6-speed Select-Shift)" },
  { code: "AV", label: "AV (CVT / Single-speed EV)" },
];

function classToSegment(vclass: string): string {
  if (vclass.startsWith("Two-Wheeler")) return "Two-Wheeler";
  if (vclass === "Three-Wheeler") return "Three-Wheeler";
  if (vclass.startsWith("LCV")) return "LCV";
  if (vclass === "Compact" || vclass === "Subcompact") return "Hatchback";
  if (vclass === "Mid-size") return "Sedan";
  return "SUV";
}

export default function EstimatePage() {
  const [fuelType, setFuelType] = useState<FuelType>("Petrol");
  const [vehicleClass, setVehicleClass] = useState("SUV - Small");
  const [engineSize, setEngineSize] = useState("1.5");
  const [cylinders, setCylinders] = useState("4");
  const [transmission, setTransmission] = useState("A6");
  const [knowsConsumption, setKnowsConsumption] = useState(false);
  const [fuelConsumption, setFuelConsumption] = useState("7.5");
  const [kwhPer100km, setKwhPer100km] = useState("14.5");
  const [reportedCo2, setReportedCo2] = useState("");
  const [annualKm, setAnnualKm] = useState(15000);
  const [drivingProfile, setDrivingProfile] = useState<DrivingProfile>("city_india_traffic");
  const [gridPreset, setGridPreset] = useState("india_national_fy25_26");
  const [includeWtt, setIncludeWtt] = useState(false);
  const [includeTdLoss, setIncludeTdLoss] = useState(false);

  const [gridPresets, setGridPresets] = useState(FALLBACK_GRID_PRESETS);
  const [catalogItems, setCatalogItems] = useState<CatalogItem[]>([]);
  const [catalogQuery, setCatalogQuery] = useState("");
  const [catalogDisclaimer, setCatalogDisclaimer] = useState(
    "Curated reference profiles — editable"
  );
  const [showCatalog, setShowCatalog] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<PredictionResponse | null>(null);
  const [lastSignature, setLastSignature] = useState<string | null>(null);

  const isEV = fuelType === "Electric";
  const isNon4w = NON_4W_SET.has(vehicleClass);
  const allowsOneCyl = SINGLE_CYL_SET.has(vehicleClass);

  const currentSignature = JSON.stringify({
    fuelType,
    vehicleClass,
    engineSize,
    cylinders,
    transmission,
    knowsConsumption,
    fuelConsumption,
    kwhPer100km,
    reportedCo2,
    annualKm,
    drivingProfile,
    gridPreset,
    includeWtt,
    includeTdLoss,
  });
  const isStale = result !== null && lastSignature !== null && currentSignature !== lastSignature;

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
        if (fac.grid_intensity_gco2_per_kwh.default_preset) {
          setGridPreset(fac.grid_intensity_gco2_per_kwh.default_preset);
        }
      })
      .catch(() => {
        // retain fallback presets gracefully
      });

    fetchCatalog()
      .then((c) => {
        setCatalogItems(c.items);
        setCatalogDisclaimer(c.disclaimer);
      })
      .catch(() => {
        // ignore catalog offline
      });
  }, []);

  const filteredCatalog = useMemo(() => {
    const q = catalogQuery.trim().toLowerCase();
    if (!q) return catalogItems.slice(0, 12);
    return catalogItems
      .filter(
        (it) =>
          it.label.toLowerCase().includes(q) ||
          it.segment.toLowerCase().includes(q) ||
          it.fuel_type.toLowerCase().includes(q) ||
          it.vehicle_class.toLowerCase().includes(q)
      )
      .slice(0, 12);
  }, [catalogItems, catalogQuery]);

  function applyCatalogItem(item: CatalogItem) {
    setFuelType(item.fuel_type);
    setVehicleClass(item.vehicle_class);
    setEngineSize(String(item.engine_size));
    setCylinders(String(item.cylinders));
    setTransmission(item.transmission || "AV");
    if (item.fuel_type === "Electric") {
      setKnowsConsumption(false);
      setKwhPer100km(item.kwh_per_100km != null ? String(item.kwh_per_100km) : "14.5");
    } else if (item.fuel_consumption != null) {
      setKnowsConsumption(true);
      setFuelConsumption(String(item.fuel_consumption));
    } else {
      setKnowsConsumption(false);
    }
    setReportedCo2("");
    setShowCatalog(false);
    setCatalogQuery("");
    setError(null);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    if (isEV) {
      const kwhNum = Number(kwhPer100km);
      if (kwhPer100km.trim() === "" || Number.isNaN(kwhNum) || kwhNum <= 0 || kwhNum > 80) {
        setError("Enter a valid EV energy consumption between 0.5 and 80 kWh/100km.");
        return;
      }
    }

    const engNum = isEV ? 0.0 : Number(engineSize);
    const cylNum = isEV ? 0 : Math.round(Number(cylinders));
    if (!isEV && (Number.isNaN(engNum) || engNum <= 0 || engNum > 8.5)) {
      setError("Enter a valid engine size between 0.05 and 8.5 L.");
      return;
    }
    if (!isEV && (Number.isNaN(cylNum) || cylNum < (allowsOneCyl ? 1 : 2) || cylNum > 16)) {
      setError(
        `Combustion ${vehicleClass} requires cylinders >= ${allowsOneCyl ? 1 : 2}.`
      );
      return;
    }

    if (!isEV && reportedCo2.trim() !== "") {
      const rep = Number(reportedCo2);
      if (Number.isNaN(rep) || rep < 0 || rep > 1200) {
        setError("Reported CO₂ must be between 0 and 1200 g/km.");
        return;
      }
    }

    setLoading(true);
    try {
      const payload: Record<string, unknown> = {
        fuel_type: fuelType,
        engine_size: engNum,
        cylinders: cylNum,
        transmission: isEV ? "AV" : transmission,
        vehicle_class: vehicleClass,
        annual_km: Number(annualKm),
        driving_profile: drivingProfile,
        grid_preset: gridPreset,
        include_wtt: includeWtt,
        include_td_loss: isEV ? includeTdLoss : false,
      };
      if (isEV) {
        payload.kwh_per_100km = Number(kwhPer100km);
      } else if (knowsConsumption) {
        const fcNum = Number(fuelConsumption);
        if (fuelConsumption.trim() === "" || Number.isNaN(fcNum) || fcNum <= 0 || fcNum > 40) {
          setError("Enter a valid fuel consumption between 0.1 and 40.");
          setLoading(false);
          return;
        }
        payload.fuel_consumption = fcNum;
      }
      if (!isEV && reportedCo2.trim() !== "") {
        payload.reported_co2_g_per_km = Number(reportedCo2);
      }
      const res = await postPredict(payload);
      setResult(res);
      setLastSignature(currentSignature);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Prediction request failed.");
    } finally {
      setLoading(false);
    }
  }

  const selectedGridVal =
    gridPresets.find((p) => p.key === gridPreset)?.value ?? 675;

  const gaugeScale = result
    ? Math.max(
        300,
        Math.ceil(
          (Math.max(result.interval_high_g_per_km, result.operating_co2_g_per_km) * 1.15) / 50
        ) * 50
      )
    : 450;

  const compareHref = `/compare?segment=${encodeURIComponent(
    classToSegment(vehicleClass)
  )}&profile=${drivingProfile}&grid=${selectedGridVal}&wtt=${
    includeWtt ? "1" : "0"
  }&td=${includeTdLoss ? "1" : "0"}&annualKm=${annualKm}`;

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
        <div className="max-w-2xl">
          <p className="font-mono text-xs font-semibold uppercase tracking-widest text-tealbrand">
            Vehicle Telemetry Estimator
          </p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-900">
            Single Vehicle Estimator
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Automatically routes to exact stoichiometry when consumption is known, calibrated
            spec-only ML for 4W vehicles with missing mileage, CEA India grid math for EVs, or 2015
            reference factors for 2W/3W/LCV.
          </p>
        </div>
        <Link href={compareHref} className="btn-secondary shrink-0">
          Compare in Advisor
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>

      {/* Searchable Indian Reference Catalog Quick-Fill */}
      <div className="card p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <button
            type="button"
            onClick={() => setShowCatalog((s) => !s)}
            className="inline-flex items-center gap-2 text-sm font-semibold text-forest hover:text-forest-dark transition"
          >
            <Search className="h-4 w-4" />
            Quick-fill from Indian Reference Catalog ({catalogItems.length || 33} profiles)
          </button>
          <span className="text-[11px] text-slate-500">{catalogDisclaimer}</span>
        </div>

        {showCatalog && (
          <div className="space-y-3 pt-1">
            <input
              type="text"
              value={catalogQuery}
              onChange={(e) => setCatalogQuery(e.target.value)}
              placeholder="Search e.g. scooter, CNG, hybrid, SUV, auto-rickshaw, LCV, EV..."
              className="input-field"
            />
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {filteredCatalog.map((item) => (
                <button
                  key={item.label}
                  type="button"
                  onClick={() => applyCatalogItem(item)}
                  className="text-left rounded-xl border border-line bg-canvas p-3 hover:border-tealbrand hover:bg-white transition"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-900 truncate">
                      {item.label}
                    </span>
                    <span className="shrink-0 rounded-full bg-slate-200/70 px-2 py-0.5 text-[10px] font-medium text-slate-700">
                      {item.fuel_type}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-slate-500 truncate">
                    {item.vehicle_class} ·{" "}
                    {item.estimation_domain === "factor_lookup"
                      ? "2015 Ref Factor"
                      : "4W ML / Physics"}
                  </p>
                </button>
              ))}
              {filteredCatalog.length === 0 && (
                <p className="text-xs text-slate-500 col-span-full py-2">
                  No catalog profiles matched &ldquo;{catalogQuery}&rdquo;.
                </p>
              )}
            </div>
          </div>
        )}
      </div>

      <div className="grid gap-8 lg:grid-cols-12 items-start">
        {/* Form */}
        <form onSubmit={handleSubmit} className="card p-6 lg:col-span-5 space-y-5">
          <div className="grid grid-cols-2 gap-4">
            <div className="col-span-2">
              <label className="label-sm">Fuel / Powertrain</label>
              <select
                className="input-field"
                value={fuelType}
                onChange={(e) => {
                  const next = e.target.value as FuelType;
                  setFuelType(next);
                  if (next === "Electric") {
                    setEngineSize("0");
                    setCylinders("0");
                  } else if (Number(engineSize) === 0) {
                    setEngineSize(allowsOneCyl ? "0.125" : "1.5");
                    setCylinders(allowsOneCyl ? "1" : "4");
                  }
                }}
              >
                {FUEL_OPTIONS.map((f) => (
                  <option key={f} value={f}>
                    {f}
                  </option>
                ))}
              </select>
            </div>

            <div className="col-span-2">
              <label className="label-sm">Vehicle Class</label>
              <select
                className="input-field"
                value={vehicleClass}
                onChange={(e) => {
                  const nextCls = e.target.value;
                  setVehicleClass(nextCls);
                  if (!isEV && SINGLE_CYL_SET.has(nextCls)) {
                    if (Number(engineSize) >= 1.0) setEngineSize("0.125");
                    if (Number(cylinders) > 2) setCylinders("1");
                  } else if (isEV && nextCls.startsWith("Two-Wheeler")) {
                    setKwhPer100km("2.6");
                  } else if (isEV && nextCls === "Three-Wheeler") {
                    setKwhPer100km("7.0");
                  } else if (isEV && nextCls.startsWith("LCV")) {
                    setKwhPer100km("28.0");
                  }
                }}
              >
                {VEHICLE_CLASSES.map((grp) => (
                  <optgroup key={grp.group} label={grp.group}>
                    {grp.items.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </optgroup>
                ))}
              </select>
              {isNon4w && (
                <p className="mt-1 text-[11px] text-sky-700">
                  Routes to India GHG Program (2015) reference factors — outside the 4W ML model.
                </p>
              )}
            </div>

            <div>
              <label className="label-sm">Engine Size (L)</label>
              <input
                type="number"
                step="0.01"
                min={isEV ? 0 : 0.05}
                max={8.5}
                disabled={isEV}
                value={isEV ? "0" : engineSize}
                onChange={(e) => setEngineSize(e.target.value)}
                className="input-field disabled:bg-slate-100 disabled:text-slate-400"
              />
            </div>

            <div>
              <label className="label-sm">Cylinders</label>
              <input
                type="number"
                min={isEV ? 0 : allowsOneCyl ? 1 : 2}
                max={16}
                disabled={isEV}
                value={isEV ? "0" : cylinders}
                onChange={(e) => setCylinders(e.target.value)}
                className="input-field disabled:bg-slate-100 disabled:text-slate-400"
              />
            </div>

            <div className="col-span-2">
              <label className="label-sm">Transmission</label>
              <select
                className="input-field"
                disabled={isEV}
                value={isEV ? "AV" : transmission}
                onChange={(e) => setTransmission(e.target.value)}
              >
                {TRANSMISSIONS.map((t) => (
                  <option key={t.code} value={t.code}>
                    {t.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {isEV ? (
            <div className="rounded-xl border border-emerald-200 bg-forest-soft/60 p-4 space-y-3">
              <p className="text-xs font-medium text-forest flex items-center gap-1.5">
                <Zap className="h-3.5 w-3.5" /> EV mode: engine &amp; cylinders disabled
              </p>
              <div>
                <label className="label-sm">Energy Consumption (kWh / 100 km)</label>
                <input
                  type="number"
                  step="0.1"
                  min={1}
                  max={80}
                  value={kwhPer100km}
                  onChange={(e) => setKwhPer100km(e.target.value)}
                  className="input-field"
                />
                <p className="mt-1 text-[10px] text-slate-500">
                  Typical: e-2W ~2.4–3.5 · e-3W ~7.0 · EV car ~12.5–18.5 · e-LCV ~28 kWh/100km
                </p>
              </div>
              <div>
                <label className="label-sm flex items-center gap-1">
                  India Electricity Grid
                  <InfoTooltip
                    label="About grid intensity"
                    text="Grams of CO₂ emitted per kWh generated. India operates one unified national grid; CEA v22.0 FY 2025–26 averages 675 gCO₂/kWh."
                  />
                </label>
                <select
                  className="input-field"
                  value={gridPreset}
                  onChange={(e) => setGridPreset(e.target.value)}
                >
                  {gridPresets.map((p) => (
                    <option key={p.key} value={p.key}>
                      {p.label}
                    </option>
                  ))}
                </select>
              </div>
              <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={includeTdLoss}
                  onChange={(e) => setIncludeTdLoss(e.target.checked)}
                  className="h-3.5 w-3.5 rounded border-slate-300 text-forest"
                />
                Include AT&amp;C / T&amp;D grid loss (~15%)
                <InfoTooltip
                  label="About T&D loss"
                  text="Distribution losses between power-plant busbar and wall socket. Turning this on scales upstream generation by 1 / (1 − 0.15) = ×1.176 (does not alter electricity bill)."
                />
              </label>
            </div>
          ) : (
            <div className="rounded-xl border border-line bg-canvas p-4 space-y-3">
              <label className="flex items-center gap-2 text-sm font-medium text-slate-800 cursor-pointer">
                <input
                  type="checkbox"
                  checked={knowsConsumption}
                  onChange={(e) => setKnowsConsumption(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-forest focus:ring-forest"
                />
                I know measured fuel consumption
              </label>
              {knowsConsumption ? (
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="label-sm">
                      {fuelType === "CNG" ? "kg / 100 km" : "L / 100 km"}
                    </label>
                    <input
                      type="number"
                      step="0.1"
                      min={0.5}
                      max={40}
                      value={fuelConsumption}
                      onChange={(e) => setFuelConsumption(e.target.value)}
                      className="input-field"
                    />
                  </div>
                  <div>
                    <label className="label-sm">Reported CO₂ (opt.)</label>
                    <input
                      type="number"
                      min={0}
                      max={1200}
                      placeholder="e.g. 310"
                      value={reportedCo2}
                      onChange={(e) => setReportedCo2(e.target.value)}
                      className="input-field"
                    />
                  </div>
                </div>
              ) : (
                <div className="space-y-2">
                  <p className="text-xs text-slate-500">
                    {isNon4w
                      ? "Uses India GHG Program (2015) reference factor for this class and fuel."
                      : "Leaving fuel consumption blank invokes spec-only ML with a calibrated ~90% interval and local SHAP drivers."}
                  </p>
                  <div>
                    <label className="label-sm">Reported CO₂ anomaly check (opt.)</label>
                    <input
                      type="number"
                      min={0}
                      max={1200}
                      placeholder="Optional g/km"
                      value={reportedCo2}
                      onChange={(e) => setReportedCo2(e.target.value)}
                      className="input-field"
                    />
                  </div>
                </div>
              )}
            </div>
          )}

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="label-sm">Annual km</label>
              <input
                type="number"
                step={1000}
                min={0}
                max={250000}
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
                <option value="city_india_traffic">India City (×1.32)</option>
                <option value="mixed">Mixed (×1.18)</option>
                <option value="highway">Highway (×1.05)</option>
              </select>
            </div>
          </div>

          {!isEV && (
            <label className="flex items-center gap-2 text-xs text-slate-600 cursor-pointer">
              <input
                type="checkbox"
                checked={includeWtt}
                onChange={(e) => setIncludeWtt(e.target.checked)}
                className="h-3.5 w-3.5 rounded border-slate-300 text-forest"
              />
              Include upstream Well-to-Tank (WTW)
              <InfoTooltip
                label="About WTW"
                text="Well-to-Tank (WTT) adds refining, extraction, and transport emissions to tailpipe CO₂ (e.g. ×1.21 Petrol, ×1.20 Diesel, ×1.15 CNG) so comparisons approach Well-to-Wheel (WTW)."
              />
            </label>
          )}

          {error && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
              {error}
            </div>
          )}

          <button type="submit" disabled={loading} className="btn-primary w-full">
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            Estimate Carbon Footprint
          </button>
        </form>

        {/* Results */}
        <div className="lg:col-span-7 space-y-5">
          {!result ? (
            <div className="card p-10 text-center space-y-3 border-dashed">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-forest-soft text-forest">
                <Cpu className="h-6 w-6" />
              </div>
              <h2 className="text-base font-semibold text-slate-800">Ready to estimate</h2>
              <p className="text-sm text-slate-500 max-w-md mx-auto">
                Configure specs on the left or pick a profile from the Indian Reference Catalog
                above. Try Petrol (E20), Diesel Pickup, Electric Scooter, or leave consumption blank
                to see calibrated ML uncertainty.
              </p>
            </div>
          ) : (
            <div className={`space-y-5 transition ${isStale ? "opacity-75" : "opacity-100"}`}>
              {isStale && (
                <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs font-medium text-amber-900 flex items-center justify-between gap-2">
                  <span>Inputs changed — showing previous estimate. Re-run to update.</span>
                  <button
                    type="button"
                    onClick={handleSubmit}
                    className="underline font-semibold hover:text-amber-950"
                  >
                    Update now
                  </button>
                </div>
              )}

              {/* Anomaly / OOD Alerts */}
              {result.anomaly_flag && (
                <div className="rounded-xl border border-red-300 bg-red-50 p-4 flex gap-3">
                  <ShieldAlert className="h-5 w-5 text-red-600 shrink-0 mt-0.5" />
                  <div className="text-xs text-red-800">
                    <p className="font-semibold">Physics Anomaly Detected</p>
                    <p className="mt-0.5">{result.anomaly_message}</p>
                  </div>
                </div>
              )}

              {result.ood_warning && (
                <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 flex gap-3">
                  <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
                  <div className="text-xs text-amber-900 space-y-1">
                    <p className="font-semibold flex items-center gap-1">
                      Out-of-Domain (OOD) Input Warning
                      <InfoTooltip
                        label="About OOD warnings"
                        text="Indicates numeric specs outside the 1st–99th training percentiles or categories unseen during ML training. Predictions may extrapolate poorly."
                      />
                    </p>
                    <ul className="list-disc pl-4 space-y-0.5">
                      {result.ood_details.map((d, i) => (
                        <li key={i}>{d}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}

              {result.slice_reliability_note && (
                <div
                  className={`rounded-xl border p-4 flex gap-3 text-xs ${
                    result.slice_reliability_level === "low"
                      ? "border-orange-300 bg-orange-50 text-orange-950"
                      : "border-sky-200 bg-sky-50 text-sky-950"
                  }`}
                >
                  <Info
                    className={`h-4 w-4 shrink-0 mt-0.5 ${
                      result.slice_reliability_level === "low"
                        ? "text-orange-600"
                        : "text-sky-600"
                    }`}
                  />
                  <div>
                    <p className="font-semibold">
                      {result.slice_reliability_level === "low"
                        ? "Lower Slice Reliability"
                        : "Moderate Slice Reliability"}
                    </p>
                    <p className="mt-0.5">{result.slice_reliability_note}</p>
                  </div>
                </div>
              )}

              {/* Primary KPI Card */}
              <div className="card p-6 space-y-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ${
                      result.estimation_mode === "factor_lookup"
                        ? "bg-sky-50 text-sky-800"
                        : result.estimation_mode === "ev_grid"
                        ? "bg-emerald-50 text-emerald-800"
                        : "bg-forest-soft text-forest"
                    }`}
                  >
                    {result.estimation_mode === "ml_spec" ? (
                      <Cpu className="h-3.5 w-3.5" />
                    ) : result.estimation_mode === "ev_grid" ? (
                      <Zap className="h-3.5 w-3.5" />
                    ) : (
                      <CheckCircle2 className="h-3.5 w-3.5" />
                    )}
                    {MODE_LABELS[result.estimation_mode] || result.estimation_mode}
                    {result.estimation_mode === "ml_spec" ? ` (${result.model_used})` : ""}
                  </span>
                  <span className="text-xs text-slate-500">
                    Uplift ×{result.real_world_uplift_factor.toFixed(2)}
                    {result.include_wtt ? " + WTT" : ""}
                    {result.include_td_loss ? " + T&D" : ""}
                  </span>
                </div>

                <div className="grid gap-4 sm:grid-cols-3">
                  <div className="sm:col-span-2">
                    <p className="text-xs uppercase tracking-wider text-slate-500">
                      Real-World Operating CO₂
                    </p>
                    <div className="mt-1 flex items-baseline gap-2">
                      <span className="font-mono text-4xl font-bold text-slate-900 tabular-nums">
                        {result.operating_co2_g_per_km.toFixed(1)}
                      </span>
                      <span className="text-sm text-slate-500">gCO₂ / km</span>
                    </div>
                    <p className="mt-1.5 text-xs text-slate-600 tabular-nums flex flex-wrap items-center gap-1">
                      <span>
                        Estimated range:{" "}
                        <span className="font-mono font-medium text-slate-900">
                          {result.interval_low_g_per_km.toFixed(1)} –{" "}
                          {result.interval_high_g_per_km.toFixed(1)} g/km
                        </span>
                      </span>
                      <InfoTooltip
                        label="About estimated range"
                        text="When mileage is blank, this shows a likely range estimated from vehicle specs — enter your actual km/L for exact fuel-based math. For direct fuel and EV calculations, the band reflects ±4–15% real-world variation."
                      />
                      <span className="text-slate-400">
                        · Tailpipe: {result.tailpipe_co2_g_per_km.toFixed(1)} g/km
                      </span>
                    </p>
                  </div>

                  <div className="rounded-xl bg-canvas border border-line p-3.5 flex flex-col justify-center">
                    <p className="text-xs text-slate-500">Annual Energy Cost</p>
                    <p className="mt-0.5 font-mono text-xl font-bold text-slate-900 tabular-nums">
                      {formatINR(result.annual_energy_cost_inr)}
                    </p>
                    <p className="text-[11px] text-slate-500">
                      {Number(annualKm).toLocaleString("en-IN")} km / yr
                    </p>
                  </div>
                </div>

                {/* Dynamic Scale Gauge Bar */}
                <div className="space-y-1.5">
                  <div className="relative h-2.5 w-full rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className="absolute top-0 bottom-0 rounded-full bg-tealbrand/35 transition-all duration-300"
                      style={{
                        left: `${Math.min(96, (result.interval_low_g_per_km / gaugeScale) * 100)}%`,
                        width: `${Math.max(
                          3,
                          Math.min(
                            100,
                            ((result.interval_high_g_per_km - result.interval_low_g_per_km) /
                              gaugeScale) *
                              100
                          )
                        )}%`,
                      }}
                    />
                    <div
                      className="absolute top-0 bottom-0 w-1.5 bg-forest rounded-full transition-all duration-300"
                      style={{
                        left: `${Math.min(99, (result.operating_co2_g_per_km / gaugeScale) * 100)}%`,
                      }}
                    />
                  </div>
                  <div className="flex justify-between text-[10px] font-mono text-slate-400">
                    <span>0</span>
                    <span>{Math.round(gaugeScale / 3)}</span>
                    <span>{Math.round((gaugeScale * 2) / 3)}</span>
                    <span>{gaugeScale} g/km</span>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3 pt-2 border-t border-line">
                  <div className="text-xs">
                    <span className="text-slate-500">Annual Emissions: </span>
                    <span className="font-mono font-semibold text-slate-900 tabular-nums">
                      {result.annual_co2_tonnes.toFixed(2)} tCO₂/yr
                    </span>
                    <span className="text-slate-400">
                      {" "}
                      ({result.annual_co2_low_tonnes.toFixed(2)}–
                      {result.annual_co2_high_tonnes.toFixed(2)})
                    </span>
                  </div>
                  <div className="text-xs flex items-center gap-1.5 justify-end text-slate-600">
                    <Trees className="h-3.5 w-3.5 text-forest" />
                    <span className="font-mono font-medium tabular-nums">
                      ~{Math.round(result.tree_equivalents_per_year)}
                    </span>{" "}
                    trees/yr context
                  </div>
                </div>

                <div className="rounded-lg bg-slate-50 border border-slate-100 p-3 flex gap-2 text-xs text-slate-600">
                  <Info className="h-4 w-4 text-slate-400 shrink-0 mt-0.5" />
                  <span>{result.estimation_explanation}</span>
                </div>

                {result.caveats.length > 0 && (
                  <div className="rounded-lg border border-amber-200 bg-amber-50/50 p-3 text-[11px] text-amber-900 space-y-1">
                    {result.caveats.map((c, i) => (
                      <p key={i}>• {c}</p>
                    ))}
                  </div>
                )}

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-3 text-xs">
                  <span className="text-slate-500">
                    {result.factor_source
                      ? result.factor_source
                      : result.grid_source
                      ? result.grid_source
                      : `Data basis: ${result.data_source}`}
                  </span>
                  <Link
                    href={compareHref}
                    className="inline-flex items-center gap-1 font-semibold text-forest hover:underline"
                  >
                    Compare against alternatives
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </div>

              {/* SHAP Driver Chart */}
              {result.top_drivers.length > 0 && (
                <div className="card p-6 space-y-4">
                  <div>
                    <h2 className="text-base font-semibold text-slate-900">
                      Top Grouped Feature Drivers (Local SHAP)
                    </h2>
                    <p className="text-xs text-slate-500">
                      Explains <span className="font-medium text-slate-700">tailpipe baseline</span>{" "}
                      CO₂ (gCO₂/km, before traffic uplift &amp; WTT). One-hot categories are grouped
                      so only the selected fuel, class, and transmission appear.
                    </p>
                  </div>
                  <div className="h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={result.top_drivers}
                        layout="vertical"
                        margin={{ left: 20, right: 24, top: 4, bottom: 4 }}
                      >
                        <XAxis type="number" tick={{ fontSize: 11 }} />
                        <YAxis
                          type="category"
                          dataKey="label"
                          width={175}
                          tick={{ fontSize: 11 }}
                        />
                        <Tooltip
                          formatter={(val: number) => [
                            `${val > 0 ? "+" : ""}${val.toFixed(1)} g/km`,
                            "Tailpipe SHAP Impact",
                          ]}
                        />
                        <ReferenceLine x={0} stroke="#64748b" />
                        <Bar
                          dataKey="impact_g_per_km"
                          radius={[4, 4, 4, 4]}
                          isAnimationActive={false}
                        >
                          {result.top_drivers.map((entry, idx) => (
                            <Cell
                              key={`${entry.feature}-${idx}`}
                              fill={entry.impact_g_per_km >= 0 ? "#dc2626" : "#0f766e"}
                            />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// All client requests go through the runtime Next.js App Router proxy (/api/[...path]),
// so cookies stay same-origin and work seamlessly in `output: "standalone"` Docker builds.
export const API_BASE = "/api";

export type FuelType =
  | "Petrol"
  | "Premium Petrol"
  | "Petrol (E20)"
  | "Diesel"
  | "CNG"
  | "Hybrid"
  | "E85"
  | "Electric";

export type DrivingProfile = "highway" | "mixed" | "city_india_traffic";

export type EstimationMode = "physics" | "ml_spec" | "ev_grid" | "factor_lookup";

export interface GridPreset {
  label: string;
  short_label?: string;
  gco2_per_kwh: number;
  operating_margin_gco2?: number;
  build_margin_gco2?: number;
  combined_margin_gco2?: number;
  version?: string;
  source: string;
}

export interface IndiaFactorsResponse {
  metadata?: { region: string; brand?: string; last_reviewed: string; notes: string };
  grid_intensity_gco2_per_kwh: {
    default_preset: string;
    unified_grid_note?: string;
    presets: Record<string, GridPreset>;
  };
  ev_defaults: {
    charging_loss_fraction: number;
    td_loss_fraction: number;
    td_loss_source?: string;
    coal_wtt_asymmetry_note?: string;
    battery_manufacturing_kg_co2_per_kwh: number;
    default_battery_kwh: number;
    default_kwh_per_100km: number;
  };
  real_world_uplift: {
    highway: number;
    mixed: number;
    city_india_traffic: number;
    source?: string;
  };
  default_prices_inr: {
    petrol_per_l: number;
    diesel_per_l: number;
    cng_per_kg: number;
    electricity_per_kwh: number;
  };
}

export interface CatalogItem {
  label: string;
  segment: string;
  fuel_type: FuelType;
  engine_size: number;
  cylinders: number;
  transmission: string;
  vehicle_class: string;
  fuel_consumption: number | null;
  kwh_per_100km: number | null;
  battery_kwh: number;
  indicative_price_inr: number;
  estimation_domain: "factor_lookup" | "4w_ml_or_physics";
  notes: string;
}

export interface CatalogResponse {
  disclaimer: string;
  count: number;
  segments: string[];
  fuel_types: string[];
  items: CatalogItem[];
}

export interface DriverContribution {
  feature: string;
  label: string;
  impact_g_per_km: number;
  direction: "increases" | "decreases";
}

export interface PredictionResponse {
  estimation_mode: EstimationMode;
  estimation_explanation: string;
  tailpipe_co2_g_per_km: number;
  operating_co2_g_per_km: number;
  interval_low_g_per_km: number;
  interval_high_g_per_km: number;
  annual_co2_tonnes: number;
  annual_co2_low_tonnes: number;
  annual_co2_high_tonnes: number;
  annual_energy_cost_inr: number;
  tree_equivalents_per_year: number;
  grid_gco2_per_kwh_used: number | null;
  grid_source: string | null;
  charging_loss_fraction: number | null;
  include_td_loss: boolean;
  td_loss_fraction: number | null;
  real_world_uplift_factor: number;
  include_wtt: boolean;
  anomaly_flag: boolean;
  anomaly_message: string | null;
  ood_warning: boolean;
  ood_details: string[];
  slice_reliability_level?: "ok" | "caution" | "low" | null;
  slice_reliability_note?: string | null;
  slice_fuel_sample_size?: number | null;
  slice_class_sample_size?: number | null;
  caveats: string[];
  factor_source: string | null;
  top_drivers: DriverContribution[];
  model_used: string;
  data_source: string;
}

export interface DecisionBrief {
  headline: string;
  bullets: string[];
  caveat: string;
}

export interface VehicleCompareRow {
  label: string;
  segment: string;
  vehicle_class: string;
  fuel_type: string;
  estimation_domain: string;
  indicative_price_inr: number;
  tailpipe_co2_g_per_km: number;
  operating_co2_g_per_km: number;
  annual_co2_tonnes: number;
  annual_energy_cost_inr: number;
  battery_mfg_debt_tonnes: number;
  is_baseline: boolean;
  co2_saved_vs_baseline_t_yr: number;
  cost_saved_vs_baseline_inr_yr: number;
  cost_payback_years: number | null;
  carbon_breakeven_km: number | null;
  notes: string;
}

export interface CompareResponse {
  baseline_label: string;
  segment: string;
  annual_km: number;
  driving_profile: DrivingProfile;
  horizon_years: number;
  battery_mfg_kg_per_kwh: number;
  grid_preset: string | null;
  grid_gco2_per_kwh: number;
  grid_label: string;
  grid_source: string;
  real_world_uplift: number;
  include_wtt: boolean;
  include_td_loss: boolean;
  td_loss_fraction: number | null;
  charging_loss_fraction: number;
  prices_inr: Record<string, number>;
  catalog_disclaimer: string;
  coal_wtt_asymmetry_note: string;
  decision_brief: DecisionBrief;
  vehicles: VehicleCompareRow[];
  yearly_curves: Record<string, number>[];
}

export interface FleetAuditRow {
  vehicle_id: string;
  make: string;
  model: string;
  vehicle_class: string;
  fuel_type: string;
  annual_km: number;
  estimation_mode: EstimationMode;
  operating_co2_g_per_km: number;
  interval_low_g_per_km: number;
  interval_high_g_per_km: number;
  annual_co2_tonnes: number;
  annual_energy_cost_inr: number;
  ev_benchmark_kwh_per_100km: number;
  ev_switch_co2_saving_t_yr: number;
  ev_switch_cost_saving_inr_yr: number;
  anomaly_flag: boolean;
  anomaly_message: string | null;
  ood_warning: boolean;
  ood_details: string[];
  notes: string | null;
  replacement_priority_rank: number | null;
}

export interface DriftCheckResult {
  label: string;
  overall_status: "in_domain" | "moderate_shift" | "significant_shift" | "insufficient_data";
  n_4w_ice_rows_checked: number;
  summary: string;
  numeric_checks: {
    feature: string;
    ks_stat: number;
    ks_pvalue: number;
    psi: number;
    ref_median: number;
    fleet_median: number;
    status: string;
  }[];
  categorical_checks: {
    feature: string;
    unseen_rate: number;
    unseen_values: string[];
    status: string;
  }[];
  note: string;
}

export interface SkippedRow {
  row_number: number;
  vehicle_id: string;
  reason: string;
}

export interface FleetAuditResponse {
  summary: {
    total_vehicles: number;
    skipped_rows_count: number;
    missing_consumption_imputed_by_ml: number;
    imputed_engine_size_count: number;
    imputed_cylinders_count: number;
    imputed_kwh_count: number;
    imputed_annual_km_count: number;
    anomalies_flagged: number;
    ood_warnings: number;
    total_annual_co2_tonnes: number;
    total_annual_co2_low_tonnes: number;
    total_annual_co2_high_tonnes: number;
    total_annual_energy_cost_inr: number;
    total_ev_switch_saving_t_yr: number;
    total_ev_switch_saving_inr_yr: number;
    top_5_switch_saving_t_yr: number;
    grid_label: string;
    grid_gco2_per_kwh: number;
    include_wtt: boolean;
    include_td_loss: boolean;
    driving_profile: DrivingProfile;
    prices_inr: Record<string, number>;
  };
  decision_brief: DecisionBrief;
  drift_check: DriftCheckResult;
  skipped_rows: SkippedRow[];
  vehicles: FleetAuditRow[];
}

export interface SliceMetric {
  group: string;
  count: number;
  mae: number;
  rmse: number;
  r2: number;
}

export interface GlobalShapItem {
  feature: string;
  label: string;
  mean_abs_shap_g_per_km: number;
}

export interface ModelInfoResponse {
  model_name: string;
  lightgbm_available: boolean;
  data_source: string;
  data_source_label: string;
  data_hash: string;
  total_rows: number;
  dropped_invalid_rows: number;
  train_rows: number;
  test_rows: number;
  split_strategy: string;
  physics_benchmark: { mae: number; rmse: number; r2: number; n_rows: number };
  best_model_test_metrics: { mae: number; rmse: number; r2: number };
  interval_calibration: {
    target_coverage: number;
    empirical_test_coverage: number;
    avg_interval_width_g_per_km: number;
    cqr_q_hat: number;
  };
  cv_results: {
    name: string;
    cv_mae_mean: number;
    cv_mae_std: number;
    cv_rmse_mean: number;
    cv_rmse_std: number;
    cv_r2_mean: number;
    cv_r2_std: number;
    cv_time_s: number;
  }[];
  global_shap_importance?: GlobalShapItem[];
  slice_metrics_by_fuel: SliceMetric[];
  slice_metrics_by_class?: SliceMetric[];
  efficiency: {
    fit_time_ms: number;
    inference_ms_per_row: number;
    hardware: string;
  };
  sklearn_version: string;
  trained_at_utc: string;
  limitations: string[];
}

export interface HealthResponse {
  status: string;
  brand?: string;
  model_ready: boolean;
  database_ready?: boolean;
  version: string;
  default_grid_preset?: string;
  default_grid_gco2_per_kwh?: number;
}

export interface UserPublic {
  id: number;
  name: string;
  email: string;
  created_at: string;
}

export interface SavedAuditSummary {
  id: number;
  title: string;
  created_at: string;
  driving_profile: string;
  grid_label: string;
  grid_gco2_per_kwh: number;
  include_wtt: boolean;
  include_td_loss: boolean;
  total_vehicles: number;
  total_annual_co2_tonnes: number;
  total_annual_energy_cost_inr: number;
  total_ev_switch_saving_t_yr: number;
  total_ev_switch_saving_inr_yr: number;
}

export interface SavedComparisonSummary {
  id: number;
  title: string;
  created_at: string;
  segment: string;
  annual_km: number;
  driving_profile: string;
  grid_gco2_per_kwh: number;
  include_wtt: boolean;
  include_td_loss: boolean;
  baseline_label: string;
}

export interface TrendPoint {
  id: number;
  title: string;
  created_at: string;
  total_vehicles: number;
  total_annual_co2_tonnes: number;
  total_annual_energy_cost_inr: number;
  total_ev_switch_saving_t_yr: number;
  grid_gco2_per_kwh: number;
}

export function formatFastApiError(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const msgs = detail
      .map((item) => {
        if (typeof item === "string") return item;
        if (item && typeof item === "object") {
          const obj = item as { loc?: unknown[]; msg?: string };
          const field = Array.isArray(obj.loc)
            ? obj.loc.filter((p) => p !== "body").join(".")
            : "";
          const msg = obj.msg ?? "Invalid value";
          return field ? `${field}: ${msg}` : msg;
        }
        return String(item);
      })
      .filter(Boolean);
    if (msgs.length > 0) return msgs.join(" • ");
  }
  if (detail && typeof detail === "object") {
    return JSON.stringify(detail);
  }
  return "Request failed.";
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body && body.detail !== undefined) {
        detail = formatFastApiError(body.detail);
      }
    } catch {
      // ignore json parse failure
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/health`, {
    cache: "no-store",
    credentials: "include",
  });
  return handleResponse(res);
}

export async function fetchModelInfo(): Promise<ModelInfoResponse> {
  const res = await fetch(`${API_BASE}/model-info`, {
    cache: "no-store",
    credentials: "include",
  });
  return handleResponse(res);
}

export async function fetchFactors(): Promise<IndiaFactorsResponse> {
  const res = await fetch(`${API_BASE}/factors`, {
    cache: "no-store",
    credentials: "include",
  });
  return handleResponse(res);
}

export async function fetchCatalog(params?: {
  segment?: string;
  fuel_type?: string;
  q?: string;
}): Promise<CatalogResponse> {
  const qs = new URLSearchParams();
  if (params?.segment && params.segment !== "All") qs.set("segment", params.segment);
  if (params?.fuel_type && params.fuel_type !== "All") qs.set("fuel_type", params.fuel_type);
  if (params?.q && params.q.trim()) qs.set("q", params.q.trim());
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  const res = await fetch(`${API_BASE}/catalog${suffix}`, {
    cache: "no-store",
    credentials: "include",
  });
  return handleResponse(res);
}

export async function postPredict(payload: Record<string, unknown>): Promise<PredictionResponse> {
  const res = await fetch(`${API_BASE}/predict`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export async function postCompare(payload: Record<string, unknown>): Promise<CompareResponse> {
  const res = await fetch(`${API_BASE}/compare`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export interface FleetAuditParams {
  driving_profile: DrivingProfile;
  grid_preset: string;
  custom_grid_gco2_per_kwh?: number | null;
  include_wtt: boolean;
  include_td_loss: boolean;
  electricity_price_inr?: number | null;
}

export async function postAuditSample(params: FleetAuditParams): Promise<FleetAuditResponse> {
  const qs = new URLSearchParams({
    driving_profile: params.driving_profile,
    grid_preset: params.grid_preset,
    include_wtt: String(params.include_wtt),
    include_td_loss: String(params.include_td_loss),
  });
  if (params.custom_grid_gco2_per_kwh != null) {
    qs.set("custom_grid_gco2_per_kwh", String(params.custom_grid_gco2_per_kwh));
  }
  if (params.electricity_price_inr != null) {
    qs.set("electricity_price_inr", String(params.electricity_price_inr));
  }
  const res = await fetch(`${API_BASE}/audit/sample?${qs.toString()}`, {
    method: "POST",
    credentials: "include",
  });
  return handleResponse(res);
}

export async function postAuditCsv(
  file: File,
  params: FleetAuditParams
): Promise<FleetAuditResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("driving_profile", params.driving_profile);
  form.append("grid_preset", params.grid_preset);
  form.append("include_wtt", String(params.include_wtt));
  form.append("include_td_loss", String(params.include_td_loss));
  if (params.custom_grid_gco2_per_kwh != null) {
    form.append("custom_grid_gco2_per_kwh", String(params.custom_grid_gco2_per_kwh));
  }
  if (params.electricity_price_inr != null) {
    form.append("electricity_price_inr", String(params.electricity_price_inr));
  }
  const res = await fetch(`${API_BASE}/audit`, {
    method: "POST",
    credentials: "include",
    body: form,
  });
  return handleResponse(res);
}

// ---------- Auth & Saved Workspace ----------

export async function fetchMe(): Promise<UserPublic> {
  const res = await fetch(`${API_BASE}/auth/me`, {
    cache: "no-store",
    credentials: "include",
  });
  return handleResponse(res);
}

export async function postRegister(payload: {
  name: string;
  email: string;
  password: string;
}): Promise<UserPublic> {
  const res = await fetch(`${API_BASE}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export async function postLogin(payload: {
  email: string;
  password: string;
}): Promise<UserPublic> {
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export async function postLogout(): Promise<void> {
  await fetch(`${API_BASE}/auth/logout`, {
    method: "POST",
    credentials: "include",
  });
}

export async function saveFleetAudit(
  title: string,
  audit_result: FleetAuditResponse
): Promise<{ id: number; title: string; created_at: string }> {
  const res = await fetch(`${API_BASE}/saved/audits`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ title, audit_result }),
  });
  return handleResponse(res);
}

export async function fetchSavedAudits(): Promise<{ items: SavedAuditSummary[] }> {
  const res = await fetch(`${API_BASE}/saved/audits`, {
    cache: "no-store",
    credentials: "include",
  });
  return handleResponse(res);
}

export async function deleteSavedAudit(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/saved/audits/${id}`, {
    method: "DELETE",
    credentials: "include",
  });
  await handleResponse(res);
}

export async function saveComparisonRecord(
  title: string,
  request_params: Record<string, unknown>,
  comparison_result: CompareResponse
): Promise<{ id: number; title: string; created_at: string }> {
  const res = await fetch(`${API_BASE}/saved/comparisons`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ title, request_params, comparison_result }),
  });
  return handleResponse(res);
}

export async function fetchSavedComparisons(): Promise<{ items: SavedComparisonSummary[] }> {
  const res = await fetch(`${API_BASE}/saved/comparisons`, {
    cache: "no-store",
    credentials: "include",
  });
  return handleResponse(res);
}

export async function deleteSavedComparison(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/saved/comparisons/${id}`, {
    method: "DELETE",
    credentials: "include",
  });
  await handleResponse(res);
}

export async function fetchAuditTrends(): Promise<{ items: TrendPoint[] }> {
  const res = await fetch(`${API_BASE}/saved/trends`, {
    cache: "no-store",
    credentials: "include",
  });
  return handleResponse(res);
}

export async function downloadAuthenticatedPdf(url: string, filename: string): Promise<void> {
  const res = await fetch(url, { credentials: "include", cache: "no-store" });
  if (!res.ok) {
    throw new Error(`PDF download failed (${res.status}).`);
  }
  const blob = await res.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objUrl);
}

// ---------- Helpers ----------

export function formatINR(value: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(value);
}

export const MODE_LABELS: Record<string, string> = {
  physics: "Exact Stoichiometry",
  ml_spec: "Spec-Only ML",
  ev_grid: "EV Grid Math",
  factor_lookup: "2015 Ref Factor",
};

export const FUEL_COLORS: Record<string, string> = {
  Petrol: "#dc2626",
  "Premium Petrol": "#991b1b",
  "Petrol (E20)": "#ea580c",
  Diesel: "#b45309",
  CNG: "#0284c7",
  Hybrid: "#0f766e",
  E85: "#7c3aed",
  Electric: "#059669",
};

export const FALLBACK_GRID_PRESETS: { key: string; label: string; value: number }[] = [
  { key: "india_national_fy25_26", label: "CEA FY25–26 (675 g/kWh)", value: 675 },
  { key: "india_national_fy24_25", label: "CEA FY24–25 (710 g/kWh)", value: 710 },
  { key: "india_national_fy23_24", label: "CEA FY23–24 (727 g/kWh)", value: 727 },
  { key: "solar_assisted_home", label: "Solar-Assisted Home (220 g/kWh)", value: 220 },
  { key: "green_tariff_renewable", label: "Renewable Tariff (45 g/kWh)", value: 45 },
];

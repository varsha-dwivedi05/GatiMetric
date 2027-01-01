# GatiMetric — System Architecture & Technical Workflow

This document holds the **behind-the-scenes engineering, ML pipeline, data lineage, and security design** so the product UI can stay clean and jargon-free for everyday buyers and fleet operators.

---

## 1. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend (Next.js 14 App Router + TypeScript)"]
        UI_HOME["/ — Overview & Interactive Preview"]
        UI_EST["/estimate — Single Vehicle Estimator"]
        UI_CMP["/compare — Buyer Advisor & Break-Even"]
        UI_FLT["/fleet — Fleet CSV Auditor & PDF Export"]
        UI_HIS["/history — Optional Signed-In Workspace"]
        UI_MC["/model-card — Live Metrics & Benchmarks"]
        PROXY["/api/[...path]/route.ts\n(Runtime Node Proxy)"]
    end

    subgraph Backend["Backend API (FastAPI + Pydantic)"]
        API["api/main.py\n(REST, CORS, Origin CSRF, Latency Header)"]
        AUTH["auth.py\n(bcrypt + Signed JWT HttpOnly Cookie)"]
        DB["db.py\n(SQLAlchemy — SQLite local / Postgres prod)"]
        PDF["reports.py\n(Vector PDF via ReportLab)"]
    end

    subgraph Core["Estimation & Decision Engine (src/carbon_predictor)"]
        ROUTER["predict.py\n(CarbonEstimator Router)"]
        PHY["physics.py\n(Stoichiometry + Anomaly Check + CEA Grid)"]
        ML["train.py / features.py\n(GroupKFold CV + CQR ~90% Intervals)"]
        SHAP["explain.py\n(Cached TreeExplainer + Grouped OHE)"]
        DRIFT["drift.py\n(SciPy KS-test / PSI Domain Check)"]
        ADV["advisor.py\n(Catalog, Break-Even, Fleet Ranker, Briefs)"]
    end

    subgraph Data["Data & Factor Layer"]
        NRCAN["NRCan 2015–2024 CSV\n(10,060 real 4W records — proxy)"]
        CAT["india_reference_vehicles.csv\n(Curated Indian mileage presets)"]
        FACTORS["config/india_factors.yaml\n(CEA FY25–26, IPCC, India GHG Program)"]
    end

    Client --> PROXY --> API
    API --> AUTH --> DB
    API --> PDF
    API --> ROUTER
    API --> ADV
    ADV --> DRIFT
    ADV --> ROUTER
    ROUTER --> PHY
    ROUTER --> ML
    ML --> SHAP
    NRCAN --> ML
    CAT --> ADV
    FACTORS --> PHY
    FACTORS --> ADV
```

---

## 2. Four-Mode Estimation Routing (Why Not Just ML?)

Every prediction request is routed through the simplest, most defensible method:

1. **Direct Fuel Math (`physics`):** When fuel consumption (`L/100km` or `kg/100km`) is known on ICE/CNG/Hybrid vehicles, exact stoichiometry applies:
   - Petrol: `2.31 kg CO₂/L` (`23.1 × L/100km` g/km)
   - Diesel: `2.68 kg CO₂/L`
   - CNG: `2.69 kg CO₂/kg`
   - Petrol (E20): `1.85 kg CO₂/L` net fossil basis *(excludes 20% biogenic ethanol; ~3–6% energy penalty caveat disclosed)*
   - Flags `anomaly_flag = True` when a reported CO₂ value deviates `>12%` from stoichiometry.
2. **Spec-Only ML (`ml_spec`):** Invoked **only** when fuel consumption is missing on a 4W ICE/CNG/Hybrid vehicle.
   - Preprocessing (`ColumnTransformer` cloned inside every CV fold — zero leakage): `SimpleImputer` + `StandardScaler` + `OneHotEncoder(handle_unknown="ignore")`.
   - Split strategy: `GroupShuffleSplit` + 5-fold `GroupKFold` grouped by `Make + Model` so vehicle trims cannot leak across train/test.
   - Uncertainty: **Split-Conformalized Quantile Regression (CQR)** producing calibrated ~90% prediction intervals (`q_low`, `q_high`, `q_hat`).
   - E20 handling: Scales Petrol baseline prediction (`1.85 / 2.31`) instead of treating E20 as an unseen OHE category, preventing fuel-volume/cost inversion.
   - Explainability: Cached `shap.TreeExplainer` (supports both `.feature_importances_` and sklearn `HistGradientBoostingRegressor._predictors`) with OHE columns summed into parent features so inactive fuels never appear as misleading drivers.
3. **EV Grid Math (`ev_grid`):** Zero tailpipe CO₂; operating CO₂ uses `kWh/100km × grid_gco2_per_kwh × (1 + charging_loss)`, with optional `AT&C / T&D loss (~15%)` toggle when comparing WTW.
4. **Non-4W Reference Lookup (`factor_lookup`):** Two-wheelers, three-wheelers, and LCVs (`<3.5T`) bypass the 4W ML model completely and use **India GHG Program (2015)** reference factors (or user-provided `kWh/100km` for e-2W/e-3W/e-LCV).

---

## 3. Addressing the Canada (NRCan) vs. India Data Gap

- **Problem:** India currently lacks a freely downloadable, clean 10,000+ row car-by-car CO₂ CSV.
- **How GatiMetric handles it honestly:**
  1. **Direct mileage bypasses Canada entirely:** Any user picking a curated Indian model from `india_reference_vehicles.csv` or typing their own `km/L` gets direct India-valid stoichiometry.
  2. **Non-4W & EVs bypass Canada entirely:** 2W/3W/LCV use India GHG Program factors; EVs use **CEA v22.0 FY 2025–26 (`675 gCO₂/kWh`)**.
  3. **Fallback range & OOD disclosure:** When 4W mileage is missing, the NRCan `2015–2024` model returns a **~90% CQR interval** plus numeric + categorical out-of-distribution warnings (e.g., flagging `CNG` and `Hybrid` when absent as separate NRCan fuel codes).
  4. **Easy swap path:** Replacing `load_nrcan_dataset()` in `backend/src/carbon_predictor/data.py` with licensed Indian ARAI/OBD logs retrains the entire stack with zero API or UI changes.

---

## 4. Verified Model Benchmark (NRCan 2015–2024, 10,060 Rows)

- **Physics baseline** *(consumption known, `n=2,028`)*: `MAE 3.41` · `RMSE 4.05` · `R² 0.9950`
- **Winning spec-only ML:** `HistGradientBoosting`
  - 5-fold GroupKFold CV: `RMSE 20.47 ± 0.69` · `R² 0.8874`
  - Untouched test (`n=2,028`): `MAE 16.67` · `RMSE 24.16` · `R² 0.8207`
  - CQR 90% interval empirical test coverage: **`90.4%`** (avg width `69.5 g/km`)
- **Runner-ups (CV RMSE):** `LightGBM 20.54`, `RandomForest 21.07`, `Ridge 25.73`, `LinearRegression 25.75`, `DummyBaseline 61.47`.
- **Domain drift check:** `backend/src/carbon_predictor/drift.py` runs SciPy KS-tests / PSI and unseen-category rates comparing uploaded 4W ICE fleets against the training distribution.

---

## 5. Auth, Persistence, Reports & Security

- **Guest-first access:** Core estimation, buyer comparison, and fleet auditing work without login.
- **Optional Workspace Accounts:** `bcrypt` password hashing + signed JWT stored in `HttpOnly; SameSite=Lax` cookie (`COOKIE_SECURE=true` behind HTTPS) + Origin check on cookie-authenticated mutations.
- **Database:** SQLAlchemy (`DATABASE_URL` env var). Uses SQLite locally (`backend/artifacts/gatimetric.db`) and swaps cleanly to PostgreSQL in production.
- **Cross-user isolation:** All `/saved/*` queries scope strictly by `user_id`, returning `404` on foreign IDs to avoid enumeration.
- **PDF Reports:** Pure-Python vector PDF generation via `reportlab` (no GTK/WeasyPrint DLL dependencies).
- **Runtime API Proxy:** `frontend/src/app/api/[...path]/route.ts` reads `BACKEND_INTERNAL_URL` at runtime and forwards `Set-Cookie` headers properly under Next.js `output: "standalone"`.

---

## 6. Cloud Production & Scaling Roadmap

| Stage | Target | Architecture |
|---|---|---|
| **Stage 1 (Current)** | Single deployment / portfolio / pilot SMBs | Vercel (Next.js) + Render/Railway (FastAPI + Docker) + managed PostgreSQL |
| **Stage 2 (Pilot Growth)** | 10–100 fleets, 50k–500k vehicles | Alembic migrations, Redis/Celery async CSV workers, MLflow registry, scheduled retraining |
| **Stage 3 (India Scale)** | Lenders, marketplaces, enterprise fleets | Licensed Indian ARAI / VAHAN / OBD telematics calibration, ONNX Runtime serving, K8s autoscaling |

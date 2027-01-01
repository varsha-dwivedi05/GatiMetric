# GatiMetric — India Vehicle Carbon Intelligence Platform

**GatiMetric** is a full-stack India-focused vehicle carbon intelligence and fleet ESG platform built with a leakage-free `scikit-learn` / `LightGBM` pipeline, **Conformalized Quantile Regression (CQR)** uncertainty bands, cached grouped **SHAP** explainability, **scipy** KS/PSI drift diagnostics, **FastAPI** + SQLite persistence, pure-Python vector PDF reporting (`matplotlib PdfPages`), and a **Next.js 14 (App Router + TypeScript + Tailwind + Recharts)** frontend.

---

## Core Design Principles

1. **Right Method for Every Vehicle:**
   - **Consumption known → Exact Stoichiometry** (`2.31 kg/L` Petrol, `2.68 kg/L` Diesel, `2.69 kg/kg` CNG, `1.85 kg/L` net fossil E20 with IPCC biogenic-exclusion disclosure), plus >12% anomaly detection.
   - **4W ICE/CNG/Hybrid missing consumption → Spec-Only ML** (5-fold `GroupKFold`-validated `LightGBM` pipeline with calibrated ~90% CQR intervals, categorical + numeric OOD checks, and grouped local SHAP drivers).
   - **Electric Vehicles → CEA v22.0 Grid Math** (`675 gCO₂/kWh` FY 2025–26 national weighted average; OM `963`, BM `446`, CM `705`), 10% charging loss, optional AT&C / T&D loss toggle (`~15%`), and explicit coal-mining WTT asymmetry disclosure.
   - **2W / 3W / LCV (<3.5T) → India GHG Program (2015) Factor Lookup** (explicitly kept outside the 4W ML domain; editable electric efficiency for e-2W/e-3W/e-LCV).
2. **Guest-First, Optional Auth Workspace:** Core estimating, comparing, CSV auditing, and CSV export remain 100% open without login. Optional sign-in (SQLite + `scrypt` password hashing + HS256 JWT in `HttpOnly; SameSite=Lax` cookie with Origin CSRF check) unlocks saved fleet audits, saved comparisons, trend history charts, and downloadable vector PDF ESG reports.
3. **Runtime Same-Origin Proxy:** Client API calls route through `frontend/src/app/api/[...path]/route.ts` at runtime rather than build-time static `rewrites()`, working cleanly under `output: "standalone"` Docker deployments.

---

## Architecture

```text
Carbon-Emission-Predictor-/
├── backend/
│   ├── api/main.py            # FastAPI v2 (/health, /factors, /catalog, /model-info, /model-plots, /predict, /compare, /audit, /auth/*, /saved/*)
│   ├── config/
│   │   └── india_factors.yaml # CEA v22.0 FY 2025–26 grid, IPCC fuel, E20 biogenic notes & 2015 non-4W factors
│   ├── data/
│   │   ├── raw/               # Optional Kaggle NRCan CSV location (gitignored)
│   │   └── sample/            # 33 curated India reference profiles + 20-vehicle dirty demo fleet CSV
│   ├── src/carbon_predictor/
│   │   ├── advisor.py         # Catalog search, buyer break-even, Decision Brief & robust fleet CSV auditor
│   │   ├── auth.py            # stdlib scrypt hashing, HS256 JWT cookies, Bearer & Origin check
│   │   ├── config.py          # Paths, DATABASE_URL & cached YAML loader
│   │   ├── data.py            # NRCan adapter + physics-consistent synthetic fallback
│   │   ├── db.py              # Parameterized SQLite persistence (users, audits, comparisons, trends)
│   │   ├── drift.py           # scipy two-sample KS-test, PSI & unseen-category domain check
│   │   ├── evaluate.py        # Diagnostic PNG plot generation
│   │   ├── explain.py         # Cached TreeExplainer + grouped local/global SHAP
│   │   ├── features.py        # Leakage-free ColumnTransformer
│   │   ├── physics.py         # Stoichiometry, fuel/class aliases, T&D loss & anomaly checks
│   │   ├── predict.py         # Unified 4-mode router (physics / ml_spec / ev_grid / factor_lookup)
│   │   ├── reports.py         # Multi-page vector PDF generator (matplotlib PdfPages)
│   │   ├── schemas.py         # Pydantic v2 input/output contracts
│   │   └── train.py           # 5-fold GroupKFold CV, CQR calibration, global SHAP & drift reference
│   ├── tests/                 # 29 pytest unit, physics, E20, OOD, 2W/3W/LCV, drift, auth & PDF tests
│   └── artifacts/             # Generated metadata, plots, drift reference & gitignored binaries/DB
├── frontend/                  # Next.js 14 App Router + TypeScript + Tailwind + Recharts
│   ├── public/                # Geometric SVG logo mark & favicon
│   └── src/app/
│       ├── api/[...path]/     # Runtime backend proxy handler
│       ├── page.tsx           # /            Dark botanical-slate interactive hero + persona entry points
│       ├── estimate/page.tsx  # /estimate    Catalog quick-fill, 4-mode estimator, dynamic gauge & SHAP
│       ├── compare/page.tsx   # /compare     Auto-updating Buyer Advisor + Decision Brief + curves
│       ├── fleet/page.tsx     # /fleet       CSV template/upload, drift check, Decision Brief & PDF/CSV export
│       ├── history/page.tsx   # /history     Optional signed-in workspace & emissions trend chart
│       └── model-card/page.tsx# /model-card  CV leaderboard, global SHAP, class/fuel slices & live PNG plots
├── docker-compose.yml
└── README.md
```

---

## Verified Benchmark Results

> **Dataset Source:** Trained on the official **Government of Canada / NRCan `2015–2024` Fuel Consumption Ratings CSV** (`10,060` real vehicle records, hash `adb157dccde5d954`, stored locally at `backend/data/raw/co2_emissions_canada.csv` — gitignored so anyone can download/drop in fresh NRCan or Kaggle CSVs). If missing, training automatically falls back to the physics-consistent synthetic generator.

| Task / Model | Validation Strategy | MAE (g/km) | RMSE (g/km) | R² |
|---|---|---:|---:|---:|
| **Physics Stoichiometry** *(consumption known)* | Held-out test (`n=2,028`) | **3.41** | **4.05** | **0.9950** |
| **HistGradientBoosting** *(spec-only, winner)* | 5-fold GroupKFold CV | 14.99 ± 0.49 | **20.47 ± 0.69** | 0.8874 |
| **HistGradientBoosting** *(spec-only, winner)* | Untouched test (`n=2,028`) | **16.67** | **24.16** | **0.8207** |
| **90% CQR Interval Coverage** | Untouched test (`n=2,028`) | — | Avg width `69.5 g/km` | **90.4%** coverage |

*(LightGBM `CV RMSE 20.54`, RandomForest `21.07`, Ridge `25.73`, LinearRegression `25.75`, DummyBaseline `61.47`. Live leaderboard, per-fuel/class slices, global SHAP importance, and diagnostic plots are rendered directly at `/model-card`.)*

---

## Cited India Factors & Editable Assumptions (`backend/config/india_factors.yaml`)

- **Electricity Grid Intensity:** Central Electricity Authority (CEA) CO₂ Baseline Database **v22.0 FY 2025–26** weighted average **`675 gCO₂/kWh`** (OM `963`, BM `446`, CM `705`), keeping FY 2024–25 (`710`) and FY 2023–24 (`727`), plus illustrative Solar-Assisted (`220`) and Renewable Tariff (`45`) presets and custom slider. India operates one unified national synchronous grid — no invented state-wise factors are used.
- **Tailpipe Fuel Factors:** IPCC 2006 / India GHG Program — Petrol `2.31 kg/L`, Diesel `2.68 kg/L`, CNG `2.69 kg/kg`, Petrol (E20) `1.85 kg/L` net fossil basis *(gross ~2.18–2.22 kg/L; ~3–6% energy-penalty caveat disclosed)*.
- **2W / 3W / LCV Reference Factors:** India GHG Program (2015) — 2W ICE `29.0–54.2 g/km`, 3W CNG `107.7` / Petrol `113.5` / Diesel `132.2 g/km`, LDV/LCV `<3.5T` `307.0 g/km`; e-2W/e-3W/e-LCV via editable `kWh/100km`.
- **Editable Assumptions:** Real-world traffic uplift (`1.05` highway / `1.18` mixed / `1.32` city), retail ₹ fuel & electricity prices, EV charging loss (`10%`), optional AT&C / T&D loss (`~15%`), and battery pack manufacturing debt (`75 kg CO₂e/kWh`).
- **Reference Catalog:** `57` curated Indian vehicle reference profiles (`backend/data/sample/india_reference_vehicles.csv` — editable) spanning Hatchbacks, Sedans, SUVs, MPVs, 2-Wheelers, 3-Wheelers, and LCVs so users rarely rely on the 4W fallback model.

---

*(Full system diagram, four-mode routing logic, security design, and Canada-vs-India data notes live in [ARCHITECTURE.md](ARCHITECTURE.md).)*

## Quickstart (Local)

### 1. Backend (Python 3.12)
```powershell
python -m venv .venv
.venv\Scripts\pip install -r backend\requirements-dev.txt
cd backend
$env:PYTHONPATH = "src;."
..\.venv\Scripts\python -m carbon_predictor.train
..\.venv\Scripts\python -m carbon_predictor.evaluate
..\.venv\Scripts\uvicorn api.main:app --reload --port 8000
```

### 2. Frontend (Next.js)
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`.

### 3. Tests & Linting
```powershell
cd backend
..\.venv\Scripts\ruff check src api tests
$env:PYTHONPATH = "src;."
..\.venv\Scripts\pytest -v

cd ..\frontend
npx --no-install tsc --noEmit
npx --no-install next lint
npm run build
```

---

## Known Limitations & Roadmap

- **Current Scope:** 4W spec-only ML is trained on NRCan `2015–2024` (North American test cycles, not Indian ARAI directly); non-4W classes rely on 2015 India GHG Program reference factors; CEA busbar factors exclude upstream coal-mining/rail WTT emissions; PDF exports are decision-support reports (not statutory BRSR / ISO 14064 assurance certificates).
- **Production Upgrades:** PostgreSQL via SQLAlchemy + Alembic migrations, async CSV worker queue, MLflow registry, and verified real-world Indian drive-cycle datasets when legally licensed and available.

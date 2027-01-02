<p align="center">
  <img src="assets/gatimetric-banner.svg" alt="GatiMetric — Vehicle Carbon Intelligence for India" width="100%" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/FastAPI-Backend-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Next.js_14-Frontend-0f172a?style=for-the-badge&logo=nextdotjs&logoColor=white" alt="Next.js 14" />
  <img src="https://img.shields.io/badge/scikit--learn_%7C_LightGBM-ML-0f766e?style=for-the-badge" alt="ML Stack" />
  <img src="https://img.shields.io/badge/Tests-36%20Passing-16a34a?style=for-the-badge" alt="36 Passing Tests" />
</p>

<p align="center">
  <b>Compare Petrol, CNG, Hybrid & EV emissions and yearly ₹ costs honestly — built for Indian buyers and small fleets.</b>
</p>

<p align="center">
  <a href="https://gati-metric.vercel.app"><b>Live App</b></a> ·
  <a href="https://gatimetric-api.onrender.com/docs">API Docs</a> ·
  <a href="#features">Features</a> ·
  <a href="#benchmarks--visuals">Benchmarks</a> ·
  <a href="#data-sources">Data Sources</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="ARCHITECTURE.md">Architecture</a>
</p>

---

## Why GatiMetric?

Most "carbon predictor" tools ask for fuel mileage and throw it into an ML model — even though burning 1 liter of petrol always emits ~`2.31 kg CO₂`. Worse, they call EVs **"0 g/km"**, ignoring India's electricity grid.

**GatiMetric fixes all three:**
- Uses **exact fuel math** whenever mileage is known (and flags suspicious fleet logs).
- Uses **calibrated ML with a ~90% range** only when mileage is missing on a car.
- Counts **real power-grid emissions** for EVs using India's official **CEA FY 2025–26 factor (`675 gCO₂/kWh`)** — with an interactive slider for solar and green power.

---

## Features

<table>
  <tr>
    <td width="33%" align="center" valign="top">
      <img src="frontend/public/images/buyer-advisor.jpg" alt="Buyer Advisor" width="100%" /><br /><br />
      <b>Car Buyer Advisor</b><br />
      <sub>Compare Petrol, E20, Diesel, CNG, Hybrid & EV side by side with ₹ fuel costs, battery payback & break-even charts.</sub>
    </td>
    <td width="33%" align="center" valign="top">
      <img src="frontend/public/images/fleet-audit.jpg" alt="Fleet CSV Auditor" width="100%" /><br /><br />
      <b>Fleet CSV Auditor</b><br />
      <sub>Upload messy spreadsheets (blank mileage OK), spot bad entries, rank the top vehicles to replace first & export a PDF report.</sub>
    </td>
    <td width="33%" align="center" valign="top">
      <img src="frontend/public/images/grid-flow.jpg" alt="Grid-Aware EV Math" width="100%" /><br /><br />
      <b>Honest EV & 2W/3W Math</b><br />
      <sub>Adjustable grid intensity, optional grid-loss toggle, 57 Indian vehicle presets & guest-first optional workspace.</sub>
    </td>
  </tr>
</table>

| Capability | What It Gives You |
|---|---|
| **Single Vehicle Estimator** | Instant gCO₂/km, yearly ₹ bill, 90% uncertainty band & top feature drivers |
| **Buyer Break-Even Advisor** | Auto-updating sliders, 8-year CO₂ & TCO curves, plain-English decision summary |
| **Fleet / ESG CSV Auditor** | Handles messy rows without crashing, flags anomalies, checks domain drift & exports PDF/CSV |
| **Optional Workspace** | Guest mode works immediately; sign in (`scrypt` + JWT cookie) to save audits & track trends |
| **Live Model Card** | Accuracy scores, slice errors, global SHAP drivers & known limitations inside the app |

---

## Benchmarks & Visuals

Evaluated on **`10,060` real vehicle records** (`NRCan 2015–2024`, grouped by `Make + Model` so trims never leak across train/test):

| Mode / Model | Validation | MAE (g/km) | RMSE (g/km) | R² |
|---|---|---:|---:|---:|
| **Direct Fuel Math** *(mileage known)* | Test (`n=2,028`) | **3.41** | **4.05** | **0.9950** |
| **HistGradientBoosting** *(winner, no mileage)* | 5-fold GroupKFold CV | 14.99 ± 0.49 | **20.47 ± 0.69** | 0.8874 |
| **HistGradientBoosting** *(untouched test)* | Test (`n=2,028`) | **16.67** | **24.16** | **0.8207** |
| **90% Prediction Interval (CQR)** | Test (`n=2,028`) | — | Width `69.5 g/km` | **90.4%** hit rate *(group-level max: `94.0%`, width `87.7`)* |

<sub>Other CV RMSE scores: LightGBM `20.54` · RandomForest `21.07` · Ridge `25.73` · LinearRegression `25.75` · DummyBaseline `61.47`.</sub>

<p align="center">
  <img src="backend/artifacts/plots/model_comparison_cv.png" width="32%" alt="CV Model Comparison" />
  <img src="backend/artifacts/plots/pred_vs_actual.png" width="32%" alt="Predicted vs Actual" />
  <img src="backend/artifacts/plots/residuals_by_fuel.png" width="32%" alt="Residuals by Fuel Type" />
</p>

---

## Key Engineering Decisions

| Decision | Why It Matters |
|---|---|
| **Physics + ML Routing** | Invokes ML *only* when fuel mileage is missing (`R² 0.995` via stoichiometry vs. `0.821` spec-only ML). |
| **GroupKFold by Make + Model** | Prevents trims of the same vehicle from leaking across train and test splits. |
| **Conformal Intervals (CQR)** | Reports calibrated ~90% ranges (`90.4%` test hit rate) instead of false-precision point guesses. |
| **Cached & Grouped SHAP** | Reuses `TreeExplainer` once at startup and groups one-hot columns so inactive fuels never appear. |

---

## Data Sources

| Layer | Source | Role |
|---|---|---|
| **India Power Grid** | CEA CO₂ Baseline Database **v22.0 (FY 2025–26)** | `675 gCO₂/kWh` default (+ FY24–25 `710`, FY23–24 `727`, solar & renewable presets) |
| **Fuels & Non-4W Vehicles** | IPCC 2006 & India GHG Program | Petrol, Diesel, CNG, E20 net-fossil & 2W/3W/LCV reference factors |
| **Indian Vehicle Presets** | Curated segment catalog (`57` profiles) | Editable Hatchbacks, Sedans, SUVs, MPVs, 2W, 3W & LCVs |
| **4W Missing-Mileage ML** | NRCan `2015–2024` (`10,060` rows) | Cross-market proxy **only** when mileage is blank *(raw CSV gitignored)* |

---

## Quick Start

### Backend (FastAPI + Python 3.12)
```powershell
python -m venv .venv
.venv\Scripts\pip install -r backend\requirements-dev.txt
cd backend
$env:PYTHONPATH = "src;."
..\.venv\Scripts\python -m carbon_predictor.train
..\.venv\Scripts\python -m carbon_predictor.evaluate
..\.venv\Scripts\uvicorn api.main:app --reload --port 8000
```

### Frontend (Next.js 14)
```powershell
cd frontend
npm install
npm run dev
```

Open **`http://localhost:3000`** · API Swagger at **`http://127.0.0.1:8000/docs`** · Or run both with **`docker compose up --build`**.

### Verify
```powershell
cd backend
..\.venv\Scripts\ruff check src api tests
$env:PYTHONPATH = "src;."
..\.venv\Scripts\pytest -v
```

---

## Limitations & Next Steps

- **4W proxy scope:** Spec-only ML uses NRCan `2015–2024` (North American test cycles) solely when mileage is blank; non-4W classes use 2015 India GHG Program factors. Per-fuel reliability and coverage vary (e.g. `Diesel n=49, R²=0.51, cov=93.9%`; `Petrol n=1,016, R²=0.87, cov=91.3%`; `Premium Petrol n=893, R²=0.76, cov=88.7%`) and are flagged live in `/predict` and `/model-card`. All CQR coverage numbers reflect NRCan test splits only — **not** guaranteed 90% Indian-market coverage.
- **Grid boundary:** CEA busbar factors (`675 gCO₂/kWh`) exclude upstream coal mining/rail WTT (disclosed in the app with an optional ~15% grid-loss toggle).
- **License & safety:** Released under the [MIT License](LICENSE). Includes a production startup guard (`REQUIRE_REAL_DATA=true` / `APP_ENV=production`) refusing unintended synthetic artifacts, plus per-IP sliding-window rate limiting on public endpoints.
- **Directional sanity check:** `backend/scripts/indian_sanity_check.py` quantifies cross-market domain shift across `28` curated Indian 4W specs (diagnostic only — not formal ARAI validation): NRCan **over-predicts by `+37.4 g/km` mean bias** (`Petrol +26.9`, `Diesel +28.4`, `CNG +63.9`, `Hybrid +63.5`; `35.7%` band hit rate), confirming why direct Indian mileage input and OOD warnings matter.

For the system diagram, routing math, failure-mode handling, and security design, see **[ARCHITECTURE.md](ARCHITECTURE.md)**.

<sub>**Tech Stack:** Python · FastAPI · scikit-learn · LightGBM · SHAP · SciPy · SQLAlchemy · ReportLab · Next.js 14 · TypeScript · Tailwind CSS · Recharts · Docker · GitHub Actions</sub>

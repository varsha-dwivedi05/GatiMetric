"""
generate_data.py
-----------------
Generates a synthetic but realistic vehicle CO2 emissions dataset.

NOTE: For your actual project/portfolio, it's strongly recommended to swap
this out for a real dataset such as the "CO2 Emissions Canada" dataset on
Kaggle (search: CO2 Emissions Canada Kaggle). Just place that CSV in this
folder as `co2_emissions.csv` with matching column names, or adjust
`load_data()` in `train.py` accordingly.

This script exists so you can run the full pipeline right now, end-to-end,
without needing to download anything first.
"""

import numpy as np
import pandas as pd

np.random.seed(42)

N = 2000
fuel_types = ["Petrol", "Diesel", "CNG", "Electric"]
fuel_probs = [0.5, 0.3, 0.15, 0.05]

fuel_type = np.random.choice(fuel_types, size=N, p=fuel_probs)
engine_size = np.round(np.random.normal(2.2, 0.8, N).clip(0.8, 6.5), 1)
cylinders = np.clip((engine_size * 2 + np.random.normal(0, 0.7, N)).round(), 2, 12).astype(int)
fuel_consumption = np.round(
    5 + engine_size * 2.3 + np.random.normal(0, 1.2, N), 1
).clip(3, 25)

# Base CO2 emissions formula (roughly realistic g/km), influenced by
# engine size, fuel consumption, and fuel type
fuel_type_effect = pd.Series(fuel_type).map(
    {"Petrol": 1.0, "Diesel": 0.92, "CNG": 0.75, "Electric": 0.05}
).values

co2_emissions = (
    fuel_consumption * 23 * fuel_type_effect
    + engine_size * 8
    + np.random.normal(0, 8, N)
).clip(0, None).round(1)

# Inject some outliers on purpose, so the cleaning step has real work to do
outlier_idx = np.random.choice(N, size=20, replace=False)
co2_emissions[outlier_idx] *= np.random.uniform(2, 3, size=20)

# Inject a few missing values
df = pd.DataFrame({
    "fuel_type": fuel_type,
    "engine_size": engine_size,
    "cylinders": cylinders,
    "fuel_consumption": fuel_consumption,
    "co2_emissions": co2_emissions,
})

missing_idx = np.random.choice(N, size=15, replace=False)
df.loc[missing_idx, "fuel_consumption"] = np.nan

df.to_csv("co2_emissions.csv", index=False)
print(f"Generated co2_emissions.csv with {len(df)} rows")
print(df.head())

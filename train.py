"""
train.py
--------
End-to-end regression pipeline for predicting vehicle CO2 emissions.

Pipeline stages:
1. Load data
2. Clean data (missing values, outlier removal via IQR)
3. Check & handle multicollinearity (VIF)
4. Feature engineering (encode categoricals, scale numerics)
5. Train multiple regression models
6. Compare models on test set
7. Save the best model + preprocessing objects for the Streamlit app
"""

import numpy as np
import pandas as pd
import joblib
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from statsmodels.stats.outliers_influence import variance_inflation_factor

RANDOM_STATE = 42


def load_data(path="co2_emissions.csv"):
    df = pd.read_csv(path)
    return df


def clean_data(df):
    """Handle missing values and remove outliers using the IQR method."""
    df = df.copy()

    # Fill missing numeric values with median (robust to outliers)
    for col in ["fuel_consumption", "engine_size", "cylinders"]:
        if df[col].isna().sum() > 0:
            df[col] = df[col].fillna(df[col].median())

    # Remove outliers in the target using IQR
    q1, q3 = df["co2_emissions"].quantile([0.25, 0.75])
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    before = len(df)
    df = df[(df["co2_emissions"] >= lower) & (df["co2_emissions"] <= upper)]
    print(f"Outlier removal: dropped {before - len(df)} rows "
          f"({before} -> {len(df)})")

    return df.reset_index(drop=True)


def check_multicollinearity(df, numeric_cols):
    """Print VIF scores for numeric features. VIF > 5-10 signals
    problematic multicollinearity."""
    X = df[numeric_cols].copy()
    X = (X - X.mean()) / X.std()  # standardize before computing VIF
    vif_data = pd.DataFrame()
    vif_data["feature"] = numeric_cols
    vif_data["VIF"] = [
        variance_inflation_factor(X.values, i) for i in range(X.shape[1])
    ]
    print("\nVariance Inflation Factors:")
    print(vif_data.to_string(index=False))
    return vif_data


def build_preprocessor(numeric_features, categorical_features):
    return ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), numeric_features),
            ("cat", OneHotEncoder(handle_unknown="ignore"), categorical_features),
        ]
    )


def evaluate(name, model, X_test, y_test):
    preds = model.predict(X_test)
    mae = mean_absolute_error(y_test, preds)
    rmse = np.sqrt(mean_squared_error(y_test, preds))
    r2 = r2_score(y_test, preds)
    print(f"{name:20s}  MAE: {mae:7.3f}   RMSE: {rmse:7.3f}   R2: {r2:.4f}")
    return {"name": name, "mae": mae, "rmse": rmse, "r2": r2, "model": model}


def main():
    print("=" * 60)
    print("STEP 1: Load data")
    print("=" * 60)
    df = load_data()
    print(df.info())

    print("\n" + "=" * 60)
    print("STEP 2: Clean data")
    print("=" * 60)
    df = clean_data(df)

    numeric_features = ["engine_size", "cylinders", "fuel_consumption"]
    categorical_features = ["fuel_type"]

    print("\n" + "=" * 60)
    print("STEP 3: Check multicollinearity")
    print("=" * 60)
    check_multicollinearity(df, numeric_features)
    # Note: if any feature shows VIF > 10, consider dropping or combining it.
    # Here cylinders and engine_size are correlated by construction; in a
    # real dataset you'd decide whether to drop one based on this output.

    print("\n" + "=" * 60)
    print("STEP 4: Train/test split + preprocessing")
    print("=" * 60)
    X = df[numeric_features + categorical_features]
    y = df["co2_emissions"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_STATE
    )
    print(f"Train size: {len(X_train)}  Test size: {len(X_test)}")

    preprocessor = build_preprocessor(numeric_features, categorical_features)

    print("\n" + "=" * 60)
    print("STEP 5: Train & compare models")
    print("=" * 60)
    candidates = {
        "LinearRegression": LinearRegression(),
        "Ridge": Ridge(alpha=1.0),
        "RandomForest": RandomForestRegressor(n_estimators=200, random_state=RANDOM_STATE),
        "GradientBoosting": GradientBoostingRegressor(random_state=RANDOM_STATE),
    }

    results = []
    fitted_pipelines = {}
    for name, model in candidates.items():
        pipe = Pipeline(steps=[("preprocess", preprocessor), ("model", model)])
        pipe.fit(X_train, y_train)
        fitted_pipelines[name] = pipe
        results.append(evaluate(name, pipe, X_test, y_test))

    print("\n" + "=" * 60)
    print("STEP 6: Select best model (lowest RMSE)")
    print("=" * 60)
    best = min(results, key=lambda r: r["rmse"])
    print(f"Best model: {best['name']}  (RMSE={best['rmse']:.3f}, R2={best['r2']:.4f})")

    print("\n" + "=" * 60)
    print("STEP 7: Save model")
    print("=" * 60)
    joblib.dump(fitted_pipelines[best["name"]], "best_model.joblib")
    joblib.dump(best["name"], "best_model_name.joblib")
    print("Saved best_model.joblib")

    # Save a small results summary for the README / report
    pd.DataFrame(results)[["name", "mae", "rmse", "r2"]].to_csv(
        "model_comparison.csv", index=False
    )
    print("Saved model_comparison.csv")


if __name__ == "__main__":
    main()

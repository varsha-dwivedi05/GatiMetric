"""
app.py
------
Interactive Streamlit dashboard for the Carbon Emission Predictor.
Run with: streamlit run app.py
(Run train.py first so best_model.joblib exists.)
"""

import streamlit as st
import pandas as pd
import joblib
import os

st.set_page_config(page_title="Carbon Emission Predictor", page_icon="🌍", layout="centered")

st.title("🌍 Vehicle CO₂ Emission Predictor")
st.write(
    "Predict a vehicle's CO₂ emissions (g/km) from engine size, "
    "cylinder count, fuel consumption, and fuel type."
)

MODEL_PATH = "best_model.joblib"
NAME_PATH = "best_model_name.joblib"

if not os.path.exists(MODEL_PATH):
    st.error(
        "No trained model found. Run `python train.py` first "
        "(after `python generate_data.py` if you don't have your own dataset)."
    )
    st.stop()

model = joblib.load(MODEL_PATH)
model_name = joblib.load(NAME_PATH) if os.path.exists(NAME_PATH) else "model"

st.sidebar.header("Vehicle Details")
fuel_type = st.sidebar.selectbox("Fuel Type", ["Petrol", "Diesel", "CNG", "Electric"])
engine_size = st.sidebar.slider("Engine Size (L)", 0.8, 6.5, 2.0, 0.1)
cylinders = st.sidebar.slider("Cylinders", 2, 12, 4, 1)
fuel_consumption = st.sidebar.slider("Fuel Consumption (L/100km)", 3.0, 25.0, 8.0, 0.1)

input_df = pd.DataFrame([{
    "engine_size": engine_size,
    "cylinders": cylinders,
    "fuel_consumption": fuel_consumption,
    "fuel_type": fuel_type,
}])

st.subheader("Input Summary")
st.dataframe(input_df, use_container_width=True)

if st.button("Predict CO₂ Emissions", type="primary"):
    prediction = model.predict(input_df)[0]
    st.success(f"Estimated CO₂ Emissions: **{prediction:.1f} g/km**")

    if prediction < 120:
        st.info("🟢 Low emissions — relatively eco-friendly.")
    elif prediction < 200:
        st.warning("🟡 Moderate emissions.")
    else:
        st.error("🔴 High emissions.")

st.caption(f"Model used: {model_name}")

# Optional: show model comparison table if available
if os.path.exists("model_comparison.csv"):
    st.subheader("Model Comparison (from training)")
    comparison_df = pd.read_csv("model_comparison.csv")
    st.dataframe(comparison_df, use_container_width=True)

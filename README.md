# Carbon Emission Predictor — Regression & Data Analysis

A machine learning project that predicts vehicle CO₂ emissions from features like fuel type and engine size, to help support eco-friendly decision-making.

## Overview
Vehicle emissions data is messy in the real world — outliers, correlated features, and inconsistent units are common. This project builds a clean, reliable regression pipeline on top of that kind of data and makes the results accessible through an interactive dashboard.

## Features
- End-to-end regression pipeline: data cleaning → feature engineering → model comparison → deployment
- Handles real-world data issues: outlier removal and multicollinearity checks
- Compares multiple regression algorithms to select the best performer
- Interactive Streamlit dashboard for exploring predictions

## Tech Stack
- **Language:** Python
- **ML:** Scikit-learn
- **Data:** Pandas, NumPy
- **Visualization:** Matplotlib, Seaborn
- **Deployment:** Streamlit

## What I Built
- Cleaned and preprocessed real-world vehicle emissions data, addressing outliers and multicollinearity between engine size, fuel type, and other features
- Engineered features to improve model performance
- Trained and compared multiple regression algorithms, selecting the best based on evaluation metrics
- Built and deployed a Streamlit dashboard so users can interactively explore predictions

## How to Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Live Demo
[Add your Streamlit Cloud link here — free to deploy at streamlit.io/cloud]

## Dataset
[https://www.kaggle.com/code/a3amat02/carbon-co2-emmissions-analysis/input](https://www.kaggle.com/code/a3amat02/carbon-co2-emmissions-analysis/input)

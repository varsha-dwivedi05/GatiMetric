FROM python:3.12-slim

WORKDIR /app

# Runtime library for LightGBM (OpenMP) + healthcheck curl
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.txt

COPY config ./config
COPY data ./data
COPY src ./src
COPY api ./api
COPY artifacts ./artifacts

ENV PYTHONPATH=/app/src:/app \
    MPLCONFIGDIR=/tmp/mpl \
    OMP_NUM_THREADS=1 \
    LOKY_MAX_CPU_COUNT=1 \
    PORT=8000

# Only train if prebuilt artifacts are missing (keeps Render free-tier builds < 2 min)
RUN if [ ! -f artifacts/model_bundle.joblib ]; then \
      python -m carbon_predictor.train && python -m carbon_predictor.evaluate; \
    fi

EXPOSE 8000
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

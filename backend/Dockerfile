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

ENV PYTHONPATH=/app/src:/app \
    MPLCONFIGDIR=/tmp/mpl \
    PORT=8000

# Train model bundle during image build (uses NRCan CSV if present, else fallback)
RUN python -m carbon_predictor.train && python -m carbon_predictor.evaluate

EXPOSE 8000
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

FROM python:3.12-slim

WORKDIR /app

# Install minimal system runtime deps for LightGBM (libgomp1)
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.txt

COPY config ./config
COPY data ./data
COPY src ./src
COPY api ./api
RUN pip install --no-cache-dir --no-deps -e .

# Train fallback bundle at image build if artifacts aren't mounted
RUN python -m carbon_predictor.train && python -m carbon_predictor.evaluate

EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]

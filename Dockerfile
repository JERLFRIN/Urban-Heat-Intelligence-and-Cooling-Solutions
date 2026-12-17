FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV UHI_DB_PATH=/tmp/urban_heat.db
ENV UHI_WEATHER_TTL_SECONDS=900
ENV ALLOWED_ORIGINS=*

CMD ["sh", "-c", "uvicorn backend.api:app --host 0.0.0.0 --port ${PORT:-8080}"]

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app
COPY static ./static
COPY data/registry.json ./data/registry.json
COPY audio_cache ./audio_cache

RUN useradd --create-home --uid 10001 claimvoice && mkdir -p /app/data && chown -R claimvoice /app/data
USER claimvoice

EXPOSE 8000
# One worker: call sessions live in memory. Proxy headers on so HTTPS/HSTS and client IPs are correct behind the platform proxy.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*' --ws-max-size 65536 --no-server-header"]

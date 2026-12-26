FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    RNS_CONFIG_DIR=/data/reticulum \
    DB_PATH=/data/client.db \
    WEB_DIR=/app/web

WORKDIR /app

# Install backend dependencies
COPY backend/pyproject.toml /app/backend/pyproject.toml
COPY backend/app /app/backend/app
RUN pip install --upgrade pip && pip install /app/backend

# Copy frontend and default Reticulum config
COPY web /app/web
COPY docker/rns_config.default /etc/reticulum/config.default
COPY docker/entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh && mkdir -p /data/reticulum

EXPOSE 8000

VOLUME ["/data"]

ENTRYPOINT ["/app/entrypoint.sh"]

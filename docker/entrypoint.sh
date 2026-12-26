#!/usr/bin/env bash
set -euo pipefail

RNS_CONFIG_DIR="${RNS_CONFIG_DIR:-/data/reticulum}"
DB_PATH="${DB_PATH:-/data/client.db}"

mkdir -p "$RNS_CONFIG_DIR" "$(dirname "$DB_PATH")"

if [ ! -f "$RNS_CONFIG_DIR/config" ]; then
    echo "Initializing default Reticulum config at $RNS_CONFIG_DIR/config"
    cp /etc/reticulum/config.default "$RNS_CONFIG_DIR/config"
fi

echo "Starting rnsd with config dir: $RNS_CONFIG_DIR"
rnsd --config "$RNS_CONFIG_DIR" &
RNSD_PID=$!

cleanup() {
    echo "Shutting down..."
    kill "$RNSD_PID" 2>/dev/null || true
    wait "$RNSD_PID" 2>/dev/null || true
}
trap cleanup SIGTERM SIGINT

# Give rnsd a moment to open its shared instance socket
sleep 2

echo "Starting FastAPI backend on 0.0.0.0:8000"
uvicorn app.main:app --host 0.0.0.0 --port 8000 &
UVICORN_PID=$!

wait -n "$RNSD_PID" "$UVICORN_PID"
EXIT_CODE=$?
cleanup
exit "$EXIT_CODE"

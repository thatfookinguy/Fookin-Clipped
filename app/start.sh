#!/usr/bin/env bash
# Dev / foreground start. For 24/7 use systemd or docker-compose instead.
set -euo pipefail
cd "$(dirname "$0")"

mkdir -p jobs output logs

if [ ! -d .venv ]; then
  echo "Creating virtual environment..."
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r requirements.txt

# Preflight (non-fatal for dev)
if [ -x deploy/preflight.sh ]; then
  deploy/preflight.sh || echo "Preflight warnings – continuing anyway"
fi

export PYTHONUNBUFFERED=1
export LOG_LEVEL="${LOG_LEVEL:-INFO}"

echo "Starting Fookin Clipped on http://0.0.0.0:${API_PORT:-8741}"
echo "  Health:  http://127.0.0.1:${API_PORT:-8741}/health"
echo "  Ready:   http://127.0.0.1:${API_PORT:-8741}/ready"
echo "  Docs:    http://127.0.0.1:${API_PORT:-8741}/docs"
exec python main.py

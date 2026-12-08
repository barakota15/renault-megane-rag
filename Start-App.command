#!/bin/zsh
set -euo pipefail

cd "$(dirname "$0")"

PORT=8765
HOST="127.0.0.1"
URL="http://${HOST}:${PORT}"

echo "=================================================="
echo "  Mégane II Workshop Intelligence — Starting..."
echo "=================================================="

if [ ! -x ".venv/bin/python" ]; then
  echo "Error: Python virtual environment (.venv) not found."
  echo "Run: uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python fastapi 'uvicorn[standard]' pymupdf pillow fastembed numpy httpx pydantic python-dotenv python-multipart"
  exit 1
fi

# Stop any stale instance on port 8765
if lsof -ti tcp:${PORT} >/dev/null 2>&1; then
  echo "Stopping existing process on port ${PORT}..."
  lsof -ti tcp:${PORT} | xargs kill -9 2>/dev/null || true
  sleep 0.5
fi

# Open browser automatically once server responds
(
  for i in {1..30}; do
    if curl -s "${URL}/api/health" >/dev/null 2>&1; then
      open "${URL}"
      break
    fi
    sleep 0.5
  done
) &

echo "Server running at ${URL} (Press Ctrl+C to stop)"
exec .venv/bin/uvicorn backend.main:app --host "${HOST}" --port "${PORT}"

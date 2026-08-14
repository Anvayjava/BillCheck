#!/usr/bin/env bash
# Starts the backend (FastAPI/uvicorn) and frontend (Vite) dev servers together.
# Ctrl-C stops both.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

cleanup() {
  kill "${BACKEND_PID:-}" 2>/dev/null || true
}
trap cleanup EXIT

(
  cd "$ROOT_DIR/backend"
  source venv/bin/activate
  exec uvicorn app.main:app --host 0.0.0.0 --port 8000
) &
BACKEND_PID=$!

cd "$ROOT_DIR/frontend"
npm run dev

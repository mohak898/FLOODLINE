#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "Backend URL:  http://localhost:8000"
echo "Frontend URL: http://localhost:5173"

(cd "$ROOT/backend" && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload) &
BACK_PID=$!

(cd "$ROOT/frontend" && npm run dev) &
FRONT_PID=$!

trap "kill $BACK_PID $FRONT_PID 2>/dev/null || true" EXIT
wait

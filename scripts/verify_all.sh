#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "=== Backend Tests ==="
(cd "$ROOT/backend" && python -m pytest -q)

echo "=== Frontend Build ==="
(cd "$ROOT/frontend" && npm run build)

echo "=== Frontend Tests ==="
(cd "$ROOT/frontend" && npm test)

echo "ALL CHECKS PASSED"

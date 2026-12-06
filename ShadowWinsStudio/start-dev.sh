#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
echo "Starting ShadowWins Studio Backend on http://127.0.0.1:8765 ..."
(cd "$ROOT/backend" && python3 run.py) &
BACK_PID=$!
trap 'kill $BACK_PID 2>/dev/null || true' EXIT
echo "Starting ShadowWins Studio Frontend on http://127.0.0.1:5173 ..."
cd "$ROOT/frontend"
npm run dev

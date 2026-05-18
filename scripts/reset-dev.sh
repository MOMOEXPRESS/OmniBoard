#!/usr/bin/env bash
# Stop Omniboard dev processes and relaunch API + desktop.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "Stopping listeners on 8765 (API) and 5173 (Vite)…"
for port in 8765 5173; do
  pids=$(lsof -ti tcp:"$port" 2>/dev/null || true)
  if [ -n "$pids" ]; then
    kill $pids 2>/dev/null || true
    sleep 0.5
  fi
done

pkill -f "uvicorn app.main:app" 2>/dev/null || true
pkill -f "electron \\." 2>/dev/null || true

echo "Starting Omniboard (API + desktop)…"
exec npm run dev

#!/usr/bin/env bash
# Build (if needed) and run OpenHuman core JSON-RPC server for Omniboard bridge.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OH="$ROOT/vendor/openhuman"
PORT="${OPENHUMAN_CORE_PORT:-7788}"
export OPENHUMAN_CORE_PORT="$PORT"

if [[ ! -d "$OH/src" ]]; then
  echo "Missing $OH — run: bash scripts/vendor-openhuman.sh" >&2
  exit 1
fi

if ! command -v cargo >/dev/null 2>&1; then
  echo "Rust/cargo not found. Install Rust 1.93+ (see vendor/openhuman/CONTRIBUTING.md)." >&2
  exit 1
fi

echo "[openhuman-core] Building openhuman (release) ..."
(cd "$OH" && cargo build --release -p openhuman)

BIN="$OH/target/release/openhuman-core"
if [[ ! -x "$BIN" ]]; then
  echo "Binary not found at $BIN" >&2
  exit 1
fi

echo "[openhuman-core] Listening on http://127.0.0.1:${PORT}/rpc"
exec "$BIN" serve --port "$PORT"

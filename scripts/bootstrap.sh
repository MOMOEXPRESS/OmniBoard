#!/usr/bin/env bash
# One-shot local setup: .env, Python venv + pip, npm (root + apps/desktop).
# Run from anywhere:  bash /path/to/Omniboard/scripts/bootstrap.sh
# Or from repo root:   bash scripts/bootstrap.sh

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

info() { echo "[bootstrap] $*"; }
warn() { echo "[bootstrap] WARN: $*" >&2; }
die() { echo "[bootstrap] ERROR: $*" >&2; exit 1; }

command -v npm >/dev/null || die "npm not found — install Node.js 20+ (see README)."
command -v node >/dev/null || die "node not found"

# ChromaDB pulls chroma-hnswlib — wheels exist for 3.11/3.12; 3.13+ often fails to build from source.
pick_chroma_safe_python() {
  local c
  for c in python3.12 python3.11 python3; do
    if command -v "$c" >/dev/null 2>&1 \
      && "$c" -c 'import sys; raise SystemExit(0 if sys.version_info[:2] in ((3, 11), (3, 12)) else 1)' 2>/dev/null; then
      echo "$c"
      return 0
    fi
  done
  return 1
}

venv_python_ok() {
  [[ -x "$1" ]] && "$1" -c 'import sys; raise SystemExit(0 if sys.version_info[:2] in ((3, 11), (3, 12)) else 1)' 2>/dev/null
}

API_DIR="$ROOT/services/api"
VENV_PY="$API_DIR/venv/bin/python"

if [[ -d "$API_DIR/venv" ]]; then
  if ! venv_python_ok "$VENV_PY"; then
    die "services/api/venv is not Python 3.11 or 3.12 (Chroma / chroma-hnswlib will fail to build on 3.13+). Fix: rm -rf services/api/venv && bash scripts/bootstrap.sh"
  fi
  info "Using existing venv at services/api/venv ($( "$VENV_PY" -c 'import sys; print("%d.%d"%sys.version_info[:2])' ))."
else
  PYTHON_CMD="$(pick_chroma_safe_python)" || die \
    "Need Python 3.11 or 3.12 on PATH to create the venv (pip fails on 3.13+ with chroma-hnswlib). macOS: brew install python@3.12 && export PATH=\"/opt/homebrew/opt/python@3.12/bin:\$PATH\" (Intel: /usr/local/opt/python@3.12/bin)."
  info "Creating Python venv at services/api/venv using $PYTHON_CMD ..."
  "$PYTHON_CMD" -m venv "$API_DIR/venv"
fi

if [[ ! -f "$ROOT/.env" ]]; then
  cp "$ROOT/.env.example" "$ROOT/.env"
  info "Created .env from .env.example (edit ports/models if needed)."
else
  info ".env already exists — leaving unchanged."
fi

# shellcheck disable=SC1091
source "$API_DIR/venv/bin/activate"
info "Upgrading pip and installing API requirements ..."
python -m pip install -q --upgrade pip
pip install -r "$API_DIR/requirements.txt"

info "Installing Node dependencies (repo root + apps/desktop) ..."
(cd "$ROOT" && npm install)
(cd "$ROOT" && npm install --prefix apps/desktop)

info "Bootstrap finished."
echo ""
echo "Next steps:"
echo "  1. Ollama: in another terminal run  ollama serve  then  ollama pull llama3.2  (or your chosen model; see .env OMNIBOARD_DEFAULT_MODEL)."
echo "  2. From repo root:"
echo "       export VITE_API_URL=http://127.0.0.1:8765"
echo "       npm run dev"
echo "  3. macOS: grant Accessibility to Cursor or Electron if the global summon shortcut does nothing — docs/PHASE2_MACOS.md"
echo "  4. Optional: in .env set OMNIBOARD_VOICE_USE_STUB=true to skip Whisper weight downloads while iterating."
echo ""

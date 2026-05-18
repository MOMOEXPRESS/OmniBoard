#!/usr/bin/env bash
# Refresh vendor/openhuman from https://github.com/tinyhumansai/openhuman
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$ROOT/vendor/openhuman"
REPO="${OPENHUMAN_UPSTREAM_REPO:-https://github.com/tinyhumansai/openhuman.git}"
REF="${OPENHUMAN_UPSTREAM_REF:-main}"
TMP="$(mktemp -d)"

cleanup() { rm -rf "$TMP"; }
trap cleanup EXIT

echo "[vendor-openhuman] Cloning $REPO @ $REF ..."
git clone --depth 1 --branch "$REF" "$REPO" "$TMP" 2>/dev/null || {
  git clone --depth 1 "$REPO" "$TMP"
  git -C "$TMP" fetch --depth 1 origin "$REF"
  git -C "$TMP" checkout FETCH_HEAD
}

mkdir -p "$DEST"
rsync -a --delete \
  --exclude '.git' \
  --exclude 'node_modules' \
  --exclude 'app/node_modules' \
  --exclude 'target' \
  --exclude '**/target' \
  "$TMP/" "$DEST/"

echo "[vendor-openhuman] Done → $DEST"
du -sh "$DEST"

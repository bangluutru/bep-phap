#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

python3 scripts/build_webbook.py
python3 scripts/sync_vault.py

WRANGLER_BIN=""
if command -v wrangler >/dev/null 2>&1; then
  WRANGLER_BIN="$(command -v wrangler)"
else
  LATEST_NPX="$(ls -t "$HOME"/.npm/_npx/*/node_modules/.bin/wrangler 2>/dev/null | head -n 1 || true)"
  if [[ -n "$LATEST_NPX" && -x "$LATEST_NPX" ]]; then
    WRANGLER_BIN="$LATEST_NPX"
  fi
fi

if [[ -n "$WRANGLER_BIN" ]]; then
  "$WRANGLER_BIN" pages deploy output/webbook \
    --project-name bep-phap \
    --branch main \
    --commit-dirty=true
else
  npx --yes wrangler pages deploy output/webbook \
    --project-name bep-phap \
    --branch main \
    --commit-dirty=true
fi

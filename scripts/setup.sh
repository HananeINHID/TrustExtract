#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

ensure_venv() {
  local dir="$1"
  if [ ! -d "$dir/.venv" ]; then
    python3 -m venv "$dir/.venv"
  fi
  "$dir/.venv/bin/python" -m pip install --upgrade pip
  "$dir/.venv/bin/python" -m pip install -r "$dir/requirements.txt"
}

ensure_venv "$ROOT/local-ai"
ensure_venv "$ROOT/cloud-ai"
(cd "$ROOT/frontend" && npm install)

echo "Setup finished. Copy .env.example files before running Gemini or Firebase."

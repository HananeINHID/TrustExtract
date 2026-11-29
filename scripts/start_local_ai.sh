#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="$ROOT/local-ai/.venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  echo "ERROR: Local AI environment missing. Run scripts/setup_local_ai.sh first." >&2
  exit 2
fi
exec "$PYTHON" "$ROOT/scripts/start_local_ai.py"

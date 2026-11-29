#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCAL_AI="$ROOT/local-ai"
VENV="$LOCAL_AI/.venv"

PYTHON=""
for candidate in python3.13 python3.12 python3.11 python3; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys; raise SystemExit(0 if (3,11) <= sys.version_info[:2] < (3,14) else 1)' >/dev/null 2>&1; then
    PYTHON="$(command -v "$candidate")"
    break
  fi
done
if [[ -z "$PYTHON" ]]; then
  echo "ERROR: Install Python 3.11, 3.12, or 3.13 and retry." >&2
  exit 2
fi

echo "Creating or reusing the Local AI virtual environment..."
if [[ ! -d "$VENV" ]]; then "$PYTHON" -m venv "$VENV"; fi
VENV_PYTHON="$VENV/bin/python"
if [[ ! -x "$VENV_PYTHON" ]]; then
  echo "ERROR: Local AI virtual environment is incomplete: $VENV_PYTHON" >&2
  exit 2
fi
if ! "$VENV_PYTHON" -c 'import sys; raise SystemExit(0 if (3,11) <= sys.version_info[:2] < (3,14) else 1)'; then
  echo "ERROR: Existing local-ai/.venv must use Python 3.11, 3.12, or 3.13. Recreate it with a supported interpreter." >&2
  exit 2
fi

echo "Installing CPU-only PyTorch when it is missing..."
if ! "$VENV_PYTHON" -c 'import torch' >/dev/null 2>&1; then
  "$VENV_PYTHON" -m pip install torch --index-url https://download.pytorch.org/whl/cpu
fi
echo "Installing or updating Local AI Companion dependencies..."
"$VENV_PYTHON" -m pip install -r "$LOCAL_AI/requirements-companion-runtime.txt"
"$VENV_PYTHON" "$ROOT/scripts/prepare_local_ai.py"
"$VENV_PYTHON" "$ROOT/scripts/verify_local_model.py"
echo "Setup complete. Start the service with scripts/start_local_ai.sh."

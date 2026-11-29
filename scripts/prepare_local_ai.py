#!/usr/bin/env python3
"""Create local-only Local AI settings without replacing existing values."""

from __future__ import annotations

import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL_AI = ROOT / "local-ai"
ENV_FILE = LOCAL_AI / ".env"
EXAMPLE = LOCAL_AI / ".env.example"
DEFAULTS = {
    "NER_MODEL_PATH": "model_artifacts/fine_tuned/xlm_roberta",
    "LOCAL_API_ALLOWED_ORIGINS": (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "https://trustextract.web.app,https://trustextract.firebaseapp.com"
    ),
}


def main() -> int:
    if not ENV_FILE.exists():
        ENV_FILE.write_text(EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")

    lines = ENV_FILE.read_text(encoding="utf-8").splitlines()
    found: set[str] = set()
    token_created = False
    output = []
    for line in lines:
        key, separator, value = line.partition("=")
        if separator and key in {*DEFAULTS, "LOCAL_API_TOKEN"}:
            found.add(key)
            if key == "LOCAL_API_TOKEN" and not value.strip():
                value = secrets.token_urlsafe(32)
                token_created = True
            elif key in DEFAULTS and not value.strip():
                value = DEFAULTS[key]
            line = f"{key}={value}"
        output.append(line)

    for key, value in DEFAULTS.items():
        if key not in found:
            output.append(f"{key}={value}")
    if "LOCAL_API_TOKEN" not in found:
        output.append(f"LOCAL_API_TOKEN={secrets.token_urlsafe(32)}")
        token_created = True

    ENV_FILE.write_text("\n".join(output).rstrip() + "\n", encoding="utf-8")
    try:
        ENV_FILE.chmod(0o600)
    except OSError:
        pass

    if token_created:
        print("Created a private local pairing token in local-ai/.env. Do not commit or share that file.")
    else:
        print("Preserved existing local-ai/.env settings and pairing token.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

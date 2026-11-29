#!/usr/bin/env python3
"""Start the Local AI Companion on loopback and wait for model readiness."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import json
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL_AI = ROOT / "local-ai"
HOST = "127.0.0.1"
PORT = 8000


def venv_python() -> Path:
    candidates = [LOCAL_AI / ".venv" / "Scripts" / "python.exe", LOCAL_AI / ".venv" / "bin" / "python"]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise RuntimeError("Local AI virtual environment not found. Run setup_local_ai.ps1 or setup_local_ai.sh first.")


def check_python(python: Path) -> None:
    result = subprocess.run(
        [str(python), "-c", "import sys; print('%d.%d' % sys.version_info[:2])"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode or not result.stdout.strip():
        raise RuntimeError("Could not determine the Local AI Python version.")
    major, minor = (int(value) for value in result.stdout.strip().split("."))
    if (major, minor) < (3, 11) or (major, minor) >= (3, 14):
        raise RuntimeError("Local AI requires Python 3.11, 3.12, or 3.13.")


def ensure_port_free() -> None:
    with socket.socket() as probe:
        try:
            probe.bind((HOST, PORT))
        except OSError as exc:
            raise RuntimeError(
                "Port 8000 is already in use. Stop the academic Cloud AI server or other local service, then retry."
            ) from exc


def check_ready() -> tuple[bool, str]:
    try:
        with urllib.request.urlopen(f"http://{HOST}:{PORT}/ready", timeout=3) as response:
            body = response.read().decode("utf-8", errors="replace")
            return response.status == 200, body
    except urllib.error.HTTPError as exc:
        return False, exc.read().decode("utf-8", errors="replace")
    except (OSError, TimeoutError):
        return False, ""


def main() -> int:
    python = venv_python()
    check_python(python)
    ensure_port_free()

    prepare = subprocess.run([str(python), str(ROOT / "scripts" / "prepare_local_ai.py")], check=False)
    if prepare.returncode:
        return prepare.returncode
    verify = subprocess.run([str(python), str(ROOT / "scripts" / "verify_local_model.py")], check=False)
    if verify.returncode:
        return verify.returncode

    process = subprocess.Popen(
        [str(python), "-m", "uvicorn", "trustextract_local.api:app", "--host", HOST, "--port", str(PORT)],
        cwd=LOCAL_AI,
    )
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        if process.poll() is not None:
            print("Local AI server stopped during startup. Review the startup messages above.", file=sys.stderr)
            return 1
        ready, response = check_ready()
        if ready:
            print(f"Local AI Companion is ready at http://{HOST}:{PORT} (PID {process.pid}).")
            print("Health: http://127.0.0.1:8000/health | Readiness: http://127.0.0.1:8000/ready")
            print("Keep this terminal open. Press Ctrl+C to stop the service.")
            try:
                return process.wait()
            except KeyboardInterrupt:
                try:
                    return process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.terminate()
                    return process.wait()
        if response:
            try:
                status = json.loads(response)
            except json.JSONDecodeError:
                status = {}
        else:
            status = {}
        if status.get("model_artifacts_present") is False:
            process.terminate()
            print("The API started, but its model artifacts are unavailable. Set NER_MODEL_PATH and verify the model.", file=sys.stderr)
            return 1
        if status.get("model_loaded") is False:
            process.terminate()
            print("The API started, but the model failed to load. Check Python dependencies, memory, and model files.", file=sys.stderr)
            return 1
        if status.get("pairing_configured") is False:
            process.terminate()
            print("The API started, but its local pairing token is missing. Run setup_local_ai.py.", file=sys.stderr)
            return 1
        time.sleep(2)

    process.terminate()
    print("Local AI did not become ready within 5 minutes. Check the model, dependencies, and startup messages.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)

#!/usr/bin/env python3
"""Print toolchain versions. Does not download models or call Gemini."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str]) -> str:
    try:
        binary = cmd[0]
        # Resolve command with shutil.which for Windows .cmd / .bat / .exe support
        resolved = shutil.which(binary)
        target_cmd = [resolved or binary] + cmd[1:]
        completed = subprocess.run(
            target_cmd,
            capture_output=True,
            text=True,
            check=False,
            shell=(sys.platform == "win32"),
        )
        output = (completed.stdout or completed.stderr or "").strip().splitlines()
        first_line = output[0] if output else f"exit {completed.returncode}"
        if completed.returncode != 0 or "pas reconnu" in first_line or "not recognized" in first_line:
            return "not installed"
        return first_line
    except Exception as exc:
        return f"not found ({exc})"


def main() -> None:
    print(f"python: {sys.version.split()[0]} ({sys.executable})")
    print(f"node: {run(['node', '--version'])}")
    print(f"npm: {run(['npm', '--version'])}")
    print(f"git: {run(['git', '--version'])}")
    print(f"docker: {run(['docker', '--version'])}")
    print(f"firebase: {run(['firebase', '--version'])}")
    root = Path(__file__).resolve().parents[1]
    print(f"workspace: {root}")
    print(f"local-ai venv: {(root / 'local-ai' / '.venv').exists()}")
    print(f"cloud-ai venv: {(root / 'cloud-ai' / '.venv').exists()}")
    print(f"frontend node_modules: {(root / 'frontend' / 'node_modules').exists()}")
    print(f"tesseract on PATH: {bool(shutil.which('tesseract'))}")


if __name__ == "__main__":
    main()

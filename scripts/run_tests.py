#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(cmd: list[str], cwd: Path) -> int:
    print(f"\n==> {' '.join(cmd)} ({cwd})")
    completed = subprocess.run(cmd, cwd=cwd, shell=(sys.platform == "win32"))
    return completed.returncode


def venv_python(module_dir: Path) -> Path:
    if sys.platform == "win32":
        return module_dir / ".venv" / "Scripts" / "python.exe"
    return module_dir / ".venv" / "bin" / "python"


def main() -> int:
    status = 0
    cloud_py = venv_python(ROOT / "cloud-ai")
    local_py = venv_python(ROOT / "local-ai")
    if cloud_py.exists():
        status |= run([str(cloud_py), "-m", "pytest", "tests", "-q"], ROOT / "cloud-ai")
    else:
        print("cloud-ai/.venv missing")
        status |= 1
    if local_py.exists():
        status |= run([str(local_py), "-m", "pytest", "tests", "-q"], ROOT / "local-ai")
    else:
        print("local-ai/.venv missing")
        status |= 1
    status |= run(["npm", "run", "typecheck"], ROOT / "frontend")
    return status


if __name__ == "__main__":
    raise SystemExit(main())

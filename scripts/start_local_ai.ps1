$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root "local-ai\.venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { throw "Local AI environment missing. Run scripts\setup_local_ai.ps1 first." }
& $Python (Join-Path $PSScriptRoot "start_local_ai.py")
if ($LASTEXITCODE -ne 0) { throw "Local AI startup failed with exit code $LASTEXITCODE." }

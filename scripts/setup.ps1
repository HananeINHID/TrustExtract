$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path (Join-Path $Root "README.md"))) {
  $Root = Resolve-Path (Join-Path $PSScriptRoot "..")
}

Write-Host "TrustExtract setup (Windows)"
Set-Location $Root

function Find-Python() {
  # 1. Try py -3
  try {
    $ver = & py -3 --version 2>$null
    if ($LASTEXITCODE -eq 0 -and $ver) { return "py -3" }
  } catch {}

  # 2. Try python
  try {
    $ver = & python --version 2>$null
    if ($LASTEXITCODE -eq 0 -and $ver) { return "python" }
  } catch {}

  # 3. Search AppData or Program Files
  $candidates = @(
    "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe",
    "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe",
    "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe",
    "C:\Program Files\Python312\python.exe",
    "C:\Program Files\Python311\python.exe"
  )
  foreach ($c in $candidates) {
    if (Test-Path $c) { return $c }
  }
  throw "Python 3.11+ not found on system. Please install Python or add it to PATH."
}

$PythonCmd = Find-Python
Write-Host "Using Python launcher: $PythonCmd"

function Ensure-Venv($dir) {
  $venv = Join-Path $dir ".venv"
  if (-not (Test-Path $venv)) {
    Write-Host "Creating virtual environment in $venv..."
    if ($PythonCmd -eq "py -3") {
      & py -3 -m venv $venv
    } elseif ($PythonCmd -eq "python") {
      & python -m venv $venv
    } else {
      & $PythonCmd -m venv $venv
    }
  }
  Write-Host "Updating pip and dependencies in $venv..."
  & (Join-Path $venv "Scripts\python.exe") -m pip install --upgrade pip
  & (Join-Path $venv "Scripts\python.exe") -m pip install -r (Join-Path $dir "requirements.txt")
}

Ensure-Venv (Join-Path $Root "local-ai")
Ensure-Venv (Join-Path $Root "cloud-ai")

Set-Location (Join-Path $Root "frontend")
npm install
Set-Location $Root

Write-Host "Setup finished. Copy .env.example files before running Gemini or Firebase."

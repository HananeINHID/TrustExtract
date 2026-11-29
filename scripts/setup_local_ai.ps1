$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$LocalAi = Join-Path $Root "local-ai"
$Venv = Join-Path $LocalAi ".venv"

function Invoke-Checked($Executable, [string[]]$Arguments) {
  & $Executable @Arguments
  if ($LASTEXITCODE -ne 0) { throw "Command failed: $Executable $($Arguments -join ' ')" }
}

$PythonCommand = $null
$PythonPrefix = @()
if (Get-Command py -ErrorAction SilentlyContinue) {
  foreach ($Version in @("-3.13", "-3.12", "-3.11")) {
    & py $Version -c "import sys; raise SystemExit(0 if (3,11) <= sys.version_info[:2] < (3,14) else 1)" 2>$null
    if ($LASTEXITCODE -eq 0) { $PythonCommand = "py"; $PythonPrefix = @($Version); break }
  }
}
if (-not $PythonCommand -and (Get-Command python -ErrorAction SilentlyContinue)) {
  & python -c "import sys; raise SystemExit(0 if (3,11) <= sys.version_info[:2] < (3,14) else 1)" 2>$null
  if ($LASTEXITCODE -eq 0) { $PythonCommand = "python" }
}
if (-not $PythonCommand) { throw "Install Python 3.11, 3.12, or 3.13 and retry." }

Write-Host "Creating or reusing the Local AI virtual environment..."
if (-not (Test-Path $Venv)) { Invoke-Checked $PythonCommand ($PythonPrefix + @("-m", "venv", $Venv)) }
$Python = Join-Path $Venv "Scripts\python.exe"
if (-not (Test-Path $Python)) { throw "The Local AI virtual environment is incomplete: $Python" }
& $Python -c "import sys; raise SystemExit(0 if (3,11) <= sys.version_info[:2] < (3,14) else 1)"
if ($LASTEXITCODE -ne 0) { throw "Existing local-ai/.venv must use Python 3.11, 3.12, or 3.13. Recreate it with a supported interpreter." }

Write-Host "Installing CPU-only PyTorch when it is missing..."
$TorchAvailable = & {
  # An import failure is expected in a fresh venv. Windows PowerShell
  # treats redirected native stderr as an error when the preference is Stop.
  $ErrorActionPreference = "Continue"
  $PSNativeCommandUseErrorActionPreference = $false
  & $Python -c "import torch" 2>$null
  $LASTEXITCODE -eq 0
}
if (-not $TorchAvailable) {
  Invoke-Checked $Python @("-m", "pip", "install", "torch", "--index-url", "https://download.pytorch.org/whl/cpu")
}
Write-Host "Installing or updating Local AI Companion dependencies..."
Invoke-Checked $Python @("-m", "pip", "install", "-r", (Join-Path $LocalAi "requirements-companion-runtime.txt"))
Invoke-Checked $Python @((Join-Path $Root "scripts\prepare_local_ai.py"))
Invoke-Checked $Python @((Join-Path $Root "scripts\verify_local_model.py"))
Write-Host "Setup complete. Start the service with scripts\start_local_ai.ps1."

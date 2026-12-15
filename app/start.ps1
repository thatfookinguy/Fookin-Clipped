# Fookin Clipped – Windows start script
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment..."
    python -m venv .venv
}

Write-Host "Activating venv..."
& .\.venv\Scripts\Activate.ps1

Write-Host "Installing dependencies (if needed)..."
pip install -q -r requirements.txt

Write-Host ""
Write-Host "Starting Fookin Clipped on http://0.0.0.0:8741"
Write-Host "Docs: http://localhost:8741/docs"
Write-Host ""
python main.py

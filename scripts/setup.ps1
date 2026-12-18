# DYNAMISM — Windows 11 setup. Safe to re-run.
# Creates the Python environment, installs dependencies, prepares .env and migrates the database.

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "== Checking prerequisites ==" -ForegroundColor Cyan
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { throw "Python 3.12+ is required. Install from https://www.python.org/downloads/windows/" }
$node = Get-Command node -ErrorAction SilentlyContinue
if (-not $node) { throw "Node.js 20+ is required. Install from https://nodejs.org/" }
Write-Host ("Python: " + (python --version))
Write-Host ("Node:   " + (node --version))

if (-not (Test-Path ".venv")) {
    Write-Host "== Creating virtual environment ==" -ForegroundColor Cyan
    python -m venv .venv
}

Write-Host "== Installing Python dependencies ==" -ForegroundColor Cyan
& .\.venv\Scripts\python.exe -m pip install --upgrade pip | Out-Null
& .\.venv\Scripts\python.exe -m pip install -r apps\api\requirements-dev.txt

Write-Host "== Installing frontend dependencies ==" -ForegroundColor Cyan
Push-Location apps\web
npm install --no-audit --no-fund
Pop-Location

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example" -ForegroundColor Yellow
}

Write-Host "== Applying database migrations ==" -ForegroundColor Cyan
& .\scripts\migrate.ps1

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host "Next: .\scripts\dev.ps1   (starts API, worker and web)"
Write-Host "Open: http://127.0.0.1:3000"
Write-Host "Docs: http://127.0.0.1:8000/api/docs"

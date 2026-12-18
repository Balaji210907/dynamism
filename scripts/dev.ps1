# DYNAMISM — start the local stack: API, worker and web app.
# Each process gets its own window so logs stay readable. Ctrl+C in a window stops that process.

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    throw "The virtual environment is missing. Run .\scripts\setup.ps1 first."
}

$env:PYTHONPATH = "apps\api"
$env:DYNAMISM_REPO_ROOT = $root

Write-Host "Starting API on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process -FilePath "$root\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "dynamism.main:app", "--host", "127.0.0.1", "--port", "8000", "--app-dir", "apps/api" `
    -WorkingDirectory $root -WindowStyle Normal

Start-Sleep -Seconds 2

Write-Host "Starting background worker ..." -ForegroundColor Cyan
Start-Process -FilePath "$root\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "dynamism.worker" `
    -WorkingDirectory $root -WindowStyle Normal

Write-Host "Starting web app on http://127.0.0.1:3000 ..." -ForegroundColor Cyan
Start-Process -FilePath "npm.cmd" -ArgumentList "run", "dev" `
    -WorkingDirectory "$root\apps\web" -WindowStyle Normal

Write-Host ""
Write-Host "Waiting for the API health endpoint ..." -ForegroundColor Cyan
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/health" -TimeoutSec 2
        Write-Host ("API: " + $health.status) -ForegroundColor Green
        $ready = $true
        break
    } catch {
        Start-Sleep -Milliseconds 500
    }
}
if (-not $ready) {
    Write-Warning "The API did not answer. Check the API window for errors."
}

Write-Host ""
Write-Host "Web:  http://127.0.0.1:3000"
Write-Host "API:  http://127.0.0.1:8000/api/docs"
Write-Host "Stop a process by closing its window."

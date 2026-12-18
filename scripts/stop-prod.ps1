# DYNAMISM — stop the local production stack started by start-prod.ps1.
param([switch]$Quiet)

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
$runDir = Join-Path $root ".run"

foreach ($name in @("web", "worker", "api", "gateway")) {
    $pidFile = Join-Path $runDir "$name.pid"
    if (-not (Test-Path $pidFile)) { continue }
    $raw = (Get-Content $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
    if ($raw -match '^\d+$') {
        $processId = [int]$raw
        if (Get-Process -Id $processId -ErrorAction SilentlyContinue) {
            & taskkill.exe /PID $processId /T /F | Out-Null
            if (-not $Quiet) { Write-Host ("Stopped {0} PID {1}" -f $name, $processId) }
        }
    }
    Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
}
if (-not $Quiet) { Write-Host "DYNAMISM production stack stopped." -ForegroundColor Green }

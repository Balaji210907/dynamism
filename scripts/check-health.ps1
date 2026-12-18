# DYNAMISM — print component health. Exit 0 only when the application is available.

$ErrorActionPreference = "Stop"
try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/health" -TimeoutSec 10
} catch {
    Write-Host "API is not reachable at http://127.0.0.1:8000" -ForegroundColor Red
    exit 1
}

Write-Host ("Application: " + $health.application + " (" + $health.status + ")") -ForegroundColor Cyan
foreach ($name in $health.components.PSObject.Properties.Name) {
    $component = $health.components.$name
    $colour = switch ($component.status) {
        "ok" { "Green" }
        "degraded" { "Yellow" }
        default { "Red" }
    }
    Write-Host ("  {0,-12} {1,-12} {2}" -f $name, $component.status, $component.detail) -ForegroundColor $colour
}

if ($health.application -ne "available") { exit 1 }
exit 0

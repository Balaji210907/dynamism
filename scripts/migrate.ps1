# DYNAMISM — database migrations.
# Usage: .\scripts\migrate.ps1            (upgrade to head)
#        .\scripts\migrate.ps1 -Down       (downgrade one revision)
#        .\scripts\migrate.ps1 -Revision base

param(
    [switch]$Down,
    [string]$Revision = "head"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONPATH = "apps\api"

$dataDir = if ($env:DYNAMISM_DATA_DIR) { $env:DYNAMISM_DATA_DIR } else { Join-Path $env:LOCALAPPDATA "Dynamism" }
New-Item -ItemType Directory -Force -Path $dataDir | Out-Null

if (-not $env:DYNAMISM_DATABASE_URL) {
    $dbFile = (Join-Path $dataDir "dynamism.db") -replace '\\', '/'
    $env:DYNAMISM_DATABASE_URL = "sqlite:///$dbFile"
}

Write-Host "Database: $env:DYNAMISM_DATABASE_URL"
if ($Down) {
    & .\.venv\Scripts\python.exe -m alembic -c database\alembic.ini downgrade $Revision
} else {
    & .\.venv\Scripts\python.exe -m alembic -c database\alembic.ini upgrade $Revision
}
exit $LASTEXITCODE

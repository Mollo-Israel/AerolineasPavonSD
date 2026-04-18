# Levanta todos los contenedores y verifica el estado del sistema
param(
    [string]$Url = "http://localhost:8000"
)

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  AEROLINEAS PAVON - Inicio del sistema" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

Write-Host "`n[1] Levantando contenedores..." -ForegroundColor Yellow
docker compose up -d --build
if ($LASTEXITCODE -ne 0) {
    Write-Host "  ERROR: docker compose up fallo" -ForegroundColor Red
    exit 1
}

Write-Host "`n[2] Esperando que los servicios esten listos..." -ForegroundColor Yellow
$maxWait = 120
$elapsed = 0
$ready = $false
while ($elapsed -lt $maxWait) {
    try {
        $status = docker inspect --format='{{.State.Health.Status}}' aeropavon_backend 2>$null
        if ($status -eq "healthy") {
            Write-Host "  OK Backend listo" -ForegroundColor Green
            $ready = $true
            break
        }
    } catch {}
    Write-Host "  ... esperando backend ($elapsed s)"
    Start-Sleep -Seconds 5
    $elapsed += 5
}

if (-not $ready) {
    Write-Host "  ERROR: Backend no respondio en ${maxWait}s. Revisa: docker compose logs backend" -ForegroundColor Red
    exit 1
}

Write-Host "`n[3] Estado del sistema:" -ForegroundColor Yellow
python scripts/check_system.py --url $Url

Write-Host "`n============================================================" -ForegroundColor Cyan
Write-Host "  SISTEMA LISTO" -ForegroundColor Green
Write-Host ""
Write-Host "  API Docs:  $Url/api/docs"
Write-Host "  Frontend:  http://localhost:3000"
Write-Host ""
Write-Host "  Para cargar el dataset de vuelos:"
Write-Host "    python scripts/load_dataset.py --file ruta\al\dataset.csv"
Write-Host ""
Write-Host "  Para cargar matrices (flujo oficial):"
Write-Host "    python scripts/load_route_matrices.py --params .\matrices_parametros"
Write-Host ""
Write-Host "  Para verificar matrices:"
Write-Host "    python scripts/check_route_matrices.py --params .\matrices_parametros"
Write-Host "============================================================" -ForegroundColor Cyan

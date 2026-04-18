#!/usr/bin/env bash
# Levanta todos los contenedores y verifica el estado del sistema
set -e

URL="${1:-http://localhost:8000}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "============================================================"
echo "  AEROLÍNEAS PAVÓN - Inicio del sistema"
echo "============================================================"

echo ""
echo "[1] Levantando contenedores..."
docker compose up -d --build

echo ""
echo "[2] Esperando que el backend esté listo..."
MAX_WAIT=120
ELAPSED=0
READY=false
while [ "$ELAPSED" -lt "$MAX_WAIT" ]; do
  STATUS=$(docker inspect --format='{{.State.Health.Status}}' aeropavon_backend 2>/dev/null || echo "unknown")
  if [ "$STATUS" = "healthy" ]; then
    echo "  OK Backend listo"
    READY=true
    break
  fi
  echo "  ... esperando backend (${ELAPSED}s)"
  sleep 5
  ELAPSED=$((ELAPSED + 5))
done

if [ "$READY" != "true" ]; then
  echo "  ERROR: Backend no respondió en ${MAX_WAIT}s."
  echo "  Revisa: docker compose logs backend"
  exit 1
fi

echo ""
echo "[3] Estado del sistema:"
python scripts/check_system.py --url "$URL"

echo ""
echo "============================================================"
echo "  SISTEMA LISTO"
echo ""
echo "  API Docs:  $URL/api/docs"
echo "  Frontend:  http://localhost:3000"
echo ""
echo "  Para cargar el dataset de vuelos:"
echo "    python scripts/load_dataset.py --file ruta/al/dataset.csv"
echo ""
echo "  Para cargar matrices (flujo oficial):"
echo "    python scripts/load_route_matrices.py --params ./matrices_parametros"
echo ""
echo "  Para verificar matrices:"
echo "    python scripts/check_route_matrices.py --params ./matrices_parametros"
echo "============================================================"

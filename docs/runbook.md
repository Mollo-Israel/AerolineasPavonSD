# Runbook – Aerolíneas Pavón
## Práctica 3: Sincronización de Procesos Distribuidos

---

## Requisitos previos

| Herramienta | Versión mínima |
|-------------|---------------|
| Docker Desktop | 24.x |
| Docker Compose | v2.x |
| curl / Postman | cualquiera |
| Navegador moderno | Chrome, Firefox, Edge |

---

## 1. Levantar el proyecto

```bash
# Clonar o ubicarse en el directorio del proyecto
cd "D:/SISTEMAS DISTRIBUIDOS/AerolineasPavonSD"

# Copiar variables de entorno
cp .env.example .env

# Construir y levantar todos los servicios
docker compose up --build -d

# Verificar que todos los contenedores estén sanos
docker compose ps
```

Los servicios disponibles son:

| Servicio | Puerto | URL |
|----------|--------|-----|
| Frontend (React) | 3000 | http://localhost:3000 |
| Backend (FastAPI) | 8000 | http://localhost:8000 |
| API Docs (Swagger) | 8000 | http://localhost:8000/api/docs |
| API Health | 8000 | http://localhost:8000/api/health |
| PostgreSQL Nodo 1 | 5432 | postgres://localhost:5432/aeropavon_nodo1 |
| PostgreSQL Nodo 2 | 5433 | postgres://localhost:5433/aeropavon_nodo2 |
| MongoDB Nodo 3   | 27017 | mongodb://localhost:27017/aeropavon_nodo3 |

---

## 2. Verificar salud del sistema

```bash
# Health check del backend
curl http://localhost:8000/api/health

# Respuesta esperada:
# {"status": "healthy", "nodo1": {...}, "nodo2": {...}, "nodo3": {...}}
```

También puedes visitar http://localhost:3000/admin y verificar los indicadores de nodos.

---

## 3. Cargar el dataset CSV

> **IMPORTANTE**: No se carga automáticamente. Seguir estos pasos manualmente.

### Opción A — Script automatizado (recomendado)

```bash
# Desde la raíz del proyecto
python scripts/load_dataset.py

# Con ruta explícita al CSV
python scripts/load_dataset.py --csv "02 - Practica 3 Dataset Flights.csv"

# Con URL del backend diferente
python scripts/load_dataset.py --url http://localhost:8000
```

### Opción B — Comando curl directo

```bash
curl -X POST http://localhost:8000/api/loader/upload-csv \
     -F "file=@02 - Practica 3 Dataset Flights.csv" \
     --max-time 600
```

### Opción C — Desde el frontend

1. Ir a http://localhost:3000/admin
2. Clic en **"Cargar CSV"** (botón superior derecho)
3. Seleccionar el archivo `02 - Practica 3 Dataset Flights.csv`
4. Esperar el resultado (puede tardar 2-5 minutos para 60.000 vuelos)

### Verificar la carga

```bash
# Verificar métricas del dataset
curl http://localhost:8000/api/admin/dataset/metrics

# Ver primeros vuelos cargados
curl "http://localhost:8000/api/admin/flights/list?limit=5"
```

---

## 4. Verificar funcionamiento completo

```bash
# 1. Buscar vuelos (ATL → DFW, fecha futura)
curl "http://localhost:8000/api/flights/search?origin=ATL&destination=DFW&departure_date=2026-04-20&passengers=1"

# 2. Verificar estado de sincronización
curl http://localhost:8000/api/sync/state

# 3. Dashboard global
curl http://localhost:8000/api/admin/dashboard/global
```

---

## 5. Reiniciar / limpiar datos

### Reset suave (preserva vuelos, limpia reservas/boletos/eventos)
```bash
python scripts/reset_soft.py
# Luego el sistema está listo para una nueva demo con los mismos vuelos
```

También disponible vía API:
```bash
curl -X POST http://localhost:8000/api/admin/reset/soft
```

### Reset duro (limpia vuelos CSV + todo lo anterior)
```bash
python scripts/reset_hard.py
# Confirmar escribiendo 'RESET' cuando se solicite

# Después recargar el dataset:
python scripts/load_dataset.py
```

### Reset total (borra volúmenes Docker — máximo destructivo)
```bash
docker compose down -v
docker compose up --build -d
python scripts/load_dataset.py
```

### Solo reiniciar backend (sin perder datos)
```bash
docker compose restart backend
```

---

## 6. Logs y diagnóstico

```bash
# Logs del backend
docker compose logs -f backend

# Logs de PostgreSQL Nodo 1
docker compose logs -f postgres_node1

# Logs de MongoDB
docker compose logs -f mongodb

# Todos los logs
docker compose logs -f
```

---

## 7. Simular caída de nodo (para demo)

```bash
# Detener Nodo 2 (réplica PostgreSQL)
docker compose stop postgres_node2

# Verificar modo degradado
curl http://localhost:8000/api/health

# Simular caída desde la API (registra evento distribuido)
curl -X POST http://localhost:8000/api/sync/simulate-node-failure

# Restaurar Nodo 2
docker compose start postgres_node2

# Sincronizar eventos pendientes
curl -X POST http://localhost:8000/api/sync/trigger
```

---

## 8. Variables de entorno (docker-compose.yml)

Las variables ya están definidas en `docker-compose.yml`. Para override local, crear `.env` en la raíz:

```env
# Bases de datos (valores por defecto ya están en docker-compose.yml)
NODE1_DB_URL=postgresql+asyncpg://aeropavon:aeropavon_secret@postgres_node1:5432/aeropavon_nodo1
NODE2_DB_URL=postgresql+asyncpg://aeropavon:aeropavon_secret@postgres_node2:5432/aeropavon_nodo2
NODE3_MONGO_URL=mongodb://aeropavon:aeropavon_secret@mongodb_node3:27017/aeropavon_nodo3?authSource=admin
NODE3_MONGO_DB=aeropavon_nodo3

# Backend
APP_ENV=development
CORS_ORIGINS=http://localhost:3000,http://localhost:5173
REFUND_DELAY_MINUTES=15
SYNC_RETRY_SECONDS=15

# Ocupación inicial (73% vendidos, 3% reservados, 24% disponibles)
INITIAL_SOLD_PERCENTAGE=0.73
INITIAL_RESERVED_PERCENTAGE=0.03

# Frontend
VITE_API_URL=http://localhost:8000
```

---

## 9. Acceder a las bases de datos

```bash
# PostgreSQL Nodo 1
docker exec -it aeropavon_nodo1 psql -U aeropavon -d aeropavon_nodo1

# PostgreSQL Nodo 2
docker exec -it aeropavon_nodo2 psql -U aeropavon -d aeropavon_nodo2

# MongoDB Nodo 3
docker exec -it aeropavon_nodo3 mongosh -u aeropavon -p aeropavon_secret --authenticationDatabase admin aeropavon_nodo3
```

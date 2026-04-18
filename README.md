# Aerolíneas Pavón – Sistema Distribuido de Reservas
**Práctica 3 – Sincronización de Procesos Distribuidos**

---

## Descripción

Sistema full-stack de reservas aéreas que implementa sincronización de procesos distribuidos con:

- **3 nodos** heterogéneos (PostgreSQL x2 + MongoDB)
- **Relojes de Lamport** para ordenación lógica de eventos
- **Relojes Vectoriales** para detección de conflictos y causalidad
- Prevención de doble reserva con `SELECT FOR UPDATE NOWAIT`
- **Consistencia eventual** para devoluciones (15 min configurable)
- Dataset de 60.000 vuelos reales cargable desde CSV
- **Dijkstra** para rutas óptimas (precio o tiempo)
- PDF profesional con QR code para boletos
- Dashboard completo con métricas en tiempo real
- Frontend premium, responsive, totalmente en español

---

## Levantar el proyecto

```bash
# 1. Clonar / ubicarse en el directorio
cd "AerolineasPavonSD"

# 2. Copiar variables de entorno
cp .env.example .env

# 3. Levantar servicios
docker compose up --build -d

# 4. Verificar estado
curl http://localhost:8000/api/health
```

URLs disponibles:
- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **Documentación API**: http://localhost:8000/api/docs

---

## Cargar el dataset CSV

> El CSV NO se carga automáticamente. Sigue estos pasos luego de levantar el sistema.

```bash
# Opción recomendada: script automatizado
python scripts/load_dataset.py

# Opción alternativa: curl directo
curl -X POST http://localhost:8000/api/loader/upload-csv \
     -F "file=@02 - Practica 3 Dataset Flights.csv" \
     --max-time 600

# Verificar la carga
python scripts/load_dataset.py --verify-only
```

El script carga 60.000 vuelos en 2-8 minutos y genera:
- Aeropuertos automáticamente (15 aeropuertos internacionales)
- Aeronaves automáticamente (50 IDs → modelos Boeing/Airbus/Embraer)
- Precios calculados por distancia Haversine
- Número de vuelo único por fila

---

## Arquitectura

```
Frontend (React)  →  Backend (FastAPI)  →  Nodo 1 (PostgreSQL, escrituras)
                                        →  Nodo 2 (PostgreSQL, lecturas/réplica)
                                        →  Nodo 3 (MongoDB, eventos distribuidos)
```

---

## Flujo de demo completo

1. Buscar vuelo: http://localhost:3000 → origen ATL, destino DFW
2. Seleccionar asiento en mapa visual
3. Ingresar datos del pasajero
4. Reservar → confirmar compra
5. Descargar boleto PDF con QR
6. Ver en http://localhost:3000/admin/sincronizacion el evento distribuido

---

## Demos de distribución

```bash
# Simular conflicto de doble reserva (Vector Clocks)
curl -X POST http://localhost:8000/api/sync/simulate-conflict

# Simular caída de nodo
curl -X POST http://localhost:8000/api/sync/simulate-node-failure

# Sincronización manual N1 → N2
curl -X POST http://localhost:8000/api/sync/trigger

# Estado del sistema distribuido
curl http://localhost:8000/api/sync/state
```

---

## Tests

```bash
# Instalar dependencias
pip install pytest pytest-asyncio

# Ejecutar desde directorio backend/
cd backend
pytest tests/ -v
```

---

## Documentación

| Documento | Descripción |
|-----------|-------------|
| [runbook.md](docs/runbook.md) | Cómo levantar y operar el sistema |
| [demo-checklist.md](docs/demo-checklist.md) | Guía paso a paso para la defensa |
| [arquitectura.md](docs/arquitectura.md) | Diseño del sistema distribuido |
| [sincronizacion.md](docs/sincronizacion.md) | Lamport, Vector Clocks, conflictos |
| [fallos-y-recuperacion.md](docs/fallos-y-recuperacion.md) | Política de nodos y regiones |
| [dataset.md](docs/dataset.md) | Formato y carga del CSV |
| [endpoints.md](docs/endpoints.md) | Referencia completa de la API |

---

## Stack tecnológico

**Backend**: Python 3.11 · FastAPI · SQLAlchemy AsyncIO · asyncpg · Motor · ReportLab

**Frontend**: React 18 · Vite · Tailwind CSS · Recharts · React Router

**Bases de datos**: PostgreSQL 15 (×2) · MongoDB 7

**Infraestructura**: Docker · Docker Compose · nginx

# Endpoints API – Aerolíneas Pavón
## Base URL: http://localhost:8000

---

## Aeropuertos

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `GET` | `/api/airports/` | Listar o buscar aeropuertos (`?search=ATL`) |

---

## Vuelos

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `GET` | `/api/flights/search` | Buscar vuelos directos |
| `GET` | `/api/flights/routes` | Rutas óptimas con Dijkstra |
| `GET` | `/api/flights/{id}` | Detalle de un vuelo |
| `GET` | `/api/flights/{id}/seats` | Mapa de asientos (auto-genera si no existen) |
| `PUT` | `/api/flights/{id}/status` | Actualizar estado del vuelo |

### Parámetros de búsqueda de vuelos
```
origin: IATA de origen (ej: ATL)
destination: IATA de destino (ej: DFW)
departure_date: YYYY-MM-DD
passengers: 1-9 (default: 1)
seat_class: ECONOMY | BUSINESS | FIRST (default: ECONOMY)
```

### Parámetros de rutas óptimas
```
(mismos que búsqueda +)
criteria: price | time (default: price)
```

---

## Reservas

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `POST` | `/api/bookings/` | Crear reserva temporal (15 min) |
| `GET` | `/api/bookings/{code}` | Consultar reserva |
| `POST` | `/api/bookings/confirm` | Confirmar compra |
| `DELETE` | `/api/bookings/{code}` | Cancelar reserva PENDING |

### Body para crear reserva
```json
{
  "flight_id": "uuid",
  "seat_id": "uuid",
  "seat_class": "ECONOMY",
  "passenger": {
    "document_type": "DNI",
    "document_number": "12345678",
    "first_name": "Juan",
    "last_name": "Pérez",
    "email": "juan@test.com",
    "phone": "+58 412 0000000",
    "nationality": "Venezolano"
  }
}
```

---

## Boletos

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `GET` | `/api/tickets/{number}` | Consultar boleto |
| `GET` | `/api/tickets/{number}/pdf` | Descargar PDF del boleto |
| `GET` | `/api/tickets/{number}/wallet` | Datos para Apple/Google Wallet |
| `POST` | `/api/tickets/refund` | Solicitar devolución |
| `GET` | `/api/tickets/refund/{number}/status` | Estado de la devolución |

---

## Administración

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `GET` | `/api/admin/dashboard/global` | Dashboard completo del sistema |
| `GET` | `/api/admin/dashboard/flight/{id}` | Dashboard de un vuelo específico |
| `GET` | `/api/admin/flights/list` | Lista paginada de vuelos |
| `GET` | `/api/admin/sync/events` | Log de eventos distribuidos |
| `GET` | `/api/admin/dataset/metrics` | Métricas del dataset cargado |

---

## Carga de Datos

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `POST` | `/api/loader/upload-csv` | Cargar vuelos desde CSV |
| `GET` | `/api/loader/template` | Obtener plantilla del CSV |

---

## Salud

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `GET` | `/api/health` | Estado de todos los nodos |

---

## Administración – Matrices y Reset

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `POST` | `/api/admin/reset/soft` | Elimina transacciones (preserva vuelos) |
| `POST` | `/api/admin/reset/hard` | Elimina vuelos CSV + todo lo transaccional |
| `POST` | `/api/admin/matrices/load` | Carga una matriz (body JSON: `{"matrix_type": "ECONOMY"\|"FIRST"\|"TIME", "data": [...]}`) |
| `GET`  | `/api/admin/matrices` | Lista todas las matrices cargadas |
| `GET`  | `/api/admin/matrices/{type}` | Consulta matriz cargada (ECONOMY, FIRST o TIME) |

### Body para reset duro
```json
{ "include_seed": false }
```

---

## Sincronización Distribuida (completo)

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `GET`  | `/api/sync/state` | Estado completo del sistema distribuido |
| `POST` | `/api/sync/trigger` | Sincronización manual N1 → N2 |
| `POST` | `/api/sync/simulate-conflict` | Simular conflicto de doble reserva |
| `POST` | `/api/sync/simulate-node-failure` | Simular caída de nodo |
| `GET`  | `/api/sync/node-routing` | Política regional de nodos y estado actual |
| `GET`  | `/api/sync/service-check` | Disponibilidad del servicio para una ruta (`?origin=CCS&destination=BOG`) |

---

## Vuelos (completo)

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `GET` | `/api/flights/search` | Buscar vuelos directos |
| `GET` | `/api/flights/routes` | Rutas óptimas con Dijkstra (max 2 escalas) |
| `GET` | `/api/flights/tsp` | Resolver TSP para múltiples aeropuertos (`?airports=ATL,DFW,LAX`) |
| `GET` | `/api/flights/{id}` | Detalle de un vuelo |
| `GET` | `/api/flights/{id}/seats` | Mapa de asientos (auto-genera si no existen) |
| `PUT` | `/api/flights/{id}/status` | Actualizar estado del vuelo |

---

## Documentación interactiva

- **Swagger UI**: http://localhost:8000/api/docs
- **ReDoc**: http://localhost:8000/api/redoc

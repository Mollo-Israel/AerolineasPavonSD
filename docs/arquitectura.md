# Arquitectura del Sistema – Aerolíneas Pavón
## Práctica 3: Sincronización de Procesos Distribuidos

---

## Visión general

```
┌─────────────────────────────────────────────────────────────────┐
│                        AEROLÍNEAS PAVÓN                         │
│                  Sistema Distribuido de Reservas                 │
└─────────────────────────────────────────────────────────────────┘

           ┌─────────────────────────────┐
           │   FRONTEND (React + Vite)   │
           │   Puerto: 3000              │
           │   nginx en producción       │
           └──────────────┬──────────────┘
                          │ REST API (HTTP/JSON)
           ┌──────────────▼──────────────┐
           │   BACKEND (FastAPI)         │
           │   Puerto: 8000              │
           │   Python 3.11 + asyncio     │
           └──────┬──────────────────────┘
                  │
        ┌─────────┼──────────────────┐
        │         │                  │
        ▼         ▼                  ▼
┌──────────┐ ┌──────────┐    ┌──────────────┐
│ Nodo 1   │ │ Nodo 2   │    │    Nodo 3    │
│PostgreSQL│ │PostgreSQL│    │   MongoDB    │
│ Puerto   │ │ Puerto   │    │   Puerto     │
│  5432    │ │  5433    │    │   27017      │
│ PRIMARIO │ │ RÉPLICA  │    │   EVENTOS    │
└──────────┘ └──────────┘    └──────────────┘
```

---

## Nodos del sistema

### Nodo 1 — PostgreSQL Principal (Región: Américas)
- **Función**: Escrituras críticas (reservas, compras, boletos)
- **Datos**: flights, airports, aircraft, bookings, tickets, seats, passengers
- **Sincronización**: Fuente de verdad para todos los eventos distribuidos
- **Región lógica**: ATL, DFW, LAX, SAO, CCS, BOG, LIM, SCL, EZE, GRU, MEX, MIA

### Nodo 2 — PostgreSQL Réplica (Región: EMEA + Asia)
- **Función**: Lecturas y redundancia; failover del Nodo 1
- **Datos**: Copia sincronizada de Nodo 1 (eventual consistency)
- **Degraded mode**: Si cae, todas las lecturas van a Nodo 1
- **Región lógica**: LON, PAR, AMS, FRA, IST, MAD, DXB, SIN, PEK, TYO, CAN

### Nodo 3 — MongoDB Eventos
- **Función**: Log de eventos distribuidos, cola de sincronización
- **Colecciones**: `eventos_distribuidos`, `cola_sincronizacion`
- **Garantía**: Si cae, no se pierden datos críticos (PostgreSQL los preserva)

---

## Stack tecnológico

### Backend
| Componente | Tecnología | Versión |
|------------|-----------|---------|
| Framework | FastAPI | 0.110+ |
| ORM | SQLAlchemy AsyncIO | 2.0+ |
| Driver PostgreSQL | asyncpg | 0.29+ |
| Driver MongoDB | Motor | 3.3+ |
| PDF | ReportLab | 4.1+ |
| QR codes | qrcode | 7.4+ |
| Servidor | Uvicorn | 0.27+ |

### Frontend
| Componente | Tecnología | Versión |
|------------|-----------|---------|
| Framework | React | 18.x |
| Build tool | Vite | 5.x |
| CSS | Tailwind CSS | 3.x |
| Routing | React Router | 6.x |
| Gráficos | Recharts | 2.x |
| HTTP client | Axios | 1.x |
| Icons | Lucide React | latest |
| Notifications | React Hot Toast | 2.x |

### Infraestructura
| Componente | Tecnología |
|------------|-----------|
| Contenedores | Docker + Docker Compose |
| Servidor web (frontend) | nginx |
| Proceso asíncrono | Python asyncio nativo |

---

## Flujo de datos: Reserva de asiento

```
Usuario                    Frontend                Backend              PostgreSQL N1
   │                          │                      │                      │
   │──── Selecciona vuelo ───>│                      │                      │
   │                          │── GET /flights/{id}/seats ──────────────────>│
   │                          │<─ Lista de asientos ───────────────────────<│
   │──── Selecciona asiento──>│                      │                      │
   │──── Llena datos ───────>│                      │                      │
   │──── Confirmar ─────────>│                      │                      │
   │                          │── POST /bookings/ ──>│                      │
   │                          │                      │── BEGIN TRANSACTION──>│
   │                          │                      │── SELECT FOR UPDATE NOWAIT ──>│
   │                          │                      │<─ Asiento AVAILABLE ─────────<│
   │                          │                      │── UPDATE seat → RESERVED ────>│
   │                          │                      │── INSERT booking ────────────>│
   │                          │                      │── COMMIT ────────────────────>│
   │                          │                      │── emit_event(SEAT_RESERVED)──>│ (MongoDB)
   │                          │<─ {booking_code} ──<│                      │
   │<─── Pantalla de pago ──<│                      │                      │
   │──── Confirmar compra ──>│                      │                      │
   │                          │── POST /bookings/confirm ───────────────────>│
   │                          │                      │── UPDATE booking → CONFIRMED─>│
   │                          │                      │── UPDATE seat → SOLD ─────────>│
   │                          │                      │── INSERT ticket ─────────────>│
   │                          │                      │── COMMIT ────────────────────>│
   │                          │<─ {ticket_number} ─<│                      │
   │<─── Boleto + PDF ──────<│                      │                      │
```

---

## Algoritmos distribuidos implementados

### 1. Prevención de doble reserva
```sql
SELECT * FROM seats WHERE id = :seat_id FOR UPDATE NOWAIT
```
`NOWAIT` hace que si otro proceso ya tiene el lock, la transacción falla inmediatamente con error (409), en lugar de esperar indefinidamente.

### 2. Dijkstra para rutas óptimas
Criterio `price`: peso de arista = precio del vuelo en la clase seleccionada
Criterio `time`: peso de arista = duración del vuelo en minutos
Restricción: mínimo 45 minutos de conexión entre vuelos; máximo 2 escalas

### 3. Sincronización por eventos
- Cada operación emite un evento con Lamport + Vector Clock
- Los eventos se ordenan por Lamport al sincronizar entre nodos
- En caso de concurrencia, se aplica la política de resolución de conflictos

---

## Asignación regional de nodos

La política de nodos por región permite una defensa clara en caso de falla:

| Región | Aeropuertos | Nodo primario |
|--------|------------|---------------|
| Américas | ATL, DFW, LAX, SAO, CCS, BOG, LIM, SCL, EZE, GRU, MEX, MIA, SDQ, PTY | Nodo 1 |
| Europa | LON, PAR, AMS, FRA, IST, MAD, BCN | Nodo 2 |
| Asia / Oriente Medio | DXB, SIN, PEK, TYO, CAN | Nodo 2 |

**Si Nodo 1 cae**: vuelos desde Américas no aceptan nuevas reservas. Mensaje al usuario: *"Servicio temporalmente no disponible para vuelos desde esta región"*.

**Si Nodo 2 cae**: sistema continúa en modo degradado; lecturas de vuelos EMEA/Asia se sirven desde Nodo 1.

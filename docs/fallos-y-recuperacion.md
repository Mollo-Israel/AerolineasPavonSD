# Política de Fallos y Recuperación
## Aerolíneas Pavón – Sistema Distribuido

---

## Principio de diseño

El sistema implementa **degradación controlada**: cuando un componente falla, el sistema continúa operando con funcionalidad reducida en lugar de fallar completamente. Esto garantiza que:

1. Una compra ya confirmada **nunca se pierde** por una falla posterior
2. El usuario **siempre recibe un mensaje claro** sobre el estado del sistema
3. La recuperación es **automática** cuando el nodo vuelve

---

## Tabla de comportamiento por escenario de falla

| Nodo caído | Operaciones afectadas | Comportamiento | Mensaje al usuario |
|------------|----------------------|----------------|-------------------|
| **MongoDB (N3)** | Log de eventos en tiempo real | Reservas y compras continúan. Eventos se guardan solo en PostgreSQL | Ninguno visible al usuario final |
| **PostgreSQL N2** | Lecturas secundarias | Fallback automático a N1. Escrituras normales | Badge "modo degradado" en dashboard admin |
| **PostgreSQL N1** | Escrituras críticas | Sistema detiene reservas/compras. Solo lectura desde N2 | *"Servicio temporalmente no disponible"* |
| **Frontend** | Interfaz de usuario | Usuarios acceden vía API directamente | N/A |
| **Backend** | Todo | Todos los servicios no disponibles | Error de conexión |

---

## Regiones lógicas y política de disponibilidad

### Asignación de aeropuertos a nodos

| Región | Aeropuertos | Nodo responsable |
|--------|------------|-----------------|
| **Américas** | ATL, DFW, LAX, SAO, CCS, BOG, LIM, SCL, EZE, GRU, MEX, MIA, SDQ, PTY | Nodo 1 (principal) |
| **Europa** | LON, PAR, AMS, FRA, IST, MAD, BCN | Nodo 2 (réplica) |
| **Asia/Oriente Medio** | DXB, SIN, PEK, TYO, CAN | Nodo 2 (réplica) |

### Comportamiento por región

**Si Nodo 1 cae:**
- **TODAS las nuevas reservas y compras quedan bloqueadas** (Nodo 1 es el único nodo de escritura)
- Las búsquedas de vuelos continúan (atiende Nodo 2 si está en línea)
- El sistema muestra al usuario: *"El sistema de reservas no está disponible. Intente más tarde."*
- Compras ya confirmadas en Nodo 1 → **permanecen intactas** (no se pierden, están en el volumen persistente)
- **No existe failover automático de escrituras a Nodo 2** en esta arquitectura (single-primary)

**Si Nodo 2 cae:**
- El backend detecta la falla y redirige todo al Nodo 1
- La búsqueda de vuelos continúa normalmente
- No hay impacto visible para el usuario final
- Al recuperarse, el worker sincroniza todos los eventos pendientes

---

## Secuencia de recuperación

```
Nodo caído detectado
        ↓
Backend registra: is_online = FALSE en node_sync_state
        ↓
Sistema entra en modo degradado según tabla anterior
        ↓
Nodo se recupera
        ↓
Pool de conexiones detecta reconexión (pool_pre_ping=True)
        ↓
POST /api/sync/trigger propaga eventos pendientes
        ↓
UPDATE node_sync_state SET is_online = TRUE
        ↓
Sistema restaurado al 100%
```

---

## Garantías del sistema

### Garantías fuertes (strong consistency)
- **Reservas**: atómicas en Nodo 1. Si fallan, el asiento NO se marca como reservado.
- **Compras**: atómicas en Nodo 1. Si fallan, la reserva permanece en PENDING.
- **Prevención doble reserva**: `SELECT FOR UPDATE NOWAIT` garantiza exclusión mutua.

### Garantías eventuales (eventual consistency)
- **Sincronización Nodo 1 → Nodo 2**: se propaga en el siguiente ciclo de sync.
- **Devoluciones**: procesadas después del retardo configurado (15 min por defecto).
- **Log de eventos**: MongoDB recibe los eventos de forma asíncrona; si cae, se recupera del log de PostgreSQL.

### Lo que NUNCA se pierde
1. Una compra confirmada (CONFIRMED) en Nodo 1
2. Un boleto emitido (ACTIVE)
3. Los datos del pasajero
4. El historial de eventos en `distributed_events` de PostgreSQL

---

## Demo de caída y recuperación

### Simular caída de MongoDB
```bash
# Detener MongoDB (Nodo 3)
docker compose stop mongodb_node3

# El sistema continúa operando (reservas y compras siguen en PostgreSQL)
curl http://localhost:8000/api/health
# nodo3_mongodb_eventos: {"online": false}

# Restaurar
docker compose start mongodb_node3
# Al restaurar, propagar eventos pendientes:
curl -X POST http://localhost:8000/api/sync/trigger
```

### Simular caída de PostgreSQL Nodo 2
```bash
# Detener Nodo 2 (réplica de lectura)
docker compose stop postgres_node2

# Buscar vuelos → funciona (fallback automático a Nodo 1)
curl "http://localhost:8000/api/flights/search?origin=ATL&destination=DFW&departure_date=2026-04-20"

# Verificar modo degradado
curl http://localhost:8000/api/sync/service-check?origin=ATL&destination=DFW

# Restaurar y sincronizar
docker compose start postgres_node2
curl -X POST http://localhost:8000/api/sync/trigger
```

### Simular conflicto de doble reserva
```bash
curl -X POST http://localhost:8000/api/sync/simulate-conflict
```
Retorna:
- Dos reservas concurrentes con relojes vectoriales incomparables
- Detección del conflicto (`CONCURRENT`)
- Resolución automática por política Lamport + node_id

---

## Mensajes de error al usuario

| Situación | HTTP | Mensaje |
|-----------|------|---------|
| Asiento ya tomado | 409 | *"El asiento ya no está disponible. Por favor selecciona otro."* |
| Reserva expirada | 410 | *"La reserva ha expirado. Inicia una nueva reserva."* |
| Nodo primario caído | 503 | *"Servicio temporalmente no disponible. Intenta en unos minutos."* |
| Vuelo no encontrado | 404 | *"Vuelo no encontrado."* |
| Error de servidor | 500 | *"Error interno. El equipo técnico ha sido notificado."* |

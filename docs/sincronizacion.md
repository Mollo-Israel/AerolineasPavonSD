# Sincronización de Procesos Distribuidos
## Aerolíneas Pavón – Práctica 3

---

## 1. Relojes de Lamport

### Concepto
El reloj de Lamport es un contador lógico que asigna un timestamp a cada evento en un sistema distribuido, estableciendo un **orden parcial** entre eventos sin requerir sincronización de relojes físicos.

### Reglas
1. Cada proceso mantiene un contador `L` inicializado en 0.
2. Antes de cada evento local: `L = L + 1`
3. Al enviar un mensaje: incluir `L` en el mensaje, luego `L = L + 1`
4. Al recibir un mensaje con timestamp `T`: `L = max(L, T) + 1`

### Implementación (`backend/app/sync/lamport.py`)
```python
async def tick(self) -> int:
    """Incrementa el reloj antes de un evento local."""
    async with self._lock:
        self._clock += 1
        return self._clock
```

### Uso en el sistema
- **Reservas**: cada `POST /api/bookings/` incrementa el reloj → `lamport_timestamp` en la reserva
- **Confirmaciones**: cada `POST /api/bookings/confirm` incrementa el reloj
- **Sincronización**: la propagación de eventos de Nodo 1 a Nodo 2 respeta el orden Lamport
- **Resolución de conflictos**: cuando dos reservas son concurrentes, aplica la siguiente política de 3 niveles:
  1. **Gana el menor `lamport_timestamp`** — orden lógico causal
  2. **Empate → gana el menor `node_origin`** — desempate por nodo (nodo 1 siempre supera a nodo 2 y 3)
  3. **Empate total → gana el menor `booking_id` (UUID lexicográfico)** — desempate determinístico final
  
  El perdedor queda con `status = 'CANCELLED'` y el asiento se libera con `status = 'AVAILABLE'`.

---

## 2. Relojes Vectoriales

### Concepto
El reloj vectorial extiende el reloj Lamport para capturar **relaciones causales exactas** entre eventos de múltiples nodos. Permite determinar si un evento causó otro o si son concurrentes.

### Estructura
Vector `VC = {node_1: counter, node_2: counter, node_3: counter}`

### Relaciones causales
- **`VC_a < VC_b`** (a precede a b): `∀i: VC_a[i] ≤ VC_b[i]` y `∃j: VC_a[j] < VC_b[j]`
- **`VC_a || VC_b`** (concurrentes): ninguno precede al otro
- **`VC_a = VC_b`** (simultáneos): imposible en la práctica

### Ejemplo del sistema
```
Nodo 1 (CCS): VC = {1: 5, 2: 3, 3: 2}  → reserva A
Nodo 2 (DXB): VC = {1: 4, 2: 6, 3: 2}  → reserva B

Comparación:
- VC_A[1]=5 > VC_B[1]=4 → A no precede a B
- VC_A[2]=3 < VC_B[2]=6 → B no precede a A
→ CONCURRENT: ambas reservas son independientes
→ Conflicto detectado: doble reserva en el mismo asiento
```

### Implementación (`backend/app/sync/vector_clock.py`)
```python
def compare_vectors(vc1: dict, vc2: dict) -> CausalRelation:
    all_keys = set(vc1) | set(vc2)
    less_in_a, less_in_b = False, False
    for k in all_keys:
        v1, v2 = vc1.get(k, 0), vc2.get(k, 0)
        if v1 < v2: less_in_a = True
        if v1 > v2: less_in_b = True
    if less_in_a and less_in_b: return CausalRelation.CONCURRENT
    if less_in_a: return CausalRelation.BEFORE
    if less_in_b: return CausalRelation.AFTER
    return CausalRelation.EQUAL
```

---

## 3. Detección y Resolución de Conflictos

### Escenario de conflicto
```
T=0: Usuario A (Nodo 1) y Usuario B (Nodo 2) ven el asiento 15C disponible
T=1: Usuario A selecciona 15C → VC_A = {1:5, 2:3, 3:2}
T=1: Usuario B selecciona 15C → VC_B = {1:4, 2:6, 3:2}
T=2: Ambos intentan confirmar → CONFLICTO DETECTADO
```

### Política de resolución
1. Verificar si los relojes vectoriales son **comparables**
2. Si **CONCURRENT** (incomparables): aplicar desempate
   - **Regla primaria**: gana el evento con menor Lamport timestamp
   - **Regla de desempate**: si Lamport igual, gana el nodo con menor ID
3. El perdedor recibe HTTP 409 con mensaje claro

### Demostración interactiva
```bash
curl -X POST http://localhost:8000/api/sync/simulate-conflict
```
Retorna los dos relojes vectoriales, la relación causal y el ganador.

---

## 4. Cola de Sincronización

### Flujo de eventos
```
Evento ocurre (reserva, compra, etc.)
      ↓
emit_event() en backend
      ↓
┌─────────────────────────────────────────┐
│  MongoDB (Nodo 3): cola_sincronizacion  │
│  PostgreSQL (Nodo 1): distributed_events│
└─────────────────────────────────────────┘
      ↓
Worker de sincronización (periódico)
      ↓
Propaga a PostgreSQL Nodo 2
      ↓
Marca events: synced_to_node2 = TRUE
```

### Prioridades de eventos
| Evento | Prioridad |
|--------|-----------|
| SEAT_RESERVED | 10 (crítico) |
| BOOKING_CONFIRMED | 9 |
| TICKET_ISSUED | 8 |
| BOOKING_CANCELLED | 7 |
| REFUND_REQUESTED | 6 |
| REFUND_COMPLETED | 5 |
| FLIGHT_STATUS_CHANGED | 4 |
| NODE_SYNC | 1 |

### Sincronización manual
```bash
curl -X POST http://localhost:8000/api/sync/trigger
```

---

## 5. Consistencia Eventual (Devoluciones)

Las devoluciones implementan **consistencia eventual** con retardo configurable:

```
Usuario solicita devolución
      ↓
Estado: REFUND_REQUESTED
      ↓
[Esperar N minutos — configurable en .env: REFUND_DELAY_MINUTES=15]
      ↓
GET /api/tickets/{num}/refund/status → si tiempo cumplido:
      ↓
Estado: REFUNDED → asiento liberado → disponibilidad restaurada
```

Este modelo garantiza que:
1. La solicitud es inmediata (strong consistency en registro)
2. El procesamiento es eventual (todos los nodos convergen al estado REFUNDED)
3. No hay pérdida de datos aunque caiga un nodo durante el proceso

---

## 6. Modo Degradado (Tolerancia a Fallos)

### Tabla de comportamiento por fallo

| Nodo caído | Impacto | Comportamiento del sistema |
|------------|---------|---------------------------|
| MongoDB (N3) | Log de eventos no disponible | Reservas y compras continúan; eventos se registran solo en PostgreSQL |
| PostgreSQL N2 | Réplica no disponible | Lecturas caen a N1; escrituras continúan normalmente |
| PostgreSQL N1 | Nodo primario caído | Sistema detenido para escrituras críticas; lecturas desde N2 |

### Recuperación automática
Cuando un nodo vuelve a estar en línea:
1. El backend detecta la conexión (pool_pre_ping=True)
2. `POST /api/sync/trigger` propaga todos los eventos pendientes
3. Los contadores Lamport/Vector se reconcilian con `max()` update

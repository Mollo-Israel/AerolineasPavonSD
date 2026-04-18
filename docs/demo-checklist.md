# Checklist de Demo – Aerolíneas Pavón
## Práctica 3: Sincronización de Procesos Distribuidos

> Sigue estos pasos en orden. Cada paso tiene la acción esperada y lo que debes mostrar al docente.

---

## Preparación (antes de la defensa)

- [ ] `docker compose up --build -d` — sistema levantado
- [ ] `curl http://localhost:8000/api/health` — respuesta "healthy"
- [ ] Dataset cargado: `python scripts/load_dataset.py`
- [ ] Verificar: http://localhost:3000/admin muestra vuelos
- [ ] Abrir dos ventanas de navegador para el caso de doble reserva

---

## CASO 1: Búsqueda de vuelo real

**Pasos:**
1. Ir a http://localhost:3000
2. Ingresar: Origen **ATL**, Destino **DFW**, fecha futura
3. Clic en **"Buscar vuelos"**

**Mostrar:**
- Lista de vuelos directos con número de vuelo, hora, duración
- Precio por clase, disponibilidad de asientos
- Información completa: aeronave, puerta, estado

**Preguntas posibles:**
- *"¿De dónde vienen estos datos?"* → Del dataset CSV cargado en PostgreSQL Nodo 1.
- *"¿Qué pasa si no hay vuelos?"* → El sistema muestra rutas con escalas usando Dijkstra.

---

## CASO 2: Reserva completa de asiento

**Pasos:**
1. Seleccionar un vuelo ATL → DFW
2. Clic en **"Seleccionar"**
3. En el mapa de asientos: seleccionar un asiento verde (disponible), ej: 15C
4. Clic en **"Continuar"**
5. Llenar datos del pasajero:
   - Nombre: **Evo** / Apellido: **Morales**
   - Documento: DNI / 12345678
   - Email: evo.morales@test.com
6. Clic en **"Reservar asiento"**
7. Clic en **"Confirmar compra"**

**Mostrar:**
- El asiento cambia de verde a amarillo (RESERVADO) durante 15 minutos
- Confirmación con número de boleto AP…
- Metadatos distribuidos: Reloj Lamport, Reloj Vectorial, Nodo 1

**Preguntas posibles:**
- *"¿Cómo se previene la doble reserva?"* → `SELECT ... FOR UPDATE NOWAIT` bloquea el asiento a nivel de fila en PostgreSQL.
- *"¿Por qué 15 minutos?"* → Reserva temporal; si no se confirma, expira y el asiento vuelve a AVAILABLE.

---

## CASO 3: Conflicto de doble reserva (dos navegadores)

**Pasos:**
1. Abrir el **mismo vuelo** en dos ventanas de navegador simultáneamente
2. En ambas ventanas, seleccionar el **mismo asiento** (ej: 20A)
3. En la Ventana 1: clic rápido en "Reservar"
4. Inmediatamente en Ventana 2: clic en "Reservar"

**Mostrar:**
- Ventana 1: Reserva exitosa → muestra código de reserva
- Ventana 2: Error 409 *"El asiento ya no está disponible"*
- Abrir http://localhost:3000/admin/sincronizacion → muestra evento SEAT_RESERVED

**Alternativa (simulación directa):**
```bash
curl -X POST http://localhost:8000/api/sync/simulate-conflict
```
Muestra en el panel de sincronización:
- CONFLICT_DETECTED con relojes vectoriales incomparables
- CONFLICT_RESOLVED con política: "menor Lamport timestamp gana"

**Preguntas posibles:**
- *"¿Qué son los relojes vectoriales?"* → Vectores que capturan causalidad entre eventos de diferentes nodos. Si {1:5, 2:3} y {1:4, 2:6}, los eventos son concurrentes (ninguno ocurrió antes que el otro).
- *"¿Cómo se resuelve el conflicto?"* → Política: menor Lamport timestamp gana. Empate → menor node_id.

---

## CASO 4: Descarga del PDF del boleto

**Pasos:**
1. Completar la compra del Caso 2
2. En la página de confirmación: clic en **"Descargar boleto PDF"**
3. Abrir el PDF descargado

**Mostrar:**
- PDF con diseño profesional: logo, ruta, datos del pasajero
- Código QR para verificación
- Número de boleto, asiento, clase, puerta de embarque
- Timestamp UTC y metadatos distribuidos (Lamport)

---

## CASO 5: Caída de MongoDB (Nodo 3)

**Pasos:**
```bash
docker compose stop mongodb
```
1. Intentar hacer una reserva nueva → **debe funcionar**
2. Verificar http://localhost:8000/api/health → nodo3 muestra "offline"

**Mostrar:**
- El sistema continúa aceptando reservas y compras (PostgreSQL maneja datos críticos)
- El dashboard muestra Nodo 3 en rojo
- Los eventos no se registran en tiempo real pero la operación no falla

**Restaurar:**
```bash
docker compose start mongodb
```

**Preguntas posibles:**
- *"¿Qué datos se pierden?"* → Solo el log de eventos en MongoDB durante la caída. Los datos de reservas están en PostgreSQL (seguro).
- *"¿Es esto consistencia eventual?"* → Sí. Los eventos se resincronizan cuando el nodo se recupera.

---

## CASO 6: Caída de PostgreSQL Nodo 2 (réplica)

**Pasos:**
```bash
docker compose stop postgres_node2
```

**Mostrar:**
- Reservas siguen funcionando (escrituras van a Nodo 1)
- Lecturas también funcionan (degraded fallback a Nodo 1)
- Dashboard muestra Nodo 2 en rojo

**Recuperación:**
```bash
docker compose start postgres_node2
curl -X POST http://localhost:8000/api/sync/trigger
```

**Preguntas posibles:**
- *"¿Cómo se sincronizan los datos al recuperarse?"* → El worker de sincronización propaga todos los `distributed_events` con `synced_to_node2=FALSE`.

---

## CASO 7: Dashboard completo del dataset

**Pasos:**
1. Ir a http://localhost:3000/admin
2. Mostrar KPIs: vuelos totales, asientos, ingresos, ocupación
3. Expandir panel **"Verificación del Dataset"**
4. Mostrar: distribución mensual, top rutas, precios por clase

**También:**
- Vuelos retrasados y cancelados en el panel de estado
- Evento log en tiempo real
- Estado de los 3 nodos

---

## CASO 8: Reflejo entre dos bases relacionales

**Pasos:**
1. Hacer una reserva completamente
2. Conectarse a las dos bases:

```bash
# Nodo 1
docker exec -it aerolineas_postgres1 psql -U pavon -d pavon_node1 \
  -c "SELECT booking_code, status, lamport_timestamp FROM bookings ORDER BY created_at DESC LIMIT 3;"

# Nodo 2
docker exec -it aerolineas_postgres2 psql -U pavon -d pavon_node2 \
  -c "SELECT booking_code, status, lamport_timestamp FROM bookings ORDER BY created_at DESC LIMIT 3;"
```

**Mostrar:**
- La reserva aparece en Nodo 1 inmediatamente
- Después de `POST /api/sync/trigger`, aparece en Nodo 2 también
- Los Lamport timestamps coinciden

---

## CASO 9: Ruta más económica vs más rápida (Dijkstra)

**Pasos:**
1. Ir a http://localhost:3000
2. Buscar un vuelo sin vuelo directo (ej: ATL → SIN)
3. En la pestaña **"Rutas con escala"**: cambiar criterio a "Más económica" y "Más rápida"

**Mostrar:**
- Dijkstra encuentra rutas con hasta 2 escalas
- Comparativa: ruta más barata vs. ruta más rápida
- Cada escala muestra número de vuelo y tiempo de conexión

---

## Puntos de defensa clave

| Pregunta | Respuesta |
|----------|-----------|
| ¿Por qué 3 nodos? | Node 1 (escrituras críticas), Node 2 (réplica/lecturas), Node 3 (log distribuido) |
| ¿Qué es el reloj Lamport? | Contador lógico que establece orden parcial entre eventos sin sincronización de relojes |
| ¿Qué son los relojes vectoriales? | Vector de contadores por nodo que captura causalidad: `VC[i] < VC[j]` = i ocurrió antes que j |
| ¿Qué es consistencia eventual? | Las devoluciones se procesan con retardo; el sistema garantiza que todos los nodos convergen al mismo estado |
| ¿Cómo se evita la doble reserva? | FOR UPDATE NOWAIT + transacción atómica en PostgreSQL; el segundo intento falla con 409 |
| ¿Qué pasa si cae un nodo? | Degradación controlada: escrituras en Node 1, lecturas con fallback, recovery automático al volver |

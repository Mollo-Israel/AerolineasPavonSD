# Algoritmos – Aerolíneas Pavón

---

## 0. Flujo oficial de matrices

El componente de ruteo matricial es independiente del grafo de vuelos en BD.
Usa archivos CSV como única fuente de verdad de la topología.

### Archivo de configuración: `./matrices_parametros`

JSON sin extensión en la raíz del proyecto:

```json
{
  "economy_csv": "matrices/cost_matrix_economy.csv",
  "time_csv":    "matrices/time_matrix.csv",
  "first_class_multiplier": 1.7,
  "max_stops": 4,
  "max_results": 50
}
```

### Comandos oficiales

```bash
# 1. Levantar infraestructura
docker compose up -d --build

# 2. Cargar matrices (flujo oficial)
python scripts/load_route_matrices.py --params ./matrices_parametros

# 3. Verificar matrices y rutas de prueba
python scripts/check_route_matrices.py --params ./matrices_parametros

# 4. Abrir frontend: http://localhost:3000
# 5. Buscar en modo "Rutas por matriz"
```

### Compatibilidad hacia atrás

```bash
# Directorio con CSVs (fallback)
python scripts/load_route_matrices.py --dir ./matrices
```

### Semántica de celdas

| Celda | Significado |
|-------|-------------|
| Valor `> 0` | Existe arista directa |
| Blanco / `0` | No existe arista directa |
| Diagonal | Siempre `0` (mismo aeropuerto) |

Nunca se crean aristas ficticias. Las celdas vacías son **ausencia de ruta**.

### Clases de cabina

| Clase | Fuente de costo |
|-------|----------------|
| ECONOMY | `cost_matrix_economy.csv` directamente |
| FIRST | `ECONOMY × first_class_multiplier` |
| BUSINESS | `ECONOMY × 2.3` (sin matriz dedicada) |

---

## 1. Dijkstra matricial – Rutas óptimas

**Archivo:** `backend/app/services/matrix_routing.py`  
**Función:** `dijkstra_best_path(origin, dest, main_graph, aux_graph, max_stops)`  
**Endpoint:** `GET /api/flights/routes?...&graph_source=matrix`

### Criterio de búsqueda

| `criteria` | Grafo de topología | Peso primario | Peso secundario |
|------------|-------------------|---------------|-----------------|
| `price` | `cost_matrix` | Costo (USD) | Tiempo (h) |
| `time` | `time_matrix` | Tiempo (h) | Costo (USD) |

El **grafo** (qué aristas existen) proviene del mismo CSV que el criterio.
El **peso secundario** proviene del otro CSV; si la arista no existe en él, ese tramo reporta `null` (nunca `0`).

### Política de desempate (determinista)

Cuando dos rutas tienen igual peso primario, se aplica en orden:

1. **Menos escalas** (stops ascendente)
2. **Menor peso secundario acumulado** (`null` → ∞ para este criterio)
3. **Secuencia de aeropuertos lexicográficamente menor** (códigos IATA)
4. Contador FIFO como último recurso

Esta política garantiza que los mismos datos producen siempre el mismo resultado.

### Regla de integridad de métricas

- `total_cost = null` cuando algún tramo no existe en `cost_matrix`.
- `total_time = null` cuando algún tramo no existe en `time_matrix`.
- **Nunca se devuelve `0` como sustituto de un valor faltante.**
- Los campos `cost_available` y `time_available` en la respuesta indican explícitamente si la métrica está completa.

### Contrato de respuesta por ruta

```json
{
  "sequence": ["ATL", "FRA", "PAR"],
  "total_cost": 950.0,
  "total_time": 10.0,
  "stops": 1,
  "direct_or_connecting": "connecting",
  "cost_available": true,
  "time_available": true,
  "bookable": false,
  "booking_status": "preview_only",
  "legs": [
    {
      "origin": "ATL",
      "destination": "FRA",
      "cost": 800.0,
      "time_min": 9.0,
      "flight_mapping_status": "not_mapped"
    },
    {
      "origin": "FRA",
      "destination": "PAR",
      "cost": 150.0,
      "time_min": 1.0,
      "flight_mapping_status": "not_mapped"
    }
  ]
}
```

### booking_status

| Valor | Significado |
|-------|------------|
| `fully_bookable` | Todos los tramos tienen vuelo real en la BD |
| `partial` | Solo algunos tramos tienen vuelo real |
| `preview_only` | Ningún tramo tiene vuelo real (solo vista previa) |

### Resultados de verificación mandatorios

| Origen | Destino | Criterio | Secuencia | Total |
|--------|---------|----------|-----------|-------|
| ATL | PAR | price | ATL → FRA → PAR | $950 |
| PEK | FRA | price | PEK → AMS → FRA | $1 100 |
| DFW | PEK | price | DFW → LAX → PEK | $1 400 |
| ATL | PAR | time | ATL → PAR (directo) | 9 h |
| PEK | FRA | time | PEK → FRA (directo) | 10 h |

---

## 2. Enumeración DFS – Todas las rutas válidas

**Función:** `enumerate_simple_paths(origin, dest, main_graph, aux_graph, max_stops)`

Propósito exclusivo: listar todas las rutas simples (sin ciclos, sin aeropuertos repetidos)
para presentar al usuario. **No determina el óptimo** (eso lo hace Dijkstra).

- Sin límite en la generación interna.
- La respuesta HTTP aplica `max_results` post-ordenamiento con truncación honesta.
- Los campos `truncated_cost` y `truncated_time` en la respuesta indican si hubo truncación.

---

## 3. Dijkstra con vuelos BD – Rutas con vuelos reales

**Archivo:** `backend/app/services/dijkstra_service.py`  
**Endpoint:** `GET /api/flights/routes?origin=ATL&destination=LAX&departure_date=2026-04-20&criteria=price`

Usa vuelos reales de la base de datos. Distinto del modo matriz.

### Restricciones
| Parámetro | Valor |
|-----------|-------|
| Escalas máximas | 2 (máximo 3 vuelos) |
| Tiempo mínimo de conexión | 45 minutos |
| Pasajeros con asiento disponible | ≥ 1 en la clase solicitada |
| Vuelos cancelados | Excluidos |

### Ejemplo de salida
```json
{
  "rutas": [
    {
      "vuelos": [{"numero_vuelo": "PA000042", "origen": "ATL", "destino": "DFW", ...}],
      "escalas": 0,
      "duracion_total_minutos": 195,
      "precio_total": 142.50,
      "criterio": "price",
      "secuencia_aeropuertos": ["ATL", "DFW"]
    }
  ]
}
```

---

## 4. TSP – Problema del Viajante (Tour Multi-Ciudad)

### Descripción
Dado un conjunto de aeropuertos a visitar, el algoritmo TSP encuentra el orden óptimo de visita minimizando el costo o tiempo total del tour.

**Archivo:** `backend/app/services/tsp_service.py`  
**Endpoint:** `GET /api/flights/tsp?airports=ATL,DFW,LAX&graph_source=matrix&criteria=cost`

### Modo matriz (`graph_source=matrix`)

El TSP usa la misma matriz que el criterio seleccionado:
- `criteria=cost` → `ECONOMY matrix`
- `criteria=time` → `TIME matrix`

**Política de aristas faltantes:** si algún tramo del tour no existe en la matriz,
ese tour es **infactible**. No se usan penalizaciones artificiales (p.ej. 999 999).

**Para n ≤ 10:** fuerza bruta (permutaciones) → resultado exacto y definitivo.  
**Para n > 10:** Nearest Neighbor + 2-opt → heurístico; la factibilidad se verifica post-hoc.

### Respuesta TSP

```json
{
  "feasible": true,
  "secuencia_iata": ["ATL", "PEK", "FRA"],
  "tour": [{"iata": "ATL"}, {"iata": "PEK"}, {"iata": "FRA"}],
  "segmentos": [
    {"de": "ATL", "a": "PEK", "peso": 1400.0, "en_matriz": true},
    {"de": "PEK", "a": "FRA", "peso": 850.0, "en_matriz": true},
    {"de": "FRA", "a": "ATL", "peso": 950.0, "en_matriz": true}
  ],
  "peso_total": 3200.0,
  "criterio": "cost",
  "metodo": "brute_force"
}
```

Cuando `feasible=false`:
```json
{
  "feasible": false,
  "peso_total": null,
  "mensaje": "No existe ningún tour factible: una o más aristas requeridas no están presentes en la matriz."
}
```

### Verificación mandatoria

| Aeropuertos | Criterio | Resultado esperado |
|-------------|----------|-------------------|
| ATL, PEK, FRA | price | `feasible=false` (aristas faltantes en cost_matrix) |
| ATL, PEK, FRA | time | `feasible=true` (time_matrix es completa) |

### Modo Haversine (`graph_source=flights`)

Usa distancias geográficas calculadas con la fórmula de Haversine desde coordenadas de la BD.
No hay concepto de infactibilidad en este modo.

### Algoritmo: Nearest Neighbor + 2-opt

#### Fase 1: Nearest Neighbor (O(n²))
1. Partir del primer aeropuerto (o el especificado en `start`)
2. Visitar siempre el aeropuerto no visitado más cercano
3. Retornar al inicio → tour inicial

#### Fase 2: 2-opt (O(n² × iteraciones))
1. Para cada par de aristas (i, j) del tour
2. Si invertir el segmento entre i y j reduce la distancia total → aplicar
3. Repetir hasta que no haya mejoras

#### Distancia: Fórmula de Haversine
```
d = 2R × arcsin(√(sin²(Δφ/2) + cos(φ₁)cos(φ₂)sin²(Δλ/2)))
```
Donde R = 6371 km (radio de la Tierra).

### Propiedades
| Propiedad | Valor |
|-----------|-------|
| Garantía de calidad | ≥ 95% del óptimo para n ≤ 20 |
| Máximo aeropuertos | 20 por consulta |
| Caso base (n ≤ 5) | Prueba múltiples puntos de inicio |
| El tour es | **Ciclo** (regresa al inicio) |

### Ejemplo de uso
```bash
GET /api/flights/tsp?airports=ATL,DFW,LAX,SIN,TYO,AMS&start=ATL
```

### Ejemplo de salida
```json
{
  "tour": [
    {"iata": "ATL", "city": "Atlanta"},
    {"iata": "DFW", "city": "Dallas"},
    ...
  ],
  "segmentos": [
    {"de": "ATL", "a": "DFW", "distancia_km": 1143.2},
    ...
  ],
  "distancia_total_km": 48230.5,
  "escalas": 5,
  "secuencia_iata": ["ATL", "DFW", "LAX", "TYO", "SIN", "AMS"],
  "metodo": "nearest_neighbor+2opt"
}
```

---

## 3. Reloj de Lamport – Orden Causal de Eventos

**Archivo:** `backend/app/sync/lamport.py`

### Reglas
- `tick()`: L ← L + 1 (antes de cada evento)
- `update(received)`: L ← max(L, received) + 1 (al recibir mensaje)

### Política de resolución de conflictos
Si dos reservas concurrentes ocurren para el mismo asiento:
1. Gana la de menor `lamport_timestamp`
2. Si empatan → gana menor `node_origin`
3. Si empatan → gana menor `event_id` (lexicográfico)

---

## 4. Relojes Vectoriales – Causalidad Distribuida

**Archivo:** `backend/app/sync/vector_clock.py`

### Representación
```python
vc = {"1": 5, "2": 3, "3": 2}  # Nodo 1 tiene timestamp 5, etc.
```

### Relaciones causales
| Condición | Relación |
|-----------|----------|
| vc_a[k] ≤ vc_b[k] para todo k (al menos uno estricto) | a → b (BEFORE) |
| vc_b[k] ≤ vc_a[k] para todo k (al menos uno estricto) | b → a (AFTER) |
| Ninguno domina al otro | a ∥ b (CONCURRENT) |
| vc_a = vc_b | EQUAL |

### Importancia
Los eventos CONCURRENT pueden representar conflictos de doble reserva. 
El sistema los detecta y resuelve por política Lamport + node_id.

**Demo:** `POST /api/sync/simulate-conflict`

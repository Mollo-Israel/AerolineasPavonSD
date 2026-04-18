"""
Ruteo basado en matrices – Aerolíneas Pavón.

Funciones puras para construir y recorrer grafos derivados de matrices CSV.
Sin dependencias de FastAPI ni módulos de base de datos; testeable de forma aislada.

Política de matrices:
  - Blancos / None / 0 → NO existe arista directa entre esos aeropuertos.
  - Diagonal → siempre 0 (mismo aeropuerto).
  - No se crean aristas ficticias ni penalizaciones artificiales.

Criterio de búsqueda:
  - criterion="price" → grafo desde cost_matrix; pesos primarios = costos.
  - criterion="time"  → grafo desde time_matrix; pesos primarios = tiempos.

Para cada camino se reportan AMBOS pesos (costo y tiempo) usando la otra
matriz como fuente secundaria. Si la arista no existe en la matriz secundaria
se reporta None para ese tramo (nunca 0 como sustituto).

Política de desempate para Dijkstra (mejor ruta)
─────────────────────────────────────────────────
Cuando dos rutas tienen igual peso primario, se aplica en orden:
  1. Menor número de escalas (stops).
  2. Menor peso secundario acumulado (None → ∞ para este criterio).
  3. Secuencia de aeropuertos lexicográficamente menor (código IATA).
  4. Contador monotónico FIFO como último recurso.

Esta política garantiza salida determinista para los mismos datos de entrada.
"""
import heapq
import itertools
from typing import Dict, List, Optional, Tuple

_heap_counter = itertools.count()  # contador FIFO como desempate final


# ---------------------------------------------------------------------------
# Construcción de grafo
# ---------------------------------------------------------------------------

def build_graph(matrix: Dict[str, Dict[str, float]]) -> Dict[str, Dict[str, float]]:
    """
    Construye un grafo dirigido limpio desde la matriz cargada.
    Solo incluye aristas con valor > 0 (blancos y 0 se omiten).
    """
    graph: Dict[str, Dict[str, float]] = {}
    for origin, destinations in matrix.items():
        for dest, value in destinations.items():
            if value and float(value) > 0 and origin.upper() != dest.upper():
                org = origin.upper()
                dst = dest.upper()
                if org not in graph:
                    graph[org] = {}
                graph[org][dst] = float(value)
    return graph


# ---------------------------------------------------------------------------
# Helpers de pesos secundarios
# ---------------------------------------------------------------------------

def _aux_sort_key(aux_weights: List) -> float:
    """
    Clave de ordenamiento para pesos secundarios acumulados.
    Si alguno es None → ∞ (se prefieren rutas con costo/tiempo completo).
    """
    if any(w is None for w in aux_weights):
        return float("inf")
    return sum(aux_weights)


def _aux_total(aux_weights: List) -> Optional[float]:
    """
    Suma los pesos secundarios. Retorna None si CUALQUIERA es None.
    Garantía: nunca retorna 0 para sustituir un valor faltante.
    """
    if any(w is None for w in aux_weights):
        return None
    return round(sum(aux_weights), 2)


# ---------------------------------------------------------------------------
# Dijkstra: ruta óptima con desempate determinista
# ---------------------------------------------------------------------------

def dijkstra_best_path(
    origin: str,
    destination: str,
    main_graph: Dict[str, Dict[str, float]],
    aux_graph: Dict[str, Dict[str, float]],
    max_stops: int = 4,
) -> Optional[Dict]:
    """
    Shortest simple path usando un heap de mínimos (Dijkstra sobre caminos simples).

    main_graph : define la topología y los pesos primarios (costo o tiempo).
    aux_graph  : fuente de pesos secundarios por tramo (tiempo o costo).
    max_stops  : máximo de aeropuertos intermedios permitidos.

    La primera extracción del destino es el camino óptimo porque:
      - todos los pesos son ≥ 0
      - el heap siempre extrae el mínimo
      - el estado incluye los nodos visitados → camino simple (sin ciclos)

    Política de desempate (mismo peso primario):
      1. Menos escalas (n_legs ascendente)
      2. Menor peso secundario acumulado (inf si algún tramo no tiene dato)
      3. Secuencia de aeropuertos lexicográficamente menor
      4. Contador FIFO como último recurso

    Retorna None si no existe camino dentro del límite de escalas.
    """
    origin = origin.upper()
    destination = destination.upper()

    # Heap: (main_cost, n_legs, aux_key, seq_tuple, counter, node, visited, legs)
    #
    # main_cost : peso primario acumulado
    # n_legs    : cantidad de tramos (para desempate: menos es mejor)
    # aux_key   : suma pesos secundarios (inf si falta alguno; para desempate)
    # seq_tuple : secuencia de aeropuertos (para desempate lexicográfico)
    # counter   : desempate final FIFO
    heap: List[Tuple] = [(
        0.0,                   # main_cost
        0,                     # n_legs
        0.0,                   # aux_key
        (origin,),             # seq_tuple
        next(_heap_counter),   # counter
        origin,                # node
        frozenset({origin}),   # visited
        [],                    # legs
    )]

    while heap:
        cost, n_legs, _aux_key, seq_tuple, _cnt, node, visited, legs = heapq.heappop(heap)

        if node == destination and legs:
            aux_weights = [leg["aux_weight"] for leg in legs]
            total_aux = _aux_total(aux_weights)
            return {
                "sequence": list(seq_tuple),
                "legs": [_finalize_leg(leg) for leg in legs],
                "total_main": round(cost, 2),
                "total_aux": total_aux,  # None if any secondary weight missing
                "stops": n_legs - 1,
            }

        # Límite de tramos: max_stops + 1 tramos = max_stops aeropuertos intermedios
        if n_legs > max_stops:
            continue

        aux_weights_so_far = [leg["aux_weight"] for leg in legs]

        for neighbor in sorted(main_graph.get(node, {}).keys()):
            if neighbor in visited:
                continue

            main_w = main_graph[node][neighbor]
            aux_entry = aux_graph.get(node, {}).get(neighbor)
            aux_w = float(aux_entry) if aux_entry is not None else None

            new_aux_weights = aux_weights_so_far + [aux_w]
            new_aux_key = _aux_sort_key(new_aux_weights)
            new_seq = seq_tuple + (neighbor,)
            new_leg = {
                "origin": node,
                "destination": neighbor,
                "main_weight": main_w,
                "aux_weight": aux_w,
            }

            heapq.heappush(heap, (
                cost + main_w,
                n_legs + 1,
                new_aux_key,
                new_seq,
                next(_heap_counter),
                neighbor,
                visited | {neighbor},
                legs + [new_leg],
            ))

    return None


# ---------------------------------------------------------------------------
# Enumerador DFS: todos los caminos simples (propósito: listado exhaustivo)
# ---------------------------------------------------------------------------

def enumerate_simple_paths(
    origin: str,
    destination: str,
    main_graph: Dict[str, Dict[str, float]],
    aux_graph: Dict[str, Dict[str, float]],
    max_stops: int = 4,
) -> List[Dict]:
    """
    Enumera TODOS los caminos simples (sin ciclos, sin aeropuertos repetidos)
    desde origin hasta destination con como máximo max_stops escalas intermedias.

    Propósito: listado exhaustivo de rutas válidas para el usuario.
    NO se usa para decidir el óptimo matemático (eso lo hace dijkstra_best_path).

    No existe límite global en el número de caminos generados. Si se desea
    truncar la respuesta HTTP, hacerlo DESPUÉS de ordenar y marcar la
    truncación en los metadatos de respuesta.

    Utiliza DFS iterativo (pila explícita).
    """
    origin = origin.upper()
    destination = destination.upper()

    results: List[Dict] = []

    # pila: (nodo_actual, visitados_frozenset, tramos_acumulados)
    stack = [(origin, frozenset({origin}), [])]

    while stack:
        current, visited, legs = stack.pop()

        if current == destination and legs:
            total_main = sum(leg["main_weight"] for leg in legs)
            aux_weights = [leg["aux_weight"] for leg in legs]
            total_aux = _aux_total(aux_weights)  # None if any secondary weight missing
            seq = [legs[0]["origin"]] + [leg["destination"] for leg in legs]
            results.append({
                "sequence": seq,
                "legs": [_finalize_leg(leg) for leg in legs],
                "total_main": round(total_main, 2),
                "total_aux": total_aux,
                "stops": len(legs) - 1,
            })
            continue

        if len(legs) > max_stops:
            continue

        for neighbor in sorted(main_graph.get(current, {}).keys()):
            if neighbor in visited:
                continue
            main_w = main_graph[current][neighbor]
            aux_entry = aux_graph.get(current, {}).get(neighbor)
            aux_w = float(aux_entry) if aux_entry is not None else None

            stack.append((
                neighbor,
                visited | {neighbor},
                legs + [{
                    "origin": current,
                    "destination": neighbor,
                    "main_weight": main_w,
                    "aux_weight": aux_w,
                }],
            ))

    return results


# ---------------------------------------------------------------------------
# API pública principal
# ---------------------------------------------------------------------------

def find_best_routes(
    origin: str,
    destination: str,
    cost_matrix: Dict[str, Dict[str, float]],
    time_matrix: Dict[str, Dict[str, float]],
    max_stops: int = 4,
    max_results: int = 50,
) -> Dict:
    """
    Busca rutas desde origin hasta destination usando ambas matrices.

    Ejecuta:
      1. Dijkstra sobre cost_graph → mejor ruta por costo (best_by_cost).
      2. Dijkstra sobre time_graph → mejor ruta por tiempo (best_by_time).
      3. DFS sobre cost_graph     → todas las rutas por costo (routes_by_cost).
      4. DFS sobre time_graph     → todas las rutas por tiempo (routes_by_time).

    Grafos independientes por criterio:
      - Las rutas por costo usan cost_matrix como topología; time_matrix provee
        el tiempo secundario (None si la arista no existe en time_matrix).
      - Las rutas por tiempo usan time_matrix como topología; cost_matrix provee
        el costo secundario (None si la arista no existe en cost_matrix).

    max_results: límite aplicado DESPUÉS de ordenar (truncación honesta).
    max_results=0 desactiva el límite.
    """
    org = origin.upper()
    dst = destination.upper()

    cost_graph = build_graph(cost_matrix)
    time_graph = build_graph(time_matrix)

    # ── Mejores rutas por Dijkstra ─────────────────────────────────────────
    raw_best_cost = dijkstra_best_path(org, dst, cost_graph, time_graph, max_stops)
    raw_best_time = dijkstra_best_path(org, dst, time_graph, cost_graph, max_stops)

    best_by_cost = _to_route(raw_best_cost, criterion="price") if raw_best_cost else None
    best_by_time = _to_route(raw_best_time, criterion="time") if raw_best_time else None

    # ── Todas las rutas por DFS → ordenar → truncar ────────────────────────
    raw_routes_cost = enumerate_simple_paths(org, dst, cost_graph, time_graph, max_stops)
    raw_routes_time = enumerate_simple_paths(org, dst, time_graph, cost_graph, max_stops)

    all_cost = sorted(
        [_to_route(r, criterion="price") for r in raw_routes_cost],
        key=lambda r: (
            r["total_cost"] if r["total_cost"] is not None else float("inf"),
            r["stops"],
            r["total_time"] if r["total_time"] is not None else float("inf"),
            r["sequence"],
        ),
    )
    all_time = sorted(
        [_to_route(r, criterion="time") for r in raw_routes_time],
        key=lambda r: (
            r["total_time"] if r["total_time"] is not None else float("inf"),
            r["stops"],
            r["total_cost"] if r["total_cost"] is not None else float("inf"),
            r["sequence"],
        ),
    )

    n_cost = len(all_cost)
    n_time = len(all_time)

    # Truncación post-sort honesta
    if max_results and max_results > 0:
        routes_by_cost = all_cost[:max_results]
        routes_by_time = all_time[:max_results]
    else:
        routes_by_cost = all_cost
        routes_by_time = all_time

    truncated_cost = n_cost > len(routes_by_cost)
    truncated_time = n_time > len(routes_by_time)

    found = bool(best_by_cost or best_by_time)

    if not found:
        return {
            "found": False,
            "origin": org,
            "destination": dst,
            "message": (
                f"No existe ninguna ruta de {org} a {dst} "
                f"con máximo {max_stops} escalas en las matrices cargadas."
            ),
            "best_by_cost": None,
            "best_by_time": None,
            "routes_by_cost": [],
            "routes_by_time": [],
            "total_routes_cost": 0,
            "total_routes_time": 0,
            "total_routes_found": 0,
            "truncated_cost": False,
            "truncated_time": False,
        }

    trunc_note = (
        f" Mostrando primeras {max_results}." if (truncated_cost or truncated_time) else ""
    )
    return {
        "found": True,
        "origin": org,
        "destination": dst,
        "message": (
            f"Se encontraron {n_cost} ruta(s) por costo y "
            f"{n_time} por tiempo.{trunc_note}"
        ),
        "best_by_cost": best_by_cost,
        "best_by_time": best_by_time,
        "routes_by_cost": routes_by_cost,
        "routes_by_time": routes_by_time,
        "total_routes_cost": n_cost,
        "total_routes_time": n_time,
        "total_routes_found": n_cost,  # backward-compat alias
        "truncated_cost": truncated_cost,
        "truncated_time": truncated_time,
    }


def validate_airports_in_matrix(
    airports: List[str],
    matrix: Dict[str, Dict[str, float]],
) -> List[str]:
    """Devuelve lista de aeropuertos que NO están presentes como origen en la matriz."""
    available = {k.upper() for k in matrix.keys()}
    return [a for a in airports if a.upper() not in available]


# ---------------------------------------------------------------------------
# Helpers internos
# ---------------------------------------------------------------------------

def _finalize_leg(leg: Dict) -> Dict:
    """Normaliza un tramo interno (main/aux) al formato intermedio."""
    return {
        "origin": leg["origin"],
        "destination": leg["destination"],
        "main_weight": leg["main_weight"],
        "aux_weight": leg["aux_weight"],
    }


def _to_route(raw: Dict, criterion: str) -> Dict:
    """
    Convierte un camino raw (main/aux) al formato público (cost/time).

    criterion="price": main=costo, aux=tiempo
    criterion="time":  main=tiempo, aux=costo

    Regla de integridad:
      - total_cost/total_time son None cuando la métrica no es computable
        (algún tramo falta en la matriz secundaria).
      - Nunca se devuelve 0 como sustituto de un valor faltante.
    """
    if criterion == "price":
        total_cost = raw["total_main"]
        total_time = raw["total_aux"]   # None si algún tramo no tiene tiempo
        legs = [
            {
                "origin": leg["origin"],
                "destination": leg["destination"],
                "cost": leg["main_weight"],
                "time_min": leg["aux_weight"],  # None si no existe en time_matrix
                "flight_mapping_status": "pending",
            }
            for leg in raw["legs"]
        ]
    else:  # time
        total_time = raw["total_main"]
        total_cost = raw["total_aux"]   # None si algún tramo no tiene costo
        legs = [
            {
                "origin": leg["origin"],
                "destination": leg["destination"],
                "time_min": leg["main_weight"],
                "cost": leg["aux_weight"],      # None si no existe en cost_matrix
                "flight_mapping_status": "pending",
            }
            for leg in raw["legs"]
        ]

    stops = raw["stops"]
    return {
        "sequence": raw["sequence"],
        "legs": legs,
        "total_cost": total_cost,
        "total_time": total_time,
        "stops": stops,
        "direct_or_connecting": "direct" if stops == 0 else "connecting",
        "cost_available": total_cost is not None,
        "time_available": total_time is not None,
    }

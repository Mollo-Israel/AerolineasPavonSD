"""
Servicio Dijkstra para Aerolíneas Pavón.

Encapsula el algoritmo de rutas óptimas y expone una interfaz limpia
para ser usado desde rutas de API y desde tests.

El algoritmo considera vuelos como aristas de un grafo dirigido:
  - Nodo: aeropuerto (código IATA)
  - Arista: vuelo disponible entre dos aeropuertos
  - Peso: precio (criterio=price) o duración en minutos (criterio=time)

Restricciones:
  - Máximo 2 escalas (3 vuelos)
  - Tiempo mínimo de conexión: 45 minutos
  - Solo vuelos con asientos disponibles para la clase solicitada

Integración de matrices:
  Si se pasa el parámetro `matrices` (obtenido de admin.get_loaded_matrices()),
  el peso de cada arista se deriva de la matriz en lugar del precio del vuelo.
  Esto permite políticas de enrutamiento basadas en costos corporativos.

  Política para BUSINESS:
    - No existe una matriz BUSINESS explícita.
    - Se deriva de ECONOMY * 2.3 (multiplicador de cabina).
    - Si no hay matriz ECONOMY, se usa el precio del vuelo normalmente.

  Si la matriz no contiene la ruta específica A→B, se usa el precio del vuelo
  (fallback). Los vuelos siempre deben existir y tener disponibilidad real.
"""
import heapq
import logging
from datetime import date, timedelta, datetime, timezone
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

MAX_STOPS = 2
MIN_CONNECTION_MINUTES = 45
MAX_RESULTS = 5
BUSINESS_FROM_ECONOMY_MULTIPLIER = 2.3


def find_routes(
    flights: List[Dict],
    origin: str,
    destination: str,
    dep_date: date,
    passengers: int = 1,
    seat_class: str = "ECONOMY",
    criteria: str = "price",
    matrices: Optional[Dict] = None,
) -> List[Dict]:
    """
    Ejecuta Dijkstra sobre la lista de vuelos disponibles.

    Retorna una lista de rutas ordenadas por costo ascendente.
    Cada ruta incluye: vuelos, escalas, duración total, precio total.

    Si `matrices` contiene datos (obtenido de admin.get_loaded_matrices()),
    el peso de cada arista se deriva de la matriz cuando hay entrada para ese
    par origen-destino. En caso contrario se usa el precio/duración del vuelo.

    Complejidad: O((V + E) log V) donde V = aeropuertos, E = vuelos.
    """
    avail_key = {
        "ECONOMY": "seats_economy_available",
        "BUSINESS": "seats_business_available",
        "FIRST": "seats_first_available",
    }.get(seat_class.upper(), "seats_economy_available")

    price_key = {
        "ECONOMY": "price_economy",
        "BUSINESS": "price_business",
        "FIRST": "price_first",
    }.get(seat_class.upper(), "price_economy")

    # Resolve which matrix to use for edge weights
    sc_upper = seat_class.upper()
    _matrices = matrices or {}
    if sc_upper == "ECONOMY":
        _weight_matrix = _matrices.get("ECONOMY")
        _matrix_multiplier = 1.0
    elif sc_upper == "FIRST":
        _weight_matrix = _matrices.get("FIRST")
        _matrix_multiplier = 1.0
    elif sc_upper == "BUSINESS":
        # No dedicated BUSINESS matrix: derive from ECONOMY * multiplier
        _weight_matrix = _matrices.get("ECONOMY")
        _matrix_multiplier = BUSINESS_FROM_ECONOMY_MULTIPLIER
    else:
        _weight_matrix = None
        _matrix_multiplier = 1.0
    _time_matrix = _matrices.get("TIME") if criteria == "time" else None

    # Filtrar vuelos con disponibilidad y estado válido
    available = [
        f for f in flights
        if (f.get(avail_key) or 0) >= passengers
        and f.get("status") not in ("CANCELLED",)
    ]

    # Grafo: origen → lista de vuelos salientes
    graph: Dict[str, List[Dict]] = {}
    for f in available:
        orig = f.get("origin") or f.get("origin_iata", "")
        if orig not in graph:
            graph[orig] = []
        graph[orig].append(f)

    # Dijkstra: (costo, nodo_actual, arrival_time, ruta_acumulada)
    heap = [(0.0, origin, None, [])]
    visited: Dict = {}
    routes = []

    while heap and len(routes) < MAX_RESULTS:
        cost, node, arrival_time, path = heapq.heappop(heap)

        if node == destination and path:
            total_duration = sum(f.get("duration_minutes") or 0 for f in path)
            total_price = sum(
                float(f.get(price_key) or f.get("price_economy") or 0)
                for f in path
            )
            routes.append({
                "vuelos": [_format_route_flight(f, seat_class, price_key) for f in path],
                "escalas": len(path) - 1,
                "duracion_total_minutos": total_duration,
                "precio_total": round(total_price, 2),
                "criterio": criteria,
                "secuencia_aeropuertos": _get_sequence(path, origin),
            })
            continue

        if len(path) > MAX_STOPS:
            continue

        state_key = (node, arrival_time)
        if state_key in visited:
            continue
        visited[state_key] = cost

        for flight in graph.get(node, []):
            dep = flight.get("departure_time")
            if dep is None:
                continue
            # Respetar tiempo mínimo de conexión
            if arrival_time is not None:
                if dep <= arrival_time + timedelta(minutes=MIN_CONNECTION_MINUTES):
                    continue

            f_orig = flight.get("origin") or flight.get("origin_iata", "")
            f_dest = flight.get("destination") or flight.get("destination_iata", "")
            flight_price = float(flight.get(price_key) or flight.get("price_economy") or 0)
            duration = flight.get("duration_minutes") or 0

            if criteria == "price":
                if _weight_matrix and f_orig in _weight_matrix and f_dest in _weight_matrix[f_orig]:
                    edge_cost = _weight_matrix[f_orig][f_dest] * _matrix_multiplier
                else:
                    edge_cost = flight_price
            else:
                if _time_matrix and f_orig in _time_matrix and f_dest in _time_matrix[f_orig]:
                    edge_cost = _time_matrix[f_orig][f_dest]
                else:
                    edge_cost = duration

            dest = flight.get("destination") or flight.get("destination_iata", "")
            heapq.heappush(heap, (
                cost + edge_cost,
                dest,
                flight.get("arrival_time"),
                path + [dict(flight)],
            ))

    return routes


def find_cheapest_route(
    flights: List[Dict],
    origin: str,
    destination: str,
    dep_date: date,
    passengers: int = 1,
    seat_class: str = "ECONOMY",
) -> Optional[Dict]:
    """Retorna la ruta más económica o None si no existe."""
    routes = find_routes(
        flights, origin, destination, dep_date,
        passengers, seat_class, criteria="price"
    )
    return routes[0] if routes else None


def find_fastest_route(
    flights: List[Dict],
    origin: str,
    destination: str,
    dep_date: date,
    passengers: int = 1,
    seat_class: str = "ECONOMY",
) -> Optional[Dict]:
    """Retorna la ruta más rápida o None si no existe."""
    routes = find_routes(
        flights, origin, destination, dep_date,
        passengers, seat_class, criteria="time"
    )
    return routes[0] if routes else None


def _get_sequence(path: List[Dict], start: str) -> List[str]:
    """Construye la secuencia de aeropuertos a partir de los vuelos del camino."""
    seq = [start]
    for f in path:
        dest = f.get("destination") or f.get("destination_iata", "?")
        seq.append(dest)
    return seq


def _format_route_flight(f: Dict, seat_class: str, price_key: str) -> Dict:
    """Formatea un vuelo para incluir en la respuesta de ruta."""
    dep = f.get("departure_time")
    arr = f.get("arrival_time")
    return {
        "id": str(f.get("id", "")),
        "numero_vuelo": f.get("flight_number"),
        "origen": f.get("origin") or f.get("origin_iata", ""),
        "destino": f.get("destination") or f.get("destination_iata", ""),
        "salida": dep.isoformat() if hasattr(dep, "isoformat") else str(dep or ""),
        "llegada": arr.isoformat() if hasattr(arr, "isoformat") else str(arr or ""),
        "duracion_minutos": f.get("duration_minutes"),
        "precio": float(f.get(price_key) or f.get("price_economy") or 0),
        "estado": f.get("status"),
        "clase": seat_class,
    }

"""
Tests de sincronización distribuida – Aerolíneas Pavón

Prueba los algoritmos fundamentales de la Práctica 3:
- Reloj de Lamport (orden causal)
- Relojes vectoriales (relación de causalidad)
- Detección de eventos concurrentes
- Resolución de conflictos
"""
import asyncio
import pytest


# ═══════════════════════════════════════════════════
#  RELOJ DE LAMPORT
# ═══════════════════════════════════════════════════

class SimpleLamportClock:
    """Implementación minimal para tests independientes del backend."""
    def __init__(self):
        self._clock = 0

    async def tick(self) -> int:
        self._clock += 1
        return self._clock

    async def update(self, received: int) -> int:
        self._clock = max(self._clock, received) + 1
        return self._clock

    def snapshot(self) -> int:
        return self._clock


class TestLamportClock:
    """Tests del reloj de Lamport."""

    @pytest.mark.asyncio
    async def test_initial_value_is_zero(self):
        clock = SimpleLamportClock()
        assert clock.snapshot() == 0

    @pytest.mark.asyncio
    async def test_tick_increments_by_one(self):
        clock = SimpleLamportClock()
        v1 = await clock.tick()
        v2 = await clock.tick()
        v3 = await clock.tick()
        assert v1 == 1
        assert v2 == 2
        assert v3 == 3

    @pytest.mark.asyncio
    async def test_update_with_higher_value(self):
        """Al recibir un mensaje con L=10, el reloj debe saltar a 11."""
        clock = SimpleLamportClock()
        await clock.tick()  # L = 1
        result = await clock.update(10)  # L = max(1, 10) + 1 = 11
        assert result == 11

    @pytest.mark.asyncio
    async def test_update_with_lower_value(self):
        """Al recibir un mensaje con L=2 cuando ya tenemos L=5, quedamos en 6."""
        clock = SimpleLamportClock()
        for _ in range(5):
            await clock.tick()  # L = 5
        result = await clock.update(2)  # L = max(5, 2) + 1 = 6
        assert result == 6

    @pytest.mark.asyncio
    async def test_ordering_guarantees(self):
        """
        Si evento A ocurre antes que evento B, entonces L(A) < L(B).
        Propiedad fundamental de Lamport.
        """
        clock = SimpleLamportClock()
        lts_a = await clock.tick()
        lts_b = await clock.tick()
        assert lts_a < lts_b

    @pytest.mark.asyncio
    async def test_conflict_resolution_lower_lamport_wins(self):
        """
        Política de resolución: menor Lamport timestamp gana.
        """
        clock = SimpleLamportClock()
        lts_a = await clock.tick()
        lts_b = await clock.tick()
        # A tiene menor Lamport → A gana
        winner = "A" if lts_a < lts_b else "B"
        assert winner == "A"


# ═══════════════════════════════════════════════════
#  RELOJES VECTORIALES
# ═══════════════════════════════════════════════════

from enum import Enum


class CausalRelation(Enum):
    BEFORE     = "BEFORE"
    AFTER      = "AFTER"
    CONCURRENT = "CONCURRENT"
    EQUAL      = "EQUAL"


def compare_vectors(vc1: dict, vc2: dict) -> CausalRelation:
    """Compara dos relojes vectoriales y devuelve su relación causal."""
    all_keys = set(vc1) | set(vc2)
    less_in_1 = False  # vc1 tiene algún componente menor
    less_in_2 = False  # vc2 tiene algún componente menor

    for k in all_keys:
        v1 = vc1.get(k, 0)
        v2 = vc2.get(k, 0)
        if v1 < v2:
            less_in_1 = True
        if v1 > v2:
            less_in_2 = True

    if less_in_1 and less_in_2:
        return CausalRelation.CONCURRENT
    if less_in_1:
        return CausalRelation.BEFORE
    if less_in_2:
        return CausalRelation.AFTER
    return CausalRelation.EQUAL


class TestVectorClocks:
    """Tests de relojes vectoriales."""

    def test_equal_clocks(self):
        vc = {"1": 3, "2": 3, "3": 3}
        assert compare_vectors(vc, vc) == CausalRelation.EQUAL

    def test_happens_before(self):
        """VC_a < VC_b: a ocurrió antes que b."""
        vc_a = {"1": 2, "2": 1, "3": 0}
        vc_b = {"1": 3, "2": 2, "3": 1}
        assert compare_vectors(vc_a, vc_b) == CausalRelation.BEFORE

    def test_happens_after(self):
        """VC_a > VC_b: a ocurrió después que b."""
        vc_a = {"1": 5, "2": 5, "3": 5}
        vc_b = {"1": 1, "2": 1, "3": 1}
        assert compare_vectors(vc_a, vc_b) == CausalRelation.AFTER

    def test_concurrent_events(self):
        """
        Los relojes vectoriales del ejemplo de la práctica:
        Nodo 1: {1:5, 2:3, 3:2} y Nodo 2: {1:4, 2:6, 3:2}
        Son incomparables → CONCURRENT (doble reserva posible)
        """
        vc_node1 = {"1": 5, "2": 3, "3": 2}
        vc_node2 = {"1": 4, "2": 6, "3": 2}
        result = compare_vectors(vc_node1, vc_node2)
        assert result == CausalRelation.CONCURRENT

    def test_concurrent_means_conflict(self):
        """Si dos reservas tienen relojes CONCURRENT, hay conflicto potencial."""
        vc_a = {"1": 5, "2": 3, "3": 2}
        vc_b = {"1": 4, "2": 6, "3": 2}
        is_conflict = compare_vectors(vc_a, vc_b) == CausalRelation.CONCURRENT
        assert is_conflict is True

    def test_missing_node_treated_as_zero(self):
        """Un nodo ausente en el vector se trata como 0."""
        vc_a = {"1": 1}           # Nodo 2 y 3 implícitamente = 0
        vc_b = {"1": 1, "2": 0, "3": 0}
        assert compare_vectors(vc_a, vc_b) == CausalRelation.EQUAL

    def test_conflict_resolution_policy(self):
        """
        Política: en CONCURRENT, gana el evento con menor Lamport.
        Empate → gana el nodo con menor ID.
        """
        # Evento A: Lamport=5, Nodo=1
        # Evento B: Lamport=6, Nodo=2
        lts_a, node_a = 5, 1
        lts_b, node_b = 6, 2

        if lts_a < lts_b:
            winner = "A"
        elif lts_b < lts_a:
            winner = "B"
        else:  # Empate: menor node_id
            winner = "A" if node_a < node_b else "B"

        assert winner == "A"

    def test_conflict_resolution_tie_by_node_id(self):
        """Empate en Lamport → gana menor node_id."""
        lts_a, node_a = 10, 2
        lts_b, node_b = 10, 1  # Nodo 1 tiene menor ID

        if lts_a < lts_b:
            winner = "A"
        elif lts_b < lts_a:
            winner = "B"
        else:
            winner = "A" if node_a < node_b else "B"

        assert winner == "B"  # Nodo 1 (B) gana


# ═══════════════════════════════════════════════════
#  ALGORITMO DE DIJKSTRA (rutas)
# ═══════════════════════════════════════════════════

class TestDijkstra:
    """
    Tests del algoritmo de rutas óptimas.
    Importa desde app.services.dijkstra_service (módulo canónico).
    """

    def _make_flight(self, origin, destination, dep_offset_h, arr_offset_h, price, duration):
        from datetime import datetime, timezone, timedelta
        now = datetime(2026, 4, 20, tzinfo=timezone.utc)
        return {
            "id": f"{origin}-{destination}",
            "flight_number": f"PA{origin}{destination}",
            "origin": origin,
            "destination": destination,
            "departure_time": now + timedelta(hours=dep_offset_h),
            "arrival_time": now + timedelta(hours=arr_offset_h),
            "duration_minutes": duration,
            "price_economy": price,
            "price_business": price * 2,
            "price_first": price * 3,
            "seats_economy_available": 50,
            "seats_business_available": 10,
            "seats_first_available": 5,
            "status": "SCHEDULED",
        }

    def test_direct_route_found(self):
        """Dijkstra encuentra vuelo directo ATL → DFW."""
        from app.services.dijkstra_service import find_routes
        from datetime import date

        flights = [self._make_flight("ATL", "DFW", 0, 3, 120.0, 180)]
        routes = find_routes(
            flights=flights,
            origin="ATL",
            destination="DFW",
            dep_date=date(2026, 4, 20),
            passengers=1,
            seat_class="ECONOMY",
            criteria="price",
        )
        assert len(routes) >= 1
        assert routes[0]["escalas"] == 0

    def test_cheaper_route_first(self):
        """Con criterio 'price', la ruta más barata aparece primero."""
        from app.services.dijkstra_service import find_routes
        from datetime import date

        flights = [
            self._make_flight("ATL", "DFW",  0,  3,  80.0, 180),  # Más barato
            self._make_flight("ATL", "DFW",  6,  9, 200.0, 180),  # Más caro
        ]
        routes = find_routes(
            flights=flights,
            origin="ATL",
            destination="DFW",
            dep_date=date(2026, 4, 20),
            passengers=1,
            seat_class="ECONOMY",
            criteria="price",
        )
        assert routes[0]["precio_total"] <= routes[-1]["precio_total"]

    def test_no_route_for_unavailable(self):
        """Sin vuelos disponibles → lista vacía."""
        from app.services.dijkstra_service import find_routes
        from datetime import date

        routes = find_routes(
            flights=[],
            origin="ATL",
            destination="DFW",
            dep_date=date(2026, 4, 20),
            passengers=1,
            seat_class="ECONOMY",
            criteria="price",
        )
        assert routes == []


# ═══════════════════════════════════════════════════
#  CSV LOADER — Funciones de parseo
# ═══════════════════════════════════════════════════

class TestCsvLoader:
    """Tests de las funciones auxiliares del CSV loader."""

    def test_parse_datetime_mm_dd_yy(self):
        from app.services.csv_utils import _parse_datetime
        dt = _parse_datetime("03/30/26", "17:33")
        assert dt.year == 2026
        assert dt.month == 3
        assert dt.day == 30
        assert dt.hour == 17
        assert dt.minute == 33

    def test_haversine_atl_dfw(self):
        """ATL → DFW: aproximadamente 1140 km."""
        from app.services.csv_utils import _haversine_km
        dist = _haversine_km(33.6407, -84.4277, 32.8998, -97.0403)
        assert 1100 <= dist <= 1200

    def test_haversine_atl_sin(self):
        """ATL → SIN: aproximadamente 16.000 km (ruta intercontinental)."""
        from app.services.csv_utils import _haversine_km
        dist = _haversine_km(33.6407, -84.4277, 1.3644, 103.9915)
        assert 15000 <= dist <= 17000

    def test_estimate_duration_short(self):
        """Vuelo corto < 500 km → mínimo 45 min + overhead."""
        from app.services.csv_utils import _estimate_duration
        dur = _estimate_duration(300)  # 300 km
        assert dur >= 45
        assert dur <= 90

    def test_estimate_duration_intercontinental(self):
        """Vuelo largo 15.000 km → ~1100 min."""
        from app.services.csv_utils import _estimate_duration
        dur = _estimate_duration(15000)
        assert 1050 <= dur <= 1150

    def test_calculate_prices_short(self):
        """Vuelo corto → precio economy bajo."""
        from app.services.csv_utils import _calculate_prices
        eco, biz, first = _calculate_prices(300)
        assert eco > 0
        assert biz > eco
        assert first is None  # Menos de 2000 km, no hay primera

    def test_calculate_prices_long(self):
        """Vuelo largo → primera clase disponible."""
        from app.services.csv_utils import _calculate_prices
        eco, biz, first = _calculate_prices(10000)
        assert eco > 0
        assert biz > eco
        assert first is not None
        assert first > biz

    def test_simulate_availability_scheduled(self):
        """SCHEDULED: ~24% disponibles (política 73/3/24)."""
        from app.services.csv_utils import _simulate_availability
        from datetime import datetime, timezone
        dep = datetime(2026, 4, 20, 10, 0, tzinfo=timezone.utc)
        eco_avail, biz_avail, fst_avail = _simulate_availability("SCHEDULED", 200, 40, 20, dep)
        assert eco_avail == int(200 * 0.24)  # 48
        assert biz_avail == int(40 * 0.24)   # 9
        assert fst_avail == int(20 * 0.24)   # 4

    def test_simulate_availability_cancelled(self):
        """CANCELLED: sin disponibilidad."""
        from app.services.csv_utils import _simulate_availability
        from datetime import datetime, timezone
        dep = datetime(2026, 4, 20, tzinfo=timezone.utc)
        result = _simulate_availability("CANCELLED", 200, 40, 20, dep)
        assert result == (0, 0, 0)


# ═══════════════════════════════════════════════════
#  TSP — Problema del Viajante
# ═══════════════════════════════════════════════════

class TestTSP:
    """Tests del algoritmo TSP (Nearest Neighbor + 2-opt)."""

    def _airports(self):
        """Red de aeropuertos de prueba con coordenadas reales."""
        return [
            {"iata": "ATL", "lat": 33.64,  "lon": -84.43,  "city": "Atlanta"},
            {"iata": "DFW", "lat": 32.90,  "lon": -97.04,  "city": "Dallas"},
            {"iata": "LAX", "lat": 33.94,  "lon": -118.41, "city": "Los Ángeles"},
            {"iata": "SIN", "lat":  1.36,  "lon": 103.99,  "city": "Singapur"},
            {"iata": "AMS", "lat": 52.31,  "lon":   4.77,  "city": "Ámsterdam"},
        ]

    def test_tsp_returns_all_airports(self):
        """El tour debe incluir todos los aeropuertos de entrada."""
        from app.services.tsp_service import solve_tsp
        airports = self._airports()
        result = solve_tsp(airports)
        tour_iata = {a["iata"] for a in result["tour"]}
        input_iata = {a["iata"] for a in airports}
        assert tour_iata == input_iata

    def test_tsp_distance_positive(self):
        """La distancia total debe ser mayor que 0."""
        from app.services.tsp_service import solve_tsp
        result = solve_tsp(self._airports())
        assert result["distancia_total_km"] > 0

    def test_tsp_two_airports(self):
        """Con 2 aeropuertos, el tour es trivial."""
        from app.services.tsp_service import solve_tsp
        airports = [
            {"iata": "ATL", "lat": 33.64, "lon": -84.43, "city": "Atlanta"},
            {"iata": "DFW", "lat": 32.90, "lon": -97.04, "city": "Dallas"},
        ]
        result = solve_tsp(airports)
        assert len(result["tour"]) == 2

    def test_tsp_2opt_improves_or_maintains(self):
        """2-opt nunca empeora el resultado del Nearest Neighbor."""
        from app.services.tsp_service import solve_tsp
        airports = self._airports()
        result_with    = solve_tsp(airports, use_2opt=True)
        result_without = solve_tsp(airports, use_2opt=False)
        assert result_with["distancia_total_km"] <= result_without["distancia_total_km"] + 1.0

    def test_tsp_haversine_atl_dfw(self):
        """Distancia ATL→DFW debe ser ~1140 km."""
        from app.services.tsp_service import haversine_km
        dist = haversine_km(33.64, -84.43, 32.90, -97.04)
        assert 1100 <= dist <= 1200

    def test_tsp_from_flights(self):
        """solve_tsp_from_flights acepta iata + coords dict."""
        from app.services.tsp_service import solve_tsp_from_flights
        coords = {
            "ATL": {"lat": 33.64, "lon": -84.43, "city": "Atlanta"},
            "DFW": {"lat": 32.90, "lon": -97.04, "city": "Dallas"},
            "LAX": {"lat": 33.94, "lon": -118.41, "city": "Los Ángeles"},
        }
        result = solve_tsp_from_flights(["ATL", "DFW", "LAX"], coords, start_airport="ATL")
        assert result["secuencia_iata"][0] == "ATL"
        assert len(result["tour"]) == 3


# ═══════════════════════════════════════════════════
#  POLÍTICA DE RESOLUCIÓN DE CONFLICTOS (3 desempates)
# ═══════════════════════════════════════════════════

class TestConflictResolution:
    """
    Tests de la política completa de resolución de conflictos:
      1. Menor Lamport timestamp gana
      2. Empate → menor node_origin gana
      3. Empate total → menor booking_id (UUID lexicográfico) gana
    """

    def _resolve(self, lts_a, node_a, bid_a, lts_b, node_b, bid_b):
        """Replica exacta de la política en bookings.py."""
        if lts_a != lts_b:
            a_loses = lts_a > lts_b
        elif node_a != node_b:
            a_loses = node_a > node_b
        else:
            a_loses = bid_a > bid_b
        return "B" if a_loses else "A"

    def test_lower_lamport_wins(self):
        winner = self._resolve(5, 1, "aaa", 10, 2, "bbb")
        assert winner == "A"

    def test_higher_lamport_loses(self):
        winner = self._resolve(20, 1, "aaa", 10, 2, "bbb")
        assert winner == "B"

    def test_equal_lamport_lower_node_wins(self):
        winner = self._resolve(10, 1, "aaa", 10, 2, "bbb")
        assert winner == "A"

    def test_equal_lamport_higher_node_loses(self):
        winner = self._resolve(10, 3, "aaa", 10, 1, "bbb")
        assert winner == "B"

    def test_full_tie_lower_uuid_wins(self):
        winner = self._resolve(10, 1, "aaa-111", 10, 1, "bbb-222")
        assert winner == "A"  # "aaa-111" < "bbb-222" lexicográficamente

    def test_full_tie_higher_uuid_loses(self):
        winner = self._resolve(10, 1, "zzz-999", 10, 1, "aaa-111")
        assert winner == "B"  # "zzz-999" > "aaa-111", A pierde


# ═══════════════════════════════════════════════════
#  NODE ROUTING SERVICE
# ═══════════════════════════════════════════════════

class TestNodeRoutingService:
    """Tests de la política regional de nodos."""

    def test_known_airports_in_regions(self):
        from app.services.node_routing_service import (
            get_region_for_airport, REGION_LATAM_NORTH, REGION_LATAM_SOUTH, REGION_GLOBAL
        )
        assert get_region_for_airport("CCS") == "LATAM_NORTH"
        assert get_region_for_airport("BOG") == "LATAM_NORTH"
        assert get_region_for_airport("LIM") == "LATAM_SOUTH"
        assert get_region_for_airport("SCL") == "LATAM_SOUTH"
        assert get_region_for_airport("ATL") == "GLOBAL"
        assert get_region_for_airport("MAD") == "GLOBAL"

    def test_unknown_airport_defaults_to_global(self):
        from app.services.node_routing_service import get_region_for_airport
        assert get_region_for_airport("XYZ") == "GLOBAL"

    def test_system_down_when_node1_offline(self):
        from app.services.node_routing_service import check_service_availability
        result = check_service_availability("ATL", "DFW", False, True, True)
        assert result["disponible"] is False
        assert result["puede_reservar"] is False
        assert result["tipo_fallo"] == "NODO_PRIMARIO_CAIDO"

    def test_system_degraded_when_node2_offline(self):
        from app.services.node_routing_service import check_service_availability
        result = check_service_availability("ATL", "DFW", True, False, True)
        assert result["disponible"] is True
        assert result["puede_reservar"] is True
        assert result["modo"] == "DEGRADADO_LECTURA"

    def test_system_normal_all_online(self):
        from app.services.node_routing_service import check_service_availability
        result = check_service_availability("CCS", "BOG", True, True, True)
        assert result["disponible"] is True
        assert result["modo"] == "NORMAL"
        assert result["tipo_fallo"] is None

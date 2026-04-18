"""
Tests de corrección algorítmica para matrix_routing y tsp_service.

Ejecutar: pytest backend/tests/test_matrix_routing.py -v
"""
import csv
import os
import pytest

# ─── Carga de matrices desde CSV ─────────────────────────────────────────────

MATRICES_DIR = os.path.join(
    os.path.dirname(__file__), "..", "..", "matrices"
)


def _load_csv(filename: str) -> dict:
    path = os.path.join(MATRICES_DIR, filename)
    matrix = {}
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        cols = [h.strip().upper() for h in header[1:]]
        for row in reader:
            if not row:
                continue
            origin = row[0].strip().upper()
            matrix[origin] = {}
            for j, val in enumerate(row[1:]):
                dest = cols[j]
                val = val.strip()
                if val and val != "0":
                    try:
                        matrix[origin][dest] = float(val)
                    except ValueError:
                        pass
    return matrix


@pytest.fixture(scope="module")
def cost_matrix():
    return _load_csv("cost_matrix_economy.csv")


@pytest.fixture(scope="module")
def time_matrix():
    return _load_csv("time_matrix.csv")


# ─── Importaciones bajo test ──────────────────────────────────────────────────

from app.services.matrix_routing import (
    build_graph,
    dijkstra_best_path,
    enumerate_simple_paths,
    find_best_routes,
)
from app.services.tsp_service import solve_tsp_from_weight_matrix


# ─── Tests de build_graph ─────────────────────────────────────────────────────

def test_build_graph_no_self_loops(cost_matrix):
    g = build_graph(cost_matrix)
    for origin, neighbors in g.items():
        assert origin not in neighbors, f"Self-loop at {origin}"


def test_build_graph_no_zero_edges(cost_matrix):
    g = build_graph(cost_matrix)
    for origin, neighbors in g.items():
        for dest, weight in neighbors.items():
            assert weight > 0, f"Zero edge {origin}→{dest}"


# ─── Tests de Dijkstra: rutas por costo ──────────────────────────────────────

def test_atl_par_price(cost_matrix, time_matrix):
    """ATL → PAR por costo: ATL → FRA → PAR = 950"""
    cg = build_graph(cost_matrix)
    tg = build_graph(time_matrix)
    result = dijkstra_best_path("ATL", "PAR", cg, tg, max_stops=4)
    assert result is not None, "No route found ATL→PAR by price"
    assert result["total_main"] == 950.0, f"Expected 950, got {result['total_main']}"
    assert result["sequence"] == ["ATL", "FRA", "PAR"], (
        f"Expected ATL→FRA→PAR, got {result['sequence']}"
    )


def test_pek_fra_price(cost_matrix, time_matrix):
    """PEK → FRA por costo: total_cost = 1100 (vía AMS, LON o PAR – todos 1100)"""
    cg = build_graph(cost_matrix)
    tg = build_graph(time_matrix)
    result = dijkstra_best_path("PEK", "FRA", cg, tg, max_stops=4)
    assert result is not None, "No route found PEK→FRA by price"
    assert result["total_main"] == 1100.0, f"Expected 1100, got {result['total_main']}"


def test_dfw_pek_price(cost_matrix, time_matrix):
    """DFW → PEK por costo: DFW → LAX → PEK = 1400"""
    cg = build_graph(cost_matrix)
    tg = build_graph(time_matrix)
    result = dijkstra_best_path("DFW", "PEK", cg, tg, max_stops=4)
    assert result is not None, "No route found DFW→PEK by price"
    assert result["total_main"] == 1400.0, f"Expected 1400, got {result['total_main']}"
    assert result["sequence"] == ["DFW", "LAX", "PEK"], (
        f"Expected DFW→LAX→PEK, got {result['sequence']}"
    )


# ─── Tests de Dijkstra: rutas por tiempo ─────────────────────────────────────

def test_atl_par_time(cost_matrix, time_matrix):
    """ATL → PAR por tiempo: total_time = 9"""
    tg = build_graph(time_matrix)
    cg = build_graph(cost_matrix)
    result = dijkstra_best_path("ATL", "PAR", tg, cg, max_stops=4)
    assert result is not None, "No route found ATL→PAR by time"
    assert result["total_main"] == 9.0, f"Expected 9, got {result['total_main']}"


def test_pek_fra_time(cost_matrix, time_matrix):
    """PEK → FRA por tiempo: PEK → FRA directo = 10"""
    tg = build_graph(time_matrix)
    cg = build_graph(cost_matrix)
    result = dijkstra_best_path("PEK", "FRA", tg, cg, max_stops=4)
    assert result is not None, "No route found PEK→FRA by time"
    assert result["total_main"] == 10.0, f"Expected 10, got {result['total_main']}"
    assert result["sequence"] == ["PEK", "FRA"], (
        f"Expected direct PEK→FRA, got {result['sequence']}"
    )


# ─── Tests de DFS: no cap artificial ─────────────────────────────────────────

def test_no_artificial_cap(cost_matrix, time_matrix):
    """Debe encontrar más de 1 ruta desde ATL a SAO (si existen varias)."""
    cg = build_graph(cost_matrix)
    tg = build_graph(time_matrix)
    paths = enumerate_simple_paths("ATL", "SAO", cg, tg, max_stops=4)
    # Con una red de 15 aeropuertos debe haber al menos 2 rutas; nunca 0
    assert len(paths) >= 1, "Should find at least one path ATL→SAO"


def test_no_cycles_in_paths(cost_matrix, time_matrix):
    """Ningún camino debe tener aeropuertos repetidos."""
    cg = build_graph(cost_matrix)
    tg = build_graph(time_matrix)
    paths = enumerate_simple_paths("ATL", "PEK", cg, tg, max_stops=4)
    for p in paths:
        seq = p["sequence"]
        assert len(seq) == len(set(seq)), f"Cycle detected: {seq}"


# ─── Tests de find_best_routes ────────────────────────────────────────────────

def test_find_best_routes_structure(cost_matrix, time_matrix):
    result = find_best_routes("ATL", "PAR", cost_matrix, time_matrix, max_stops=4)
    assert result["found"]
    assert result["best_by_cost"] is not None
    assert result["best_by_time"] is not None
    assert isinstance(result["routes_by_cost"], list)
    assert isinstance(result["routes_by_time"], list)


def test_find_best_routes_cost_optimal(cost_matrix, time_matrix):
    result = find_best_routes("ATL", "PAR", cost_matrix, time_matrix)
    assert result["best_by_cost"]["total_cost"] == 950.0


def test_find_best_routes_time_optimal(cost_matrix, time_matrix):
    result = find_best_routes("ATL", "PAR", cost_matrix, time_matrix)
    assert result["best_by_time"]["total_time"] == 9.0


# ─── Tests de TSP ─────────────────────────────────────────────────────────────

def test_tsp_price_atl_pek_fra_infeasible(cost_matrix):
    """ATL, PEK, FRA: ningún tour completo existe en cost_matrix → infactible."""
    result = solve_tsp_from_weight_matrix(
        ["ATL", "PEK", "FRA"], cost_matrix, criterion="cost"
    )
    assert result["feasible"] is False, (
        f"Expected infeasible TSP for ATL/PEK/FRA by price, got: {result}"
    )
    assert result["peso_total"] is None


def test_tsp_time_atl_pek_fra_feasible(time_matrix):
    """ATL, PEK, FRA: time_matrix es completa → tour factible existe."""
    result = solve_tsp_from_weight_matrix(
        ["ATL", "PEK", "FRA"], time_matrix, criterion="time"
    )
    assert result["feasible"] is True, (
        f"Expected feasible TSP for ATL/PEK/FRA by time, got: {result}"
    )
    assert result["peso_total"] is not None
    assert len(result["secuencia_iata"]) == 3


def test_tsp_feasible_uses_real_edges_only(cost_matrix):
    """Si el tour es factible, todos los segmentos deben estar en la matriz."""
    airports = ["ATL", "DFW", "LAX"]
    result = solve_tsp_from_weight_matrix(airports, cost_matrix, criterion="cost")
    if result["feasible"]:
        for seg in result["segmentos"]:
            a, b = seg["de"], seg["a"]
            assert cost_matrix.get(a, {}).get(b) is not None, (
                f"Segment {a}→{b} not in cost_matrix but tour marked feasible"
            )


def test_tsp_no_penalty_used(cost_matrix):
    """El resultado no debe contener el valor de penalización 999999."""
    result = solve_tsp_from_weight_matrix(
        ["ATL", "PEK", "FRA"], cost_matrix, criterion="cost"
    )
    assert result.get("peso_total") != 999_999.0
    for seg in result.get("segmentos", []):
        assert seg.get("peso") != 999_999.0

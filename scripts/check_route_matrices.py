#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Verificador de matrices de ruteo – Aerolíneas Pavón.

Consulta el estado actual de las matrices cargadas en el backend
y realiza una búsqueda de prueba para validar el modo matrix.

Flujo oficial:
    python scripts/check_route_matrices.py --params ./matrices_parametros

Uso general:
    python scripts/check_route_matrices.py --url http://localhost:8000
    python scripts/check_route_matrices.py --route ATL PAR --date 2026-05-01
"""
import argparse
import sys

try:
    import requests
except ImportError:
    print("ERROR: pip install requests")
    sys.exit(1)

import io
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

DEFAULT_URL = "http://localhost:8000"


def check_matrices(base_url: str) -> bool:
    try:
        r = requests.get(f"{base_url}/api/admin/matrices", timeout=10)
        if r.status_code != 200:
            print(f"  ✗ /api/admin/matrices → HTTP {r.status_code}")
            return False
        data = r.json()
        loaded = data.get("matrices_cargadas", [])
        if not loaded:
            print("  ✗ No hay matrices cargadas.")
            print("    Ejecutar: python scripts/load_route_matrices.py --dir ./matrices")
            return False
        print(f"  ✓ Matrices cargadas: {', '.join(loaded)}")
        for k, v in data.get("detalle", {}).items():
            print(f"    {k}: {v['aeropuertos']} aeropuertos, {v['rutas']} rutas")
        cfg = data.get("config", {})
        if cfg:
            print(f"  Multiplicador FIRST: {cfg.get('first_class_multiplier')}")
            print(f"  max_stops: {cfg.get('max_stops')}")
        return True
    except Exception as exc:
        print(f"  ✗ Error: {exc}")
        return False


def sample_route(base_url: str, origin: str, destination: str, dep_date: str):
    print(f"\n[3] Ruta de prueba: {origin} → {destination} ({dep_date})")
    for criteria in ("price", "time"):
        try:
            r = requests.get(
                f"{base_url}/api/flights/routes",
                params={
                    "origin": origin,
                    "destination": destination,
                    "departure_date": dep_date,
                    "passengers": 1,
                    "seat_class": "ECONOMY",
                    "criteria": criteria,
                    "graph_source": "matrix",
                },
                timeout=15,
            )
            if r.status_code != 200:
                print(f"  ✗ [{criteria}] HTTP {r.status_code}: {r.text[:200]}")
                continue
            data = r.json()
            total_c = data.get("total_rutas_costo", "?")
            total_t = data.get("total_rutas_tiempo", "?")
            print(f"  [{criteria}] Rutas encontradas: {total_c} por costo, {total_t} por tiempo")
            for label, key in [("Mejor por costo", "mejor_por_costo"),
                                ("Mejor por tiempo", "mejor_por_tiempo")]:
                best = data.get(key)
                if best:
                    seq = " → ".join(best.get("sequence", []))
                    cost = best.get("total_cost")
                    time_ = best.get("total_time")
                    cost_str = f"${cost}" if cost is not None else "No disponible"
                    time_str = f"{time_} h" if time_ is not None else "No disponible"
                    print(f"    {label}: {seq}")
                    print(f"      Costo: {cost_str} | Tiempo: {time_str} | "
                          f"Escalas: {best.get('stops')} | "
                          f"Tipo: {best.get('direct_or_connecting', '?')} | "
                          f"Reservable: {best.get('bookable', False)}")
        except Exception as exc:
            print(f"  ✗ [{criteria}] Error: {exc}")


def sample_tsp(base_url: str, airports: str):
    print(f"\n[4] TSP de prueba: {airports}")
    for criteria in ("cost", "time"):
        try:
            r = requests.get(
                f"{base_url}/api/flights/tsp",
                params={"airports": airports, "graph_source": "matrix", "criteria": criteria},
                timeout=15,
            )
            if r.status_code != 200:
                print(f"  ✗ [{criteria}] HTTP {r.status_code}: {r.text[:200]}")
                continue
            data = r.json()
            feasible = data.get("feasible", "?")
            if feasible:
                seq = " → ".join(data.get("secuencia_iata", []))
                print(f"  [{criteria}] FACTIBLE: {seq} → (regreso)")
                print(f"    Peso total: {data.get('peso_total')} | Método: {data.get('metodo')}")
            else:
                print(f"  [{criteria}] INFACTIBLE: {data.get('mensaje', 'sin tour posible')}")
            if data.get("advertencia"):
                print(f"    ⚠ {data['advertencia']}")
        except Exception as exc:
            print(f"  ✗ [{criteria}] Error: {exc}")


def main():
    parser = argparse.ArgumentParser(description="Verifica el estado de las matrices de ruteo")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--params", default=None,
                        help="Archivo de parámetros (./matrices_parametros) – solo se usa para mostrar el contexto")
    parser.add_argument("--route", nargs=2, metavar=("ORIGIN", "DEST"),
                        default=["ATL", "PAR"],
                        help="Ruta de prueba (default: ATL PAR)")
    parser.add_argument("--date", default="2026-05-01",
                        help="Fecha de prueba (default: 2026-05-01)")
    parser.add_argument("--tsp", default="ATL,PEK,FRA",
                        help="Aeropuertos para TSP de prueba (default: ATL,PEK,FRA)")
    args = parser.parse_args()

    if args.params:
        print(f"  Usando configuración desde: {args.params}")

    print("=" * 60)
    print("  VERIFICADOR DE MATRICES – AEROLÍNEAS PAVÓN")
    print("=" * 60)

    print(f"\n[1] Verificando backend en {args.url}...")
    try:
        r = requests.get(f"{args.url}/api/health", timeout=5)
        data = r.json()
        online = data.get("nodo1_postgresql_principal", {}).get("online", False)
        print(f"  {'✓' if online else '✗'} Backend {'disponible' if online else 'no disponible'}")
        if not online:
            sys.exit(1)
    except Exception as exc:
        print(f"  ✗ No se puede conectar: {exc}")
        sys.exit(1)

    print(f"\n[2] Estado de matrices cargadas...")
    ok = check_matrices(args.url)
    if not ok:
        sys.exit(1)

    sample_route(args.url, args.route[0], args.route[1], args.date)
    sample_tsp(args.url, args.tsp)

    print(f"\n{'=' * 60}")
    print(f"  Documentacion: {args.url}/api/docs")
    print(f"  Estado matrices: {args.url}/api/admin/matrices")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()

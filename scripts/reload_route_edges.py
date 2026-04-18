#!/usr/bin/env python3
"""
Verificación de rutas Dijkstra/TSP – Aerolíneas Pavón

Valida que el grafo de vuelos cargado en la base de datos permite encontrar
rutas entre los pares de prueba estándar. Útil después de cargar un dataset
o para confirmar conectividad antes de la defensa.

NOTA: Este script verifica rutas consultando el endpoint /api/flights/routes.
NO reconstruye ni persiste datos del grafo en la base de datos; el grafo se
deriva en tiempo de ejecución directamente de los vuelos almacenados.
Para reconstruir los datos, carga el dataset: python scripts/load_dataset.py

Uso:
    python scripts/reload_route_edges.py
    python scripts/reload_route_edges.py --url http://localhost:8000
    python scripts/reload_route_edges.py --sample-routes
    python scripts/reload_route_edges.py --tsp
"""
import argparse
import json
import sys
import time

try:
    import requests
except ImportError:
    print("ERROR: pip install requests")
    sys.exit(1)

DEFAULT_URL = "http://localhost:8000"

SAMPLE_ROUTES = [
    ("ATL", "DFW", "2026-04-20", "ECONOMY", "price"),
    ("ATL", "LAX", "2026-04-20", "ECONOMY", "price"),
    ("CCS", "BOG", "2026-04-20", "ECONOMY", "price"),
    ("MAD", "LAX", "2026-04-20", "BUSINESS", "time"),
]

TSP_EXAMPLES = [
    "ATL,DFW,LAX",
    "CCS,BOG,LIM,SCL,EZE",
    "MAD,FRA,AMS,LON,PAR",
]


def check_backend(base_url):
    try:
        r = requests.get(f"{base_url}/api/health", timeout=5)
        return r.json().get("nodo1_postgresql_principal", {}).get("online", False)
    except Exception:
        return False


def test_dijkstra(base_url, origin, destination, dep_date, seat_class, criteria):
    try:
        r = requests.get(f"{base_url}/api/flights/routes", params={
            "origin": origin,
            "destination": destination,
            "departure_date": dep_date,
            "seat_class": seat_class,
            "criteria": criteria,
            "passengers": 1,
        }, timeout=30)
        if r.status_code == 200:
            data = r.json()
            rutas = data.get("rutas", [])
            if rutas:
                best = rutas[0]
                escalas = best.get("escalas", 0)
                precio = best.get("precio_total", 0)
                duracion = best.get("duracion_total_minutos", 0)
                print(f"  ✓ {origin} → {destination}: {len(rutas)} ruta(s) | "
                      f"Mejor: ${precio:.0f} | {duracion}min | {escalas} escala(s)")
            else:
                print(f"  ⚠ {origin} → {destination}: sin rutas disponibles para {dep_date}")
        else:
            print(f"  ✗ {origin} → {destination}: HTTP {r.status_code}")
    except Exception as e:
        print(f"  ✗ Error: {e}")


def test_tsp(base_url, airports_str):
    try:
        r = requests.get(f"{base_url}/api/flights/tsp", params={"airports": airports_str}, timeout=30)
        if r.status_code == 200:
            data = r.json()
            secuencia = " → ".join(data.get("secuencia_iata", []))
            dist = data.get("distancia_total_km", 0)
            print(f"  ✓ TSP [{airports_str}] → {secuencia} ({dist:,.0f} km)")
        else:
            print(f"  ✗ TSP {airports_str}: HTTP {r.status_code}")
    except Exception as e:
        print(f"  ✗ Error: {e}")


def show_dataset_stats(base_url):
    try:
        r = requests.get(f"{base_url}/api/admin/dataset/metrics", timeout=30)
        if r.status_code == 200:
            data = r.json()
            resumen = data.get("resumen", {})
            fuente = data.get("fuente_datos", {})
            print(f"\n  Dataset:")
            print(f"  → Vuelos totales:   {resumen.get('total_vuelos', 0):,}")
            print(f"  → Aeropuertos:      {resumen.get('origenes_distintos', 0)} origen | "
                  f"{resumen.get('destinos_distintos', 0)} destino")
            print(f"  → Fuente:           {fuente.get('tipo', 'DESCONOCIDO')}")
            print(f"  → CSV (PA%):        {fuente.get('vuelos_dataset_csv', 0):,}")
            print(f"  → Seed (AP%):       {fuente.get('vuelos_seed_demo', 0):,}")
            if fuente.get("vuelos_seed_demo", 0) > 0:
                print(f"  ⚠  Hay datos de seed mezclados con el dataset real.")
                print(f"     Para limpiar: python scripts/reset_hard.py → luego load_dataset.py")
    except Exception as e:
        print(f"  ✗ Error: {e}")


def main():
    parser = argparse.ArgumentParser(description="Verifica conectividad de rutas y Dijkstra/TSP")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--sample-routes", action="store_true", help="Muestra rutas Dijkstra de ejemplo")
    parser.add_argument("--tsp", action="store_true", help="Muestra ejemplos de TSP")
    args = parser.parse_args()

    print("=" * 60)
    print("  VERIFICACIÓN DE RUTAS DIJKSTRA/TSP – AEROLÍNEAS PAVÓN")
    print("=" * 60)

    print("\n[1] Verificando backend...")
    if not check_backend(args.url):
        print("  ✗ Backend no disponible.")
        sys.exit(1)
    print("  ✓ Backend disponible")

    print("\n[2] Estado del dataset...")
    show_dataset_stats(args.url)

    print("\n[3] Verificando rutas Dijkstra (muestra)...")
    for origin, dest, dep, cls, crit in SAMPLE_ROUTES:
        test_dijkstra(args.url, origin, dest, dep, cls, crit)

    if args.tsp:
        print("\n[4] Verificando TSP...")
        for airports in TSP_EXAMPLES:
            test_tsp(args.url, airports)

    print("\n" + "=" * 60)
    print("  ✓ VERIFICACIÓN DE RUTAS COMPLETADA")
    print(f"  Rutas disponibles en: {args.url}/api/docs")
    print("=" * 60)


if __name__ == "__main__":
    main()

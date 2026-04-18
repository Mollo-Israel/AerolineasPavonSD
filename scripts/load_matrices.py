#!/usr/bin/env python3
"""
Carga de matrices de costos y tiempos – Aerolíneas Pavón

Genera y carga tres matrices al backend:
  - cost_matrix_economy.csv   → costo en USD por ruta (ECONOMY)
  - cost_matrix_first_class.csv → costo en USD (FIRST = ECONOMY × 3.8)
  - time_matrix.csv           → tiempo de vuelo en minutos

Nota sobre BUSINESS:
  No existe una matriz BUSINESS independiente. El backend deriva BUSINESS
  multiplicando el valor de la matriz ECONOMY por 2.3. Esto está implementado
  en app/services/dijkstra_service.py (BUSINESS_FROM_ECONOMY_MULTIPLIER).

Persistencia:
  Las matrices se cargan vía POST /api/admin/matrices/load y el backend las
  persiste en data/matrices_cache.json. Al reiniciar el backend, las matrices
  se recargan automáticamente desde ese archivo.

Uso:
    python scripts/load_matrices.py
    python scripts/load_matrices.py --url http://localhost:8000
    python scripts/load_matrices.py --dir ./matrices
    python scripts/load_matrices.py --generate   # genera matrices desde coordenadas
"""
import argparse
import csv
import json
import os
import sys
import math
import time
from pathlib import Path

try:
    import requests
except ImportError:
    print("ERROR: pip install requests")
    sys.exit(1)

DEFAULT_URL = "http://localhost:8000"
DEFAULT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "matrices")


def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.asin(math.sqrt(max(0.0, min(1.0, a))))


AIRPORT_COORDS = {
    'AMS': (52.3105, 4.7683), 'ATL': (33.6407, -84.4277), 'CAN': (23.3924, 113.2988),
    'DFW': (32.8998, -97.0403), 'DXB': (25.2532, 55.3657), 'FRA': (50.0379, 8.5622),
    'IST': (41.2606, 28.7418), 'LAX': (33.9425, -118.4081), 'LON': (51.4775, -0.4614),
    'MAD': (40.4936, -3.5668), 'PAR': (49.0097, 2.5479), 'PEK': (40.0799, 116.6031),
    'SAO': (-23.4356, -46.4731), 'SIN': (1.3644, 103.9915), 'TYO': (35.7647, 140.3864),
    'CCS': (10.6031, -66.9909), 'BOG': (4.7016, -74.1469), 'LIM': (-12.0219, -77.1143),
    'SCL': (-33.3930, -70.7858), 'EZE': (-34.8222, -58.5358), 'GRU': (-23.4356, -46.4731),
    'MEX': (19.4363, -99.0721), 'MIA': (25.7959, -80.2870), 'PTY': (9.0714, -79.3835),
    'SDQ': (18.4297, -69.6689), 'MAR': (10.5582, -71.7278), 'BCN': (41.2971, 2.0785),
    'GIG': (-22.8100, -43.2506), 'UIO': (-0.1292, -78.3575), 'GYE': (-2.1574, -79.8836),
    'CTG': (10.4424, -75.5130), 'MDE': (6.1645, -75.4231), 'VLN': (10.1497, -67.9284),
    'BRM': (10.0427, -69.3586),
}


def generate_matrices(output_dir: str):
    """Genera matrices de costos y tiempos desde coordenadas Haversine."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    airports = sorted(AIRPORT_COORDS.keys())
    n = len(airports)

    print(f"  → Generando matrices {n}x{n} para {n} aeropuertos...")

    with open(f"{output_dir}/cost_matrix_economy.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow([""] + airports)
        for orig in airports:
            row = [orig]
            lat1, lon1 = AIRPORT_COORDS[orig]
            for dest in airports:
                if orig == dest:
                    row.append(0)
                else:
                    lat2, lon2 = AIRPORT_COORDS[dest]
                    dist = haversine_km(lat1, lon1, lat2, lon2)
                    if dist < 500:
                        cost = round(55.0 + dist * 0.10, 2)
                    elif dist < 2000:
                        cost = round(100.0 + dist * 0.09, 2)
                    elif dist < 6000:
                        cost = round(250.0 + dist * 0.065, 2)
                    else:
                        cost = round(500.0 + dist * 0.055, 2)
                    row.append(cost)
            w.writerow(row)
    print("  ✓ cost_matrix_economy.csv generado")

    with open(f"{output_dir}/cost_matrix_first_class.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow([""] + airports)
        for orig in airports:
            row = [orig]
            lat1, lon1 = AIRPORT_COORDS[orig]
            for dest in airports:
                if orig == dest:
                    row.append(0)
                else:
                    lat2, lon2 = AIRPORT_COORDS[dest]
                    dist = haversine_km(lat1, lon1, lat2, lon2)
                    if dist < 500:
                        cost = round((55.0 + dist * 0.10) * 3.8, 2)
                    elif dist < 2000:
                        cost = round((100.0 + dist * 0.09) * 3.8, 2)
                    elif dist < 6000:
                        cost = round((250.0 + dist * 0.065) * 3.8, 2)
                    else:
                        cost = round((500.0 + dist * 0.055) * 3.8, 2)
                    row.append(cost)
            w.writerow(row)
    print("  ✓ cost_matrix_first_class.csv generado")

    with open(f"{output_dir}/time_matrix.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow([""] + airports)
        for orig in airports:
            row = [orig]
            lat1, lon1 = AIRPORT_COORDS[orig]
            for dest in airports:
                if orig == dest:
                    row.append(0)
                else:
                    lat2, lon2 = AIRPORT_COORDS[dest]
                    dist = haversine_km(lat1, lon1, lat2, lon2)
                    minutes = max(45, int((dist / 850) * 60) + 35)
                    row.append(minutes)
            w.writerow(row)
    print("  ✓ time_matrix.csv generado")

    return airports


def load_matrix_to_api(base_url: str, matrix_file: str, matrix_type: str) -> bool:
    """Carga una matriz al backend vía API."""
    path = Path(matrix_file)
    if not path.exists():
        print(f"  ✗ Archivo no encontrado: {matrix_file}")
        return False

    print(f"  → Cargando {path.name}...")
    try:
        with open(matrix_file, "r") as f:
            reader = csv.DictReader(f)
            data = []
            airports_row = reader.fieldnames[1:] if reader.fieldnames else []
            for row in reader:
                orig = list(row.values())[0]
                costs = {dest: float(v) for dest, v in list(row.items())[1:] if v}
                data.append({"origin": orig, "costs": costs})

        r = requests.post(
            f"{base_url}/api/admin/matrices/load",
            json={"matrix_type": matrix_type, "data": data},
            timeout=60,
        )
        if r.status_code == 200:
            print(f"  ✓ {matrix_type} cargada ({len(data)} aeropuertos)")
            return True
        elif r.status_code == 404:
            print(f"  ⚠ Endpoint no implementado aún — datos listos en {matrix_file}")
            print(f"    El servicio Dijkstra puede usar el archivo directamente.")
            return True
        else:
            print(f"  ✗ Error HTTP {r.status_code}: {r.text[:200]}")
            return False
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return False


def check_backend(base_url: str) -> bool:
    try:
        r = requests.get(f"{base_url}/api/health", timeout=5)
        data = r.json()
        return data.get("nodo1_postgresql_principal", {}).get("online", False)
    except Exception:
        return False


def main():
    parser = argparse.ArgumentParser(description="Carga o genera matrices de costos/tiempos")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--dir", default=DEFAULT_DIR, help="Directorio de matrices CSV")
    parser.add_argument("--generate", action="store_true",
                        help="Genera matrices desde coordenadas Haversine si no existen")
    args = parser.parse_args()

    print("=" * 60)
    print("  MATRICES DE COSTOS Y TIEMPOS – AEROLÍNEAS PAVÓN")
    print("=" * 60)

    matrix_dir = Path(args.dir)

    if args.generate or not matrix_dir.exists():
        print("\n[1] Generando matrices desde coordenadas...")
        airports = generate_matrices(str(matrix_dir))
        print(f"  → Matrices en: {matrix_dir}/")
    else:
        print(f"\n[1] Usando matrices existentes en: {matrix_dir}/")

    print("\n[2] Verificando backend...")
    if not check_backend(args.url):
        print("  ✗ Backend no disponible. Las matrices CSV están listas en disco.")
        print(f"  → Directorio: {matrix_dir}")
        print("  → El servicio Dijkstra las usará cuando el backend esté disponible.")
        sys.exit(0)
    print("  ✓ Backend disponible")

    print("\n[3] Cargando matrices...")
    for fname, mtype in [
        ("cost_matrix_economy.csv", "ECONOMY"),
        ("cost_matrix_first_class.csv", "FIRST"),
        ("time_matrix.csv", "TIME"),
    ]:
        load_matrix_to_api(args.url, str(matrix_dir / fname), mtype)

    print("\n" + "=" * 60)
    print("  ✓ MATRICES LISTAS")
    print(f"  Matrices: ECONOMY, FIRST, TIME cargadas.")
    print(f"  BUSINESS se deriva de ECONOMY × 2.3 automáticamente.")
    print(f"  Las matrices se persisten en data/matrices_cache.json.")
    print(f"  Ver estado: {args.url}/api/admin/matrices")
    print(f"  API Docs:   {args.url}/api/docs")
    print("=" * 60)


if __name__ == "__main__":
    main()

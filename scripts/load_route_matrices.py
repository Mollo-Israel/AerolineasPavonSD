#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Carga de matrices de ruteo desde parámetros configurables - Aerolíneas Pavón.

Flujo oficial:
    python scripts/load_route_matrices.py --params ./matrices_parametros

El archivo ./matrices_parametros es un JSON sin extensión en la raíz del proyecto:
    {
      "economy_csv": "matrices/cost_matrix_economy.csv",
      "time_csv":    "matrices/time_matrix.csv",
      "first_class_multiplier": 1.7,
      "max_stops": 4,
      "max_results": 50
    }

Flujo alternativo (compatibilidad hacia atrás):
    python scripts/load_route_matrices.py --dir ./matrices
    python scripts/load_route_matrices.py --dir ./matrices --multiplier 1.7 --max-stops 3

Auto-detección (sin argumentos):
    Busca ./matrices_parametros (JSON) → ./matrices (directorio) → error.
"""
import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

try:
    import requests
except ImportError:
    print("ERROR: pip install requests")
    sys.exit(1)

# Force UTF-8 output on Windows
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

DEFAULT_URL = "http://localhost:8000"


# ── Descubrimiento de archivos ──────────────────────────────────────────────

def discover_csvs(directory: str):
    """
    Busca cost_matrix_economy, time_matrix y opcionalmente first_class en el directorio.
    Infiere el multiplicador del nombre del archivo first_class si existe.
    Retorna (economy_path, time_path, first_path_or_None, inferred_multiplier_or_None).
    """
    d = Path(directory)
    if not d.exists():
        return None, None, None, None

    files = {f.name.lower(): f for f in d.iterdir() if f.suffix == ".csv"}

    economy_path = None
    time_path = None
    first_path = None
    inferred_mult = None

    for name, path in files.items():
        if "economy" in name and "cost" in name:
            economy_path = path
        elif "time" in name:
            time_path = path
        elif "first" in name or "primera" in name:
            first_path = path
            # infer multiplier from filename, e.g. "cost_matrix_first_class_1_7.csv" → 1.7
            m = re.search(r"(\d+)[_](\d+)", name)
            if m:
                inferred_mult = float(f"{m.group(1)}.{m.group(2)}")

    return economy_path, time_path, first_path, inferred_mult


def parse_json_params(json_path: str):
    """
    Parsea un archivo JSON de parámetros (con o sin extensión .json).
    Retorna: (economy_csv, time_csv, first_class_csv, multiplier, max_stops, max_results)
    """
    with open(json_path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    return (
        data.get("economy_csv"),
        data.get("time_csv"),
        data.get("first_class_csv"),
        data.get("first_class_multiplier"),
        data.get("max_stops", 4),
        data.get("max_results", 50),
    )


# ── Lectura y validación de CSV ─────────────────────────────────────────────

def read_csv_matrix(csv_path) -> dict:
    """Lee un CSV de matriz y devuelve {origin: {dest: value}}. Blancos → omitidos."""
    matrix = {}
    with open(csv_path, "r", encoding="utf-8") as fh:
        reader = csv.reader(fh)
        header = []
        # Salta filas vacias hasta encontrar la cabecera real (algunos CSVs
        # llevan 1-2 lineas en blanco al inicio).
        for row in reader:
            if any(cell.strip() for cell in row):
                header = row
                break
        col_airports = [h.strip().upper() for h in header[1:] if h.strip()]
        for row in reader:
            if not row:
                continue
            origin = row[0].strip().upper()
            if not origin:
                continue
            costs = {}
            for i, val in enumerate(row[1:]):
                if i >= len(col_airports):
                    break
                dest = col_airports[i]
                v = val.strip()
                if v and v != "0" and origin != dest:
                    try:
                        fv = float(v)
                        if fv > 0:
                            costs[dest] = fv
                    except ValueError:
                        pass
            matrix[origin] = costs
    return matrix


def validate_matrix(matrix: dict, label: str) -> list:
    """Devuelve lista de advertencias encontradas en la matriz."""
    warnings = []
    airports = set(matrix.keys())
    for origin, dests in matrix.items():
        for dest in dests:
            if dest not in airports:
                warnings.append(f"{label}: destino '{dest}' no existe como origen")
    return warnings


def airport_sets_match(m1: dict, m2: dict, label1: str, label2: str) -> list:
    """Advierte si los conjuntos de aeropuertos difieren entre dos matrices."""
    s1, s2 = set(m1.keys()), set(m2.keys())
    issues = []
    only_in_1 = s1 - s2
    only_in_2 = s2 - s1
    if only_in_1:
        issues.append(f"  Solo en {label1}: {sorted(only_in_1)}")
    if only_in_2:
        issues.append(f"  Solo en {label2}: {sorted(only_in_2)}")
    return issues


def derive_first_from_economy(economy: dict, multiplier: float) -> dict:
    """Deriva la matriz FIRST multiplicando ECONOMY × multiplier."""
    return {
        origin: {dest: round(cost * multiplier, 2) for dest, cost in dests.items()}
        for origin, dests in economy.items()
    }


# ── Carga al backend ────────────────────────────────────────────────────────

def post_matrix(base_url: str, matrix: dict, matrix_type: str) -> bool:
    """Serializa la matriz y la envía al endpoint de carga."""
    data = [
        {"origin": origin, "costs": dests}
        for origin, dests in matrix.items()
    ]
    try:
        r = requests.post(
            f"{base_url}/api/admin/matrices/load",
            json={"matrix_type": matrix_type, "data": data},
            timeout=60,
        )
        if r.status_code == 200:
            result = r.json()
            print(f"  ✓ {matrix_type}: {result.get('aeropuertos')} aeropuertos, "
                  f"{result.get('rutas')} rutas cargadas")
            return True
        else:
            print(f"  ✗ {matrix_type}: HTTP {r.status_code} – {r.text[:200]}")
            return False
    except Exception as exc:
        print(f"  ✗ {matrix_type}: {exc}")
        return False


def post_config(base_url: str, multiplier: float, max_stops: int, max_results: int = 50) -> bool:
    """Envía la configuración de matrices al backend."""
    try:
        r = requests.post(
            f"{base_url}/api/admin/matrices/config",
            json={
                "first_class_multiplier": multiplier,
                "max_stops": max_stops,
                "max_results": max_results,
            },
            timeout=10,
        )
        if r.status_code == 200:
            print(f"  ✓ Config: multiplicador={multiplier}, max_stops={max_stops}, max_results={max_results}")
            return True
        elif r.status_code == 404:
            print(f"  ~ Config: endpoint no disponible (multiplier={multiplier} usado localmente)")
            return True
        else:
            print(f"  ~ Config: HTTP {r.status_code} – {r.text[:100]}")
            return True
    except Exception as exc:
        print(f"  ~ Config: no se pudo persistir ({exc}) – usando valores por defecto")
        return True


def check_backend(base_url: str) -> bool:
    try:
        r = requests.get(f"{base_url}/api/health", timeout=5)
        data = r.json()
        return data.get("nodo1_postgresql_principal", {}).get("online", False)
    except Exception:
        return False


# ── Main ────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Carga matrices de ruteo desde CSVs al backend de Aerolíneas Pavón"
    )
    parser.add_argument(
        "--params",
        help="Archivo JSON de parámetros o directorio con CSVs",
    )
    parser.add_argument(
        "--dir",
        help="Directorio con los CSVs (alternativa a --params)",
    )
    parser.add_argument(
        "--multiplier",
        type=float,
        default=None,
        help="Multiplicador FIRST = ECONOMY × multiplier (sobreescribe el inferido del nombre)",
    )
    parser.add_argument(
        "--max-stops",
        type=int,
        default=4,
        dest="max_stops",
        help="Escalas máximas para Dijkstra/TSP (default: 4)",
    )
    parser.add_argument(
        "--url",
        default=DEFAULT_URL,
        help=f"URL base del backend (default: {DEFAULT_URL})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validar CSVs sin cargar al backend",
    )
    args = parser.parse_args()

    print("=" * 62)
    print("  CARGA DE MATRICES DE RUTEO – AEROLÍNEAS PAVÓN")
    print("=" * 62)

    # ── Resolver rutas a los CSVs ───────────────────────────────────────────
    economy_path = time_path = first_path = None
    inferred_mult = None
    max_stops = args.max_stops
    max_results = 50  # default; overridden by params file or CLI

    if args.params:
        p = Path(args.params)
        if p.is_file():
            print(f"\n[1] Leyendo parámetros desde: {p}")
            eco_str, time_str, first_str, json_mult, json_stops, json_results = parse_json_params(str(p))
            base = p.parent
            economy_path = base / eco_str if eco_str else None
            time_path    = base / time_str if time_str else None
            first_path   = (base / first_str) if first_str else None
            if json_mult is not None:
                inferred_mult = json_mult
            max_stops = json_stops
            max_results = json_results
        elif p.is_dir():
            print(f"\n[1] Descubriendo CSVs en directorio: {p}")
            economy_path, time_path, first_path, inferred_mult = discover_csvs(str(p))
        else:
            print(f"\n✗ '{args.params}' no existe.")
            sys.exit(1)
    elif args.dir:
        print(f"\n[1] Descubriendo CSVs en directorio: {args.dir}")
        economy_path, time_path, first_path, inferred_mult = discover_csvs(args.dir)
    else:
        # Auto-detección: JSON params file primero, luego directorio
        resolved = False
        for candidate in ["./matrices_parametros", "./matrices_parametros.json"]:
            p = Path(candidate)
            if p.is_file():
                try:
                    eco_str, time_str, first_str, json_mult, json_stops, json_results = parse_json_params(str(p))
                    base = p.parent
                    economy_path = base / eco_str if eco_str else None
                    time_path    = base / time_str if time_str else None
                    first_path   = (base / first_str) if first_str else None
                    if json_mult is not None:
                        inferred_mult = json_mult
                    max_stops = json_stops
                    max_results = json_results
                    print(f"\n[1] Auto-detectado archivo de parámetros: {p}")
                    resolved = True
                    break
                except Exception as exc:
                    print(f"  ⚠ No se pudo parsear {p}: {exc}")

        if not resolved:
            for candidate in ["./matrices"]:
                p = Path(candidate)
                if p.is_dir():
                    economy_path, time_path, first_path, inferred_mult = discover_csvs(str(p))
                    if economy_path:
                        print(f"\n[1] Auto-detectado directorio: {p}")
                        resolved = True
                        break

        if not resolved or not economy_path:
            print("\n✗ No se encontró ninguna fuente de matrices.")
            print("  Flujo oficial:    python scripts/load_route_matrices.py --params ./matrices_parametros")
            print("  Flujo alternativo: python scripts/load_route_matrices.py --dir ./matrices")
            sys.exit(1)

    # Multiplicador final: CLI > JSON > inferido > default
    multiplier = args.multiplier or inferred_mult or 1.7

    # ── Verificar archivos ──────────────────────────────────────────────────
    print(f"\n[2] Verificando archivos:")
    ok = True
    for label, path in [("ECONOMY", economy_path), ("TIME", time_path)]:
        if path and Path(path).exists():
            print(f"  ✓ {label}: {path}")
        else:
            print(f"  ✗ {label}: no encontrado")
            ok = False
    if first_path and Path(first_path).exists():
        print(f"  ✓ FIRST (CSV): {first_path}")
    else:
        print(f"  ~ FIRST: se derivará de ECONOMY × {multiplier}")

    if not ok:
        print("\n✗ Archivos obligatorios no encontrados. Abortando.")
        sys.exit(1)

    # ── Leer matrices ───────────────────────────────────────────────────────
    print(f"\n[3] Leyendo matrices...")
    economy_matrix = read_csv_matrix(economy_path)
    time_matrix    = read_csv_matrix(time_path)

    if first_path and Path(first_path).exists():
        first_matrix = read_csv_matrix(first_path)
        print(f"  ✓ FIRST leída desde CSV")
    else:
        first_matrix = derive_first_from_economy(economy_matrix, multiplier)
        print(f"  ✓ FIRST derivada: ECONOMY × {multiplier}")

    airports_eco  = sorted(economy_matrix.keys())
    airports_time = sorted(time_matrix.keys())
    print(f"  Aeropuertos ECONOMY: {len(airports_eco)}")
    print(f"  Aeropuertos TIME:    {len(airports_time)}")
    print(f"  Aeropuertos FIRST:   {len(first_matrix)}")

    # ── Validación ──────────────────────────────────────────────────────────
    print(f"\n[4] Validando matrices...")
    issues = []
    issues += validate_matrix(economy_matrix, "ECONOMY")
    issues += validate_matrix(time_matrix, "TIME")
    issues += airport_sets_match(economy_matrix, time_matrix, "ECONOMY", "TIME")

    if issues:
        print(f"  ⚠ {len(issues)} advertencia(s):")
        for w in issues[:10]:
            print(f"    {w}")
        if len(issues) > 10:
            print(f"    ... y {len(issues) - 10} más")
    else:
        print(f"  ✓ Sin inconsistencias detectadas")

    # Muestra de rutas detectadas
    sample_routes = [
        f"{o}→{d}" for o, dests in list(economy_matrix.items())[:3]
        for d in list(dests.keys())[:2]
    ]
    print(f"  Rutas de muestra (ECONOMY): {', '.join(sample_routes[:6])}")

    if args.dry_run:
        print("\n[DRY-RUN] Validación completa. No se cargó al backend.")
        sys.exit(0)

    # ── Verificar backend ───────────────────────────────────────────────────
    print(f"\n[5] Verificando backend en {args.url}...")
    if not check_backend(args.url):
        print(f"  ✗ Backend no disponible en {args.url}")
        print(f"  → Matrices validadas, listas para cargar cuando el backend esté activo.")
        sys.exit(1)
    print(f"  ✓ Backend disponible")

    # ── Cargar matrices ─────────────────────────────────────────────────────
    print(f"\n[6] Cargando matrices al backend...")
    ok_eco   = post_matrix(args.url, economy_matrix, "ECONOMY")
    ok_first = post_matrix(args.url, first_matrix,  "FIRST")
    ok_time  = post_matrix(args.url, time_matrix,   "TIME")

    # ── Configurar parámetros ───────────────────────────────────────────────
    print(f"\n[7] Configurando parámetros de ruteo...")
    post_config(args.url, multiplier, max_stops, max_results)

    # ── Resumen ─────────────────────────────────────────────────────────────
    loaded = sum([ok_eco, ok_first, ok_time])
    print(f"\n{'=' * 62}")
    if loaded == 3:
        print(f"  ✓ MATRICES LISTAS ({loaded}/3 cargadas)")
    else:
        print(f"  ⚠ {loaded}/3 matrices cargadas")
    print(f"  Aeropuertos: {len(airports_eco)}")
    print(f"  ECONOMY: cargada desde CSV")
    print(f"  FIRST:   {'cargada desde CSV' if (first_path and Path(first_path).exists()) else f'derivada ECONOMY × {multiplier}'}")
    print(f"  TIME:    cargada desde CSV")
    print(f"  BUSINESS: NO tiene matriz — se deriva ECONOMY × 2.3 en Dijkstra")
    print(f"  max_stops:   {max_stops}")
    print(f"  max_results: {max_results}")
    print(f"")
    print(f"  Modo matriz activo en:")
    print(f"    GET /api/flights/routes?...&graph_source=matrix")
    print(f"    GET /api/flights/tsp?...&graph_source=matrix")
    print(f"  Estado:   {args.url}/api/admin/matrices")
    print(f"  Verificar: python scripts/check_route_matrices.py --params ./matrices_parametros")
    print(f"  Docs:     {args.url}/api/docs")
    print(f"{'=' * 62}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Regenera el dataset de 60.000 vuelos usando la matriz dispersa como fuente de
verdad de aristas permitidas (Aerolineas Pavon - Practica 3, defensa).

Entrada:
  - matrices/cost_matrix_economy_new.csv  (celdas vacias = ruta no permitida)

Salida:
  - "02 - Practica 3 Dataset Flights.csv" en la raiz del repo.
  - Mismo formato que el original:
        flight_date, flight_time, origin, destination, aircraft_id, status, gate
    (MM/DD/YY, H:MM, 3 letras, 1-50, estado, Gxx)

Politica:
  - Solo se generan (origen, destino) que existen en la matriz dispersa.
  - 60.000 filas distribuidas uniformemente entre las aristas permitidas.
  - Fechas: 03/25/26 .. 04/04/26 (11 dias) con ligera fuga a 04/05 para
    preservar el shape del dataset original.
  - Estados: 45,7% SCHEDULED + 6 estados a ~9,05% cada uno (replica original).
  - Gates: G1..G30 aleatorios.
  - aircraft_id: 1..50 aleatorios.
  - Determinista: random.Random(seed) para reproducibilidad.

Uso:
    python scripts/regenerate_flights_csv.py
    python scripts/regenerate_flights_csv.py --rows 60000 --seed 42
    python scripts/regenerate_flights_csv.py --matrix matrices/cost_matrix_economy_new.csv
"""
from __future__ import annotations

import argparse
import csv as csv_module
import random
import sys
from datetime import date, timedelta
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MATRIX = REPO_ROOT / "matrices" / "cost_matrix_economy_new.csv"
DEFAULT_OUTPUT = REPO_ROOT / "02 - Practica 3 Dataset Flights.csv"

STATUSES_WEIGHTS = [
    ("SCHEDULED", 27411),
    ("LANDED",     5484),
    ("IN_FLIGHT",  5447),
    ("DEPARTED",   5440),
    ("BOARDING",   5431),
    ("CANCELLED",  5422),
    ("DELAYED",    5365),
]

DATES_WEIGHTS = [
    (date(2026, 3, 25), 4955),
    (date(2026, 3, 26), 5664),
    (date(2026, 3, 27), 5457),
    (date(2026, 3, 28), 5355),
    (date(2026, 3, 29), 5346),
    (date(2026, 3, 30), 5398),
    (date(2026, 3, 31), 5557),
    (date(2026, 4,  1), 5435),
    (date(2026, 4,  2), 5382),
    (date(2026, 4,  3), 5410),
    (date(2026, 4,  4), 5508),
    (date(2026, 4,  5),  533),
]


def _load_allowed_edges(matrix_path: Path) -> list[tuple[str, str]]:
    """Lee la matriz dispersa y devuelve los pares (origen, destino) permitidos."""
    edges: list[tuple[str, str]] = []
    with matrix_path.open(encoding="utf-8") as f:
        reader = csv_module.reader(f)
        header = next(reader)
        airports = [a.strip().upper() for a in header[1:]]
        for row in reader:
            if not row or not row[0].strip():
                continue
            origin = row[0].strip().upper()
            for idx, cell in enumerate(row[1:]):
                dest = airports[idx]
                val = cell.strip()
                if not val:
                    continue
                try:
                    num = float(val)
                except ValueError:
                    continue
                if num <= 0:
                    continue
                if origin == dest:
                    continue
                edges.append((origin, dest))
    return edges


def _format_date(d: date) -> str:
    """MM/DD/YY (ej: 03/25/26). Preserva ceros a la izquierda en MM/DD."""
    return f"{d.month:02d}/{d.day:02d}/{d.year % 100:02d}"


def _format_time(hour: int, minute: int) -> str:
    """H:MM en el formato original (sin cero a la izquierda en la hora)."""
    return f"{hour}:{minute:02d}"


def generate(
    output_path: Path,
    edges: list[tuple[str, str]],
    n_rows: int,
    seed: int,
) -> None:
    rng = random.Random(seed)

    # Peso uniforme entre aristas: ~n_rows/len(edges) por arista.
    if not edges:
        print("ERROR: la matriz no contiene aristas permitidas", file=sys.stderr)
        sys.exit(2)

    statuses, status_weights = zip(*STATUSES_WEIGHTS)
    dates, date_weights = zip(*DATES_WEIGHTS)

    # Escribir preservando el shape del archivo original:
    # 5 lineas vacias iniciales + cabecera " flight_date, flight_time, ..."
    # luego filas "MM/DD/YY,H:MM,ORI,DST,ID,STATUS,Gxx".
    with output_path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(" \n" * 5)
        f.write(" flight_date, flight_time, origin, destination, aircraft_id, status, gate\n")

        # Reparto uniforme con barajado de las aristas para no agrupar todos los
        # vuelos de la misma ruta seguidos (simula el orden aleatorio del CSV).
        per_edge = n_rows // len(edges)
        remainder = n_rows - per_edge * len(edges)

        edge_counts: list[tuple[tuple[str, str], int]] = []
        for i, edge in enumerate(edges):
            count = per_edge + (1 if i < remainder else 0)
            edge_counts.append((edge, count))

        # Expand a lista plana y barajar
        flat: list[tuple[str, str]] = []
        for edge, count in edge_counts:
            flat.extend([edge] * count)
        rng.shuffle(flat)

        for (origin, dest) in flat:
            d = rng.choices(dates, weights=date_weights, k=1)[0]
            hour = rng.randint(0, 23)
            minute = rng.randint(0, 59)
            aircraft_id = rng.randint(1, 50)
            status = rng.choices(statuses, weights=status_weights, k=1)[0]
            gate = f"G{rng.randint(1, 30)}"

            f.write(
                f"{_format_date(d)},{_format_time(hour, minute)},"
                f"{origin},{dest},{aircraft_id},{status},{gate}\n"
            )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--matrix", default=str(DEFAULT_MATRIX),
                    help="Ruta a la matriz dispersa de origen-destino")
    ap.add_argument("--output", default=str(DEFAULT_OUTPUT),
                    help="Ruta al CSV de salida (60k filas)")
    ap.add_argument("--rows", type=int, default=60000,
                    help="Numero total de vuelos a generar (default: 60000)")
    ap.add_argument("--seed", type=int, default=42,
                    help="Seed para reproducibilidad (default: 42)")
    args = ap.parse_args()

    matrix_path = Path(args.matrix)
    output_path = Path(args.output)

    if not matrix_path.exists():
        print(f"ERROR: no se encontro la matriz en {matrix_path}", file=sys.stderr)
        return 1

    edges = _load_allowed_edges(matrix_path)
    print(f"[..] Aristas permitidas en la matriz: {len(edges)}")
    origins = sorted({e[0] for e in edges})
    dests = sorted({e[1] for e in edges})
    print(f"[..] Aeropuertos origen:  {len(origins)} -> {','.join(origins)}")
    print(f"[..] Aeropuertos destino: {len(dests)} -> {','.join(dests)}")

    generate(output_path, edges, args.rows, args.seed)

    # Verificacion rapida
    with output_path.open(encoding="utf-8") as f:
        lines = f.readlines()
    # 5 blank + 1 header + data
    data_lines = len(lines) - 6
    print(f"[OK] CSV generado en {output_path}")
    print(f"[OK] Filas de datos: {data_lines} (esperado: {args.rows})")
    if data_lines != args.rows:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

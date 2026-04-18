#!/usr/bin/env python3
"""
Seeder idempotente de los 30.000 pasajeros – Aerolíneas Pavón (Fase B).

Lee `pasajeros_30k.csv` y carga la tabla `passengers` con ON CONFLICT DO NOTHING.
El archivo tiene columnas: id, nombre, primer_apellido, segundo_apellido, pasaporte.

Mapeo al esquema existente (no se modifica la tabla):
    document_type   = 'PASSPORT'
    document_number = pasaporte del CSV (verificado único en las 30k filas)
    first_name      = nombre
    last_name       = primer_apellido (+ " " + segundo_apellido si existe)
    email           = <nombre>.<primer_apellido><id>@pavon.test  (determinístico)
    nationality     = 'ES'  (dataset con nombres españoles)
    phone / birth_date = NULL

Uso:
    python scripts/seed_passengers.py
    python scripts/seed_passengers.py --dsn postgresql://.../aeropavon_nodo1
    python scripts/seed_passengers.py --csv pasajeros_30k.csv
"""
from __future__ import annotations

import argparse
import asyncio
import csv as csv_module
import os
import sys
import unicodedata
from pathlib import Path

try:
    import asyncpg  # type: ignore
except ImportError:
    print("ERROR: se requiere asyncpg (pip install asyncpg)")
    sys.exit(1)


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = REPO_ROOT / "pasajeros_30k.csv"
DEFAULT_DSN = os.environ.get(
    "PAX_DSN",
    "postgresql://aeropavon:aeropavon_secret@localhost:5432/aeropavon_nodo1",
)


def _slug(text: str) -> str:
    """Normaliza a ASCII minúsculas sin acentos para construir emails."""
    s = unicodedata.normalize("NFKD", text)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower()
    return "".join(c if c.isalnum() else "" for c in s) or "x"


def _rows_from_csv(path: Path) -> list[tuple]:
    rows: list[tuple] = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv_module.DictReader(f)
        for r in reader:
            try:
                pid = int(r["id"])
            except (ValueError, KeyError, TypeError):
                continue
            nombre = (r.get("nombre") or "").strip()
            ap1 = (r.get("primer_apellido") or "").strip()
            ap2 = (r.get("segundo_apellido") or "").strip()
            pas = (r.get("pasaporte") or "").strip()
            if not nombre or not ap1 or not pas:
                continue

            last_name = (ap1 + " " + ap2).strip()
            email = f"{_slug(nombre)}.{_slug(ap1)}{pid}@pavon.test"
            rows.append((
                pas,            # document_number
                "PASSPORT",     # document_type
                nombre,
                last_name,
                email,
                "ES",           # nationality
            ))
    return rows


INSERT_SQL = """
INSERT INTO passengers
    (document_number, document_type, first_name, last_name, email, nationality)
VALUES ($1, $2, $3, $4, $5, $6)
ON CONFLICT (document_type, document_number) DO NOTHING
"""


async def seed(dsn: str, csv_path: Path) -> int:
    if not csv_path.exists():
        print(f"ERROR: no se encontro el CSV en {csv_path}")
        return 1

    rows = _rows_from_csv(csv_path)
    print(f"[..] CSV parseado: {len(rows)} filas validas")

    conn = await asyncpg.connect(dsn)
    try:
        pre_count = await conn.fetchval("SELECT COUNT(*) FROM passengers")
        async with conn.transaction():
            await conn.executemany(INSERT_SQL, rows)
        post_count = await conn.fetchval("SELECT COUNT(*) FROM passengers")

        inserted = post_count - pre_count
        skipped = len(rows) - inserted
        print(f"[OK] passengers insertados: {inserted}")
        print(f"[OK] passengers ya existian (ON CONFLICT): {skipped}")
        print(f"[OK] passengers total en BD: {post_count}")

        # Muestra determinística
        sample = await conn.fetch(
            "SELECT document_number, first_name, last_name, email "
            "FROM passengers ORDER BY document_number LIMIT 3"
        )
        print("\n-- Muestra --")
        for r in sample:
            print(f"  {r['document_number']}  {r['first_name']} {r['last_name']}  <{r['email']}>")

        return 0 if post_count >= 30000 else 2
    finally:
        await conn.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dsn", default=DEFAULT_DSN, help="DSN de PostgreSQL")
    ap.add_argument("--csv", default=str(DEFAULT_CSV), help="Ruta al pasajeros_30k.csv")
    args = ap.parse_args()

    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(seed(args.dsn, Path(args.csv)))
    finally:
        loop.close()


if __name__ == "__main__":
    sys.exit(main())

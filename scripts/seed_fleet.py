#!/usr/bin/env python3
"""
Seeder idempotente de la flota de 50 aeronaves – Aerolíneas Pavón.

Usa app.core.fleet como fuente única de verdad. Aplica UPSERT contra la
tabla `aircraft`, de modo que se puede re-ejecutar sin duplicar ni fallar.

Uso:
    python scripts/seed_fleet.py
    python scripts/seed_fleet.py --dsn postgresql://aeropavon:aeropavon_secret@localhost:5432/aeropavon_nodo1
    python scripts/seed_fleet.py --verify-only

Este script es necesario porque `db/init/02_seed_data.sql` SOLO se ejecuta la
primera vez que se crea el volumen de Postgres. Para BDs ya creadas (caso
habitual en demo y desarrollo) hay que aplicar la flota vía este seeder.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

# Permitir importar app.core.fleet sin instalar el paquete
REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

try:
    import asyncpg  # type: ignore
except ImportError:
    print("ERROR: se requiere asyncpg (pip install asyncpg)")
    sys.exit(1)

from app.core import fleet  # noqa: E402


DEFAULT_DSN = os.environ.get(
    "FLEET_DSN",
    "postgresql://aeropavon:aeropavon_secret@localhost:5432/aeropavon_nodo1",
)

UPSERT_SQL = """
INSERT INTO aircraft
    (registration, model, manufacturer, total_seats,
     first_class_seats, business_seats, economy_seats)
VALUES ($1, $2, $3, $4, $5, $6, $7)
ON CONFLICT (registration) DO UPDATE SET
    model             = EXCLUDED.model,
    manufacturer      = EXCLUDED.manufacturer,
    total_seats       = EXCLUDED.total_seats,
    first_class_seats = EXCLUDED.first_class_seats,
    business_seats    = EXCLUDED.business_seats,
    economy_seats     = EXCLUDED.economy_seats
"""

DISTRIBUTION_SQL = """
SELECT model, COUNT(*)::int AS n
FROM aircraft
WHERE registration LIKE 'AP-%'
GROUP BY model
ORDER BY n DESC, model
"""

CAPACITY_CHECK_SQL = """
SELECT DISTINCT model, first_class_seats, business_seats, economy_seats
FROM aircraft
WHERE registration LIKE 'AP-%'
ORDER BY model
"""


async def seed(dsn: str) -> None:
    conn = await asyncpg.connect(dsn)
    try:
        async with conn.transaction():
            for spec in fleet.all_aircraft():
                await conn.execute(
                    UPSERT_SQL,
                    spec["registration"], spec["name"], spec["manufacturer"],
                    spec["total"], spec["first"], spec["business"], spec["economy"],
                )
        print(f"[OK] Flota seeded: {fleet.FLEET_SIZE} aeronaves UPSERT en aircraft")
        await _report(conn)
    finally:
        await conn.close()


async def verify(dsn: str) -> int:
    conn = await asyncpg.connect(dsn)
    try:
        return await _report(conn)
    finally:
        await conn.close()


async def _report(conn) -> int:
    rows = await conn.fetch(DISTRIBUTION_SQL)
    print("\n-- Distribucion de la flota (esperada vs. real) --")
    expected = fleet.distribution()
    ok = True
    for r in rows:
        exp = expected.get(r["model"], 0)
        flag = "[OK]" if r["n"] == exp else "[!!]"
        print(f"  {flag} {r['model']:30s}  real={r['n']:>3}  esperado={exp}")
        if r["n"] != exp:
            ok = False
    total = sum(r["n"] for r in rows)
    print(f"\n  Total aeronaves AP-*: {total} (esperado: {fleet.FLEET_SIZE})")
    if total != fleet.FLEET_SIZE:
        ok = False

    print("\n-- Capacidades por modelo --")
    caps = await conn.fetch(CAPACITY_CHECK_SQL)
    for c in caps:
        # Find expected
        exp_spec = next(
            (s for s in fleet.all_aircraft() if s["name"] == c["model"]),
            None,
        )
        if not exp_spec:
            print(f"  [!!] {c['model']} NO está en fleet.py")
            ok = False
            continue
        if (c["first_class_seats"] == exp_spec["first"]
                and c["business_seats"] == exp_spec["business"]
                and c["economy_seats"] == exp_spec["economy"]):
            print(f"  [OK] {c['model']:30s}  first={c['first_class_seats']} "
                  f"business={c['business_seats']} economy={c['economy_seats']}")
        else:
            print(f"  [!!] {c['model']} desajuste")
            ok = False

    print("\n" + ("[OK] Flota VALIDADA" if ok else "[!!] Flota NO valida"))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dsn", default=DEFAULT_DSN, help="DSN de PostgreSQL")
    ap.add_argument("--verify-only", action="store_true", help="Solo reportar estado")
    args = ap.parse_args()

    loop = asyncio.new_event_loop()
    try:
        if args.verify_only:
            return loop.run_until_complete(verify(args.dsn))
        loop.run_until_complete(seed(args.dsn))
        return 0
    finally:
        loop.close()


if __name__ == "__main__":
    sys.exit(main())

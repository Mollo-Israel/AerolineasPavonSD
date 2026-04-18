#!/usr/bin/env python3
"""
Mirror Nodo 1 -> Nodo 2 (Aerolineas Pavon).

El CSV loader unicamente escribe en el Nodo 1. El endpoint
/api/flights/search lee del Nodo 2 (replica de solo lectura).
Este script copia airports/aircraft/flights del Nodo 1 al Nodo 2 para
que las busquedas y el ruteo funcionen tras cargar un nuevo dataset.

Politica:
  - TRUNCATE ... CASCADE en Nodo 2 antes de copiar (estado limpio).
  - COPY via asyncpg.copy_records_to_table por lotes.
  - Solo tablas estructurales (airports, aircraft, flights). Las
    transaccionales (bookings, tickets, seats, distributed_events)
    se mantienen aisladas entre nodos porque representan escrituras
    del Nodo 1 (primario) y se replican via distributed_events.

Uso:
    python scripts/mirror_node1_to_node2.py
    python scripts/mirror_node1_to_node2.py --truncate-transactional
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys

try:
    import asyncpg  # type: ignore
except ImportError:
    print("ERROR: pip install asyncpg")
    sys.exit(1)


DEFAULT_DSN_N1 = os.environ.get(
    "N1_DSN",
    "postgresql://aeropavon:aeropavon_secret@localhost:5432/aeropavon_nodo1",
)
DEFAULT_DSN_N2 = os.environ.get(
    "N2_DSN",
    "postgresql://aeropavon:aeropavon_secret@localhost:5433/aeropavon_nodo2",
)

BATCH = 5000


async def _fetch_all(conn, sql: str) -> list:
    return [tuple(r) for r in await conn.fetch(sql)]


async def mirror(n1_dsn: str, n2_dsn: str, truncate_transactional: bool) -> int:
    c1 = await asyncpg.connect(n1_dsn)
    c2 = await asyncpg.connect(n2_dsn)
    try:
        # 1) Limpiar Nodo 2 (preservando passengers y node_sync_state)
        async with c2.transaction():
            if truncate_transactional:
                await c2.execute(
                    "TRUNCATE tickets, bookings, seats, distributed_events "
                    "RESTART IDENTITY CASCADE"
                )
            await c2.execute(
                "TRUNCATE flights, aircraft, airports "
                "RESTART IDENTITY CASCADE"
            )

        # 2) AIRPORTS
        airports = await _fetch_all(c1, """
            SELECT id, iata_code, name, city, country,
                   latitude, longitude, timezone, created_at
            FROM airports
        """)
        if airports:
            await c2.copy_records_to_table(
                "airports",
                records=airports,
                columns=["id", "iata_code", "name", "city", "country",
                         "latitude", "longitude", "timezone", "created_at"],
            )
        print(f"[OK] airports:  {len(airports):>6} filas copiadas")

        # 3) AIRCRAFT
        aircraft = await _fetch_all(c1, """
            SELECT id, registration, model, manufacturer, total_seats,
                   first_class_seats, business_seats, economy_seats,
                   created_at
            FROM aircraft
        """)
        if aircraft:
            await c2.copy_records_to_table(
                "aircraft",
                records=aircraft,
                columns=["id", "registration", "model", "manufacturer",
                         "total_seats", "first_class_seats",
                         "business_seats", "economy_seats",
                         "created_at"],
            )
        print(f"[OK] aircraft:  {len(aircraft):>6} filas copiadas")

        # 4) FLIGHTS (lotes de BATCH para no agotar memoria)
        total = await c1.fetchval("SELECT COUNT(*) FROM flights")
        print(f"[..] flights:   {total} filas por copiar en lotes de {BATCH}")

        offset = 0
        copied = 0
        while offset < total:
            rows = await c1.fetch("""
                SELECT id, flight_number, origin_airport_id, destination_airport_id,
                       aircraft_id, departure_time, arrival_time, status,
                       price_economy, price_business, price_first,
                       seats_economy_total, seats_economy_available,
                       seats_business_total, seats_business_available,
                       seats_first_total, seats_first_available,
                       lamport_timestamp, node_origin, version,
                       gate, created_at, updated_at
                FROM flights
                ORDER BY id
                OFFSET $1 LIMIT $2
            """, offset, BATCH)
            if not rows:
                break
            records = [tuple(r) for r in rows]
            await c2.copy_records_to_table(
                "flights",
                records=records,
                columns=[
                    "id", "flight_number", "origin_airport_id", "destination_airport_id",
                    "aircraft_id", "departure_time", "arrival_time", "status",
                    "price_economy", "price_business", "price_first",
                    "seats_economy_total", "seats_economy_available",
                    "seats_business_total", "seats_business_available",
                    "seats_first_total", "seats_first_available",
                    "lamport_timestamp", "node_origin", "version",
                    "gate", "created_at", "updated_at",
                ],
            )
            copied += len(rows)
            offset += BATCH
            if copied % (BATCH * 4) == 0 or offset >= total:
                print(f"     ... {copied}/{total}")

        print(f"[OK] flights:   {copied:>6} filas copiadas")

        # 5) Verificacion simetrica
        n1_counts = {
            "airports": await c1.fetchval("SELECT COUNT(*) FROM airports"),
            "aircraft": await c1.fetchval("SELECT COUNT(*) FROM aircraft"),
            "flights":  await c1.fetchval("SELECT COUNT(*) FROM flights"),
        }
        n2_counts = {
            "airports": await c2.fetchval("SELECT COUNT(*) FROM airports"),
            "aircraft": await c2.fetchval("SELECT COUNT(*) FROM aircraft"),
            "flights":  await c2.fetchval("SELECT COUNT(*) FROM flights"),
        }
        print("\n-- Verificacion simetrica --")
        ok = True
        for k in n1_counts:
            flag = "[OK]" if n1_counts[k] == n2_counts[k] else "[!!]"
            print(f"  {flag} {k:10s}  n1={n1_counts[k]:>6}  n2={n2_counts[k]:>6}")
            if n1_counts[k] != n2_counts[k]:
                ok = False
        return 0 if ok else 2
    finally:
        await c1.close()
        await c2.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n1-dsn", default=DEFAULT_DSN_N1)
    ap.add_argument("--n2-dsn", default=DEFAULT_DSN_N2)
    ap.add_argument("--truncate-transactional", action="store_true",
                    help="Tambien trunca bookings/tickets/seats en Nodo 2")
    args = ap.parse_args()

    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(
            mirror(args.n1_dsn, args.n2_dsn, args.truncate_transactional)
        )
    finally:
        loop.close()


if __name__ == "__main__":
    sys.exit(main())

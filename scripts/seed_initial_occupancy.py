#!/usr/bin/env python3
"""
Seeder de ocupacion inicial – Aerolíneas Pavón (Fase B).

Para cada vuelo existente (creado en Fase A) materializa:
  * la tabla `seats` completa (FIRST + ECONOMY)
  * las `bookings` correspondientes a los asientos SOLD (CONFIRMED) y RESERVED (PENDING)
  * los `tickets` correspondientes a los asientos SOLD (ACTIVE)
  * actualiza los contadores seats_first_available y seats_economy_available del
    vuelo para que reflejen el numero real de asientos AVAILABLE.

Distribucion por vuelo (sobre total_first + total_economy):
    73% SOLD       -> seat.status='SOLD'       + booking CONFIRMED + ticket ACTIVE
     3% RESERVED   -> seat.status='RESERVED'   + booking PENDING
    24% AVAILABLE  -> seat.status='AVAILABLE'

Invariantes:
  - Cada asiento es unico por (flight_id, seat_number).
  - Un asiento NUNCA es SOLD y RESERVED a la vez (se asigna exactamente uno).
  - Cada booking apunta a un unico seat y a un unico passenger.
  - Cada ticket apunta a un unico booking (y el booking tiene status CONFIRMED).
  - Los pasajeros se REUTILIZAN entre vuelos (el dataset solo tiene 30k pasajeros
    mientras que la ocupacion total es ~13M bookings). Esto es intencional: los
    30k son el catalogo de clientes, no una lista de viajes 1-a-1.

Determinismo:
  - La asignacion de status por asiento se hace con random.Random sembrado por
    hash(seed | flight_number). Reejecutar produce el mismo estado.

Idempotencia:
  - Si un vuelo ya tiene filas en `seats`, se omite (skipped).
  - Los contadores y secuencias booking_code / ticket_number se calculan desde
    MAX() existente al iniciar, para poder reanudar sin colision.

Uso:
    python scripts/seed_initial_occupancy.py
    python scripts/seed_initial_occupancy.py --max-flights 500
    python scripts/seed_initial_occupancy.py --seed 123 --batch-size 200
    python scripts/seed_initial_occupancy.py --dry-run
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import os
import random
import sys
import time
import uuid
from typing import Iterable

try:
    import asyncpg  # type: ignore
except ImportError:
    print("ERROR: se requiere asyncpg (pip install asyncpg)")
    sys.exit(1)


DEFAULT_DSN = os.environ.get(
    "OCCUPANCY_DSN",
    "postgresql://aeropavon:aeropavon_secret@localhost:5432/aeropavon_nodo1",
)

SOLD_PCT = 0.73
RESERVED_PCT = 0.03

# Alfabeto base36 para booking_code (VARCHAR(8), hasta 36^8 = 2.8e12 combinaciones)
_B36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _b36(n: int, width: int = 8) -> str:
    if n == 0:
        return "0".rjust(width, "0")
    out: list[str] = []
    x = n
    while x > 0:
        x, r = divmod(x, 36)
        out.append(_B36[r])
    s = "".join(reversed(out))
    return s.rjust(width, "0")


def _seeded_rng(seed_base: int, flight_number: str) -> random.Random:
    h = hashlib.sha1(f"{seed_base}:{flight_number}".encode()).digest()
    return random.Random(int.from_bytes(h[:8], "big"))


def _plan_statuses(total: int, rng: random.Random) -> list[str]:
    """Devuelve una lista de 'SOLD'/'RESERVED'/'AVAILABLE' de longitud `total`."""
    sold_n = round(total * SOLD_PCT)
    reserved_n = round(total * RESERVED_PCT)
    avail_n = total - sold_n - reserved_n
    if avail_n < 0:
        # ajustar por errores de redondeo
        reserved_n += avail_n
        avail_n = 0
    statuses = ["SOLD"] * sold_n + ["RESERVED"] * reserved_n + ["AVAILABLE"] * avail_n
    rng.shuffle(statuses)
    return statuses


FLIGHT_QUERY = """
SELECT f.id, f.flight_number,
       f.seats_economy_total, f.seats_first_total,
       COALESCE(f.price_economy, 0)::float8 AS price_economy,
       COALESCE(f.price_first, COALESCE(f.price_economy, 0) * 3)::float8 AS price_first
FROM flights f
WHERE NOT EXISTS (SELECT 1 FROM seats s WHERE s.flight_id = f.id)
ORDER BY f.flight_number
"""


async def _fetch_max_seqs(conn) -> tuple[int, int]:
    """Determina desde donde arrancar los contadores globales para evitar colisiones."""
    bk_seq = 0
    tk_seq = 0
    # booking_code es base36; si no hubo nunca otra carga, estan vacios
    row = await conn.fetchrow(
        "SELECT COUNT(*) AS n, COALESCE(MAX(booking_code), '') AS max_code FROM bookings"
    )
    if row and row["n"] > 0 and row["max_code"]:
        # intento parsear base36; si no se puede, partimos de N.
        try:
            bk_seq = int(row["max_code"], 36)
        except ValueError:
            bk_seq = int(row["n"])
    # ticket_number es "T" + 12 digitos
    row = await conn.fetchrow(
        "SELECT COUNT(*) AS n, COALESCE(MAX(ticket_number), '') AS max_tk FROM tickets"
    )
    if row and row["n"] > 0 and row["max_tk"]:
        try:
            tk_seq = int(row["max_tk"][1:])
        except ValueError:
            tk_seq = int(row["n"])
    return bk_seq, tk_seq


async def _fetch_passenger_ids(conn) -> list[uuid.UUID]:
    rows = await conn.fetch("SELECT id FROM passengers ORDER BY document_number")
    return [r["id"] for r in rows]


def _build_flight_records(
    flight: dict,
    seed_base: int,
    pax_ids: list,
    pax_rng: random.Random,
    bk_seq_start: int,
    tk_seq_start: int,
) -> tuple[list, list, list, int, int, int, int]:
    """
    Construye las listas de registros para seats/bookings/tickets de UN vuelo.

    Retorna:
        seat_rows, booking_rows, ticket_rows,
        new_bk_seq, new_tk_seq,
        avail_first, avail_economy
    """
    f_id = flight["id"]
    f_number = flight["flight_number"]
    total_eco = int(flight["seats_economy_total"] or 0)
    total_first = int(flight["seats_first_total"] or 0)
    price_eco = float(flight["price_economy"] or 0)
    price_first = float(flight["price_first"] or price_eco * 3)

    rng = _seeded_rng(seed_base, f_number)

    seat_rows: list = []
    booking_rows: list = []
    ticket_rows: list = []

    bk_seq = bk_seq_start
    tk_seq = tk_seq_start

    avail_counters = {"FIRST": 0, "ECONOMY": 0}

    for class_name, total, price in (
        ("FIRST", total_first, price_first),
        ("ECONOMY", total_eco, price_eco),
    ):
        if total <= 0:
            continue
        prefix = "F" if class_name == "FIRST" else "E"
        statuses = _plan_statuses(total, rng)
        for idx, status in enumerate(statuses, start=1):
            seat_id = uuid.uuid4()
            seat_number = f"{prefix}{idx}"
            # seats columns: id, flight_id, seat_number, class, status, lamport_timestamp
            seat_rows.append((seat_id, f_id, seat_number, class_name, status, 0))

            if status == "AVAILABLE":
                avail_counters[class_name] += 1
                continue

            pax_id = pax_ids[pax_rng.randrange(len(pax_ids))]
            bk_id = uuid.uuid4()
            bk_seq += 1
            bk_code = _b36(bk_seq, 8)
            bk_status = "CONFIRMED" if status == "SOLD" else "PENDING"
            # bookings columns: id, booking_code, flight_id, passenger_id, seat_id,
            #                   class, status, price_paid, node_origin
            booking_rows.append((
                bk_id, bk_code, f_id, pax_id, seat_id,
                class_name, bk_status, price, 1,
            ))

            if status == "SOLD":
                tk_seq += 1
                tk_id = uuid.uuid4()
                tk_number = f"T{tk_seq:012d}"
                # tickets columns: id, ticket_number, booking_id, flight_id,
                #                  passenger_id, seat_id, class, status, price_paid,
                #                  node_origin
                ticket_rows.append((
                    tk_id, tk_number, bk_id, f_id, pax_id, seat_id,
                    class_name, "ACTIVE", price, 1,
                ))

    return (
        seat_rows, booking_rows, ticket_rows,
        bk_seq, tk_seq,
        avail_counters["FIRST"], avail_counters["ECONOMY"],
    )


SEAT_COLS = ["id", "flight_id", "seat_number", "class", "status", "lamport_timestamp"]
BOOKING_COLS = [
    "id", "booking_code", "flight_id", "passenger_id", "seat_id",
    "class", "status", "price_paid", "node_origin",
]
TICKET_COLS = [
    "id", "ticket_number", "booking_id", "flight_id", "passenger_id", "seat_id",
    "class", "status", "price_paid", "node_origin",
]


async def _flush_batch(
    conn,
    seats: list, bookings: list, tickets: list,
    flight_updates: list,
) -> None:
    async with conn.transaction():
        if seats:
            await conn.copy_records_to_table("seats", records=seats, columns=SEAT_COLS)
        if bookings:
            await conn.copy_records_to_table("bookings", records=bookings, columns=BOOKING_COLS)
        if tickets:
            await conn.copy_records_to_table("tickets", records=tickets, columns=TICKET_COLS)
        if flight_updates:
            await conn.executemany(
                "UPDATE flights SET seats_economy_available=$1, "
                "seats_first_available=$2 WHERE id=$3",
                flight_updates,
            )


async def run(args) -> int:
    conn = await asyncpg.connect(args.dsn)
    try:
        # ── Pre-cheques ─────────────────────────────
        pax_count = await conn.fetchval("SELECT COUNT(*) FROM passengers")
        if pax_count < 1000:
            print(f"ERROR: solo hay {pax_count} pasajeros; ejecuta primero seed_passengers.py")
            return 2

        pax_ids = await _fetch_passenger_ids(conn)
        print(f"[..] passengers disponibles: {len(pax_ids)}")

        rows = await conn.fetch(FLIGHT_QUERY)
        if args.max_flights and args.max_flights > 0:
            rows = rows[: args.max_flights]
        print(f"[..] vuelos sin seats a procesar: {len(rows)}")
        if not rows:
            print("[OK] nada que hacer (todos los vuelos ya tienen seats)")
            return 0

        bk_seq, tk_seq = await _fetch_max_seqs(conn)
        print(f"[..] punto de arranque: bk_seq={bk_seq}, tk_seq={tk_seq}")

        if args.dry_run:
            print("[DRY-RUN] saliendo sin escribir")
            return 0

        # pax_rng global para que cada vuelo tome pasajeros de forma reproducible
        pax_rng = random.Random(args.seed)

        t0 = time.perf_counter()
        flights_done = 0
        total_seats = 0
        total_sold = 0
        total_reserved = 0
        total_available = 0
        total_bookings = 0
        total_tickets = 0

        buf_seats: list = []
        buf_bk: list = []
        buf_tk: list = []
        buf_upd: list = []

        for flight in rows:
            (
                seat_rows, booking_rows, ticket_rows,
                bk_seq, tk_seq,
                avail_first, avail_eco,
            ) = _build_flight_records(
                flight, args.seed, pax_ids, pax_rng, bk_seq, tk_seq,
            )
            total_seats += len(seat_rows)
            total_bookings += len(booking_rows)
            total_tickets += len(ticket_rows)
            # (sold = tickets, reserved = bookings sin ticket)
            total_sold += len(ticket_rows)
            total_reserved += (len(booking_rows) - len(ticket_rows))
            total_available += (avail_first + avail_eco)

            buf_seats.extend(seat_rows)
            buf_bk.extend(booking_rows)
            buf_tk.extend(ticket_rows)
            buf_upd.append((avail_eco, avail_first, flight["id"]))

            flights_done += 1
            if flights_done % args.batch_size == 0:
                await _flush_batch(conn, buf_seats, buf_bk, buf_tk, buf_upd)
                elapsed = time.perf_counter() - t0
                rate = flights_done / elapsed if elapsed else 0
                print(
                    f"  [{flights_done:>6}/{len(rows)}] "
                    f"seats={total_seats:>10}  bookings={total_bookings:>10}  "
                    f"tickets={total_tickets:>10}  rate={rate:5.1f} vuelos/s"
                )
                buf_seats.clear(); buf_bk.clear(); buf_tk.clear(); buf_upd.clear()

        # Lote final
        if buf_seats or buf_bk or buf_tk or buf_upd:
            await _flush_batch(conn, buf_seats, buf_bk, buf_tk, buf_upd)

        elapsed = time.perf_counter() - t0
        print("")
        print("-- Resumen Fase B (ocupacion) --")
        print(f"  vuelos procesados    : {flights_done}")
        print(f"  seats creados        : {total_seats}")
        print(f"    SOLD               : {total_sold}")
        print(f"    RESERVED           : {total_reserved}")
        print(f"    AVAILABLE          : {total_available}")
        print(f"  bookings creadas     : {total_bookings}")
        print(f"  tickets creados      : {total_tickets}")
        print(f"  tiempo total         : {elapsed:.1f}s "
              f"({flights_done/elapsed:.1f} vuelos/s)" if elapsed else "")
        # Sanity
        if total_bookings != (total_sold + total_reserved):
            print("  [!!] bookings != sold+reserved  (bug)")
            return 3
        if total_tickets != total_sold:
            print("  [!!] tickets != sold            (bug)")
            return 4
        return 0
    finally:
        await conn.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dsn", default=DEFAULT_DSN, help="DSN de PostgreSQL")
    ap.add_argument("--max-flights", type=int, default=0,
                    help="Procesa solo los primeros N vuelos (0 = todos)")
    ap.add_argument("--seed", type=int, default=42,
                    help="Semilla global para la asignacion de statuses")
    ap.add_argument("--batch-size", type=int, default=500,
                    help="Cantidad de vuelos por transaccion/flush")
    ap.add_argument("--dry-run", action="store_true",
                    help="No escribe en la BD, solo reporta el plan")
    args = ap.parse_args()

    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(run(args))
    finally:
        loop.close()


if __name__ == "__main__":
    sys.exit(main())

"""
Rutas de reservas: crear, confirmar, cancelar.
Implementa prevención de doble reserva con Lamport + Vector Clocks.
"""
import json
import logging
import random
import string
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr, field_validator
from sqlalchemy import text

from app.db.postgres import get_node1_session
from app.sync.event_manager import (
    emit_event,
    EVENT_SEAT_RESERVED,
    EVENT_BOOKING_CONFIRMED,
    EVENT_BOOKING_CANCELLED,
    detect_seat_conflict,
)
from app.sync.lamport import get_lamport_clock
from app.sync.vector_clock import get_vector_clock

logger = logging.getLogger(__name__)
router = APIRouter()


# ─── ESQUEMAS ────────────────────────────────────

class PassengerData(BaseModel):
    document_type: str = "DNI"
    document_number: str
    first_name: str
    last_name: str
    email: str
    phone: str = ""
    nationality: str = ""
    birth_date: str = ""

    @field_validator("document_number", "first_name", "last_name")
    @classmethod
    def not_empty(cls, v):
        if not v.strip():
            raise ValueError("Campo requerido")
        return v.strip()


class CreateBookingRequest(BaseModel):
    flight_id: str
    seat_id: str
    seat_class: str = "ECONOMY"
    passenger: PassengerData


class ConfirmPurchaseRequest(BaseModel):
    booking_code: str


# ─── CREAR RESERVA ───────────────────────────────

@router.post("/")
async def create_booking(req: CreateBookingRequest):
    """
    Crea una reserva temporal (estado PENDING).
    Reserva el asiento por 15 minutos.
    Detecta conflictos de doble reserva usando relojes vectoriales.
    """
    lamport = get_lamport_clock()
    vclock = get_vector_clock()

    async with get_node1_session() as session:
        async with session.begin():
            # 1. Verificar que el asiento esté disponible (con bloqueo FOR UPDATE)
            seat_result = await session.execute(
                text("""
                    SELECT s.id, s.status, s.flight_id, s.seat_number, s.class,
                           f.price_economy, f.price_business, f.price_first
                    FROM seats s
                    JOIN flights f ON f.id = s.flight_id
                    WHERE s.id = :seat_id AND s.flight_id = :flight_id
                    FOR UPDATE NOWAIT
                """),
                {"seat_id": req.seat_id, "flight_id": req.flight_id}
            )
            seat = seat_result.mappings().first()

            if not seat:
                raise HTTPException(404, "Asiento no encontrado")

            if seat["status"] != "AVAILABLE":
                raise HTTPException(409, f"El asiento ya no está disponible (estado: {seat['status']})")

            # 2. Generar timestamps
            lts = await lamport.tick()
            vc = await vclock.tick()

            # 3. Upsert del pasajero
            passenger_id = await _upsert_passenger(session, req.passenger)

            # 4. Determinar precio según clase
            price = _get_price(seat, req.seat_class)

            # 5. Crear la reserva
            booking_code = _generate_booking_code()
            expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)

            booking_result = await session.execute(
                text("""
                    INSERT INTO bookings
                        (booking_code, flight_id, passenger_id, seat_id, class,
                         status, price_paid, lamport_timestamp, vector_clock,
                         node_origin, expires_at)
                    VALUES
                        (:code, :flight_id, :passenger_id, :seat_id, :class,
                         'PENDING', :price, :lts, :vc::jsonb, 1, :expires_at)
                    RETURNING id
                """),
                {
                    "code": booking_code,
                    "flight_id": req.flight_id,
                    "passenger_id": str(passenger_id),
                    "seat_id": req.seat_id,
                    "class": req.seat_class.upper(),
                    "price": price,
                    "lts": lts,
                    "vc": json.dumps(vc),
                    "expires_at": expires_at,
                }
            )
            booking_id = booking_result.scalar()

            # 6. Marcar asiento como RESERVED
            await session.execute(
                text("""
                    UPDATE seats
                    SET status = 'RESERVED',
                        reserved_until = :expires_at,
                        lamport_timestamp = :lts,
                        updated_at = NOW()
                    WHERE id = :seat_id
                """),
                {"expires_at": expires_at, "lts": lts, "seat_id": req.seat_id}
            )

        # 7. Emitir evento distribuido (persistido en PG + MongoDB)
        async with session.begin():
            await emit_event(
                event_type=EVENT_SEAT_RESERVED,
                entity_type="booking",
                entity_id=str(booking_id),
                payload={
                    "booking_code": booking_code,
                    "flight_id": req.flight_id,
                    "seat_id": req.seat_id,
                    "seat_number": seat["seat_number"],
                    "passenger_email": req.passenger.email,
                    "precio": float(price),
                    "expira_en": expires_at.isoformat(),
                    "lamport": lts,
                    "vector_clock": vc,
                },
                node_id=1,
                pg_session=session,
            )

        # 8. Detectar conflicto: si otro PENDING existe para el mismo asiento
        async with session.begin():
            conflict_check = await session.execute(
                text("""
                    SELECT b2.id, b2.booking_code, b2.lamport_timestamp, b2.vector_clock, b2.node_origin
                    FROM bookings b2
                    WHERE b2.flight_id = :fid AND b2.seat_id = :sid
                      AND b2.status = 'PENDING'
                      AND b2.id != :bid
                    ORDER BY b2.lamport_timestamp ASC
                    LIMIT 1
                """),
                {"fid": req.flight_id, "sid": req.seat_id, "bid": str(booking_id)}
            )
            rival = conflict_check.mappings().first()

        if rival:
            rival_vc = dict(rival["vector_clock"]) if rival["vector_clock"] else {}
            conflict = await detect_seat_conflict(
                flight_id=req.flight_id,
                seat_number=seat["seat_number"],
                booking_id_a=str(booking_id),
                booking_id_b=str(rival["id"]),
                vc_a=vc,
                vc_b=rival_vc,
            )
            if conflict:
                # Política de resolución:
                #   1. Menor lamport_timestamp gana
                #   2. Empate → menor node_origin gana
                #   3. Empate total → menor booking_id (UUID lexicográfico) gana
                rival_lts = rival["lamport_timestamp"] or 0
                rival_node = rival["node_origin"] or 99
                my_node = 1
                my_booking_id_str = str(booking_id)
                rival_booking_id_str = str(rival["id"])

                if lts != rival_lts:
                    i_lose = lts > rival_lts
                elif my_node != rival_node:
                    i_lose = my_node > rival_node
                else:
                    i_lose = my_booking_id_str > rival_booking_id_str

                if i_lose:
                    async with get_node1_session() as s2:
                        async with s2.begin():
                            await s2.execute(
                                text("UPDATE bookings SET status='CANCELLED' WHERE id=:id"),
                                {"id": my_booking_id_str}
                            )
                            await s2.execute(
                                text("UPDATE seats SET status='AVAILABLE', reserved_until=NULL WHERE id=:sid"),
                                {"sid": req.seat_id}
                            )
                    raise HTTPException(
                        409,
                        f"Conflicto de reserva concurrente detectado. "
                        f"Su reserva fue rechazada por política Lamport "
                        f"(Lamport local={lts}, rival={rival_lts}). "
                        f"Intente con otro asiento."
                    )

    return {
        "codigo_reserva": booking_code,
        "estado": "PENDING",
        "asiento": seat["seat_number"],
        "clase": req.seat_class.upper(),
        "precio": float(price),
        "expira_en": expires_at.isoformat(),
        "lamport_timestamp": lts,
        "vector_clock": vc,
        "mensaje": "Reserva creada. Tiene 15 minutos para confirmar la compra.",
    }


# ─── OBTENER RESERVA ─────────────────────────────

@router.get("/{booking_code}")
async def get_booking(booking_code: str):
    """Consulta el estado de una reserva por su código."""
    query = text("""
        SELECT
            b.id, b.booking_code, b.status, b.price_paid,
            b.created_at, b.expires_at, b.class AS seat_class,
            b.lamport_timestamp, b.vector_clock,
            f.flight_number, f.departure_time, f.arrival_time,
            oa.iata_code AS origin, oa.city AS origin_city,
            da.iata_code AS destination, da.city AS destination_city,
            s.seat_number,
            p.first_name, p.last_name, p.email, p.document_number
        FROM bookings b
        JOIN flights f ON f.id = b.flight_id
        JOIN airports oa ON oa.id = f.origin_airport_id
        JOIN airports da ON da.id = f.destination_airport_id
        LEFT JOIN seats s ON s.id = b.seat_id
        JOIN passengers p ON p.id = b.passenger_id
        WHERE b.booking_code = :code
    """)

    async with get_node1_session() as session:
        result = await session.execute(query, {"code": booking_code.upper()})
        row = result.mappings().first()

    if not row:
        raise HTTPException(404, "Reserva no encontrada")

    return _format_booking(row)


# ─── CONFIRMAR COMPRA ────────────────────────────

@router.post("/confirm")
async def confirm_purchase(req: ConfirmPurchaseRequest):
    """
    Confirma la compra de una reserva y emite el boleto.
    Transición: PENDING → CONFIRMED, luego genera ticket.
    """
    lamport = get_lamport_clock()
    vclock = get_vector_clock()

    async with get_node1_session() as session:
        async with session.begin():
            # Obtener reserva con bloqueo
            booking_result = await session.execute(
                text("""
                    SELECT b.id, b.booking_code, b.status, b.price_paid,
                           b.flight_id, b.passenger_id, b.seat_id, b.class,
                           b.expires_at, b.vector_clock
                    FROM bookings b
                    WHERE b.booking_code = :code
                    FOR UPDATE
                """),
                {"code": req.booking_code.upper()}
            )
            booking = booking_result.mappings().first()

            if not booking:
                raise HTTPException(404, "Reserva no encontrada")
            if booking["status"] != "PENDING":
                raise HTTPException(409, f"La reserva está en estado {booking['status']}, no se puede confirmar")
            # Comparación correcta con timezone: usar astimezone si el campo ya trae tzinfo
            expires = booking["expires_at"]
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            if expires < datetime.now(timezone.utc):
                raise HTTPException(410, "La reserva ha expirado")

            lts = await lamport.tick()
            vc = await vclock.tick()

            # Confirmar reserva
            await session.execute(
                text("""
                    UPDATE bookings
                    SET status = 'CONFIRMED', lamport_timestamp = :lts,
                        vector_clock = :vc::jsonb, updated_at = NOW()
                    WHERE id = :id
                """),
                {"lts": lts, "vc": json.dumps(vc), "id": str(booking["id"])}
            )

            # Marcar asiento como SOLD
            await session.execute(
                text("""
                    UPDATE seats
                    SET status = 'SOLD', reserved_until = NULL,
                        lamport_timestamp = :lts, updated_at = NOW()
                    WHERE id = :seat_id
                """),
                {"lts": lts, "seat_id": str(booking["seat_id"])}
            )

            # Decrementar disponibilidad del vuelo
            class_col = _class_to_available_col(booking["class"])
            await session.execute(
                text(f"""
                    UPDATE flights
                    SET {class_col} = {class_col} - 1,
                        lamport_timestamp = :lts,
                        updated_at = NOW()
                    WHERE id = :flight_id AND {class_col} > 0
                """),
                {"lts": lts, "flight_id": str(booking["flight_id"])}
            )

            # Generar número de ticket
            ticket_number = _generate_ticket_number()
            ticket_result = await session.execute(
                text("""
                    INSERT INTO tickets
                        (ticket_number, booking_id, flight_id, passenger_id, seat_id,
                         class, status, price_paid, lamport_timestamp, vector_clock, node_origin)
                    VALUES
                        (:ticket_num, :booking_id, :flight_id, :passenger_id, :seat_id,
                         :class, 'ACTIVE', :price, :lts, :vc::jsonb, 1)
                    RETURNING id
                """),
                {
                    "ticket_num": ticket_number,
                    "booking_id": str(booking["id"]),
                    "flight_id": str(booking["flight_id"]),
                    "passenger_id": str(booking["passenger_id"]),
                    "seat_id": str(booking["seat_id"]) if booking["seat_id"] else None,
                    "class": booking["class"],
                    "price": float(booking["price_paid"]),
                    "lts": lts,
                    "vc": json.dumps(vc),
                }
            )
            ticket_id = ticket_result.scalar()

        # Emitir eventos distribuidos (persistido en PG + MongoDB)
        async with session.begin():
            await emit_event(
                event_type=EVENT_BOOKING_CONFIRMED,
                entity_type="booking",
                entity_id=str(booking["id"]),
                payload={
                    "booking_code": booking["booking_code"],
                    "ticket_number": ticket_number,
                    "flight_id": str(booking["flight_id"]),
                    "seat_id": str(booking["seat_id"]),
                    "lamport": lts,
                    "vector_clock": vc,
                },
                node_id=1,
                pg_session=session,
            )

    return {
        "mensaje": "Compra confirmada exitosamente",
        "codigo_reserva": booking["booking_code"],
        "numero_boleto": ticket_number,
        "estado": "CONFIRMED",
        "lamport_timestamp": lts,
    }


# ─── CANCELAR RESERVA ────────────────────────────

@router.delete("/{booking_code}")
async def cancel_booking(booking_code: str):
    """Cancela una reserva en estado PENDING."""
    lamport = get_lamport_clock()

    async with get_node1_session() as session:
        async with session.begin():
            booking_result = await session.execute(
                text("""
                    SELECT id, status, seat_id, flight_id, class
                    FROM bookings WHERE booking_code = :code
                    FOR UPDATE
                """),
                {"code": booking_code.upper()}
            )
            booking = booking_result.mappings().first()

            if not booking:
                raise HTTPException(404, "Reserva no encontrada")
            if booking["status"] not in ("PENDING",):
                raise HTTPException(409, f"No se puede cancelar una reserva en estado {booking['status']}")

            lts = await lamport.tick()

            await session.execute(
                text("UPDATE bookings SET status = 'CANCELLED', lamport_timestamp = :lts WHERE id = :id"),
                {"lts": lts, "id": str(booking["id"])}
            )

            if booking["seat_id"]:
                await session.execute(
                    text("""
                        UPDATE seats SET status = 'AVAILABLE', reserved_until = NULL,
                               lamport_timestamp = :lts WHERE id = :seat_id
                    """),
                    {"lts": lts, "seat_id": str(booking["seat_id"])}
                )

        async with session.begin():
            await emit_event(
                event_type=EVENT_BOOKING_CANCELLED,
                entity_type="booking",
                entity_id=str(booking["id"]),
                payload={
                    "booking_code": booking_code,
                    "razon": "cancelacion_usuario",
                    "lamport": lts,
                },
                node_id=1,
                pg_session=session,
            )

    return {"mensaje": "Reserva cancelada", "codigo_reserva": booking_code}


# ─── UTILIDADES ──────────────────────────────────

def _generate_booking_code() -> str:
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=8))


def _generate_ticket_number() -> str:
    prefix = "AP"
    numbers = "".join(random.choices(string.digits, k=10))
    return f"{prefix}{numbers}"


def _get_price(seat: dict, seat_class: str) -> float:
    mapping = {
        "ECONOMY": "price_economy",
        "BUSINESS": "price_business",
        "FIRST": "price_first",
    }
    col = mapping.get(seat_class.upper(), "price_economy")
    price = seat.get(col)
    if price is None:
        price = seat.get("price_economy", 0)
    return float(price)


def _class_to_available_col(seat_class: str) -> str:
    return {
        "ECONOMY": "seats_economy_available",
        "BUSINESS": "seats_business_available",
        "FIRST": "seats_first_available",
    }.get(seat_class.upper(), "seats_economy_available")


async def _upsert_passenger(session, passenger: PassengerData) -> str:
    result = await session.execute(
        text("""
            INSERT INTO passengers (document_type, document_number, first_name, last_name, email, phone, nationality)
            VALUES (:doc_type, :doc_num, :first, :last, :email, :phone, :nationality)
            ON CONFLICT (document_type, document_number)
            DO UPDATE SET
                first_name = EXCLUDED.first_name,
                last_name = EXCLUDED.last_name,
                email = EXCLUDED.email,
                phone = EXCLUDED.phone
            RETURNING id
        """),
        {
            "doc_type": passenger.document_type,
            "doc_num": passenger.document_number,
            "first": passenger.first_name,
            "last": passenger.last_name,
            "email": passenger.email,
            "phone": passenger.phone or "",
            "nationality": passenger.nationality or "",
        }
    )
    return result.scalar()


def _format_booking(row) -> dict:
    r = dict(row)
    return {
        "id": str(r.get("id", "")),
        "codigo_reserva": r.get("booking_code"),
        "estado": r.get("status"),
        "clase": r.get("seat_class"),
        "precio": float(r.get("price_paid") or 0),
        "asiento": r.get("seat_number"),
        "vuelo": {
            "numero": r.get("flight_number"),
            "origen": r.get("origin"),
            "ciudad_origen": r.get("origin_city"),
            "destino": r.get("destination"),
            "ciudad_destino": r.get("destination_city"),
            "salida": r["departure_time"].isoformat() if r.get("departure_time") else None,
            "llegada": r["arrival_time"].isoformat() if r.get("arrival_time") else None,
        },
        "pasajero": {
            "nombre": f"{r.get('first_name')} {r.get('last_name')}",
            "email": r.get("email"),
            "documento": r.get("document_number"),
        },
        "creado_en": r["created_at"].isoformat() if r.get("created_at") else None,
        "expira_en": r["expires_at"].isoformat() if r.get("expires_at") else None,
        "lamport_timestamp": r.get("lamport_timestamp"),
        "vector_clock": r.get("vector_clock"),
    }

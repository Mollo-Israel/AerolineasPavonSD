"""
Rutas de boletos: consulta, descarga PDF, devolución (consistencia eventual).
"""
import logging
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import text

from app.db.postgres import get_node1_session
from app.sync.event_manager import emit_event, EVENT_REFUND_REQUESTED, EVENT_REFUND_COMPLETED
from app.sync.lamport import get_lamport_clock
from app.core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


class RefundRequest(BaseModel):
    ticket_number: str
    reason: str = "Cancelación voluntaria"


@router.get("/{ticket_number}")
async def get_ticket(ticket_number: str):
    """Consulta un boleto por su número."""
    query = text("""
        SELECT
            t.id, t.ticket_number, t.status, t.price_paid,
            t.created_at, t.refund_requested_at, t.refund_completed_at,
            t.class AS seat_class, t.lamport_timestamp, t.vector_clock,
            f.flight_number, f.departure_time, f.arrival_time, f.status AS flight_status,
            f.duration_minutes, f.gate,
            oa.iata_code AS origin_iata, oa.city AS origin_city,
            oa.name AS origin_airport, oa.country AS origin_country,
            da.iata_code AS dest_iata, da.city AS dest_city,
            da.name AS dest_airport, da.country AS dest_country,
            s.seat_number,
            ac.model AS aircraft_model,
            p.first_name, p.last_name, p.email, p.document_number, p.document_type,
            p.nationality, p.phone
        FROM tickets t
        JOIN flights f ON f.id = t.flight_id
        JOIN airports oa ON oa.id = f.origin_airport_id
        JOIN airports da ON da.id = f.destination_airport_id
        LEFT JOIN seats s ON s.id = t.seat_id
        LEFT JOIN aircraft ac ON ac.id = f.aircraft_id
        JOIN passengers p ON p.id = t.passenger_id
        WHERE t.ticket_number = :ticket_number
    """)

    async with get_node1_session() as session:
        result = await session.execute(query, {"ticket_number": ticket_number.upper()})
        row = result.mappings().first()

    if not row:
        raise HTTPException(404, "Boleto no encontrado")

    return _format_ticket(row)


@router.get("/{ticket_number}/pdf")
async def download_ticket_pdf(ticket_number: str):
    """Genera y descarga el boleto en formato PDF."""
    # Primero obtener los datos del boleto
    query = text("""
        SELECT
            t.ticket_number, t.status, t.price_paid, t.class AS seat_class,
            t.created_at, t.pdf_path,
            f.flight_number, f.departure_time, f.arrival_time, f.gate,
            oa.iata_code AS origin_iata, oa.city AS origin_city, oa.country AS origin_country,
            da.iata_code AS dest_iata, da.city AS dest_city, da.country AS dest_country,
            s.seat_number,
            ac.model AS aircraft_model,
            p.first_name, p.last_name, p.email, p.document_number, p.document_type
        FROM tickets t
        JOIN flights f ON f.id = t.flight_id
        JOIN airports oa ON oa.id = f.origin_airport_id
        JOIN airports da ON da.id = f.destination_airport_id
        LEFT JOIN seats s ON s.id = t.seat_id
        LEFT JOIN aircraft ac ON ac.id = f.aircraft_id
        JOIN passengers p ON p.id = t.passenger_id
        WHERE t.ticket_number = :ticket_number
    """)

    async with get_node1_session() as session:
        result = await session.execute(query, {"ticket_number": ticket_number.upper()})
        row = result.mappings().first()

    if not row:
        raise HTTPException(404, "Boleto no encontrado")

    if row["status"] == "CANCELLED":
        raise HTTPException(410, "Este boleto ha sido cancelado")

    # Generar PDF – pasar gate del vuelo al servicio
    from app.services.pdf_service import generate_ticket_pdf
    ticket_data = dict(row)
    ticket_data["gate"] = ticket_data.get("gate")  # campo ya incluido en la query
    pdf_path = await generate_ticket_pdf(ticket_data)

    # Actualizar ruta del PDF en la base de datos
    async with get_node1_session() as session:
        await session.execute(
            text("UPDATE tickets SET pdf_path = :path WHERE ticket_number = :num"),
            {"path": pdf_path, "num": ticket_number.upper()}
        )
        await session.commit()

    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=f"boleto_{ticket_number}.pdf",
    )


@router.post("/refund")
async def request_refund(req: RefundRequest):
    """
    Solicita la devolución de un boleto.
    Implementa consistencia eventual con retraso configurable (15 min por defecto).
    La devolución no es inmediata; se procesa después del retardo.
    """
    lamport = get_lamport_clock()
    lts = await lamport.tick()

    async with get_node1_session() as session:
        async with session.begin():
            result = await session.execute(
                text("""
                    SELECT id, status, price_paid, refund_requested_at
                    FROM tickets WHERE ticket_number = :num
                    FOR UPDATE
                """),
                {"num": req.ticket_number.upper()}
            )
            ticket = result.mappings().first()

            if not ticket:
                raise HTTPException(404, "Boleto no encontrado")
            if ticket["status"] not in ("ACTIVE",):
                raise HTTPException(409, f"No se puede solicitar devolución de un boleto en estado {ticket['status']}")
            if ticket["refund_requested_at"]:
                raise HTTPException(409, "Ya se ha solicitado una devolución para este boleto")

            refund_complete_at = datetime.now(timezone.utc) + timedelta(
                minutes=settings.refund_delay_minutes
            )

            await session.execute(
                text("""
                    UPDATE tickets
                    SET status = 'REFUND_REQUESTED',
                        refund_requested_at = NOW(),
                        refund_reason = :reason,
                        lamport_timestamp = :lts,
                        updated_at = NOW()
                    WHERE id = :id
                """),
                {"reason": req.reason, "lts": lts, "id": str(ticket["id"])}
            )

        async with session.begin():
            await emit_event(
                event_type=EVENT_REFUND_REQUESTED,
                entity_type="ticket",
                entity_id=str(ticket["id"]),
                payload={
                    "ticket_number": req.ticket_number,
                    "razon": req.reason,
                    "monto": float(ticket["price_paid"]),
                    "completar_en": refund_complete_at.isoformat(),
                    "retardo_minutos": settings.refund_delay_minutes,
                    "lamport": lts,
                },
                node_id=1,
                pg_session=session,
            )

    return {
        "mensaje": "Solicitud de devolución registrada",
        "estado": "REFUND_REQUESTED",
        "numero_boleto": req.ticket_number.upper(),
        "monto_a_devolver": float(ticket["price_paid"]),
        "procesamiento_estimado": refund_complete_at.isoformat(),
        "retardo_consistencia_eventual": f"{settings.refund_delay_minutes} minutos",
        "lamport_timestamp": lts,
        "nota": (
            f"La devolución se procesará en aprox. {settings.refund_delay_minutes} minutos "
            "debido a la política de consistencia eventual del sistema distribuido."
        ),
    }


@router.get("/{ticket_number}/wallet")
async def get_wallet_pass(ticket_number: str):
    """
    Genera los datos para el pase de embarque digital (Apple Wallet / Google Wallet).
    Retorna la estructura PKPass y Google Wallet JWT lista para integrar.
    """
    ticket_data = await get_ticket(ticket_number)
    from app.services.wallet_service import generate_wallet_pass_data
    return generate_wallet_pass_data(ticket_data)


@router.get("/refund/{ticket_number}/status")
async def get_refund_status(ticket_number: str):
    """Consulta el estado de una solicitud de devolución."""
    async with get_node1_session() as session:
        result = await session.execute(
            text("""
                SELECT ticket_number, status, price_paid,
                       refund_requested_at, refund_completed_at, refund_reason
                FROM tickets WHERE ticket_number = :num
            """),
            {"num": ticket_number.upper()}
        )
        ticket = result.mappings().first()

    if not ticket:
        raise HTTPException(404, "Boleto no encontrado")

    now = datetime.now(timezone.utc)
    r = dict(ticket)

    estado_devolucion = None
    tiempo_restante = None

    if r["refund_requested_at"]:
        expected_complete = r["refund_requested_at"].replace(tzinfo=timezone.utc) + timedelta(
            minutes=settings.refund_delay_minutes
        )
        if now >= expected_complete and r["status"] == "REFUND_REQUESTED":
            # Procesar la devolución automáticamente
            await _complete_refund(ticket_number)
            estado_devolucion = "COMPLETADA"
        elif r["status"] == "REFUNDED":
            estado_devolucion = "COMPLETADA"
        else:
            remaining = (expected_complete - now).total_seconds()
            tiempo_restante = max(0, int(remaining))
            estado_devolucion = "EN_PROCESO"

    return {
        "numero_boleto": r["ticket_number"],
        "estado_boleto": r["status"],
        "estado_devolucion": estado_devolucion,
        "monto": float(r["price_paid"]),
        "solicitado_en": r["refund_requested_at"].isoformat() if r["refund_requested_at"] else None,
        "completado_en": r["refund_completed_at"].isoformat() if r["refund_completed_at"] else None,
        "razon": r["refund_reason"],
        "segundos_restantes": tiempo_restante,
    }


async def _complete_refund(ticket_number: str):
    """Completa el proceso de devolución (consistencia eventual)."""
    lamport = get_lamport_clock()
    lts = await lamport.tick()

    async with get_node1_session() as session:
        async with session.begin():
            result = await session.execute(
                text("SELECT id, flight_id, seat_id, class FROM tickets WHERE ticket_number = :num FOR UPDATE"),
                {"num": ticket_number.upper()}
            )
            ticket = result.mappings().first()
            if not ticket:
                return

            await session.execute(
                text("""
                    UPDATE tickets SET status = 'REFUNDED',
                           refund_completed_at = NOW(), lamport_timestamp = :lts
                    WHERE ticket_number = :num
                """),
                {"lts": lts, "num": ticket_number.upper()}
            )

            # Liberar el asiento
            if ticket["seat_id"]:
                await session.execute(
                    text("UPDATE seats SET status = 'AVAILABLE' WHERE id = :sid"),
                    {"sid": str(ticket["seat_id"])}
                )

            # Restaurar disponibilidad del vuelo
            class_col = {
                "ECONOMY": "seats_economy_available",
                "BUSINESS": "seats_business_available",
                "FIRST": "seats_first_available",
            }.get(ticket["class"], "seats_economy_available")

            await session.execute(
                text(f"UPDATE flights SET {class_col} = {class_col} + 1 WHERE id = :fid"),
                {"fid": str(ticket["flight_id"])}
            )

        async with session.begin():
            await emit_event(
                event_type=EVENT_REFUND_COMPLETED,
                entity_type="ticket",
                entity_id=str(ticket["id"]),
                payload={
                    "ticket_number": ticket_number,
                    "estado": "REFUNDED",
                    "lamport": lts,
                },
                node_id=1,
                pg_session=session,
            )


def _format_ticket(row) -> dict:
    r = dict(row)
    return {
        "numero_boleto": r.get("ticket_number"),
        "estado": r.get("status"),
        "clase": r.get("seat_class"),
        "precio_pagado": float(r.get("price_paid") or 0),
        "asiento": r.get("seat_number"),
        "vuelo": {
            "numero": r.get("flight_number"),
            "estado": r.get("flight_status"),
            "salida": r["departure_time"].isoformat() if r.get("departure_time") else None,
            "llegada": r["arrival_time"].isoformat() if r.get("arrival_time") else None,
            "duracion_minutos": r.get("duration_minutes"),
            "aeronave": r.get("aircraft_model"),
            "puerta": r.get("gate"),
        },
        "origen": {
            "iata": r.get("origin_iata"),
            "ciudad": r.get("origin_city"),
            "aeropuerto": r.get("origin_airport"),
            "pais": r.get("origin_country"),
        },
        "destino": {
            "iata": r.get("dest_iata"),
            "ciudad": r.get("dest_city"),
            "aeropuerto": r.get("dest_airport"),
            "pais": r.get("dest_country"),
        },
        "pasajero": {
            "nombre_completo": f"{r.get('first_name')} {r.get('last_name')}",
            "email": r.get("email"),
            "documento": f"{r.get('document_type')}: {r.get('document_number')}",
            "nacionalidad": r.get("nationality"),
            "telefono": r.get("phone"),
        },
        "emitido_en": r["created_at"].isoformat() if r.get("created_at") else None,
        "devolucion_solicitada": r["refund_requested_at"].isoformat() if r.get("refund_requested_at") else None,
        "devolucion_completada": r["refund_completed_at"].isoformat() if r.get("refund_completed_at") else None,
        "lamport_timestamp": r.get("lamport_timestamp"),
        "vector_clock": r.get("vector_clock"),
    }

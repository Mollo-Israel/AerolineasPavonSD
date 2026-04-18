"""
Gestor de eventos distribuidos.
Coordina la creación, registro y propagación de eventos entre los 3 nodos.

Cada operación crítica genera un evento con:
  - ID del nodo origen
  - Tipo de evento
  - Entidad afectada
  - Timestamp de Lamport
  - Reloj vectorial
  - Timestamp UTC
  - Payload con datos del evento
  - Estado de sincronización
"""
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from app.sync.lamport import get_lamport_clock
from app.sync.vector_clock import get_vector_clock, default_vector
from app.db.mongo import get_mongo_db_or_none


def _to_json(obj) -> str:
    """Serializa cualquier objeto a JSON de forma segura para JSONB en PostgreSQL."""
    return json.dumps(obj, default=str)

logger = logging.getLogger(__name__)

# Tipos de eventos del sistema
EVENT_SEAT_RESERVED = "SEAT_RESERVED"
EVENT_BOOKING_CONFIRMED = "BOOKING_CONFIRMED"
EVENT_TICKET_ISSUED = "TICKET_ISSUED"
EVENT_BOOKING_CANCELLED = "BOOKING_CANCELLED"
EVENT_REFUND_REQUESTED = "REFUND_REQUESTED"
EVENT_REFUND_COMPLETED = "REFUND_COMPLETED"
EVENT_FLIGHT_STATUS_CHANGED = "FLIGHT_STATUS_CHANGED"
EVENT_NODE_SYNC = "NODE_SYNC"
EVENT_CONFLICT_DETECTED = "CONFLICT_DETECTED"
EVENT_CONFLICT_RESOLVED = "CONFLICT_RESOLVED"


async def emit_event(
    event_type: str,
    entity_type: str,
    entity_id: str,
    payload: Dict[str, Any],
    node_id: int = 1,
    pg_session=None,
) -> Dict[str, Any]:
    """
    Emite un evento distribuido y lo persiste en MongoDB (Nodo 3) y PostgreSQL (Nodo 1).

    1. Incrementa el reloj de Lamport
    2. Incrementa el reloj vectorial
    3. Construye el documento de evento
    4. Lo persiste en MongoDB (Nodo 3 – log de eventos)
    5. Lo persiste en PostgreSQL si se pasa una sesión (Nodo 1)
    6. Encola para sincronización con Nodo 2

    Retorna el evento creado.
    """
    lamport = get_lamport_clock()
    vclock = get_vector_clock()

    lts = await lamport.tick()
    vc = await vclock.tick()

    event = {
        "_id": str(uuid.uuid4()),
        "event_type": event_type,
        "entity_type": entity_type,
        "entity_id": str(entity_id),
        "node_id": node_id,
        "lamport_timestamp": lts,
        "vector_clock": vc,
        "payload": payload,
        "sync_status": "PENDING",
        "synced_to_node2": False,
        "synced_to_node3": True,  # Ya estamos en el proceso de persistirlo en Nodo 3
        "created_at": datetime.now(timezone.utc),
    }

    # Persistir en MongoDB (Nodo 3)
    mongo_db = get_mongo_db_or_none()
    if mongo_db is not None:
        try:
            await mongo_db.eventos_distribuidos.insert_one(event.copy())
            event["sync_status"] = "SYNCED" if not pg_session else "PENDING"
        except Exception as e:
            logger.warning(f"Error persistiendo evento en Nodo 3: {e}")

    # Persistir en PostgreSQL (Nodo 1) si se pasa sesión
    if pg_session:
        try:
            from sqlalchemy import text
            await pg_session.execute(
                text("""
                    INSERT INTO distributed_events
                        (id, event_type, entity_type, entity_id, node_id,
                         lamport_timestamp, vector_clock, payload, sync_status,
                         synced_to_node2, synced_to_node3, created_at)
                    VALUES
                        (:id, :event_type, :entity_type, :entity_id, :node_id,
                         :lamport_timestamp, :vector_clock::jsonb, :payload::jsonb,
                         :sync_status, :synced_to_node2, :synced_to_node3, :created_at)
                """),
                {
                    "id": event["_id"],
                    "event_type": event_type,
                    "entity_type": entity_type,
                    "entity_id": str(entity_id),
                    "node_id": node_id,
                    "lamport_timestamp": lts,
                    "vector_clock": _to_json(vc),
                    "payload": _to_json(payload),
                    "sync_status": "PENDING",
                    "synced_to_node2": False,
                    "synced_to_node3": True,
                    "created_at": event["created_at"],
                }
            )
        except Exception as e:
            logger.warning(f"Error persistiendo evento en Nodo 1 (PostgreSQL): {e}")

    # Encolar para sincronización con Nodo 2
    if mongo_db is not None:
        try:
            await mongo_db.cola_sincronizacion.insert_one({
                "event_id": event["_id"],
                "event_type": event_type,
                "target_node": 2,
                "payload": event,
                "status": "PENDING",
                "retries": 0,
                "priority": _get_event_priority(event_type),
                "created_at": datetime.now(timezone.utc),
            })
        except Exception as e:
            logger.warning(f"Error encolando evento para sincronización: {e}")

    logger.info(
        f"[Evento] {event_type} | Entidad: {entity_type}#{entity_id} | "
        f"Lamport: {lts} | VC: {vc}"
    )
    return event


async def get_recent_events(limit: int = 50) -> list:
    """Obtiene los eventos más recientes del log distribuido."""
    mongo_db = get_mongo_db_or_none()
    if mongo_db is None:
        return []
    try:
        cursor = mongo_db.eventos_distribuidos.find(
            {}, {"_id": 0}
        ).sort("lamport_timestamp", -1).limit(limit)
        return await cursor.to_list(length=limit)
    except Exception as e:
        logger.warning(f"Error leyendo eventos del Nodo 3: {e}")
        return []


async def get_pending_sync_count() -> int:
    """Retorna el número de eventos pendientes de sincronizar."""
    mongo_db = get_mongo_db_or_none()
    if mongo_db is None:
        return 0
    try:
        return await mongo_db.cola_sincronizacion.count_documents({"status": "PENDING"})
    except Exception:
        return 0


def _get_event_priority(event_type: str) -> int:
    """Asigna prioridad de sincronización (mayor número = más urgente)."""
    priorities = {
        EVENT_SEAT_RESERVED: 10,
        EVENT_BOOKING_CONFIRMED: 9,
        EVENT_TICKET_ISSUED: 8,
        EVENT_BOOKING_CANCELLED: 7,
        EVENT_REFUND_REQUESTED: 6,
        EVENT_REFUND_COMPLETED: 5,
        EVENT_FLIGHT_STATUS_CHANGED: 4,
        EVENT_NODE_SYNC: 2,
    }
    return priorities.get(event_type, 1)


async def detect_seat_conflict(
    flight_id: str,
    seat_number: str,
    booking_id_a: str,
    booking_id_b: str,
    vc_a: dict,
    vc_b: dict,
) -> Optional[Dict]:
    """
    Detecta conflicto de doble reserva del mismo asiento.
    Usa relojes vectoriales para determinar si son concurrentes.
    Política de resolución: el evento con menor Lamport timestamp gana.
    Si empatan, gana el nodo con menor ID.
    """
    from app.sync.vector_clock import are_concurrent

    if are_concurrent(vc_a, vc_b):
        conflict = {
            "tipo": "DOBLE_RESERVA",
            "vuelo_id": flight_id,
            "asiento": seat_number,
            "reserva_a": booking_id_a,
            "reserva_b": booking_id_b,
            "relacion_causal": "CONCURRENTE",
            "descripcion": "Dos reservas concurrentes detectadas para el mismo asiento",
        }
        logger.warning(f"[CONFLICTO] Doble reserva detectada: {conflict}")

        mongo_db = get_mongo_db_or_none()
        if mongo_db:
            await emit_event(
                event_type=EVENT_CONFLICT_DETECTED,
                entity_type="seat",
                entity_id=f"{flight_id}:{seat_number}",
                payload=conflict,
            )
        return conflict
    return None

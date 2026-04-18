"""
Rutas de sincronización distribuida.
Muestra el estado del sistema distribuido y permite operaciones manuales.
"""
import logging
from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from app.db.postgres import get_node1_session
from app.db.mongo import get_mongo_db_or_none
from app.sync.lamport import get_lamport_clock
from app.sync.vector_clock import get_vector_clock

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/state")
async def get_sync_state():
    """Estado completo de sincronización del sistema distribuido."""
    lamport = get_lamport_clock()
    vclock = get_vector_clock()

    from app.db.postgres import get_node1_status, get_node2_status
    from app.db.mongo import get_mongo_status
    nodo1 = await get_node1_status()
    nodo2 = await get_node2_status()
    nodo3 = await get_mongo_status()

    # Estado desde PostgreSQL
    async with get_node1_session() as session:
        sync_state = await session.execute(text("""
            SELECT node_id, last_lamport, vector_clock, last_sync_at, is_online
            FROM node_sync_state ORDER BY node_id
        """))
        states = [dict(r) for r in sync_state.mappings().all()]

        # Eventos pendientes en PostgreSQL
        pending_pg = await session.execute(text("""
            SELECT COUNT(*) FROM distributed_events WHERE sync_status = 'PENDING'
        """))
        pending_pg_count = pending_pg.scalar()

    # Cola de sincronización en MongoDB
    mongo_db = get_mongo_db_or_none()
    pending_mongo = 0
    cola_items = []
    if mongo_db:
        try:
            pending_mongo = await mongo_db.cola_sincronizacion.count_documents({"status": "PENDING"})
            cursor = mongo_db.cola_sincronizacion.find(
                {"status": "PENDING"}, {"_id": 0, "payload": 0}
            ).sort("priority", -1).limit(10)
            cola_items = await cursor.to_list(length=10)
        except Exception:
            pass

    return {
        "reloj_lamport_actual": lamport.snapshot(),
        "vector_clock_actual": vclock.snapshot(),
        "nodo_actual": 1,
        "estado_nodos": [
            {
                "nodo_id": s["node_id"],
                "lamport": s["last_lamport"],
                "vector_clock": s["vector_clock"],
                "en_linea": s["is_online"],
                "ultima_sync": s["last_sync_at"].isoformat() if s["last_sync_at"] else None,
            }
            for s in states
        ],
        "conectividad": {
            "nodo1": nodo1,
            "nodo2": nodo2,
            "nodo3": nodo3,
        },
        "cola_sincronizacion": {
            "pendientes_postgres": pending_pg_count,
            "pendientes_mongodb": pending_mongo,
            "items_pendientes": [
                {
                    "tipo": item.get("event_type"),
                    "nodo_destino": item.get("target_node"),
                    "prioridad": item.get("priority"),
                    "reintentos": item.get("retries", 0),
                    "creado_en": item["created_at"].isoformat() if item.get("created_at") else None,
                }
                for item in cola_items
            ],
        },
    }


@router.post("/trigger")
async def trigger_sync():
    """
    Dispara una sincronización manual del Nodo 1 al Nodo 2.
    Propaga eventos pendientes.
    """
    lamport = get_lamport_clock()
    lts = await lamport.tick()

    synced = 0
    errors = 0

    async with get_node1_session() as session_n1:
        # Obtener eventos pendientes de sync con Nodo 2
        result = await session_n1.execute(text("""
            SELECT id, event_type, entity_type, entity_id, node_id,
                   lamport_timestamp, vector_clock, payload
            FROM distributed_events
            WHERE synced_to_node2 = FALSE
            ORDER BY lamport_timestamp ASC
            LIMIT 100
        """))
        pending_events = result.mappings().all()

        from app.db.postgres import get_node2_session
        try:
            async with get_node2_session() as session_n2:
                for event in pending_events:
                    try:
                        await session_n2.execute(text("""
                            INSERT INTO distributed_events
                                (id, event_type, entity_type, entity_id, node_id,
                                 lamport_timestamp, vector_clock, payload, sync_status,
                                 synced_to_node2, synced_to_node3)
                            VALUES
                                (:id, :event_type, :entity_type, :entity_id, :node_id,
                                 :lamport_timestamp, :vector_clock::jsonb, :payload::jsonb,
                                 'SYNCED', TRUE, TRUE)
                            ON CONFLICT (id) DO UPDATE SET sync_status = 'SYNCED'
                        """), dict(event))
                        synced += 1
                    except Exception:
                        errors += 1

                await session_n2.commit()

            # Actualizar estado sync en Nodo 1
            if synced > 0:
                event_ids = [str(e["id"]) for e in pending_events[:synced]]
                for eid in event_ids:
                    await session_n1.execute(
                        text("UPDATE distributed_events SET synced_to_node2=TRUE, sync_status='SYNCED' WHERE id=:id"),
                        {"id": eid}
                    )
                await session_n1.commit()

        except Exception as e:
            errors = len(pending_events)

    from app.sync.event_manager import emit_event, EVENT_NODE_SYNC
    await emit_event(
        event_type=EVENT_NODE_SYNC,
        entity_type="system",
        entity_id="sync_operation",
        payload={"eventos_sincronizados": synced, "errores": errors, "lamport": lts},
    )

    return {
        "mensaje": "Sincronización completada",
        "eventos_sincronizados": synced,
        "errores": errors,
        "lamport_timestamp": lts,
    }


@router.post("/simulate-conflict")
async def simulate_conflict():
    """
    Simula un conflicto de doble reserva concurrente entre nodos para demo.
    Crea dos eventos concurrentes con relojes vectoriales incomparables y
    los resuelve usando la política Lamport + node_id como desempate.
    """
    from app.sync.event_manager import emit_event, EVENT_CONFLICT_DETECTED, EVENT_CONFLICT_RESOLVED
    from app.sync.vector_clock import VectorClock, compare_vectors, CausalRelation
    import uuid

    lamport = get_lamport_clock()

    # Simular reloj vectorial del Nodo 1 (avant)
    vc_node1 = VectorClock(node_id=1, initial={"1": 5, "2": 3, "3": 2})
    # Simular reloj vectorial del Nodo 2 (concurrente – valores no comparables)
    vc_node2 = VectorClock(node_id=2, initial={"1": 4, "2": 6, "3": 2})

    snap1 = vc_node1.snapshot()
    snap2 = vc_node2.snapshot()
    relacion = compare_vectors(snap1, snap2)

    lts_a = await lamport.tick()
    lts_b = await lamport.tick()

    # IDs sintéticos para la simulación – no dependen de ningún vuelo real en BD.
    # Esta simulación modela el algoritmo de detección/resolución de conflictos;
    # no modifica ningún dato de vuelo ni asiento existente.
    flight_id = "sim-00000000-0000-0000-0000-000000000001"
    seat_demo = "SIM-DEMO"
    booking_a = str(uuid.uuid4())
    booking_b = str(uuid.uuid4())

    # Registrar conflicto detectado
    conflict_payload = {
        "tipo": "DOBLE_RESERVA",
        "descripcion": "Simulación de conflicto: dos reservas concurrentes en el mismo asiento",
        "vuelo_id": flight_id,
        "asiento": seat_demo,
        "reserva_a": booking_a,
        "reserva_b": booking_b,
        "nodo_a": 1,
        "nodo_b": 2,
        "lamport_a": lts_a,
        "lamport_b": lts_b,
        "vector_clock_a": snap1,
        "vector_clock_b": snap2,
        "relacion_causal": relacion.value,
        "es_concurrente": relacion == CausalRelation.CONCURRENT,
    }

    await emit_event(
        event_type=EVENT_CONFLICT_DETECTED,
        entity_type="seat",
        entity_id=f"{flight_id}:{seat_demo}",
        payload=conflict_payload,
    )

    # Resolver con política: menor Lamport gana; empate → menor node_id
    if lts_a < lts_b:
        ganador = {"reserva": booking_a, "nodo": 1, "lamport": lts_a, "razon": "Menor Lamport timestamp"}
        perdedor = {"reserva": booking_b, "nodo": 2}
    elif lts_b < lts_a:
        ganador = {"reserva": booking_b, "nodo": 2, "lamport": lts_b, "razon": "Menor Lamport timestamp"}
        perdedor = {"reserva": booking_a, "nodo": 1}
    else:
        ganador = {"reserva": booking_a, "nodo": 1, "lamport": lts_a, "razon": "Empate Lamport → menor node_id gana"}
        perdedor = {"reserva": booking_b, "nodo": 2}

    lts_res = await lamport.tick()
    await emit_event(
        event_type=EVENT_CONFLICT_RESOLVED,
        entity_type="seat",
        entity_id=f"{flight_id}:{seat_demo}",
        payload={
            "descripcion": "Conflicto resuelto por política Lamport + node_id",
            "ganador": ganador,
            "perdedor": perdedor,
            "asiento_asignado_a": ganador["reserva"],
            "lamport_resolucion": lts_res,
        },
    )

    logger.info(f"[DEMO] Conflicto simulado resuelto. Ganador: Nodo {ganador['nodo']}")

    return {
        "mensaje": "Conflicto simulado y resuelto exitosamente",
        "descripcion": (
            "Se simularon dos reservas concurrentes (escenario sintético) "
            "desde los nodos 1 y 2 simultáneamente. "
            "Los relojes vectoriales son incomparables (eventos concurrentes). "
            "La política de resolución asigna el asiento al evento con menor Lamport timestamp. "
            "Esta simulación no modifica vuelos ni asientos reales en la base de datos."
        ),
        "relacion_causal": relacion.value,
        "es_concurrente": relacion == CausalRelation.CONCURRENT,
        "relojes": {
            "nodo1": {"vector_clock": snap1, "lamport": lts_a},
            "nodo2": {"vector_clock": snap2, "lamport": lts_b},
        },
        "resolucion": {
            "politica": "Menor Lamport timestamp; empate → menor ID de nodo",
            "ganador": ganador,
            "perdedor": perdedor,
            "lamport_resolucion": lts_res,
        },
        "eventos_generados": [EVENT_CONFLICT_DETECTED, EVENT_CONFLICT_RESOLVED],
    }


@router.post("/simulate-node-failure")
async def simulate_node_failure():
    """
    Simula la caída del Nodo 2 y muestra el comportamiento del sistema
    (degradación controlada: escrituras críticas solo en Nodo 1).
    """
    from app.db.postgres import get_node2_status
    nodo2 = await get_node2_status()

    lamport = get_lamport_clock()
    lts = await lamport.tick()

    from app.sync.event_manager import emit_event, EVENT_NODE_SYNC
    await emit_event(
        event_type=EVENT_NODE_SYNC,
        entity_type="system",
        entity_id="node_failure_simulation",
        payload={
            "descripcion": "Simulación de caída del Nodo 2",
            "nodo_caido": 2,
            "politica": "El sistema continúa operando con Nodo 1 (primario). Las escrituras críticas se mantienen en Nodo 1 hasta que Nodo 2 se recupere.",
            "estado_nodo2": nodo2,
            "lamport": lts,
        },
    )

    return {
        "mensaje": "Simulación de caída de nodo registrada",
        "descripcion": (
            "El sistema distribuido Aerolíneas Pavón implementa degradación controlada. "
            "Cuando el Nodo 2 (réplica) no está disponible, el sistema continúa procesando "
            "reservas y compras en el Nodo 1 (primario). Al recuperarse el Nodo 2, "
            "el worker de sincronización propaga todos los eventos pendientes."
        ),
        "nodo_afectado": 2,
        "tipo": "replica",
        "impacto": "Solo operaciones de lectura en modo degradado. Escrituras críticas siguen disponibles.",
        "recuperacion": "Usar POST /api/sync/trigger para propagar eventos pendientes al recuperarse.",
        "estado_actual_nodo2": nodo2,
        "lamport_timestamp": lts,
    }


@router.get("/node-routing")
async def get_node_routing():
    """
    Retorna la política regional de enrutamiento de nodos.
    Muestra qué aeropuertos corresponden a cada región y el estado actual de disponibilidad.
    """
    from app.db.postgres import get_node1_status, get_node2_status
    from app.db.mongo import get_mongo_status
    from app.services.node_routing_service import (
        REGION_LATAM_NORTH, REGION_LATAM_SOUTH, REGION_GLOBAL,
        check_service_availability,
    )

    n1 = await get_node1_status()
    n2 = await get_node2_status()
    n3 = await get_mongo_status()

    availability = check_service_availability(
        origin="CCS", destination="BOG",
        node1_online=n1.get("online", False),
        node2_online=n2.get("online", False),
        node3_online=n3.get("online", False),
    )

    return {
        "politica": {
            "nodo1_postgresql_primario": {
                "rol": "Escritura crítica (reservas, compras, cancelaciones)",
                "regiones_cubiertas": "TODAS",
                "si_cae": "Sistema NO puede procesar reservas ni compras. Mensaje claro al usuario.",
            },
            "nodo2_postgresql_replica": {
                "rol": "Lectura (búsquedas de vuelos)",
                "regiones_cubiertas": "TODAS (espejo del Nodo 1)",
                "si_cae": "Las búsquedas se redirigen al Nodo 1. Degradación de rendimiento leve.",
            },
            "nodo3_mongodb": {
                "rol": "Registro de eventos distribuidos y cola de sincronización",
                "regiones_cubiertas": "Sistema completo",
                "si_cae": "Eventos no se registran en MongoDB. Operaciones críticas siguen en PG Nodo 1.",
            },
        },
        "regiones": {
            "LATAM_NORTH": sorted(REGION_LATAM_NORTH),
            "LATAM_SOUTH": sorted(REGION_LATAM_SOUTH),
            "GLOBAL":      sorted(REGION_GLOBAL),
        },
        "estado_actual": {
            "nodo1": n1,
            "nodo2": n2,
            "nodo3": n3,
        },
        "disponibilidad_servicio": availability,
    }


@router.get("/service-check")
async def check_service(origin: str = "CCS", destination: str = "BOG"):
    """
    Verifica si el servicio está disponible para una ruta específica.
    Útil para el frontend para mostrar mensajes claros al usuario antes de intentar reservar.
    """
    from app.db.postgres import get_node1_status, get_node2_status
    from app.db.mongo import get_mongo_status
    from app.services.node_routing_service import check_service_availability

    n1 = await get_node1_status()
    n2 = await get_node2_status()
    n3 = await get_mongo_status()

    return check_service_availability(
        origin=origin.upper(),
        destination=destination.upper(),
        node1_online=n1.get("online", False),
        node2_online=n2.get("online", False),
        node3_online=n3.get("online", False),
    )

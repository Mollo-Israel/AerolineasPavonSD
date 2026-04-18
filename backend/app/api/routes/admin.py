"""
Rutas del dashboard administrativo.
Métricas globales y por vuelo específico.
"""
import json
import logging
import os
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from app.db.postgres import get_node1_session
from app.db.mongo import get_mongo_db_or_none
from app.sync.event_manager import get_recent_events, get_pending_sync_count

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/dashboard/global")
async def global_dashboard():
    """
    Dashboard global del sistema:
    - Resumen de vuelos por estado
    - Totales de reservas y boletos
    - Ingresos por clase
    - Estado de sincronización entre nodos
    - Cola de eventos pendientes
    """
    async with get_node1_session() as session:
        # Vuelos por estado
        vuelos_estado = await session.execute(text("""
            SELECT status, COUNT(*) as total
            FROM flights
            GROUP BY status
            ORDER BY total DESC
        """))
        vuelos_por_estado = {r["status"]: r["total"] for r in vuelos_estado.mappings().all()}

        # Totales de reservas
        reservas = await session.execute(text("""
            SELECT status, COUNT(*) as total
            FROM bookings
            GROUP BY status
        """))
        reservas_por_estado = {r["status"]: r["total"] for r in reservas.mappings().all()}

        # Totales de boletos
        boletos = await session.execute(text("""
            SELECT status, COUNT(*) as total
            FROM tickets
            GROUP BY status
        """))
        boletos_por_estado = {r["status"]: r["total"] for r in boletos.mappings().all()}

        # Ingresos por clase
        ingresos = await session.execute(text("""
            SELECT class, SUM(price_paid) as total_ingresos, COUNT(*) as cantidad
            FROM tickets
            WHERE status IN ('ACTIVE', 'USED')
            GROUP BY class
        """))
        ingresos_por_clase = {
            r["class"]: {"ingresos": float(r["total_ingresos"] or 0), "cantidad": r["cantidad"]}
            for r in ingresos.mappings().all()
        }

        # Asientos: total, vendidos, reservados, disponibles
        asientos_stats = await session.execute(text("""
            SELECT
                SUM(seats_economy_total + seats_business_total + seats_first_total) AS total,
                SUM(
                    (seats_economy_total - seats_economy_available) +
                    (seats_business_total - seats_business_available) +
                    (seats_first_total - seats_first_available)
                ) AS vendidos,
                SUM(seats_economy_available + seats_business_available + seats_first_available) AS disponibles
            FROM flights WHERE status NOT IN ('CANCELLED')
        """))
        asientos_row = asientos_stats.mappings().first()

        # Reservas pendientes (asientos RESERVED en tabla seats)
        reservados_count = await session.execute(text(
            "SELECT COUNT(*) FROM seats WHERE status = 'RESERVED'"
        ))

        # Devoluciones
        devoluciones = await session.execute(text("""
            SELECT status, COUNT(*) as total
            FROM tickets WHERE status IN ('REFUND_REQUESTED', 'REFUNDED')
            GROUP BY status
        """))
        dev_map = {r["status"]: r["total"] for r in devoluciones.mappings().all()}

        # Vuelos retrasados y cancelados (ya están en por_estado)

        # Top 5 rutas por número de boletos vendidos
        top_rutas = await session.execute(text("""
            SELECT
                oa.iata_code AS origen, oa.city AS ciudad_origen,
                da.iata_code AS destino, da.city AS ciudad_destino,
                COUNT(t.id) AS boletos
            FROM flights f
            JOIN airports oa ON oa.id = f.origin_airport_id
            JOIN airports da ON da.id = f.destination_airport_id
            LEFT JOIN tickets t ON t.flight_id = f.id AND t.status IN ('ACTIVE','USED')
            GROUP BY oa.iata_code, oa.city, da.iata_code, da.city
            ORDER BY boletos DESC NULLS LAST
            LIMIT 5
        """))

        # Top 5 aeronaves por número de vuelos
        top_aeronaves = await session.execute(text("""
            SELECT ac.model, ac.registration, COUNT(f.id) AS vuelos
            FROM flights f
            JOIN aircraft ac ON ac.id = f.aircraft_id
            GROUP BY ac.model, ac.registration
            ORDER BY vuelos DESC
            LIMIT 5
        """))

        # Vuelos por fecha (próximos 14 días)
        vuelos_por_fecha = await session.execute(text("""
            SELECT
                DATE(departure_time AT TIME ZONE 'UTC') AS fecha,
                COUNT(*) AS vuelos
            FROM flights
            WHERE departure_time >= NOW()
              AND departure_time <= NOW() + INTERVAL '14 days'
              AND status NOT IN ('CANCELLED')
            GROUP BY fecha ORDER BY fecha ASC
        """))

        # Ventas por fecha (últimos 14 días)
        ventas_por_fecha = await session.execute(text("""
            SELECT
                DATE(created_at AT TIME ZONE 'UTC') AS fecha,
                COUNT(*) AS boletos,
                SUM(price_paid) AS ingresos
            FROM tickets
            WHERE created_at >= NOW() - INTERVAL '14 days'
              AND status IN ('ACTIVE','USED')
            GROUP BY fecha ORDER BY fecha ASC
        """))

        # Ocupación promedio
        ocupacion = await session.execute(text("""
            SELECT
                AVG(
                    CASE WHEN (seats_economy_total + seats_business_total + seats_first_total) > 0
                    THEN 100.0 * (
                        (seats_economy_total - seats_economy_available) +
                        (seats_business_total - seats_business_available) +
                        (seats_first_total - seats_first_available)
                    ) / NULLIF(seats_economy_total + seats_business_total + seats_first_total, 0)
                    ELSE 0 END
                ) AS ocupacion_promedio,
                COUNT(*) as total_vuelos
            FROM flights
            WHERE status NOT IN ('CANCELLED')
        """))
        ocup_row = ocupacion.mappings().first()

        # Top 5 vuelos por ingresos
        top_vuelos = await session.execute(text("""
            SELECT
                f.flight_number,
                oa.iata_code AS origin,
                da.iata_code AS destination,
                COUNT(t.id) as boletos_vendidos,
                SUM(t.price_paid) as ingresos
            FROM flights f
            JOIN airports oa ON oa.id = f.origin_airport_id
            JOIN airports da ON da.id = f.destination_airport_id
            LEFT JOIN tickets t ON t.flight_id = f.id AND t.status IN ('ACTIVE','USED')
            GROUP BY f.id, f.flight_number, oa.iata_code, da.iata_code
            ORDER BY ingresos DESC NULLS LAST
            LIMIT 5
        """))
        top_5 = [
            {
                "vuelo": r["flight_number"],
                "ruta": f"{r['origin']} → {r['destination']}",
                "boletos": r["boletos_vendidos"],
                "ingresos": float(r["ingresos"] or 0),
            }
            for r in top_vuelos.mappings().all()
        ]

        # Eventos distribuidos recientes
        eventos_recientes = await get_recent_events(20)
        pendientes_sync = await get_pending_sync_count()

        # Estado de los nodos
        from app.db.postgres import get_node1_status, get_node2_status
        from app.db.mongo import get_mongo_status
        nodo1 = await get_node1_status()
        nodo2 = await get_node2_status()
        nodo3 = await get_mongo_status()

    total_asientos = int(asientos_row["total"] or 0)
    vendidos = int(asientos_row["vendidos"] or 0)
    disponibles = int(asientos_row["disponibles"] or 0)
    reservados = int(reservados_count.scalar() or 0)

    return {
        "vuelos": {
            "por_estado": vuelos_por_estado,
            "total": sum(vuelos_por_estado.values()),
            "retrasados": vuelos_por_estado.get("DELAYED", 0),
            "cancelados": vuelos_por_estado.get("CANCELLED", 0),
        },
        "reservas": {
            "por_estado": reservas_por_estado,
            "total": sum(reservas_por_estado.values()),
        },
        "boletos": {
            "por_estado": boletos_por_estado,
            "total": sum(boletos_por_estado.values()),
            "activos": boletos_por_estado.get("ACTIVE", 0),
        },
        "asientos": {
            "total": total_asientos,
            "vendidos": vendidos,
            "reservados": reservados,
            "disponibles": disponibles,
        },
        "devoluciones": {
            "pendientes": dev_map.get("REFUND_REQUESTED", 0),
            "completadas": dev_map.get("REFUNDED", 0),
        },
        "ingresos": {
            "por_clase": ingresos_por_clase,
            "total": sum(v["ingresos"] for v in ingresos_por_clase.values()),
        },
        "ocupacion": {
            "promedio_porcentaje": round(float(ocup_row["ocupacion_promedio"] or 0), 2),
            "total_vuelos": ocup_row["total_vuelos"],
        },
        "top_vuelos": top_5,
        "top_rutas": [
            {
                "origen": r["origen"], "ciudad_origen": r["ciudad_origen"],
                "destino": r["destino"], "ciudad_destino": r["ciudad_destino"],
                "boletos": r["boletos"] or 0,
            }
            for r in top_rutas.mappings().all()
        ],
        "top_aeronaves": [
            {"modelo": r["model"], "matricula": r["registration"], "vuelos": r["vuelos"]}
            for r in top_aeronaves.mappings().all()
        ],
        "vuelos_por_fecha": [
            {"fecha": str(r["fecha"]), "vuelos": r["vuelos"]}
            for r in vuelos_por_fecha.mappings().all()
        ],
        "ventas_por_fecha": [
            {
                "fecha": str(r["fecha"]),
                "boletos": r["boletos"],
                "ingresos": float(r["ingresos"] or 0),
            }
            for r in ventas_por_fecha.mappings().all()
        ],
        "sincronizacion": {
            "eventos_recientes": [_format_event(e) for e in eventos_recientes],
            "eventos_pendientes_sync": pendientes_sync,
        },
        "nodos": {
            "nodo1_postgresql_principal": nodo1,
            "nodo2_postgresql_replica": nodo2,
            "nodo3_mongodb_eventos": nodo3,
        },
    }


@router.get("/dashboard/flight/{flight_id}")
async def flight_dashboard(flight_id: str):
    """Dashboard específico de un vuelo."""
    async with get_node1_session() as session:
        # Datos del vuelo
        flight_result = await session.execute(text("""
            SELECT
                f.*,
                oa.iata_code AS origin_iata, oa.city AS origin_city,
                da.iata_code AS dest_iata, da.city AS dest_city,
                ac.model AS aircraft_model
            FROM flights f
            JOIN airports oa ON oa.id = f.origin_airport_id
            JOIN airports da ON da.id = f.destination_airport_id
            LEFT JOIN aircraft ac ON ac.id = f.aircraft_id
            WHERE f.id = :flight_id
        """), {"flight_id": flight_id})
        flight = flight_result.mappings().first()

        if not flight:
            raise HTTPException(404, "Vuelo no encontrado")

        # Asientos por estado y clase
        seats_stats = await session.execute(text("""
            SELECT class, status, COUNT(*) as total
            FROM seats
            WHERE flight_id = :flight_id
            GROUP BY class, status
            ORDER BY class, status
        """), {"flight_id": flight_id})

        seat_map = {}
        for r in seats_stats.mappings().all():
            cls = r["class"]
            if cls not in seat_map:
                seat_map[cls] = {}
            seat_map[cls][r["status"]] = r["total"]

        # Ingresos del vuelo
        ingresos = await session.execute(text("""
            SELECT
                SUM(t.price_paid) as total_ingresos,
                COUNT(*) as boletos_activos
            FROM tickets t
            WHERE t.flight_id = :flight_id AND t.status IN ('ACTIVE','USED')
        """), {"flight_id": flight_id})
        ing_row = ingresos.mappings().first()

        # Timeline de reservas por hora
        timeline = await session.execute(text("""
            SELECT
                DATE_TRUNC('hour', b.created_at) as hora,
                COUNT(*) as reservas
            FROM bookings b
            WHERE b.flight_id = :flight_id
            GROUP BY hora
            ORDER BY hora ASC
        """), {"flight_id": flight_id})
        reservas_timeline = [
            {"hora": r["hora"].isoformat(), "reservas": r["reservas"]}
            for r in timeline.mappings().all()
        ]

        # Eventos distribuidos de este vuelo
        mongo_db = get_mongo_db_or_none()
        eventos_vuelo = []
        if mongo_db:
            try:
                cursor = mongo_db.eventos_distribuidos.find(
                    {"payload.flight_id": flight_id},
                    {"_id": 0}
                ).sort("lamport_timestamp", -1).limit(20)
                eventos_vuelo = await cursor.to_list(length=20)
            except Exception:
                pass

    f = dict(flight)
    total_seats = (f.get("seats_economy_total", 0) +
                   f.get("seats_business_total", 0) +
                   f.get("seats_first_total", 0))
    available_seats = (f.get("seats_economy_available", 0) +
                       f.get("seats_business_available", 0) +
                       f.get("seats_first_available", 0))
    sold_seats = total_seats - available_seats

    return {
        "vuelo": {
            "id": str(f["id"]),
            "numero": f.get("flight_number"),
            "origen": f.get("origin_iata"),
            "ciudad_origen": f.get("origin_city"),
            "destino": f.get("dest_iata"),
            "ciudad_destino": f.get("dest_city"),
            "salida": f["departure_time"].isoformat() if f.get("departure_time") else None,
            "llegada": f["arrival_time"].isoformat() if f.get("arrival_time") else None,
            "duracion_minutos": f.get("duration_minutes"),
            "estado": f.get("status"),
            "aeronave": f.get("aircraft_model"),
        },
        "asientos": {
            "total": total_seats,
            "vendidos": sold_seats,
            "disponibles": available_seats,
            "porcentaje_ocupacion": round(100 * sold_seats / total_seats, 1) if total_seats > 0 else 0,
            "por_clase": seat_map,
        },
        "ingresos": {
            "total": float(ing_row["total_ingresos"] or 0),
            "boletos_vendidos": ing_row["boletos_activos"],
        },
        "timeline_reservas": reservas_timeline,
        "eventos_distribuidos": [_format_event(e) for e in eventos_vuelo],
        "precios": {
            "economy": float(f.get("price_economy") or 0),
            "business": float(f.get("price_business") or 0),
            "first": float(f.get("price_first") or 0),
        },
        "lamport_timestamp": f.get("lamport_timestamp"),
    }


@router.get("/flights/list")
async def list_flights_admin(limit: int = 50, offset: int = 0):
    """Lista todos los vuelos para el panel administrativo."""
    async with get_node1_session() as session:
        result = await session.execute(text("""
            SELECT
                f.id, f.flight_number, f.status, f.departure_time, f.arrival_time,
                f.seats_economy_available, f.seats_business_available, f.seats_first_available,
                f.seats_economy_total, f.seats_business_total, f.seats_first_total,
                f.price_economy, f.price_business, f.price_first,
                oa.iata_code AS origin, oa.city AS origin_city,
                da.iata_code AS destination, da.city AS dest_city,
                COUNT(t.id) as boletos_vendidos
            FROM flights f
            JOIN airports oa ON oa.id = f.origin_airport_id
            JOIN airports da ON da.id = f.destination_airport_id
            LEFT JOIN tickets t ON t.flight_id = f.id AND t.status IN ('ACTIVE','USED')
            GROUP BY f.id, oa.iata_code, oa.city, da.iata_code, da.city
            ORDER BY f.departure_time ASC
            LIMIT :limit OFFSET :offset
        """), {"limit": limit, "offset": offset})

        rows = result.mappings().all()
        total = await session.execute(text("SELECT COUNT(*) FROM flights"))
        total_count = total.scalar()

    return {
        "vuelos": [_format_admin_flight(r) for r in rows],
        "total": total_count,
        "limit": limit,
        "offset": offset,
    }


@router.get("/sync/events")
async def get_sync_events(limit: int = 50):
    """Obtiene el log de eventos distribuidos para el panel de sincronización."""
    events = await get_recent_events(limit)
    pending = await get_pending_sync_count()
    return {
        "eventos": [_format_event(e) for e in events],
        "total": len(events),
        "pendientes_sync": pending,
    }


@router.get("/dataset/metrics")
async def dataset_metrics():
    """
    Métricas completas del dataset cargado.
    Permite verificar que el CSV fue cargado correctamente.
    """
    async with get_node1_session() as session:
        # Totales generales
        totales = await session.execute(text("""
            SELECT
                COUNT(*) AS total_vuelos,
                COUNT(DISTINCT origin_airport_id) AS origenes_distintos,
                COUNT(DISTINCT destination_airport_id) AS destinos_distintos,
                COUNT(DISTINCT aircraft_id) AS aeronaves_distintas,
                MIN(departure_time) AS vuelo_mas_antiguo,
                MAX(departure_time) AS vuelo_mas_reciente,
                SUM(seats_economy_total + seats_business_total + seats_first_total) AS total_asientos,
                SUM(seats_economy_total + seats_business_total + seats_first_total
                    - seats_economy_available - seats_business_available - seats_first_available
                ) AS asientos_ocupados
            FROM flights
        """))
        t = dict(totales.mappings().first())

        # Por estado
        por_estado = await session.execute(text("""
            SELECT status, COUNT(*) as total
            FROM flights GROUP BY status ORDER BY total DESC
        """))
        estados = {r["status"]: r["total"] for r in por_estado.mappings().all()}

        # Top 10 orígenes
        top_origenes = await session.execute(text("""
            SELECT a.iata_code, a.city, a.country, COUNT(f.id) AS vuelos
            FROM flights f
            JOIN airports a ON a.id = f.origin_airport_id
            GROUP BY a.iata_code, a.city, a.country
            ORDER BY vuelos DESC LIMIT 10
        """))

        # Top 10 destinos
        top_destinos = await session.execute(text("""
            SELECT a.iata_code, a.city, a.country, COUNT(f.id) AS vuelos
            FROM flights f
            JOIN airports a ON a.id = f.destination_airport_id
            GROUP BY a.iata_code, a.city, a.country
            ORDER BY vuelos DESC LIMIT 10
        """))

        # Vuelos por aeronave
        por_aeronave = await session.execute(text("""
            SELECT ac.model, ac.registration, COUNT(f.id) AS vuelos
            FROM flights f
            JOIN aircraft ac ON ac.id = f.aircraft_id
            GROUP BY ac.model, ac.registration
            ORDER BY vuelos DESC
        """))

        # Rutas más populares (por volumen)
        top_rutas = await session.execute(text("""
            SELECT
                oa.iata_code AS origen, oa.city AS ciudad_origen,
                da.iata_code AS destino, da.city AS ciudad_destino,
                COUNT(*) AS frecuencia,
                AVG(f.price_economy) AS precio_promedio
            FROM flights f
            JOIN airports oa ON oa.id = f.origin_airport_id
            JOIN airports da ON da.id = f.destination_airport_id
            GROUP BY oa.iata_code, oa.city, da.iata_code, da.city
            ORDER BY frecuencia DESC LIMIT 10
        """))

        # Por fecha (agrupado por mes)
        por_mes = await session.execute(text("""
            SELECT
                TO_CHAR(departure_time, 'YYYY-MM') AS mes,
                COUNT(*) AS vuelos
            FROM flights
            GROUP BY mes ORDER BY mes ASC LIMIT 24
        """))

        # Rango de precios
        precios = await session.execute(text("""
            SELECT
                MIN(price_economy) AS precio_min,
                MAX(price_economy) AS precio_max,
                AVG(price_economy) AS precio_promedio,
                MIN(price_business) AS biz_min,
                MAX(price_business) AS biz_max,
                MIN(price_first) AS first_min,
                MAX(price_first) AS first_max
            FROM flights WHERE price_economy IS NOT NULL
        """))
        pr = dict(precios.mappings().first())

    total_asientos = int(t.get("total_asientos") or 0)
    asientos_ocupados = int(t.get("asientos_ocupados") or 0)

    # Contar vuelos del dataset real (PA%) vs seed (AP%)
    async with get_node1_session() as session2:
        csv_count_result = await session2.execute(
            text("SELECT COUNT(*) FROM flights WHERE flight_number LIKE 'PA%'")
        )
        seed_count_result = await session2.execute(
            text("SELECT COUNT(*) FROM flights WHERE flight_number LIKE 'AP%'")
        )
        csv_flight_count = int(csv_count_result.scalar() or 0)
        seed_flight_count = int(seed_count_result.scalar() or 0)

    has_real_dataset = csv_flight_count > 0
    data_source = "DATASET_REAL" if has_real_dataset else "SOLO_SEED_DEMO"

    return {
        "fuente_datos": {
            "tipo": data_source,
            "vuelos_dataset_csv": csv_flight_count,
            "vuelos_seed_demo": seed_flight_count,
            "tiene_dataset_real": has_real_dataset,
            "nota": (
                "Los vuelos PA% provienen del CSV real. "
                "Los vuelos AP% son datos de desarrollo (seed). "
                "Para demo limpia: ejecutar reset_hard luego load_dataset."
            ) if seed_flight_count > 0 else "Dataset CSV cargado sin datos de seed.",
        },
        "resumen": {
            "total_vuelos": int(t.get("total_vuelos") or 0),
            "origenes_distintos": int(t.get("origenes_distintos") or 0),
            "destinos_distintos": int(t.get("destinos_distintos") or 0),
            "aeronaves_distintas": int(t.get("aeronaves_distintas") or 0),
            "total_asientos": total_asientos,
            "asientos_ocupados": asientos_ocupados,
            "asientos_disponibles": total_asientos - asientos_ocupados,
            "porcentaje_ocupacion": round(100 * asientos_ocupados / total_asientos, 2) if total_asientos > 0 else 0,
            "vuelo_mas_antiguo": t["vuelo_mas_antiguo"].isoformat() if t.get("vuelo_mas_antiguo") else None,
            "vuelo_mas_reciente": t["vuelo_mas_reciente"].isoformat() if t.get("vuelo_mas_reciente") else None,
        },
        "por_estado": estados,
        "top_origenes": [
            {"iata": r["iata_code"], "ciudad": r["city"], "pais": r["country"], "vuelos": r["vuelos"]}
            for r in top_origenes.mappings().all()
        ],
        "top_destinos": [
            {"iata": r["iata_code"], "ciudad": r["city"], "pais": r["country"], "vuelos": r["vuelos"]}
            for r in top_destinos.mappings().all()
        ],
        "por_aeronave": [
            {"modelo": r["model"], "matricula": r["registration"], "vuelos": r["vuelos"]}
            for r in por_aeronave.mappings().all()
        ],
        "top_rutas": [
            {
                "origen": r["origen"], "ciudad_origen": r["ciudad_origen"],
                "destino": r["destino"], "ciudad_destino": r["ciudad_destino"],
                "frecuencia": r["frecuencia"],
                "precio_promedio": round(float(r["precio_promedio"] or 0), 2),
            }
            for r in top_rutas.mappings().all()
        ],
        "por_mes": [
            {"mes": r["mes"], "vuelos": r["vuelos"]}
            for r in por_mes.mappings().all()
        ],
        "precios": {
            "economy": {
                "min": float(pr.get("precio_min") or 0),
                "max": float(pr.get("precio_max") or 0),
                "promedio": round(float(pr.get("precio_promedio") or 0), 2),
            },
            "business": {
                "min": float(pr.get("biz_min") or 0),
                "max": float(pr.get("biz_max") or 0),
            },
            "primera_clase": {
                "min": float(pr.get("first_min") or 0),
                "max": float(pr.get("first_max") or 0),
            },
        },
    }


def _format_admin_flight(r) -> dict:
    r = dict(r)
    total = (r.get("seats_economy_total", 0) + r.get("seats_business_total", 0) + r.get("seats_first_total", 0))
    available = (r.get("seats_economy_available", 0) + r.get("seats_business_available", 0) + r.get("seats_first_available", 0))
    return {
        "id": str(r["id"]),
        "numero_vuelo": r.get("flight_number"),
        "origen": r.get("origin"),
        "ciudad_origen": r.get("origin_city"),
        "destino": r.get("destination"),
        "ciudad_destino": r.get("dest_city"),
        "salida": r["departure_time"].isoformat() if r.get("departure_time") else None,
        "llegada": r["arrival_time"].isoformat() if r.get("arrival_time") else None,
        "estado": r.get("status"),
        "asientos_totales": total,
        "asientos_disponibles": available,
        "porcentaje_ocupacion": round(100 * (total - available) / total, 1) if total > 0 else 0,
        "boletos_vendidos": r.get("boletos_vendidos", 0),
        "precio_economy": float(r.get("price_economy") or 0),
    }


@router.post("/reset/soft")
async def reset_soft():
    """
    Reset suave: elimina reservas, boletos, asientos y eventos distribuidos.
    Preserva los vuelos cargados desde CSV y los datos maestros.
    """
    async with get_node1_session() as session:
        async with session.begin():
            t = await session.execute(text("DELETE FROM tickets RETURNING id"))
            tickets_count = t.rowcount

            b = await session.execute(text("DELETE FROM bookings RETURNING id"))
            bookings_count = b.rowcount

            s = await session.execute(text("DELETE FROM seats RETURNING id"))
            seats_count = s.rowcount

            e = await session.execute(text("DELETE FROM distributed_events RETURNING id"))
            events_count = e.rowcount

            # Resetear contadores de Lamport en node_sync_state
            await session.execute(text(
                "UPDATE node_sync_state SET last_lamport = 0, vector_clock = '{}'::jsonb"
            ))

            total_flights = await session.execute(text("SELECT COUNT(*) FROM flights"))
            flights_count = total_flights.scalar()

    # Limpiar MongoDB
    from app.db.mongo import get_mongo_db_or_none
    mongo_db = get_mongo_db_or_none()
    mongo_events = 0
    mongo_queue = 0
    if mongo_db:
        try:
            r1 = await mongo_db.eventos_distribuidos.delete_many({})
            r2 = await mongo_db.cola_sincronizacion.delete_many({})
            mongo_events = r1.deleted_count
            mongo_queue = r2.deleted_count
        except Exception:
            pass

    # Resetear relojes en memoria
    from app.sync.lamport import get_lamport_clock
    from app.sync.vector_clock import get_vector_clock
    get_lamport_clock()._time = 0
    get_vector_clock()._vector = {"1": 0, "2": 0, "3": 0}

    return {
        "mensaje": "Reset suave completado",
        "tickets_eliminados": tickets_count,
        "bookings_eliminados": bookings_count,
        "seats_eliminados": seats_count,
        "eventos_pg_eliminados": events_count,
        "eventos_mongo_eliminados": mongo_events,
        "cola_sync_eliminada": mongo_queue,
        "vuelos_conservados": flights_count,
    }


class HardResetRequest(BaseModel):
    include_seed: bool = False


@router.post("/reset/hard")
async def reset_hard(request: HardResetRequest = None):
    """
    Reset duro: elimina vuelos CSV + todo lo del reset suave.
    Preserva aeropuertos y aeronaves del seed original.

    Body JSON (opcional): {"include_seed": false}

    Alternativa completa: docker compose down -v && docker compose up --build
    """
    if request is None:
        request = HardResetRequest()
    include_seed = request.include_seed
    async with get_node1_session() as session:
        async with session.begin():
            # Primero limpiar dependencias
            await session.execute(text("DELETE FROM tickets"))
            await session.execute(text("DELETE FROM bookings"))
            await session.execute(text("DELETE FROM seats"))
            await session.execute(text("DELETE FROM distributed_events"))

            # Eliminar vuelos CSV (number LIKE 'PA%') o todos si include_seed
            if include_seed:
                f = await session.execute(text("DELETE FROM flights RETURNING id"))
            else:
                f = await session.execute(
                    text("DELETE FROM flights WHERE flight_number LIKE 'PA%' RETURNING id")
                )
            flights_deleted = f.rowcount

            # Aeronaves CSV (matrícula AP-NNN)
            ac = await session.execute(
                text("DELETE FROM aircraft WHERE registration LIKE 'AP-%' RETURNING id")
            )
            aircraft_deleted = ac.rowcount

            # Aeropuertos creados por CSV (no están en el seed con IDs fijos)
            # Los del seed tienen IDs como 'a0000001-...' y 'ac000001-...'
            ap = await session.execute(
                text("""
                    DELETE FROM airports
                    WHERE id::text NOT LIKE 'a0000001%'
                    RETURNING id
                """)
            )
            airports_deleted = ap.rowcount

            await session.execute(text(
                "UPDATE node_sync_state SET last_lamport = 0, vector_clock = '{}'::jsonb"
            ))

    # Limpiar MongoDB
    from app.db.mongo import get_mongo_db_or_none
    mongo_db = get_mongo_db_or_none()
    if mongo_db:
        try:
            await mongo_db.eventos_distribuidos.delete_many({})
            await mongo_db.cola_sincronizacion.delete_many({})
        except Exception:
            pass

    return {
        "mensaje": "Reset duro completado",
        "vuelos_eliminados": flights_deleted,
        "aeronaves_csv_eliminadas": aircraft_deleted,
        "aeropuertos_csv_eliminados": airports_deleted,
        "include_seed": include_seed,
        "siguiente_paso": "python scripts/load_dataset.py",
    }


# ── Matrices de costos/tiempos ──────────────────────────────────────
# Almacenadas en memoria; persisten a disco para sobrevivir reinicios.
_loaded_matrices: dict[str, dict] = {}
_matrix_config: dict = {"first_class_multiplier": 1.7, "max_stops": 4, "max_results": 50}

_MATRICES_CACHE_PATH = os.environ.get(
    "MATRICES_CACHE_PATH",
    os.path.join(os.path.dirname(__file__), "../../../../data/matrices_cache.json"),
)


def get_loaded_matrices() -> dict:
    """Retorna las matrices actualmente cargadas (para uso en Dijkstra)."""
    return _loaded_matrices


def get_matrix_config() -> dict:
    """Retorna la configuración actual de matrices."""
    return _matrix_config


def _save_matrices_to_disk():
    """Persiste _loaded_matrices y _matrix_config en disco para sobrevivir reinicios."""
    try:
        path = os.path.abspath(_MATRICES_CACHE_PATH)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        payload = {"matrices": _loaded_matrices, "config": _matrix_config}
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False)
        logger.info(f"Matrices guardadas en {path}")
    except Exception as exc:
        logger.warning(f"No se pudo guardar matrices en disco: {exc}")


def load_matrices_from_disk():
    """Carga matrices y config desde disco al iniciar el backend."""
    global _loaded_matrices, _matrix_config
    try:
        path = os.path.abspath(_MATRICES_CACHE_PATH)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                # Soporte para formato nuevo {matrices, config} y formato antiguo plano
                if "matrices" in data:
                    _loaded_matrices.update(data["matrices"])
                    _matrix_config.update(data.get("config", {}))
                else:
                    _loaded_matrices.update(data)
                logger.info(f"Matrices recargadas desde {path}: {list(_loaded_matrices.keys())}")
    except Exception as exc:
        logger.warning(f"No se pudieron cargar matrices desde disco: {exc}")


@router.post("/matrices/load")
async def load_matrices(payload: dict):
    """
    Carga matrices de costos o tiempos para uso en Dijkstra.

    Cuerpo esperado:
      {
        "matrix_type": "ECONOMY" | "FIRST" | "TIME",
        "data": [{"origin": "CCS", "costs": {"BOG": 95.5, ...}}, ...]
      }

    Las matrices se almacenan en memoria y pueden ser consultadas en
    GET /api/admin/matrices/{matrix_type}.
    """
    matrix_type = payload.get("matrix_type", "").upper()
    data = payload.get("data", [])

    if matrix_type not in ("ECONOMY", "FIRST", "TIME"):
        raise HTTPException(400, "matrix_type debe ser ECONOMY, FIRST o TIME")
    if not data:
        raise HTTPException(400, "data no puede estar vacío")

    matrix: dict[str, dict[str, float]] = {}
    for entry in data:
        origin = entry.get("origin", "")
        costs  = entry.get("costs", {})
        if origin and isinstance(costs, dict):
            matrix[origin.upper()] = {k.upper(): float(v) for k, v in costs.items() if v is not None}

    _loaded_matrices[matrix_type] = matrix
    _save_matrices_to_disk()
    airports = sorted(matrix.keys())

    return {
        "mensaje": f"Matriz {matrix_type} cargada y persistida correctamente",
        "aeropuertos": len(airports),
        "rutas": sum(len(v) for v in matrix.values()),
        "tipo": matrix_type,
    }


class MatrixConfigRequest(BaseModel):
    first_class_multiplier: float = 1.7
    max_stops: int = 4
    max_results: int = 50


@router.get("/matrices")
async def list_matrices():
    """Lista todas las matrices cargadas actualmente."""
    return {
        "matrices_cargadas": list(_loaded_matrices.keys()),
        "detalle": {
            k: {
                "aeropuertos": len(v),
                "rutas": sum(len(r) for r in v.values()),
            }
            for k, v in _loaded_matrices.items()
        },
        "config": _matrix_config,
        "nota_business": (
            "No existe una matriz BUSINESS explícita. "
            "Dijkstra la deriva de la matriz ECONOMY × 2.3."
        ),
        "instrucciones": {
            "carga_oficial": "python scripts/load_route_matrices.py --params ./matrices_parametros",
            "carga_alternativa": "python scripts/load_route_matrices.py --dir ./matrices",
            "verificar": "python scripts/check_route_matrices.py --params ./matrices_parametros",
        },
    }


@router.get("/matrices/config")
async def get_matrix_config_endpoint():
    """Retorna la configuración activa de ruteo matricial."""
    return {
        "config": _matrix_config,
        "notas": {
            "first_class_multiplier": "Se aplica sobre ECONOMY cuando no existe matriz FIRST explícita.",
            "max_stops": "Escalas intermedias máximas para Dijkstra y enumeración DFS.",
            "max_results": "Límite de rutas devueltas por lista (aplicado post-ordenamiento).",
        },
    }


@router.post("/matrices/config")
async def set_matrix_config(request: MatrixConfigRequest):
    """
    Configura parámetros globales de ruteo matricial.

    Body: {"first_class_multiplier": 1.7, "max_stops": 4, "max_results": 50}
    """
    global _matrix_config
    if request.first_class_multiplier <= 0:
        raise HTTPException(400, "first_class_multiplier debe ser > 0")
    if not (1 <= request.max_stops <= 10):
        raise HTTPException(400, "max_stops debe estar entre 1 y 10")
    if not (0 <= request.max_results <= 500):
        raise HTTPException(400, "max_results debe estar entre 0 y 500 (0 = sin límite)")
    _matrix_config["first_class_multiplier"] = request.first_class_multiplier
    _matrix_config["max_stops"] = request.max_stops
    _matrix_config["max_results"] = request.max_results
    _save_matrices_to_disk()
    return {
        "mensaje": "Configuración actualizada",
        "config": _matrix_config,
    }


@router.get("/matrices/{matrix_type}")
async def get_matrix(matrix_type: str):
    """Consulta una matriz cargada (ECONOMY, FIRST o TIME)."""
    key = matrix_type.upper()
    if key not in _loaded_matrices:
        return {
            "cargada": False,
            "tipo": key,
            "mensaje": f"Matriz {key} no cargada. Usa: python scripts/load_matrices.py --generate",
        }
    matrix = _loaded_matrices[key]
    return {
        "cargada": True,
        "tipo": key,
        "aeropuertos": sorted(matrix.keys()),
        "total_rutas": sum(len(v) for v in matrix.values()),
    }


def _format_event(e: dict) -> dict:
    return {
        "tipo": e.get("event_type"),
        "entidad": e.get("entity_type"),
        "entidad_id": str(e.get("entity_id", "")),
        "nodo": e.get("node_id"),
        "lamport": e.get("lamport_timestamp"),
        "vector_clock": e.get("vector_clock"),
        "estado_sync": e.get("sync_status"),
        "creado_en": e.get("created_at").isoformat() if hasattr(e.get("created_at"), "isoformat") else str(e.get("created_at", "")),
        "payload": e.get("payload", {}),
    }

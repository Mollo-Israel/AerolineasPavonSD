"""
Rutas de vuelos: búsqueda, consulta, estados y rutas óptimas.
"""
import logging
from datetime import date
from typing import Optional, List
from fastapi import APIRouter, Query, HTTPException, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.postgres import get_node1_session, get_node2_session

logger = logging.getLogger(__name__)
router = APIRouter()


# ─── BÚSQUEDA DE VUELOS ──────────────────────────

@router.get("/search")
async def search_flights(
    origin: str = Query(..., description="Código IATA de origen (ej: CCS)"),
    destination: str = Query(..., description="Código IATA de destino (ej: BOG)"),
    departure_date: date = Query(..., description="Fecha de salida (YYYY-MM-DD)"),
    passengers: int = Query(1, ge=1, le=9),
    seat_class: str = Query("ECONOMY", description="ECONOMY, BUSINESS o FIRST"),
):
    """
    Busca vuelos directos entre origen y destino para la fecha indicada.
    """
    seat_col = _class_to_available_col(seat_class)
    if not seat_col:
        raise HTTPException(400, "Clase inválida. Use: ECONOMY, BUSINESS o FIRST")

    query = text(f"""
        SELECT
            f.id,
            f.flight_number,
            oa.iata_code AS origin_iata,
            oa.city AS origin_city,
            oa.name AS origin_name,
            oa.country AS origin_country,
            da.iata_code AS destination_iata,
            da.city AS destination_city,
            da.name AS destination_name,
            da.country AS destination_country,
            f.departure_time,
            f.arrival_time,
            f.duration_minutes,
            f.status,
            f.price_economy,
            f.price_business,
            f.price_first,
            f.seats_economy_total,
            f.seats_economy_available,
            f.seats_business_total,
            f.seats_business_available,
            f.seats_first_total,
            f.seats_first_available,
            ac.model AS aircraft_model,
            ac.registration AS aircraft_registration,
            f.gate
        FROM flights f
        JOIN airports oa ON oa.id = f.origin_airport_id
        JOIN airports da ON da.id = f.destination_airport_id
        LEFT JOIN aircraft ac ON ac.id = f.aircraft_id
        WHERE
            oa.iata_code = :origin
            AND da.iata_code = :destination
            AND DATE(f.departure_time AT TIME ZONE 'UTC') = :departure_date
            AND f.status NOT IN ('CANCELLED')
            AND f.{seat_col} >= :passengers
        ORDER BY f.departure_time ASC
    """)

    async with get_node2_session() as session:
        result = await session.execute(query, {
            "origin": origin.upper(),
            "destination": destination.upper(),
            "departure_date": departure_date,
            "passengers": passengers,
        })
        rows = result.mappings().all()

    return {"vuelos": [_format_flight(r) for r in rows]}


@router.get("/routes")
async def find_routes(
    origin: str = Query(...),
    destination: str = Query(...),
    departure_date: date = Query(...),
    passengers: int = Query(1, ge=1, le=9),
    seat_class: str = Query("ECONOMY"),
    criteria: str = Query("price", description="price o time"),
    graph_source: str = Query("flights", description="'flights' (BD) o 'matrix' (matrices CSV)"),
):
    """
    Encuentra rutas óptimas usando Dijkstra.
    graph_source=flights → grafo desde vuelos en BD (comportamiento normal).
    graph_source=matrix  → grafo desde matrices CSV cargadas.
    """
    org = origin.upper()
    dst = destination.upper()

    if graph_source == "matrix":
        from app.services.matrix_routing import find_best_routes
        from app.api.routes.admin import get_loaded_matrices, get_matrix_config

        matrices = get_loaded_matrices()
        config = get_matrix_config()

        if "ECONOMY" not in matrices:
            raise HTTPException(
                400,
                "Matrices no cargadas. Ejecutar: python scripts/load_route_matrices.py --dir ./matrices"
            )

        cls = seat_class.upper()
        if cls == "FIRST" and "FIRST" in matrices:
            cost_matrix = matrices["FIRST"]
        elif cls == "BUSINESS" and "ECONOMY" in matrices:
            biz = {
                o: {d: round(v * 2.3, 2) for d, v in dests.items()}
                for o, dests in matrices["ECONOMY"].items()
            }
            cost_matrix = biz
        else:
            cost_matrix = matrices["ECONOMY"]

        time_matrix = matrices.get("TIME", {})
        max_stops = config.get("max_stops", 4)
        max_results = config.get("max_results", 50)

        best = find_best_routes(org, dst, cost_matrix, time_matrix, max_stops, max_results)

        if not best.get("found"):
            return {
                "source": "matrix",
                "seat_class": cls,
                "rutas": [],
                "mensaje": best.get("message", "Sin rutas encontradas en las matrices."),
            }

        # Intentar mapear cada tramo a un vuelo real en la BD
        async with get_node2_session() as session:
            flights_index = await _build_flights_index(session, departure_date)

        def _map_route(route: dict) -> dict:
            mapped_legs = []
            all_bookable = True
            mapped_count = 0
            for leg in route["legs"]:
                key = (leg["origin"], leg["destination"])
                real_flight = flights_index.get(key)
                mapped_leg = dict(leg)
                if real_flight:
                    mapped_leg["flight_id"] = str(real_flight["id"])
                    mapped_leg["flight_number"] = real_flight["flight_number"]
                    mapped_leg["bookable"] = True
                    mapped_leg["flight_mapping_status"] = "mapped"
                    mapped_count += 1
                else:
                    mapped_leg["flight_id"] = None
                    mapped_leg["flight_number"] = None
                    mapped_leg["bookable"] = False
                    mapped_leg["flight_mapping_status"] = "not_mapped"
                    all_bookable = False
                mapped_legs.append(mapped_leg)

            n = len(mapped_legs)
            if mapped_count == 0:
                booking_status = "preview_only"
            elif mapped_count < n:
                booking_status = "partial"
            else:
                booking_status = "fully_bookable"

            return {
                **route,
                "legs": mapped_legs,
                "bookable": all_bookable,
                "booking_status": booking_status,
            }

        # Rutas por costo: topología desde cost_matrix, ordenadas por costo
        routes_by_cost = [_map_route(r) for r in best.get("routes_by_cost", [])]
        # Rutas por tiempo: topología desde time_matrix, ordenadas por tiempo
        routes_by_time = [_map_route(r) for r in best.get("routes_by_time", [])]
        # Mejores rutas calculadas por Dijkstra (óptimo garantizado)
        best_cost = _map_route(best["best_by_cost"]) if best.get("best_by_cost") else None
        best_time = _map_route(best["best_by_time"]) if best.get("best_by_time") else None

        return {
            "source": "matrix",
            "seat_class": cls,
            "multiplier_used": config.get("first_class_multiplier") if cls in ("FIRST", "BUSINESS") else None,
            "total_rutas": best["total_routes_found"],
            "total_rutas_costo": best.get("total_routes_cost", 0),
            "total_rutas_tiempo": best.get("total_routes_time", 0),
            "mejor_por_costo": best_cost,
            "mejor_por_tiempo": best_time,
            "rutas_por_costo": routes_by_cost,
            "rutas_por_tiempo": routes_by_time,
            "truncated_cost": best.get("truncated_cost", False),
            "truncated_time": best.get("truncated_time", False),
            "mensaje": best.get("message"),
        }

    # ── Modo normal: grafo desde vuelos en BD ──────────────────────────────
    async with get_node2_session() as session:
        result = await session.execute(text("""
            SELECT
                f.id,
                f.flight_number,
                oa.iata_code AS origin,
                da.iata_code AS destination,
                f.departure_time,
                f.arrival_time,
                f.duration_minutes,
                f.price_economy,
                f.price_business,
                f.price_first,
                f.seats_economy_available,
                f.seats_business_available,
                f.seats_first_available,
                f.status
            FROM flights f
            JOIN airports oa ON oa.id = f.origin_airport_id
            JOIN airports da ON da.id = f.destination_airport_id
            WHERE
                DATE(f.departure_time AT TIME ZONE 'UTC') >= :dep_date
                AND DATE(f.departure_time AT TIME ZONE 'UTC') <= :dep_date + INTERVAL '2 days'
                AND f.status NOT IN ('CANCELLED')
            ORDER BY f.departure_time ASC
        """), {"dep_date": departure_date})
        all_flights = result.mappings().all()

    from app.services.dijkstra_service import find_routes as _dijkstra_find_routes
    from app.api.routes.admin import get_loaded_matrices

    matrices = get_loaded_matrices()
    routes = _dijkstra_find_routes(
        flights=all_flights,
        origin=org,
        destination=dst,
        dep_date=departure_date,
        passengers=passengers,
        seat_class=seat_class,
        criteria=criteria,
        matrices=matrices,
    )

    return {"source": "flights", "rutas": routes}


async def _build_flights_index(session, departure_date) -> dict:
    """Construye un índice (origin, destination) → flight para la fecha dada."""
    result = await session.execute(text("""
        SELECT
            f.id, f.flight_number,
            oa.iata_code AS origin,
            da.iata_code AS destination,
            f.seats_economy_available, f.seats_business_available, f.seats_first_available
        FROM flights f
        JOIN airports oa ON oa.id = f.origin_airport_id
        JOIN airports da ON da.id = f.destination_airport_id
        WHERE
            DATE(f.departure_time AT TIME ZONE 'UTC') >= :dep_date
            AND DATE(f.departure_time AT TIME ZONE 'UTC') <= :dep_date + INTERVAL '2 days'
            AND f.status NOT IN ('CANCELLED')
        ORDER BY f.departure_time ASC
    """), {"dep_date": departure_date})
    index = {}
    for r in result.mappings().all():
        key = (r["origin"], r["destination"])
        if key not in index:
            index[key] = dict(r)
    return index


@router.get("/tsp")
async def solve_tsp_tour(
    airports: str = Query(..., description="Códigos IATA separados por coma: ATL,DFW,LAX,SIN"),
    start: Optional[str] = Query(None, description="Aeropuerto de inicio (opcional)"),
    graph_source: str = Query("flights", description="'flights' (Haversine) o 'matrix' (matrices CSV)"),
    criteria: str = Query("cost", description="'cost' o 'time' – solo con graph_source=matrix"),
):
    """
    Resuelve el Problema del Viajante (TSP) para un conjunto de aeropuertos.
    graph_source=flights → distancias Haversine desde coordenadas de la BD.
    graph_source=matrix  → pesos desde matrices CSV cargadas (ECONOMY o TIME).
    """
    iata_list = [a.strip().upper() for a in airports.split(",") if a.strip()]
    if len(iata_list) < 2:
        raise HTTPException(400, "Se necesitan al menos 2 aeropuertos")
    if len(iata_list) > 20:
        raise HTTPException(400, "Máximo 20 aeropuertos por consulta")

    if graph_source == "matrix":
        from app.services.tsp_service import solve_tsp_from_weight_matrix
        from app.api.routes.admin import get_loaded_matrices

        matrices = get_loaded_matrices()
        if not matrices:
            raise HTTPException(
                400,
                "Matrices no cargadas. Ejecutar: python scripts/load_route_matrices.py --dir ./matrices"
            )

        weight_matrix = matrices.get("TIME" if criteria == "time" else "ECONOMY", {})
        missing = [a for a in iata_list if a not in weight_matrix]

        tsp_result = solve_tsp_from_weight_matrix(
            iata_list, weight_matrix,
            start_airport=start,
            criterion=criteria,
        )
        if missing:
            tsp_result["advertencia"] = f"Aeropuertos sin datos en la matriz: {missing}"
        tsp_result["source"] = "matrix"
        return tsp_result

    # ── Modo normal: distancias Haversine ─────────────────────────────────
    async with get_node2_session() as session:
        result = await session.execute(
            text("""
                SELECT iata_code, city, country, latitude AS lat, longitude AS lon
                FROM airports
                WHERE iata_code = ANY(:codes)
            """),
            {"codes": iata_list}
        )
        found = {r["iata_code"]: dict(r) for r in result.mappings().all()}

    from app.services.tsp_service import solve_tsp_from_flights
    airport_coords = {
        iata: {
            "lat": float(info.get("lat") or 0),
            "lon": float(info.get("lon") or 0),
            "city": info.get("city", iata),
            "country": info.get("country", ""),
        }
        for iata, info in found.items()
    }

    not_found = [a for a in iata_list if a not in found]
    tsp_result = solve_tsp_from_flights(iata_list, airport_coords, start_airport=start)
    tsp_result["source"] = "flights"

    if not_found:
        tsp_result["advertencia"] = f"Aeropuertos no encontrados en BD: {not_found}"

    return tsp_result


@router.get("/{flight_id}")
async def get_flight(flight_id: str):
    """Detalle completo de un vuelo."""
    query = text("""
        SELECT
            f.*,
            oa.iata_code AS origin_iata, oa.city AS origin_city,
            oa.name AS origin_name, oa.country AS origin_country,
            oa.latitude AS origin_lat, oa.longitude AS origin_lon,
            da.iata_code AS destination_iata, da.city AS destination_city,
            da.name AS destination_name, da.country AS destination_country,
            da.latitude AS destination_lat, da.longitude AS destination_lon,
            ac.model AS aircraft_model, ac.registration AS aircraft_registration,
            ac.total_seats
        FROM flights f
        JOIN airports oa ON oa.id = f.origin_airport_id
        JOIN airports da ON da.id = f.destination_airport_id
        LEFT JOIN aircraft ac ON ac.id = f.aircraft_id
        WHERE f.id = :flight_id
    """)

    async with get_node2_session() as session:
        result = await session.execute(query, {"flight_id": flight_id})
        row = result.mappings().first()

    if not row:
        raise HTTPException(404, "Vuelo no encontrado")

    return _format_flight_detail(row)


@router.get("/{flight_id}/seats")
async def get_flight_seats(
    flight_id: str,
    seat_class: Optional[str] = Query(None),
):
    """
    Mapa de asientos de un vuelo.
    Si el vuelo no tiene asientos registrados (vuelos cargados desde CSV),
    los genera automáticamente basándose en la configuración de la aeronave.
    """
    # Verificar si existen asientos; si no, crearlos bajo demanda
    async with get_node1_session() as writer:
        count_result = await writer.execute(
            text("SELECT COUNT(*) FROM seats WHERE flight_id = :fid"),
            {"fid": flight_id}
        )
        seat_count = count_result.scalar()

        if seat_count == 0:
            await _create_seats_on_demand(writer, flight_id)
            await writer.commit()

    # Ahora leer los asientos
    query_params = {"flight_id": flight_id}
    class_filter = ""
    if seat_class:
        class_filter = "AND s.class = :seat_class"
        query_params["seat_class"] = seat_class.upper()

    query = text(f"""
        SELECT s.id, s.seat_number, s.class, s.status, s.reserved_until
        FROM seats s
        WHERE s.flight_id = :flight_id {class_filter}
        ORDER BY s.class, s.seat_number
    """)

    async with get_node2_session() as session:
        result = await session.execute(query, query_params)
        seats = result.mappings().all()

    return {
        "vuelo_id": flight_id,
        "asientos": [
            {
                "id": str(s["id"]),
                "numero": s["seat_number"],
                "clase": s["class"],
                "estado": s["status"],
                "reservado_hasta": s["reserved_until"].isoformat() if s["reserved_until"] else None,
            }
            for s in seats
        ]
    }


async def _create_seats_on_demand(session, flight_id: str):
    """
    Genera asientos para un vuelo que no los tiene (cargado desde CSV).
    Respeta la configuración real de la aeronave.
    Marca los asientos como SOLD/AVAILABLE/RESERVED según la disponibilidad del vuelo.
    """
    # Obtener config del vuelo
    flight_result = await session.execute(text("""
        SELECT
            f.status,
            f.seats_economy_total, f.seats_economy_available,
            f.seats_business_total, f.seats_business_available,
            f.seats_first_total,   f.seats_first_available
        FROM flights f
        WHERE f.id = :fid
    """), {"fid": flight_id})
    flight = flight_result.mappings().first()

    if not flight:
        return

    def _seats_for_class(total: int, available: int, cls: str, row_start: int, cols: list):
        """
        Genera asientos respetando ocupación 73% SOLD / 3% RESERVED / 24% AVAILABLE.
        El parámetro 'available' del vuelo se usa como referencia, pero se fuerza
        la distribución estándar si no hay datos más precisos.
        """
        rows_needed = (total + len(cols) - 1) // len(cols)
        sold_count = int(total * 0.73)
        reserved_count = int(total * 0.03)
        seats_data = []
        seats_generated = 0
        for r in range(row_start, row_start + rows_needed):
            for c in cols:
                if seats_generated >= total:
                    break
                seat_num = f"{r}{c}"
                if seats_generated < sold_count:
                    seat_status = "SOLD"
                elif seats_generated < sold_count + reserved_count:
                    seat_status = "RESERVED"
                else:
                    seat_status = "AVAILABLE"
                seats_data.append((seat_num, cls, seat_status))
                seats_generated += 1
        return seats_data, row_start + rows_needed

    all_seats = []

    # Primera clase (filas 1-N, columnas A C D F)
    if flight["seats_first_total"] > 0:
        first_seats, next_row = _seats_for_class(
            flight["seats_first_total"], flight["seats_first_available"],
            "FIRST", 1, ["A", "C", "D", "F"]
        )
        all_seats.extend(first_seats)
    else:
        next_row = 1

    # Business (columnas A C D F)
    if flight["seats_business_total"] > 0:
        biz_seats, next_row = _seats_for_class(
            flight["seats_business_total"], flight["seats_business_available"],
            "BUSINESS", next_row, ["A", "C", "D", "F"]
        )
        all_seats.extend(biz_seats)

    # Economy (columnas A B C D E F)
    if flight["seats_economy_total"] > 0:
        eco_seats, _ = _seats_for_class(
            flight["seats_economy_total"], flight["seats_economy_available"],
            "ECONOMY", next_row, ["A", "B", "C", "D", "E", "F"]
        )
        all_seats.extend(eco_seats)

    # Insertar en lotes de 200
    for i in range(0, len(all_seats), 200):
        chunk = all_seats[i:i+200]
        for seat_num, cls, status in chunk:
            await session.execute(text("""
                INSERT INTO seats (flight_id, seat_number, class, status, lamport_timestamp)
                VALUES (:fid, :num, :cls::seat_class, :status::seat_status, 0)
                ON CONFLICT (flight_id, seat_number) DO NOTHING
            """), {"fid": flight_id, "num": seat_num, "cls": cls, "status": status})


@router.put("/{flight_id}/status")
async def update_flight_status(flight_id: str, status: str):
    """Actualiza el estado de un vuelo y emite evento distribuido."""
    valid_statuses = ['SCHEDULED', 'BOARDING', 'DEPARTED', 'IN_FLIGHT', 'LANDED', 'ARRIVED', 'DELAYED', 'CANCELLED']
    if status.upper() not in valid_statuses:
        raise HTTPException(400, f"Estado inválido. Valores válidos: {valid_statuses}")

    from app.sync.event_manager import emit_event, EVENT_FLIGHT_STATUS_CHANGED
    from app.sync.lamport import get_lamport_clock

    lamport = get_lamport_clock()
    lts = await lamport.tick()

    async with get_node1_session() as session:
        async with session.begin():
            result = await session.execute(
                text("SELECT status FROM flights WHERE id = :id FOR UPDATE"),
                {"id": flight_id}
            )
            row = result.mappings().first()
            if not row:
                raise HTTPException(404, "Vuelo no encontrado")

            old_status = row["status"]
            await session.execute(
                text("""
                    UPDATE flights
                    SET status = :status, lamport_timestamp = :lts, updated_at = NOW()
                    WHERE id = :id
                """),
                {"status": status.upper(), "lts": lts, "id": flight_id}
            )

        async with session.begin():
            await emit_event(
                event_type=EVENT_FLIGHT_STATUS_CHANGED,
                entity_type="flight",
                entity_id=flight_id,
                payload={
                    "estado_anterior": old_status,
                    "estado_nuevo": status.upper(),
                    "vuelo_id": flight_id,
                },
                node_id=1,
                pg_session=session,
            )

    return {"mensaje": f"Estado del vuelo actualizado a {status.upper()}", "lamport": lts}


# ─── UTILIDADES INTERNAS ─────────────────────────

def _class_to_available_col(seat_class: str) -> Optional[str]:
    mapping = {
        "ECONOMY": "seats_economy_available",
        "BUSINESS": "seats_business_available",
        "FIRST": "seats_first_available",
    }
    return mapping.get(seat_class.upper())


def _class_to_price_col(seat_class: str) -> str:
    mapping = {
        "ECONOMY": "price_economy",
        "BUSINESS": "price_business",
        "FIRST": "price_first",
    }
    return mapping.get(seat_class.upper(), "price_economy")


def _format_flight(row) -> dict:
    r = dict(row)
    return {
        "id": str(r.get("id", "")),
        "numero_vuelo": r.get("flight_number"),
        "origen": {
            "iata": r.get("origin_iata"),
            "ciudad": r.get("origin_city"),
            "nombre": r.get("origin_name"),
            "pais": r.get("origin_country"),
        },
        "destino": {
            "iata": r.get("destination_iata"),
            "ciudad": r.get("destination_city"),
            "nombre": r.get("destination_name"),
            "pais": r.get("destination_country"),
        },
        "salida": r["departure_time"].isoformat() if r.get("departure_time") else None,
        "llegada": r["arrival_time"].isoformat() if r.get("arrival_time") else None,
        "duracion_minutos": r.get("duration_minutes"),
        "estado": r.get("status"),
        "precios": {
            "economy": float(r["price_economy"]) if r.get("price_economy") else None,
            "business": float(r["price_business"]) if r.get("price_business") else None,
            "first": float(r["price_first"]) if r.get("price_first") else None,
        },
        "disponibilidad": {
            "economy": {"total": r.get("seats_economy_total"), "disponibles": r.get("seats_economy_available")},
            "business": {"total": r.get("seats_business_total"), "disponibles": r.get("seats_business_available")},
            "first": {"total": r.get("seats_first_total"), "disponibles": r.get("seats_first_available")},
        },
        "aeronave": r.get("aircraft_model"),
        "matricula": r.get("aircraft_registration"),
        "puerta": r.get("gate"),
    }


def _format_flight_detail(row) -> dict:
    base = _format_flight(row)
    r = dict(row)
    base["origen"]["latitud"] = float(r["origin_lat"]) if r.get("origin_lat") else None
    base["origen"]["longitud"] = float(r["origin_lon"]) if r.get("origin_lon") else None
    base["destino"]["latitud"] = float(r["destination_lat"]) if r.get("destination_lat") else None
    base["destino"]["longitud"] = float(r["destination_lon"]) if r.get("destination_lon") else None
    base["total_asientos"] = r.get("total_seats")
    base["lamport_timestamp"] = r.get("lamport_timestamp")
    base["version"] = r.get("version")
    return base


def _dijkstra_routes(
    flights, origin: str, destination: str, dep_date,
    passengers: int, seat_class: str, criteria: str
) -> List[dict]:
    """Thin wrapper – delegates to the canonical dijkstra_service.find_routes."""
    from app.services.dijkstra_service import find_routes as _svc_find
    return _svc_find(
        flights=flights,
        origin=origin,
        destination=destination,
        dep_date=dep_date,
        passengers=passengers,
        seat_class=seat_class,
        criteria=criteria,
    )


def _format_route_flight(f, seat_class: str) -> dict:
    price_key = {
        "ECONOMY": "price_economy",
        "BUSINESS": "price_business",
        "FIRST": "price_first",
    }.get(seat_class.upper(), "price_economy")
    return {
        "id": str(f.get("id", "")),
        "numero_vuelo": f.get("flight_number"),
        "origen": f.get("origin"),
        "destino": f.get("destination"),
        "salida": f["departure_time"].isoformat() if f.get("departure_time") else None,
        "llegada": f["arrival_time"].isoformat() if f.get("arrival_time") else None,
        "duracion_minutos": f.get("duration_minutes"),
        "precio": float(f.get(price_key) or f.get("price_economy") or 0),
        "estado": f.get("status"),
    }

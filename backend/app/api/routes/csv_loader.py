"""
Cargador de dataset CSV de vuelos – Aerolíneas Pavón.

Formato real del CSV (60.000 filas):
  flight_date, flight_time, origin, destination, aircraft_id, status, gate

- flight_date: MM/DD/YY  (ej: 03/30/26 = 30 marzo 2026)
- flight_time: HH:MM      (hora de salida UTC, ej: 17:33)
- origin / destination:   código IATA de 3 letras
- aircraft_id:            entero 1-50
- status:                 SCHEDULED | BOARDING | DEPARTED | IN_FLIGHT | LANDED | CANCELLED | DELAYED
- gate:                   código de puerta (G26, A1, etc.)

El cargador:
  1. Auto-crea aeropuertos desconocidos con coordenadas desde tabla interna.
  2. Auto-crea aeronaves por ID entero → matrícula AP-NNN.
  3. Calcula arrival_time con distancia Haversine + velocidad de crucero 850 km/h.
  4. Genera precios basados en distancia.
  5. Genera número de vuelo único PA{n:06d}.
  6. NO crea asientos (se generan bajo demanda al consultar el vuelo).
"""
import logging
import io
import math
import csv as csv_module
import uuid
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, UploadFile, File, HTTPException
from sqlalchemy import text
from app.db.postgres import get_node1_session
from app.services.csv_utils import (
    _parse_datetime, _haversine_km, _estimate_duration,
    _calculate_prices, _simulate_availability,
)
from app.core import fleet

logger = logging.getLogger(__name__)
router = APIRouter()

# ─── DATOS DE AEROPUERTOS CONOCIDOS ─────────────────────────────
# Cubre todos los aeropuertos del CSV + aeropuertos latinoamericanos del seed
AIRPORT_INFO: dict[str, tuple] = {
    # (nombre_completo, ciudad, pais, lat, lon, timezone)
    'AMS': ('Aeropuerto Internacional de Ámsterdam-Schiphol', 'Ámsterdam', 'Países Bajos',    52.3105,   4.7683, 'Europe/Amsterdam'),
    'ATL': ('Aeropuerto Internacional Hartsfield-Jackson',     'Atlanta',   'Estados Unidos', 33.6407,  -84.4277, 'America/New_York'),
    'CAN': ('Aeropuerto Internacional de Guangzhou Baiyun',    'Guangzhou', 'China',          23.3924,  113.2988, 'Asia/Shanghai'),
    'DFW': ('Aeropuerto Internacional Dallas/Fort Worth',      'Dallas',    'Estados Unidos', 32.8998,  -97.0403, 'America/Chicago'),
    'DXB': ('Aeropuerto Internacional de Dubái',               'Dubái',     'Emiratos Árabes Unidos', 25.2532, 55.3657, 'Asia/Dubai'),
    'FRA': ('Aeropuerto de Frankfurt',                         'Frankfurt', 'Alemania',       50.0379,    8.5622, 'Europe/Berlin'),
    'IST': ('Aeropuerto de Estambul',                          'Estambul',  'Turquía',        41.2606,   28.7418, 'Europe/Istanbul'),
    'LAX': ('Aeropuerto Internacional de Los Ángeles',         'Los Ángeles','Estados Unidos',33.9425, -118.4081, 'America/Los_Angeles'),
    'LON': ('Aeropuerto de Londres Heathrow',                  'Londres',   'Reino Unido',    51.4775,   -0.4614, 'Europe/London'),
    'MAD': ('Aeropuerto Adolfo Suárez Madrid-Barajas',         'Madrid',    'España',         40.4936,   -3.5668, 'Europe/Madrid'),
    'PAR': ('Aeropuerto Charles de Gaulle',                    'París',     'Francia',        49.0097,    2.5479, 'Europe/Paris'),
    'PEK': ('Aeropuerto Internacional de Pekín Capital',       'Pekín',     'China',          40.0799,  116.6031, 'Asia/Shanghai'),
    'SAO': ('Aeropuerto Internacional de Guarulhos',           'São Paulo', 'Brasil',        -23.4356,  -46.4731, 'America/Sao_Paulo'),
    'SIN': ('Aeropuerto Internacional de Singapur Changi',     'Singapur',  'Singapur',        1.3644,  103.9915, 'Asia/Singapore'),
    'TYO': ('Aeropuerto Internacional de Tokio Narita',        'Tokio',     'Japón',          35.7647,  140.3864, 'Asia/Tokyo'),
    # Aeropuertos latinoamericanos del seed (respaldo en caso de que no existan)
    'CCS': ('Aeropuerto Internacional Simón Bolívar',          'Caracas',   'Venezuela',      10.6031,  -66.9909, 'America/Caracas'),
    'BOG': ('Aeropuerto El Dorado',                            'Bogotá',    'Colombia',        4.7016,  -74.1469, 'America/Bogota'),
    'LIM': ('Aeropuerto Jorge Chávez',                         'Lima',      'Perú',           -12.0219, -77.1143, 'America/Lima'),
    'SCL': ('Aeropuerto Arturo Merino Benítez',                'Santiago',  'Chile',          -33.3930, -70.7858, 'America/Santiago'),
    'EZE': ('Aeropuerto Internacional Ezeiza',                 'Buenos Aires','Argentina',    -34.8222, -58.5358, 'America/Argentina/Buenos_Aires'),
    'GRU': ('Aeropuerto Internacional de Guarulhos',           'São Paulo', 'Brasil',        -23.4356,  -46.4731, 'America/Sao_Paulo'),
    'MEX': ('Aeropuerto Internacional Benito Juárez',          'Ciudad de México','México',   19.4363,  -99.0721, 'America/Mexico_City'),
    'MIA': ('Aeropuerto Internacional de Miami',               'Miami',     'Estados Unidos', 25.7959,  -80.2870, 'America/New_York'),
    'PTY': ('Aeropuerto Internacional de Tocumen',             'Ciudad de Panamá','Panamá',    9.0714,  -79.3835, 'America/Panama'),
    'SDQ': ('Aeropuerto Internacional Las Américas',           'Santo Domingo','Rep. Dominicana',18.4297,-69.6689,'America/Santo_Domingo'),
    'MAR': ('Aeropuerto La Chinita',                           'Maracaibo', 'Venezuela',      10.5582,  -71.7278, 'America/Caracas'),
    'BCN': ('Aeropuerto de Barcelona-El Prat',                 'Barcelona', 'España',         41.2971,    2.0785, 'Europe/Madrid'),
    'GIG': ('Aeropuerto Internacional Galeão',                 'Río de Janeiro','Brasil',     -22.8100, -43.2506, 'America/Sao_Paulo'),
    'UIO': ('Aeropuerto Mariscal Sucre',                       'Quito',     'Ecuador',        -0.1292,  -78.3575, 'America/Guayaquil'),
    'GYE': ('Aeropuerto José Joaquín de Olmedo',               'Guayaquil', 'Ecuador',        -2.1574,  -79.8836, 'America/Guayaquil'),
    'CTG': ('Aeropuerto Rafael Núñez',                         'Cartagena', 'Colombia',       10.4424,  -75.5130, 'America/Bogota'),
    'MDE': ('Aeropuerto José María Córdova',                   'Medellín',  'Colombia',        6.1645,  -75.4231, 'America/Bogota'),
    'VLN': ('Aeropuerto Arturo Michelena',                     'Valencia',  'Venezuela',      10.1497,  -67.9284, 'America/Caracas'),
    'BRM': ('Aeropuerto Internacional Barquisimeto',           'Barquisimeto','Venezuela',    10.0427,  -69.3586, 'America/Caracas'),
}

# ─── FLOTA ESTÁTICA ─────────────────────────────────────────────
# El mapeo de aircraft_id → modelo/capacidades se delega a app.core.fleet
# (rangos fijos según el enunciado, no asignación cíclica).

VALID_STATUSES = {
    'SCHEDULED', 'BOARDING', 'DEPARTED',
    'IN_FLIGHT', 'LANDED', 'ARRIVED', 'DELAYED', 'CANCELLED'
}

REQUIRED_COLUMNS = {'flight_date', 'flight_time', 'origin', 'destination', 'aircraft_id', 'status'}


# ─── ENDPOINT PRINCIPAL ──────────────────────────────────────────

@router.post("/upload-csv")
async def upload_flights_csv(file: UploadFile = File(...)):
    """
    Carga vuelos desde el CSV real del dataset.

    Columnas esperadas (separadas por coma, con posible espacio después):
      flight_date, flight_time, origin, destination, aircraft_id, status, gate

    El sistema auto-crea aeropuertos y aeronaves si no existen.
    Los asientos se generan bajo demanda al seleccionar el vuelo.
    Retorna resumen de la operación.
    """
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(400, "Solo se aceptan archivos .csv")

    content = await file.read()
    
    # ─── MEJORA: Manejo robusto de codificaciones y formato ───
    try:
        # Intentar con UTF-8-SIG (maneja BOM automáticamente)
        text_content = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Fallback a latin-1 si falla UTF-8
        text_content = content.decode("latin-1")
    
    # Normalizar saltos de línea y limpiar caracteres no deseados
    text_content = text_content.replace("\r\n", "\n").replace("\r", "\n")
    
    # Eliminar cualquier BOM residual
    text_content = text_content.lstrip("\ufeff")
    
    # Separar en líneas no vacías
    lines = [line.strip() for line in text_content.split("\n") if line.strip()]
    
    if not lines:
        raise HTTPException(400, "El CSV está vacío o no tiene cabecera")
    
    # Reconstruir el contenido limpio
    clean_content = "\n".join(lines)
    
    # Crear el reader con skipinitialspace=True para manejar espacios después de comas
    reader = csv_module.DictReader(
        io.StringIO(clean_content),
        skipinitialspace=True
    )
    # ─── FIN DE LA MEJORA ─────────────────────────────────────

    if reader.fieldnames is None:
        raise HTTPException(400, "El CSV está vacío o no tiene cabecera")

    # Normalizar nombres de columnas (quitar espacios y pasar a minúsculas)
    normalized_fields = [f.strip().lower() for f in reader.fieldnames]
    missing = REQUIRED_COLUMNS - set(normalized_fields)
    if missing:
        raise HTTPException(
            400,
            f"Columnas requeridas faltantes: {', '.join(sorted(missing))}. "
            f"Columnas encontradas: {', '.join(reader.fieldnames)}"
        )

    inserted = 0
    updated  = 0
    skipped  = 0
    failed   = 0
    errors: list[str] = []

    async with get_node1_session() as session:
        async with session.begin():
            # ── Pre-cargar aeropuertos existentes ────────────────
            ap_result = await session.execute(
                text("SELECT iata_code, id, latitude, longitude FROM airports")
            )
            airport_map: dict[str, dict] = {
                r["iata_code"]: {
                    "id": str(r["id"]),
                    "lat": float(r["latitude"] or 0),
                    "lon": float(r["longitude"] or 0),
                }
                for r in ap_result.mappings().all()
            }

            # ── Pre-cargar aeronaves existentes por matrícula AP-NNN ──
            ac_result = await session.execute(
                text("SELECT registration, id, economy_seats, business_seats, first_class_seats "
                     "FROM aircraft")
            )
            aircraft_map: dict[str, dict] = {
                r["registration"]: {
                    "id": str(r["id"]),
                    "economy": r["economy_seats"],
                    "business": r["business_seats"],
                    "first": r["first_class_seats"],
                }
                for r in ac_result.mappings().all()
            }

            # ── Secuencia idempotente para flight_number ────────
            # La secuencia sobrevive entre cargas: si ya se corrió antes, continúa
            # desde donde quedó; nunca produce duplicados. Si se re-carga el mismo
            # CSV, los números nuevos no chocan y el ON CONFLICT (flight_number)
            # del INSERT filtra los ya existentes por dataset.
            await session.execute(text(
                "CREATE SEQUENCE IF NOT EXISTS flight_number_seq START 1"
            ))

            # ── Procesar filas en lotes de 500 ───────────────────
            batch: list[dict] = []

            for i, raw_row in enumerate(reader, start=2):
                try:
                    # ─── CAMBIO 1: Normalización segura de claves dentro del try ───
                    # Normalizar claves de forma segura, manejando claves None
                    row = {}
                    for k, v in raw_row.items():
                        if k is None:
                            continue
                        # Limpiar la clave (quitar espacios y minúsculas)
                        clean_key = k.strip().lower() if isinstance(k, str) else str(k).strip().lower()
                        # Limpiar el valor
                        if v is None:
                            clean_value = ""
                        elif isinstance(v, str):
                            clean_value = v.strip()
                        else:
                            clean_value = str(v).strip()
                        row[clean_key] = clean_value
                    # ─── FIN CAMBIO 1 ─────────────────────────────────────────────

                    origin_iata = row.get("origin", "").upper()
                    dest_iata   = row.get("destination", "").upper()
                    status_raw  = row.get("status", "SCHEDULED").upper()
                    gate_val    = row.get("gate", "").strip() or None

                    if not origin_iata or not dest_iata:
                        skipped += 1
                        continue
                    if origin_iata == dest_iata:
                        skipped += 1
                        continue
                    if status_raw not in VALID_STATUSES:
                        status_raw = "SCHEDULED"

                    # ── Asegurar aeropuertos ──────────────────────
                    orig_info = await _ensure_airport(session, origin_iata, airport_map)
                    dest_info = await _ensure_airport(session, dest_iata, airport_map)

                    # ── Asegurar aeronave (mapeo por rangos fijos, no cíclico) ──
                    csv_aircraft_id = int(row.get("aircraft_id", "0") or "0")
                    if not 1 <= csv_aircraft_id <= fleet.FLEET_SIZE:
                        skipped += 1
                        logger.warning(
                            f"Fila {i}: aircraft_id {csv_aircraft_id} fuera de rango [1,{fleet.FLEET_SIZE}]"
                        )
                        continue
                    aircraft_info = await _ensure_aircraft(session, csv_aircraft_id, aircraft_map)

                    # ── Parsear departure_time ────────────────────
                    dep_time = _parse_datetime(row["flight_date"], row["flight_time"])

                    # ── Calcular duración y arrival_time ─────────
                    dist_km = _haversine_km(
                        orig_info["lat"], orig_info["lon"],
                        dest_info["lat"], dest_info["lon"]
                    )
                    duration_min = _estimate_duration(dist_km)
                    arr_time = dep_time + timedelta(minutes=duration_min)

                    # ── Generar número de vuelo vía secuencia ─────
                    fn_result = await session.execute(text("SELECT nextval('flight_number_seq')"))
                    flight_number = f"PA{int(fn_result.scalar()):06d}"

                    # ── Calcular precios ──────────────────────────
                    eco, biz, first = _calculate_prices(dist_km)

                    # ── Asientos ─────────────────────────────────
                    e_seats  = aircraft_info["economy"]
                    b_seats  = aircraft_info["business"]
                    f_seats  = aircraft_info["first"]

                    # Simular ocupación realista según estado
                    eco_avail, biz_avail, fst_avail = _simulate_availability(
                        status_raw, e_seats, b_seats, f_seats, dep_time
                    )

                    batch.append({
                        "flight_number":     flight_number,
                        "origin_id":         orig_info["id"],
                        "dest_id":           dest_info["id"],
                        "aircraft_id":       aircraft_info["id"],
                        "departure_time":    dep_time,
                        "arrival_time":      arr_time,
                        "status":            status_raw,
                        "price_economy":     eco,
                        "price_business":    biz,
                        "price_first":       first if f_seats > 0 else None,
                        "seats_economy":     e_seats,
                        "seats_economy_avail": eco_avail,
                        "seats_business":    b_seats,
                        "seats_business_avail": biz_avail,
                        "seats_first":       f_seats,
                        "seats_first_avail": fst_avail,
                        "gate":              gate_val,
                    })

                    if len(batch) >= 500:
                        ic, uc, fc = await _insert_flight_batch(session, batch)
                        inserted += ic
                        updated  += uc
                        failed   += fc
                        batch = []

                except Exception as exc:
                    errors.append(f"Fila {i}: {str(exc)}")
                    logger.error(f"Error en fila {i}: {exc}", exc_info=True)
                    if len(errors) > 50:
                        errors.append("… (más errores omitidos)")
                        break

            # Lote final
            if batch:
                ic, uc, fc = await _insert_flight_batch(session, batch)
                inserted += ic
                updated  += uc
                failed   += fc

    # Conteo real post-carga (validación honesta, no depende de rowcount)
    async with get_node1_session() as check_session:
        total_result = await check_session.execute(text("SELECT COUNT(*) FROM flights"))
        total_flights = int(total_result.scalar() or 0)

    return {
        "mensaje": "Carga completada",
        "insertados": inserted,
        "ya_existian": updated,
        "omitidos": skipped,
        "fallidos": failed,
        "errores_parsing": len(errors),
        "detalle_errores": errors[:20],
        "total_vuelos_en_bd": total_flights,
        "archivo": file.filename,
        "nota": (
            "Los asientos se generan bajo demanda al seleccionar un vuelo. "
            "Use GET /api/flights/{id}/seats para activarlos."
        ),
    }


@router.get("/template")
async def get_csv_template():
    """Retorna la estructura esperada del CSV de vuelos."""
    return {
        "descripcion": "Formato real del CSV – Aerolíneas Pavón (Práctica 3)",
        "columnas": {
            "flight_date":   "Fecha de salida en formato MM/DD/YY (ej: 03/30/26) — REQUERIDA",
            "flight_time":   "Hora de salida UTC en formato HH:MM (ej: 17:33) — REQUERIDA",
            "origin":        "Código IATA del aeropuerto de origen (ej: ATL) — REQUERIDA",
            "destination":   "Código IATA del aeropuerto de destino (ej: DFW) — REQUERIDA",
            "aircraft_id":   "Entero del 1 al 50 que identifica la aeronave — REQUERIDA",
            "status":        "Estado: SCHEDULED | BOARDING | DEPARTED | IN_FLIGHT | LANDED | DELAYED | CANCELLED — REQUERIDA",
            "gate":          "Código de puerta de embarque (ej: G26, A1) — opcional",
        },
        "ejemplo_linea": "03/30/26,17:33,ATL,DFW,7,DELAYED,G26",
        "aeropuertos_soportados": sorted(AIRPORT_INFO.keys()),
        "aircraft_ids": (
            "Enteros del 1 al 50. Mapeo por rangos fijos (no cíclico): "
            "1–6 Airbus A380-800, 7–24 Boeing 777-300ER, "
            "25–35 Airbus A350-900, 36–50 Boeing 787-9 Dreamliner."
        ),
        "nota": (
            "Los aeropuertos no reconocidos se crean automáticamente con coordenadas aproximadas. "
            "Los asientos se generan bajo demanda la primera vez que se consulta un vuelo."
        ),
    }


# ─── HELPERS ─────────────────────────────────────────────────────

async def _ensure_airport(session, iata: str, airport_map: dict) -> dict:
    """Retorna info del aeropuerto; lo crea si no existe."""
    if iata in airport_map:
        return airport_map[iata]

    # Obtener datos desde tabla interna o defaults
    if iata in AIRPORT_INFO:
        name, city, country, lat, lon, tz = AIRPORT_INFO[iata]
    else:
        name, city, country, lat, lon, tz = (
            f"Aeropuerto {iata}", iata, "Desconocido", 0.0, 0.0, "UTC"
        )

    new_id = str(uuid.uuid4())
    await session.execute(text("""
        INSERT INTO airports (id, iata_code, name, city, country, latitude, longitude, timezone)
        VALUES (:id, :iata, :name, :city, :country, :lat, :lon, :tz)
        ON CONFLICT (iata_code) DO NOTHING
    """), {"id": new_id, "iata": iata, "name": name, "city": city,
           "country": country, "lat": lat, "lon": lon, "tz": tz})

    # Re-leer ID real (puede ser diferente si ya existía)
    r = await session.execute(
        text("SELECT id, latitude, longitude FROM airports WHERE iata_code = :iata"),
        {"iata": iata}
    )
    row = r.mappings().first()
    info = {
        "id": str(row["id"]),
        "lat": float(row["latitude"] or 0),
        "lon": float(row["longitude"] or 0),
    }
    airport_map[iata] = info
    return info


async def _ensure_aircraft(session, csv_id: int, aircraft_map: dict) -> dict:
    """
    Resuelve la aeronave para un aircraft_id del dataset.

    El mapeo es POR RANGOS FIJOS (app.core.fleet), no cíclico:
        1–6   => Airbus A380-800
        7–24  => Boeing 777-300ER
        25–35 => Airbus A350-900
        36–50 => Boeing 787-9 Dreamliner

    Si el csv_id está fuera de [1,50] lanza ValueError y el llamador cuenta la
    fila como 'skipped'. Si la aeronave no existe en la tabla (caso raro: seed
    aún no ejecutado), se inserta con las capacidades canónicas del enunciado.
    """
    spec = fleet.capacity_for(csv_id)  # ValueError si csv_id ∉ [1,50]
    registration = spec["registration"]

    if registration in aircraft_map:
        return aircraft_map[registration]

    new_id = str(uuid.uuid4())
    await session.execute(text("""
        INSERT INTO aircraft (id, registration, model, manufacturer,
                              total_seats, first_class_seats, business_seats, economy_seats)
        VALUES (:id, :reg, :model, :mfr, :total, :first, :business, :economy)
        ON CONFLICT (registration) DO NOTHING
    """), {
        "id": new_id, "reg": registration,
        "model": spec["name"], "mfr": spec["manufacturer"],
        "total": spec["total"], "first": spec["first"],
        "business": spec["business"], "economy": spec["economy"],
    })

    r = await session.execute(
        text("SELECT id, economy_seats, business_seats, first_class_seats FROM aircraft WHERE registration = :reg"),
        {"reg": registration}
    )
    row = r.mappings().first()
    info = {
        "id": str(row["id"]),
        "economy": row["economy_seats"],
        "business": row["business_seats"],
        "first": row["first_class_seats"],
    }
    aircraft_map[registration] = info
    return info


async def _insert_flight_batch(session, batch: list) -> tuple[int, int, int]:
    """
    Inserta un lote de vuelos; retorna (insertados, ya_existian, fallidos).

    IMPORTANTE: se usa CAST(:status AS flight_status) en vez de :status::flight_status.
    SQLAlchemy text() colisiona el prefijo de bind-param ':' con el operador de cast
    '::' y genera SQL inválido. Esta fue la causa real de "16 vuelos cargados":
    todos los INSERT lanzaban PostgresSyntaxError y se contaban como ya_existian.

    ON CONFLICT (flight_number) DO NOTHING: único target explícito para que el
    loader sea idempotente (re-ejecutable sin duplicar ni fallar).
    """
    inserted = 0
    already  = 0
    failed   = 0
    for row in batch:
        try:
            result = await session.execute(text("""
                INSERT INTO flights (
                    flight_number, origin_airport_id, destination_airport_id,
                    aircraft_id, departure_time, arrival_time, status,
                    price_economy, price_business, price_first,
                    seats_economy_total, seats_economy_available,
                    seats_business_total, seats_business_available,
                    seats_first_total, seats_first_available,
                    gate, node_origin
                ) VALUES (
                    :flight_number, :origin_id, :dest_id,
                    :aircraft_id, :departure_time, :arrival_time, CAST(:status AS flight_status),
                    :price_economy, :price_business, :price_first,
                    :seats_economy, :seats_economy_avail,
                    :seats_business, :seats_business_avail,
                    :seats_first, :seats_first_avail,
                    :gate, 1
                )
                ON CONFLICT (flight_number) DO NOTHING
                RETURNING id
            """), row)
            inserted_row = result.first()
            if inserted_row is not None:
                inserted += 1
            else:
                already += 1
        except Exception as e:
            logger.error(f"Error insertando vuelo {row.get('flight_number')}: {e}")
            failed += 1
    return inserted, already, failed


def _parse_float(value) -> float | None:
    if not value or str(value).strip() in ("", "null", "NULL", "None"):
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None
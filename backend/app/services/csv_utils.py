"""
Funciones utilitarias puras para el procesamiento del dataset CSV – Aerolíneas Pavón.

Este módulo NO importa FastAPI ni módulos de base de datos, por lo que puede
usarse directamente desde tests sin necesidad del stack de infraestructura.
"""
import math
from datetime import datetime, timezone


def _parse_datetime(date_str: str, time_str: str) -> datetime:
    """Convierte 'MM/DD/YY' + 'HH:MM' a datetime UTC."""
    date_str = date_str.strip()
    time_str = time_str.strip()
    try:
        dt = datetime.strptime(f"{date_str} {time_str}", "%m/%d/%y %H:%M")
    except ValueError:
        try:
            dt = datetime.strptime(f"{date_str} {time_str}", "%d/%m/%Y %H:%M")
        except ValueError:
            dt = datetime.now()
    return dt.replace(tzinfo=timezone.utc)


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia entre dos puntos en la superficie terrestre (km)."""
    if lat1 == 0 and lon1 == 0:
        return 3000.0
    R = 6371.0
    φ1 = math.radians(lat1)
    φ2 = math.radians(lat2)
    Δφ = math.radians(lat2 - lat1)
    Δλ = math.radians(lon2 - lon1)
    a = math.sin(Δφ / 2) ** 2 + math.cos(φ1) * math.cos(φ2) * math.sin(Δλ / 2) ** 2
    return 2 * R * math.asin(math.sqrt(max(0, min(1, a))))


def _estimate_duration(dist_km: float) -> int:
    """Estima duración en minutos a partir de la distancia."""
    if dist_km < 100:
        return 60
    cruise_min = (dist_km / 850) * 60
    return max(45, int(cruise_min) + 35)


def _calculate_prices(dist_km: float):
    """
    Calcula precios Economy, Business y Primera basados en distancia.

    Política de cabina:
      - Business = Economy × 2.3
      - Primera  = Economy × 3.8 (solo para vuelos >= 2000 km)
    """
    if dist_km < 500:
        base = 55.0 + dist_km * 0.10
    elif dist_km < 2000:
        base = 100.0 + dist_km * 0.09
    elif dist_km < 6000:
        base = 250.0 + dist_km * 0.065
    else:
        base = 500.0 + dist_km * 0.055

    eco   = round(base, 2)
    biz   = round(base * 2.3, 2)
    first = round(base * 3.8, 2) if dist_km >= 2000 else None
    return eco, biz, first


def _simulate_availability(
    status: str, eco: int, biz: int, first: int, dep_time: datetime
):
    """
    Calcula asientos disponibles según política de ocupación inicial:
      - 73% SOLD  |  3% RESERVED  |  24% AVAILABLE
    """
    AVAIL_PCT = 0.24

    if status in ('DEPARTED', 'IN_FLIGHT', 'LANDED', 'ARRIVED', 'CANCELLED'):
        return 0, 0, 0
    elif status == 'BOARDING':
        return max(0, int(eco * 0.03)), max(0, int(biz * 0.03)), max(0, int(first * 0.03))
    elif status == 'DELAYED':
        return max(0, int(eco * 0.10)), max(0, int(biz * 0.10)), max(0, int(first * 0.10))
    else:
        return max(0, int(eco * AVAIL_PCT)), max(0, int(biz * AVAIL_PCT)), max(0, int(first * AVAIL_PCT))

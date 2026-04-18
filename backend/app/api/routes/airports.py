"""Rutas de aeropuertos."""
from fastapi import APIRouter, Query
from sqlalchemy import text
from app.db.postgres import get_node2_session

router = APIRouter()


@router.get("/")
async def list_airports(search: str = Query("", description="Buscar por ciudad, IATA o nombre")):
    """Lista aeropuertos. Si se proporciona búsqueda, filtra por ciudad, código IATA o nombre."""
    if search:
        query = text("""
            SELECT iata_code, name, city, country, latitude, longitude
            FROM airports
            WHERE
                city ILIKE :q
                OR iata_code ILIKE :q
                OR name ILIKE :q
                OR country ILIKE :q
            ORDER BY city ASC
            LIMIT 20
        """)
        params = {"q": f"%{search}%"}
    else:
        query = text("SELECT iata_code, name, city, country, latitude, longitude FROM airports ORDER BY city ASC")
        params = {}

    async with get_node2_session() as session:
        result = await session.execute(query, params)
        rows = result.mappings().all()

    return {
        "aeropuertos": [
            {
                "iata": r["iata_code"],
                "nombre": r["name"],
                "ciudad": r["city"],
                "pais": r["country"],
                "latitud": float(r["latitude"]) if r["latitude"] else None,
                "longitud": float(r["longitude"]) if r["longitude"] else None,
            }
            for r in rows
        ]
    }

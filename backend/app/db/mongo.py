"""
Conexión al Nodo 3: MongoDB.
Rol: almacén de eventos distribuidos, documentos de reserva/boleto,
cola de sincronización y métricas de dashboards.
"""
import logging
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from app.core.config import settings

logger = logging.getLogger(__name__)

_client: AsyncIOMotorClient | None = None
_db: AsyncIOMotorDatabase | None = None


async def init_mongo() -> None:
    global _client, _db
    try:
        _client = AsyncIOMotorClient(
            settings.node3_mongo_url,
            serverSelectionTimeoutMS=5000
        )
        _db = _client[settings.node3_mongo_db]

        # Verifica conexión real
        await _db.command("ping")

        logger.info("Nodo 3 (MongoDB) conectado.")
    except Exception as e:
        logger.warning(f"Nodo 3 no disponible (modo degradado): {e}")
        _client = None
        _db = None


async def close_mongo() -> None:
    global _client, _db

    if _client is not None:
        _client.close()

    _client = None
    _db = None


async def get_mongo_status() -> dict:
    if _db is None:
        return {"online": False, "error": "No conectado (modo degradado)"}

    try:
        info = await _db.command("serverStatus")
        return {"online": True, "version": info.get("version", "OK")}
    except Exception as e:
        return {"online": False, "error": str(e)[:100]}


def get_mongo_db() -> AsyncIOMotorDatabase:
    """Retorna la base de datos MongoDB del Nodo 3."""
    if _db is None:
        raise RuntimeError("Nodo 3 (MongoDB) no disponible")
    return _db


def get_mongo_db_or_none() -> AsyncIOMotorDatabase | None:
    """Versión tolerante a fallos: retorna None si el nodo no está disponible."""
    return _db
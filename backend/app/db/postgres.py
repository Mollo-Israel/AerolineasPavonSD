"""
Conexiones a los nodos PostgreSQL 1 y 2.
Nodo 1: base de datos principal (escrituras críticas)
Nodo 2: réplica sincronizada (lecturas y resiliencia)
"""
import logging
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text
from app.core.config import settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


# ─── NODO 1 ─────────────────────────────────────
_engine_node1 = None
_session_node1: async_sessionmaker | None = None


async def init_node1():
    global _engine_node1, _session_node1
    try:
        _engine_node1 = create_async_engine(
            settings.node1_db_url,
            echo=False,
            pool_size=10,
            max_overflow=20,
            pool_pre_ping=True,
        )
        _session_node1 = async_sessionmaker(_engine_node1, expire_on_commit=False)
        async with _engine_node1.connect() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info("Nodo 1 (PostgreSQL principal) conectado.")
    except Exception as e:
        logger.error(f"Error conectando Nodo 1: {e}")
        _engine_node1 = None


async def close_node1():
    if _engine_node1:
        await _engine_node1.dispose()


async def get_node1_status() -> dict:
    if not _engine_node1:
        return {"online": False, "error": "No conectado"}
    try:
        async with _engine_node1.connect() as conn:
            result = await conn.execute(text("SELECT version()"))
            row = result.fetchone()
        return {"online": True, "version": str(row[0])[:50] if row else "OK"}
    except Exception as e:
        return {"online": False, "error": str(e)[:100]}


def get_node1_session() -> AsyncSession:
    if not _session_node1:
        raise RuntimeError("Nodo 1 no disponible")
    return _session_node1()


# ─── NODO 2 ─────────────────────────────────────
_engine_node2 = None
_session_node2: async_sessionmaker | None = None


async def init_node2():
    global _engine_node2, _session_node2
    try:
        _engine_node2 = create_async_engine(
            settings.node2_db_url,
            echo=False,
            pool_size=5,
            max_overflow=10,
            pool_pre_ping=True,
        )
        _session_node2 = async_sessionmaker(_engine_node2, expire_on_commit=False)
        async with _engine_node2.connect() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info("Nodo 2 (PostgreSQL réplica) conectado.")
    except Exception as e:
        logger.warning(f"Nodo 2 no disponible (modo degradado): {e}")
        _engine_node2 = None


async def close_node2():
    if _engine_node2:
        await _engine_node2.dispose()


async def get_node2_status() -> dict:
    if not _engine_node2:
        return {"online": False, "error": "No conectado (modo degradado)"}
    try:
        async with _engine_node2.connect() as conn:
            result = await conn.execute(text("SELECT version()"))
            row = result.fetchone()
        return {"online": True, "version": str(row[0])[:50] if row else "OK"}
    except Exception as e:
        return {"online": False, "error": str(e)[:100]}


def get_node2_session() -> AsyncSession:
    """Retorna sesión del Nodo 2. Si no está disponible, usa Nodo 1 (degradado)."""
    if _session_node2:
        return _session_node2()
    if _session_node1:
        logger.warning("Nodo 2 caído. Usando Nodo 1 como fallback.")
        return _session_node1()
    raise RuntimeError("Ningún nodo PostgreSQL disponible")

"""
Aerolíneas Pavón – Sistema Distribuido de Reservas
Backend principal: FastAPI con 3 nodos de base de datos
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import logging
import os

from app.core.config import settings
from app.db.postgres import init_node1, init_node2, close_node1, close_node2
from app.db.mongo import init_mongo, close_mongo
from app.api.routes import flights, bookings, tickets, admin, sync, airports, csv_loader

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ciclo de vida: inicializar conexiones al arrancar, cerrarlas al detener."""
    logger.info("Iniciando conexiones a bases de datos...")
    await init_node1()
    await init_node2()
    await init_mongo()
    logger.info("Todas las conexiones establecidas.")
    # Recargar matrices desde disco si existen
    from app.api.routes.admin import load_matrices_from_disk
    load_matrices_from_disk()
    yield
    logger.info("Cerrando conexiones...")
    await close_node1()
    await close_node2()
    await close_mongo()


app = FastAPI(
    title="Aerolíneas Pavón – API Distribuida",
    description="Sistema de reservas aéreas con sincronización distribuida usando relojes de Lamport y vectoriales.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# ─── CORS ───────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── RUTAS API ──────────────────────────────────
app.include_router(airports.router,    prefix="/api/airports",   tags=["Aeropuertos"])
app.include_router(flights.router,     prefix="/api/flights",    tags=["Vuelos"])
app.include_router(bookings.router,    prefix="/api/bookings",   tags=["Reservas"])
app.include_router(tickets.router,     prefix="/api/tickets",    tags=["Boletos"])
app.include_router(admin.router,       prefix="/api/admin",      tags=["Administración"])
app.include_router(sync.router,        prefix="/api/sync",       tags=["Sincronización"])
app.include_router(csv_loader.router,  prefix="/api/loader",     tags=["Carga de Datos"])

# ─── ARCHIVOS ESTÁTICOS (PDFs) ──────────────────
os.makedirs("tickets_pdf", exist_ok=True)
app.mount("/tickets", StaticFiles(directory="tickets_pdf"), name="tickets")


@app.get("/", tags=["Estado"])
async def root():
    return {
        "sistema": "Aerolíneas Pavón",
        "version": "1.0.0",
        "estado": "operacional",
        "nodos": {
            "nodo1": "PostgreSQL (primario)",
            "nodo2": "PostgreSQL (réplica)",
            "nodo3": "MongoDB (eventos/NoSQL)"
        }
    }


@app.get("/api/health", tags=["Estado"])
async def health():
    """Verificación de salud del sistema distribuido (3 nodos)."""
    from app.db.postgres import get_node1_status, get_node2_status
    from app.db.mongo import get_mongo_status
    n1 = await get_node1_status()
    n2 = await get_node2_status()
    n3 = await get_mongo_status()
    return {
        "nodo1_postgresql_principal": n1,
        "nodo2_postgresql_replica": n2,
        "nodo3_mongodb_eventos": n3,
        "sistema": "operacional" if n1.get("online") else "degradado",
    }

"""Configuración central del sistema."""
from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import List


class Settings(BaseSettings):
    # Nodo 1 – PostgreSQL principal
    node1_db_url: str = "postgresql+asyncpg://aeropavon:aeropavon_secret@localhost:5432/aeropavon_nodo1"
    # Nodo 2 – PostgreSQL réplica
    node2_db_url: str = "postgresql+asyncpg://aeropavon:aeropavon_secret@localhost:5433/aeropavon_nodo2"
    # Nodo 3 – MongoDB
    node3_mongo_url: str = "mongodb://aeropavon:aeropavon_secret@localhost:27017/aeropavon_nodo3?authSource=admin"
    node3_mongo_db: str = "aeropavon_nodo3"

    # Configuración general
    app_env: str = "development"
    cors_origins: List[str] = ["http://localhost:3000", "http://localhost:5173"]

    # Sincronización distribuida
    sync_retry_seconds: int = 15
    refund_delay_minutes: int = 15

    # Porcentajes iniciales de ocupación
    initial_sold_percentage: float = 0.73
    initial_reserved_percentage: float = 0.03

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors(cls, v):
        """Acepta lista JSON o string separado por comas desde variables de entorno."""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()

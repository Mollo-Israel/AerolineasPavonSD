"""
Configuración de pytest – Aerolíneas Pavón

Para ejecutar los tests:
    pip install pytest pytest-asyncio
    cd backend
    pytest tests/ -v

Para tests que usan la API del backend (integración):
    Requiere docker compose up con el sistema corriendo.
    pytest tests/ -v -m integration
"""
import pytest


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "integration: test que requiere el sistema levantado con Docker"
    )


# Configuración para pytest-asyncio
pytest_plugins = ('pytest_asyncio',)

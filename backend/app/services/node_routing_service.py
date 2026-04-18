"""
Servicio de enrutamiento regional por nodo – Aerolíneas Pavón.

Política:
  Nodo 1 (PostgreSQL primario) → responsable de TODOS los aeropuertos.
    Es el nodo de escritura para reservas, compras y cancelaciones.

  Nodo 2 (PostgreSQL réplica) → disponible para LECTURA (búsquedas).
    Si cae, las búsquedas se degradan a Nodo 1. Las escrituras no se afectan.

  Nodo 3 (MongoDB) → responsable de eventos distribuidos y cola de sincronización.
    Si cae, las operaciones críticas se completan pero sin registro de eventos.
    Al recuperarse, se propagan los eventos pendientes vía /api/sync/trigger.

Asignación lógica de regiones (para mostrar en UI y defender en entrega):
  REGION_LATAM_NORTH: CCS, MAR, VLN, BRM, BOG, MDE, CTG, UIO, GYE, PTY, SDQ, MIA
  REGION_LATAM_SOUTH: LIM, SCL, EZE, GRU, GIG, MEX
  REGION_GLOBAL:      ATL, DFW, LAX, MAD, BCN, FRA, AMS, LON, PAR, IST, DXB, SIN, TYO, PEK, CAN, SAO

Si el Nodo 1 cae → sistema NO puede procesar reservas ni compras (nodo primario).
  El sistema debe informar al usuario con un mensaje claro.
Si el Nodo 2 cae → búsquedas se atienden desde Nodo 1 (degradado, más lento).
Si el Nodo 3 cae → eventos no se registran en MongoDB; operaciones siguen en Nodo 1.
"""

from typing import Optional

REGION_LATAM_NORTH = frozenset({
    "CCS", "MAR", "VLN", "BRM",   # Venezuela
    "BOG", "MDE", "CTG",           # Colombia
    "UIO", "GYE",                  # Ecuador
    "PTY",                         # Panamá
    "SDQ",                         # República Dominicana
    "MIA",                         # Miami (hub Norte)
})

REGION_LATAM_SOUTH = frozenset({
    "LIM",                         # Perú
    "SCL",                         # Chile
    "EZE",                         # Argentina
    "GRU", "GIG",                  # Brasil
    "MEX",                         # México
})

REGION_GLOBAL = frozenset({
    "ATL", "DFW", "LAX",           # EE.UU.
    "MAD", "BCN",                  # España
    "FRA", "AMS",                  # Europa Central
    "LON",                         # Reino Unido
    "PAR",                         # Francia
    "IST",                         # Turquía
    "DXB",                         # Emiratos
    "SIN",                         # Singapur
    "TYO",                         # Japón
    "PEK", "CAN",                  # China
    "SAO",                         # São Paulo (alias GRU)
})

# Mapa: región → nodo responsable de escritura (siempre Nodo 1 en esta arquitectura)
REGION_NODE_MAP = {
    "LATAM_NORTH": 1,
    "LATAM_SOUTH": 1,
    "GLOBAL":      1,
}


def get_region_for_airport(iata_code: str) -> str:
    code = iata_code.upper()
    if code in REGION_LATAM_NORTH:
        return "LATAM_NORTH"
    if code in REGION_LATAM_SOUTH:
        return "LATAM_SOUTH"
    if code in REGION_GLOBAL:
        return "GLOBAL"
    return "GLOBAL"


def get_write_node_for_route(origin: str, destination: str) -> int:
    """Retorna el ID del nodo responsable de escritura para una ruta."""
    # En esta arquitectura single-primary, siempre es Nodo 1.
    return 1


def get_read_node_preferred(origin: str, destination: str, node2_online: bool) -> int:
    """Retorna el nodo preferido para lecturas (búsquedas)."""
    return 2 if node2_online else 1


def check_service_availability(
    origin: str,
    destination: str,
    node1_online: bool,
    node2_online: bool,
    node3_online: bool,
) -> dict:
    """
    Verifica disponibilidad del servicio para una ruta específica.
    Retorna diccionario con estado, modo y mensaje al usuario.
    """
    if not node1_online:
        return {
            "disponible": False,
            "modo": "FUERA_DE_SERVICIO",
            "puede_reservar": False,
            "puede_buscar": False,
            "mensaje_usuario": (
                "El sistema de reservas no está disponible en este momento. "
                "El servidor principal (Nodo 1) está fuera de línea. "
                "Por favor, intente más tarde."
            ),
            "nodo_afectado": 1,
            "tipo_fallo": "NODO_PRIMARIO_CAIDO",
        }

    if not node2_online and not node3_online:
        return {
            "disponible": True,
            "modo": "DEGRADADO_SEVERO",
            "puede_reservar": True,
            "puede_buscar": True,
            "mensaje_usuario": (
                "El sistema opera en modo degradado. "
                "Las búsquedas pueden ser más lentas y los eventos distribuidos "
                "no se registrarán temporalmente. Las reservas confirmadas quedan seguras."
            ),
            "nodo_afectado": "2,3",
            "tipo_fallo": "REPLICAS_CAIDAS",
        }

    if not node2_online:
        return {
            "disponible": True,
            "modo": "DEGRADADO_LECTURA",
            "puede_reservar": True,
            "puede_buscar": True,
            "mensaje_usuario": (
                "El sistema opera en modo reducido. "
                "Las búsquedas se procesan desde el servidor principal. "
                "Las reservas y compras están completamente disponibles."
            ),
            "nodo_afectado": 2,
            "tipo_fallo": "REPLICA_LECTURA_CAIDA",
        }

    if not node3_online:
        return {
            "disponible": True,
            "modo": "DEGRADADO_EVENTOS",
            "puede_reservar": True,
            "puede_buscar": True,
            "mensaje_usuario": (
                "El registro de eventos distribuidos está temporalmente limitado. "
                "Las reservas y compras funcionan con normalidad."
            ),
            "nodo_afectado": 3,
            "tipo_fallo": "NODO_EVENTOS_CAIDO",
        }

    return {
        "disponible": True,
        "modo": "NORMAL",
        "puede_reservar": True,
        "puede_buscar": True,
        "mensaje_usuario": "Sistema completamente operacional.",
        "nodo_afectado": None,
        "tipo_fallo": None,
    }

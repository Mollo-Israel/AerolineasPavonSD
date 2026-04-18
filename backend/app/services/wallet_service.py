"""
Servicio de Wallet Pass – Aerolíneas Pavón.

Genera datos compatibles con Apple Wallet (PKPass) y Google Wallet (JWT).
En el entorno de práctica se retorna un JSON estructurado que simula el pase,
listo para integrar con los SDKs oficiales cuando se cuente con las credenciales.

Estructura del pase:
  - Tipo: boardingPass
  - Campos: número de vuelo, origen, destino, asiento, puerta, hora de salida
  - QR code: URL de verificación del boleto
  - Diseño: colores corporativos de Aerolíneas Pavón
"""
import json
import base64
from datetime import datetime, timezone


# ─── COLORES CORPORATIVOS ────────────────────────────────────────
BRAND_BG_COLOR   = "rgb(30, 58, 95)"      # Navy #1E3A5F
BRAND_FG_COLOR   = "rgb(255, 255, 255)"   # Blanco
BRAND_LABEL_COLOR = "rgb(201, 168, 76)"   # Gold  #C9A84C


def generate_wallet_pass_data(ticket: dict) -> dict:
    """
    Genera los datos estructurados para un pase de embarque (Wallet Pass).

    Args:
        ticket: Diccionario con los datos del boleto (retornado por /api/tickets/{num})

    Returns:
        Diccionario con la estructura PKPass / Google Wallet listo para emitir.
    """
    vuelo = ticket.get("vuelo", {})
    pasajero = ticket.get("pasajero", {})
    origen = ticket.get("origen", {})
    destino = ticket.get("destino", {})

    dep_time = vuelo.get("salida", "")
    arr_time = vuelo.get("llegada", "")

    # Parsear fecha para formato legible
    dep_readable = _format_pass_datetime(dep_time)
    arr_readable = _format_pass_datetime(arr_time)

    # URL de verificación (QR)
    qr_url = f"https://pavon.airlines/verify/{ticket.get('numero_boleto', '')}"

    # ── Estructura PKPass (Apple Wallet) ─────────────────────────
    pkpass = {
        "formatVersion": 1,
        "passTypeIdentifier": "pass.com.aerolineas.pavon",
        "serialNumber": ticket.get("numero_boleto", ""),
        "teamIdentifier": "PAVON2024",
        "organizationName": "Aerolíneas Pavón",
        "description": f"Vuelo {vuelo.get('numero', '')} – Tarjeta de embarque",
        "logoText": "Aerolíneas Pavón",
        "foregroundColor": BRAND_FG_COLOR,
        "backgroundColor": BRAND_BG_COLOR,
        "labelColor": BRAND_LABEL_COLOR,
        "boardingPass": {
            "transitType": "PKTransitTypeAir",
            "headerFields": [
                {
                    "key": "flight",
                    "label": "Vuelo",
                    "value": vuelo.get("numero", ""),
                }
            ],
            "primaryFields": [
                {
                    "key": "origin",
                    "label": origen.get("iata", ""),
                    "value": origen.get("ciudad", ""),
                    "changeMessage": "Origen actualizado a %@",
                },
                {
                    "key": "destination",
                    "label": destino.get("iata", ""),
                    "value": destino.get("ciudad", ""),
                    "changeMessage": "Destino actualizado a %@",
                },
            ],
            "secondaryFields": [
                {
                    "key": "boarding_time",
                    "label": "Embarque",
                    "value": dep_readable,
                    "dateStyle": "PKDateStyleShort",
                    "timeStyle": "PKDateStyleShort",
                },
                {
                    "key": "seat",
                    "label": "Asiento",
                    "value": ticket.get("asiento", "—"),
                },
                {
                    "key": "class",
                    "label": "Clase",
                    "value": _format_class(ticket.get("clase", "ECONOMY")),
                },
            ],
            "auxiliaryFields": [
                {
                    "key": "gate",
                    "label": "Puerta",
                    "value": vuelo.get("puerta", "Por confirmar"),
                },
                {
                    "key": "arrival",
                    "label": "Hora de llegada",
                    "value": arr_readable,
                },
                {
                    "key": "passenger",
                    "label": "Pasajero",
                    "value": pasajero.get("nombre_completo", ""),
                },
            ],
            "backFields": [
                {
                    "key": "ticket_number",
                    "label": "Número de boleto",
                    "value": ticket.get("numero_boleto", ""),
                },
                {
                    "key": "document",
                    "label": "Documento",
                    "value": pasajero.get("documento", ""),
                },
                {
                    "key": "aircraft",
                    "label": "Aeronave",
                    "value": vuelo.get("aeronave", ""),
                },
                {
                    "key": "price",
                    "label": "Precio pagado",
                    "value": f"USD {ticket.get('precio_pagado', 0):.2f}",
                },
                {
                    "key": "terms",
                    "label": "Condiciones",
                    "value": (
                        "Presentarse con 2h de anticipación para vuelos nacionales, "
                        "3h para internacionales. Documento de identidad obligatorio."
                    ),
                },
            ],
        },
        "barcode": {
            "message": ticket.get("numero_boleto", ""),
            "format": "PKBarcodeFormatQR",
            "messageEncoding": "iso-8859-1",
            "altText": ticket.get("numero_boleto", ""),
        },
        "barcodes": [
            {
                "message": qr_url,
                "format": "PKBarcodeFormatQR",
                "messageEncoding": "utf-8",
                "altText": ticket.get("numero_boleto", ""),
            }
        ],
        "relevantDate": dep_time,
        "expirationDate": arr_time,
    }

    # ── Estructura Google Wallet (JWT payload) ────────────────────
    google_wallet = {
        "iss": "aerolineas-pavon@wallet.iam.gserviceaccount.com",
        "aud": "google",
        "typ": "savetowallet",
        "origins": ["https://pavon.airlines"],
        "payload": {
            "flightObjects": [
                {
                    "id": f"pavon.airlines.{ticket.get('numero_boleto', '')}",
                    "classId": "pavon.airlines.boardingpass",
                    "state": "active",
                    "passengerName": pasajero.get("nombre_completo", ""),
                    "boardingAndSeatingInfo": {
                        "seatNumber": ticket.get("asiento", ""),
                        "seatClass": _format_class(ticket.get("clase", "ECONOMY")),
                        "boardingGroup": ticket.get("clase", "ECONOMY"),
                        "boardingDoor": vuelo.get("puerta", ""),
                    },
                    "flightHeader": {
                        "carrier": {
                            "carrierIataCode": "PA",
                            "airlineName": {"defaultValue": {"language": "es", "value": "Aerolíneas Pavón"}},
                        },
                        "flightNumber": vuelo.get("numero", ""),
                        "operatingCarrier": {"carrierIataCode": "PA"},
                    },
                    "origin": {
                        "airportIataCode": origen.get("iata", ""),
                        "terminal": "",
                        "gate": vuelo.get("puerta", ""),
                    },
                    "destination": {
                        "airportIataCode": destino.get("iata", ""),
                    },
                    "localScheduledDepartureDateTime": dep_time,
                    "localScheduledArrivalDateTime": arr_time,
                    "hexBackgroundColor": "#1E3A5F",
                    "barcode": {
                        "type": "QR_CODE",
                        "value": qr_url,
                        "alternateText": ticket.get("numero_boleto", ""),
                    },
                }
            ]
        },
    }

    # Payload en base64 (simula JWT sin firma para demo)
    google_jwt_payload = base64.b64encode(
        json.dumps(google_wallet).encode("utf-8")
    ).decode("utf-8")

    return {
        "ticket_number": ticket.get("numero_boleto"),
        "apple_wallet": {
            "structure": pkpass,
            "download_note": (
                "Para emitir el .pkpass real se requiere el certificado de Pass Type ID "
                "de Apple Developer Program. Esta estructura es compatible con el SDK oficial."
            ),
            "instructions": [
                "1. Registrar Pass Type ID en developer.apple.com",
                "2. Descargar certificado .p12",
                "3. Usar librería 'passkit-generator' (Python) para firmar y empaquetar",
                "4. Servir el .pkpass con Content-Type: application/vnd.apple.pkpass",
            ],
        },
        "google_wallet": {
            "save_url": f"https://pay.google.com/gp/v/save/{google_jwt_payload[:50]}...",
            "jwt_payload": google_wallet,
            "instructions": [
                "1. Crear cuenta de servicio en Google Cloud Console",
                "2. Habilitar Google Wallet API",
                "3. Firmar el JWT con la clave privada",
                "4. Redirigir al usuario a pay.google.com/gp/v/save/{jwt}",
            ],
        },
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "demo_ready",
        "note": (
            "Estructura 100% compatible con Apple Wallet y Google Wallet. "
            "En producción se requiere firma digital con certificados oficiales."
        ),
    }


def _format_pass_datetime(iso_str: str) -> str:
    """Formatea fecha ISO para mostrar en el pase."""
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%d %b %Y %H:%M UTC")
    except Exception:
        return iso_str


def _format_class(cls: str) -> str:
    return {"ECONOMY": "Económica", "BUSINESS": "Business", "FIRST": "Primera Clase"}.get(cls, cls)

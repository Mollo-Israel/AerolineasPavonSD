"""
Servicio de generación de boletos PDF usando ReportLab.
Genera boletos con aspecto profesional de aerolínea, incluyendo código QR.
"""
import os
import io
import logging
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.graphics.shapes import Drawing, Rect, String, Line
from reportlab.graphics import renderPDF

logger = logging.getLogger(__name__)

OUTPUT_DIR = "tickets_pdf"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ─── PALETA DE COLORES AEROLÍNEAS PAVÓN ─────────
COLOR_AZUL_OSCURO  = colors.HexColor("#0A1628")
COLOR_AZUL_MEDIO   = colors.HexColor("#1E3A5F")
COLOR_DORADO       = colors.HexColor("#C9A84C")
COLOR_DORADO_CLARO = colors.HexColor("#F0D080")
COLOR_GRIS_CLARO   = colors.HexColor("#F5F5F5")
COLOR_GRIS_MEDIO   = colors.HexColor("#CCCCCC")
COLOR_BLANCO       = colors.white
COLOR_VERDE        = colors.HexColor("#1A8A2A")
COLOR_TEXTO        = colors.HexColor("#1A1A2E")


def _hex(c) -> str:
    """Convierte un color ReportLab a cadena #RRGGBB válida para markup XML."""
    if c is None:
        return "#1A1A2E"
    if isinstance(c, str):
        return c
    try:
        # HexColor.hexval() devuelve '0xRRGGBBaa' – extraer solo RRGGBB
        hv = c.hexval()
        return "#" + hv[2:8]
    except AttributeError:
        return str(c)


async def generate_ticket_pdf(ticket_data: dict) -> str:
    """
    Genera el PDF del boleto y retorna la ruta del archivo generado.
    """
    ticket_num = ticket_data.get("ticket_number", "UNKNOWN")
    filename = f"{OUTPUT_DIR}/boleto_{ticket_num}.pdf"
    try:
        _build_pdf(filename, ticket_data)
        logger.info(f"PDF generado: {filename}")
        return filename
    except Exception as e:
        logger.error(f"Error generando PDF: {e}")
        raise


def _make_qr_image(text: str, size_px: int = 200):
    """
    Genera un código QR como imagen PIL y devuelve el objeto para ReportLab.
    Retorna None si qrcode no está disponible.
    """
    try:
        import qrcode
        from reportlab.lib.utils import ImageReader
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=4,
            border=2,
        )
        qr.add_data(text)
        qr.make(fit=True)
        img = qr.make_image(fill_color="#0A1628", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        return ImageReader(buf)
    except Exception as e:
        logger.warning(f"No se pudo generar QR: {e}")
        return None


def _build_pdf(filename: str, d: dict):
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )

    story = []

    # ─── CABECERA ────────────────────────────────
    header_table = Table(
        [[
            Paragraph(
                f'<font color="white" size="22"><b>Aerolíneas Pavón</b></font>',
                ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=22,
                               textColor=COLOR_BLANCO, alignment=TA_LEFT)
            ),
            Paragraph(
                f'<font color="{_hex(COLOR_DORADO)}" size="11">TARJETA DE EMBARQUE</font>',
                ParagraphStyle("sub", fontName="Helvetica", fontSize=11,
                               textColor=COLOR_DORADO, alignment=TA_RIGHT)
            ),
        ]],
        colWidths=[12 * cm, 6 * cm],
    )
    header_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), COLOR_AZUL_OSCURO),
        ("LEFTPADDING",  (0, 0), (-1, -1), 20),
        ("RIGHTPADDING", (0, 0), (-1, -1), 20),
        ("TOPPADDING",   (0, 0), (-1, -1), 15),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 15),
        ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 0.4 * cm))

    # ─── RUTA PRINCIPAL ──────────────────────────
    origin_iata  = d.get("origin_iata",  "???")
    dest_iata    = d.get("dest_iata",    "???")
    origin_city  = d.get("origin_city",  "")
    dest_city    = d.get("dest_city",    "")

    route_table = Table(
        [[
            Paragraph(
                f'<font size="38" color="{_hex(COLOR_AZUL_OSCURO)}"><b>{origin_iata}</b></font>',
                ParagraphStyle("r", alignment=TA_CENTER)
            ),
            Paragraph(
                f'<font size="24" color="{_hex(COLOR_DORADO)}">&#9992;</font>',
                ParagraphStyle("arr", alignment=TA_CENTER)
            ),
            Paragraph(
                f'<font size="38" color="{_hex(COLOR_AZUL_OSCURO)}"><b>{dest_iata}</b></font>',
                ParagraphStyle("r2", alignment=TA_CENTER)
            ),
        ],
        [
            Paragraph(f'<font size="11" color="#666666">{origin_city}</font>',
                      ParagraphStyle("c1", alignment=TA_CENTER)),
            Paragraph("", ParagraphStyle("mid")),
            Paragraph(f'<font size="11" color="#666666">{dest_city}</font>',
                      ParagraphStyle("c2", alignment=TA_CENTER)),
        ]],
        colWidths=[7 * cm, 4 * cm, 7 * cm],
    )
    route_table.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), COLOR_GRIS_CLARO),
        ("TOPPADDING",    (0, 0), (-1, -1), 15),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(route_table)
    story.append(Spacer(1, 0.4 * cm))

    # ─── DETALLES DEL VUELO ──────────────────────
    dep = d.get("departure_time")
    arr = d.get("arrival_time")
    if hasattr(dep, "strftime"):
        dep_str = dep.strftime("%d %b %Y  %H:%M")
        arr_str = arr.strftime("%d %b %Y  %H:%M") if arr else "-"
    else:
        dep_str = str(dep)[:16] if dep else "-"
        arr_str = str(arr)[:16] if arr else "-"

    gate = d.get("gate") or "-"
    aircraft_model = d.get("aircraft_model") or "N/A"

    details_data = [
        [_label("Vuelo"), _label("Salida"), _label("Llegada"), _label("Puerta"), _label("Aeronave")],
        [
            _value(d.get("flight_number", "-"), bold=True),
            _value(dep_str),
            _value(arr_str),
            _value(gate, bold=True, color=COLOR_DORADO),
            _value(aircraft_model),
        ],
    ]
    det_table = Table(details_data, colWidths=[3*cm, 4.5*cm, 4.5*cm, 2*cm, 4*cm])
    det_table.setStyle(_detail_style())
    story.append(det_table)
    story.append(Spacer(1, 0.3 * cm))

    # ─── PASAJERO Y ASIENTO ──────────────────────
    class_labels = {"ECONOMY": "Económica", "BUSINESS": "Business", "FIRST": "Primera Clase"}
    seat_class = d.get("seat_class", "ECONOMY")
    class_label = class_labels.get(seat_class, seat_class)
    seat_number = d.get("seat_number") or "SIN ASIG."

    pax_data = [
        [_label("Pasajero"), _label("Documento"), _label("Asiento"), _label("Clase")],
        [
            _value(f"{d.get('first_name', '')} {d.get('last_name', '')}"),
            _value(f"{d.get('document_type', 'DNI')}: {d.get('document_number', '-')}"),
            _value(seat_number, size=20, bold=True, color=COLOR_AZUL_MEDIO),
            _value(class_label, bold=True),
        ],
    ]
    pax_table = Table(pax_data, colWidths=[5.5*cm, 4.5*cm, 3*cm, 5*cm])
    pax_table.setStyle(_detail_style(highlight_col=2))
    story.append(pax_table)
    story.append(Spacer(1, 0.5 * cm))

    # ─── LÍNEA SEPARADORA DORADA ─────────────────
    story.append(HRFlowable(width="100%", thickness=2, color=COLOR_DORADO, spaceAfter=0.4*cm))

    # ─── NÚMERO DE BOLETO, PRECIO Y QR ───────────
    ticket_number = d.get("ticket_number", "-")
    qr_data = f"PAVON:{ticket_number}|{origin_iata}-{dest_iata}|{dep_str}|{seat_number}|{seat_class}"
    qr_img = _make_qr_image(qr_data, size_px=140)

    now_str = datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
    created_str = str(d.get("created_at", ""))[:16] or now_str

    from reportlab.platypus import Image as RLImage
    if qr_img:
        qr_cell = RLImage(qr_img, width=3 * cm, height=3 * cm)
    else:
        qr_cell = Paragraph(
            f'<font size="7" color="#999999">[QR: {ticket_number}]</font>',
            ParagraphStyle("qr_fallback", alignment=TA_CENTER)
        )

    ticket_info_col = [
        _label("Número de boleto"),
        _value(ticket_number, size=14, bold=True),
        Spacer(1, 0.2 * cm),
        _label("Precio pagado"),
        _value(f"USD {float(d.get('price_paid', 0)):,.2f}", size=16, bold=True, color=COLOR_AZUL_MEDIO),
        Spacer(1, 0.2 * cm),
        _label("Estado"),
        _value("ACTIVO ✓", bold=True, color=COLOR_VERDE),
        Spacer(1, 0.2 * cm),
        _label("Emitido"),
        _value(created_str),
    ]

    ticket_row = Table(
        [[ticket_info_col, qr_cell]],
        colWidths=[13 * cm, 5 * cm],
    )
    ticket_row.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("ALIGN",         (1, 0), (1, 0),   "CENTER"),
        ("TOPPADDING",    (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 0),
    ]))
    story.append(ticket_row)
    story.append(Spacer(1, 0.5 * cm))

    # ─── INSTRUCCIONES ───────────────────────────
    story.append(HRFlowable(width="100%", thickness=1, color=COLOR_GRIS_MEDIO))
    story.append(Spacer(1, 0.3 * cm))

    notas = [
        "• Preséntese en el aeropuerto con al menos 2 horas de anticipación para vuelos nacionales y 3 horas para internacionales.",
        "• Este boleto es personal e intransferible. Lleve su documento de identidad original.",
        "• Equipaje de mano: 1 pieza hasta 10 kg. Equipaje de bodega según tarifa contratada.",
        "• Para cambios o devoluciones, use el portal de Aerolíneas Pavón o llame a su centro de servicio.",
        "• El código QR contiene la información de su viaje y es válido como comprobante de embarque.",
        "• Contacto: servicios@aerolineaspabon.com  |  Línea directa: +58 800-PAVON",
    ]
    for nota in notas:
        story.append(Paragraph(
            nota,
            ParagraphStyle("nota", fontName="Helvetica", fontSize=7.5,
                           textColor=colors.HexColor("#666666"), spaceAfter=2)
        ))

    story.append(Spacer(1, 0.5 * cm))

    # ─── PIE DE PÁGINA ───────────────────────────
    footer_table = Table([[
        Paragraph(
            f'<font size="8" color="white">© 2024-2025 Aerolíneas Pavón S.A. '
            f'| Sistema Distribuido v1.0 | Nodo 1 – PostgreSQL Principal | '
            f'Ref: {ticket_number} | {now_str}</font>',
            ParagraphStyle("foot", alignment=TA_CENTER)
        )
    ]], colWidths=[18 * cm])
    footer_table.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), COLOR_AZUL_OSCURO),
        ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING",    (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(footer_table)

    doc.build(story)


def _label(text: str) -> Paragraph:
    return Paragraph(
        f'<font size="8" color="#999999">{text.upper()}</font>',
        ParagraphStyle("lbl", fontName="Helvetica", alignment=TA_LEFT)
    )


def _value(text: str, size: int = 12, bold: bool = False, color=None) -> Paragraph:
    font = "Helvetica-Bold" if bold else "Helvetica"
    col_str = _hex(color) if color is not None else "#1A1A2E"
    return Paragraph(
        f'<font size="{size}" color="{col_str}">{text}</font>',
        ParagraphStyle("val", fontName=font, alignment=TA_LEFT)
    )


def _detail_style(highlight_col: int = -1):
    base = [
        ("BACKGROUND",    (0, 0), (-1, 0),  COLOR_AZUL_MEDIO),
        ("TEXTCOLOR",     (0, 0), (-1, 0),  COLOR_BLANCO),
        ("BACKGROUND",    (0, 1), (-1, -1), COLOR_BLANCO),
        ("BOX",           (0, 0), (-1, -1), 1, COLOR_GRIS_MEDIO),
        ("INNERGRID",     (0, 0), (-1, -1), 0.5, COLOR_GRIS_MEDIO),
        ("TOPPADDING",    (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING",   (0, 0), (-1, -1), 10),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 10),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
    ]
    if highlight_col >= 0:
        base.append(("BACKGROUND", (highlight_col, 1), (highlight_col, -1), COLOR_DORADO_CLARO))
    return TableStyle(base)

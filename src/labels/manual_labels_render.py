"""Renderizado ReportLab A4 (2 etiquetas grandes/hoja) y térmico (100x150 mm) con QR grande."""

from __future__ import annotations

from html import escape
from pathlib import Path
from typing import TYPE_CHECKING, Any

from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

if TYPE_CHECKING:
    from .manual_labels import SolicitudEtiquetaManual

QR_TAMANO_A4_CM = 5.4
QR_TAMANO_TERMICO_CM = 5.0
ETIQUETAS_MANUALES_POR_HOJA_A4 = 2


def crear_qr_grande(contenido: str, tamano_cm: float) -> Drawing:
    """Crea un código QR vectorizado grande de alta legibilidad (ECC nivel M)."""
    qr_widget = QrCodeWidget(contenido, barLevel="M")
    bounds = qr_widget.getBounds()
    ancho_orig = bounds[2] - bounds[0]
    alto_orig = bounds[3] - bounds[1]
    tam_pt = tamano_cm * cm
    sx = tam_pt / max(ancho_orig, 1)
    sy = tam_pt / max(alto_orig, 1)
    drawing = Drawing(tam_pt, tam_pt, transform=[sx, 0, 0, sy, 0, 0])
    drawing.add(qr_widget)
    return drawing


def _html_multilinea(texto: str, placeholder: str = "Sin detalle especificado") -> str:
    if not texto.strip():
        return f"<i>{escape(placeholder)}</i>"
    return escape(texto).replace("\n", "<br/>")


def _contenido_caja(solicitud: SolicitudEtiquetaManual, bulto_idx: int) -> str:
    if solicitud.asignaciones_por_caja:
        productos_por_id = {producto.linea_id: producto for producto in solicitud.productos_remito}
        lineas = []
        for asignacion in solicitud.asignaciones_por_caja[bulto_idx - 1]:
            producto = productos_por_id[asignacion.linea_id]
            identificador = f" [{producto.codigo}]" if producto.codigo else ""
            lineas.append(
                f"{asignacion.cantidad}x {producto.nombre}{identificador}"
                f" | Lote: {asignacion.lote}"
                f" | Vto: {asignacion.fecha_vencimiento.strftime('%d/%m/%Y')}"
            )
        return "\n".join(lineas)
    return solicitud.contenidos_por_caja[bulto_idx - 1]


def _tamano_cliente(texto: str, base: float) -> tuple[float, float]:
    n = len(texto)
    if n > 42:
        sz = max(12.0, base - 7.0)
    elif n > 28:
        sz = max(14.0, base - 4.0)
    else:
        sz = base
    return sz, sz * 1.16


def _construir_tarjeta_a4_manual(
    solicitud: SolicitudEtiquetaManual,
    bulto_idx: int,
    qr_payload: str,
) -> Table:
    """Construye una etiqueta A4 grande (2 por hoja, ~19.2x12.6 cm) con QR grande de 5.4 cm."""
    styles = getSampleStyleSheet()
    uid = f"MA4_{bulto_idx}_{id(solicitud)}"
    contenido_caja = _contenido_caja(solicitud, bulto_idx)
    cli_sz, cli_lead = _tamano_cliente(solicitud.cliente, base=20.0)

    est_hdr_i = ParagraphStyle(f"{uid}_hi", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=10, leading=12, textColor=colors.HexColor("#dc2626"))
    est_hdr_d = ParagraphStyle(f"{uid}_hd", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=13, leading=15, alignment=2, textColor=colors.HexColor("#0f172a"))
    est_cli = ParagraphStyle(f"{uid}_cli", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=cli_sz, leading=cli_lead, textColor=colors.black)
    est_dir = ParagraphStyle(f"{uid}_dir", parent=styles["Normal"], fontName="Helvetica", fontSize=10, leading=12.5, textColor=colors.HexColor("#334155"))
    est_bulto = ParagraphStyle(f"{uid}_bul", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=16, leading=19, alignment=1, textColor=colors.white)
    est_meta = ParagraphStyle(f"{uid}_meta", parent=styles["Normal"], fontName="Helvetica", fontSize=9.5, leading=12, textColor=colors.HexColor("#1e293b"))
    est_cont_lbl = ParagraphStyle(f"{uid}_clbl", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.5, leading=10.5, textColor=colors.HexColor("#475569"))
    est_cont_val = ParagraphStyle(f"{uid}_cval", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=colors.HexColor("#0f172a"))
    est_qr_pie = ParagraphStyle(f"{uid}_qrp", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.5, leading=10.5, alignment=1, textColor=colors.HexColor("#334155"))

    ancho_izq = 12.6 * cm
    ancho_qr_col = 6.2 * cm

    remito_hdr = f"Remito: {escape(solicitud.numero_remito)}"
    if solicitud.numero_envio:
        remito_hdr += f" · Envío #{solicitud.numero_envio}"
    t_hdr = Table(
        [[Paragraph("ETIQUETA DE DESPACHO", est_hdr_i), Paragraph(remito_hdr, est_hdr_d)]],
        colWidths=[5.2 * cm, ancho_izq - 5.2 * cm],
    )
    t_hdr.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))

    filas_cli = [[Paragraph(escape(solicitud.cliente), est_cli)]]
    if solicitud.direccion:
        filas_cli.append([Paragraph(f"Dir: {escape(solicitud.direccion)}", est_dir)])
    t_cli = Table(filas_cli, colWidths=[ancho_izq])
    t_cli.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))

    t_bulto = Table([[Paragraph(f"CAJA {bulto_idx} DE {solicitud.cantidad_bultos}", est_bulto)]], colWidths=[ancho_izq])
    t_bulto.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#dc2626")), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))

    bloques_izq: list[Any] = [t_hdr, Spacer(1, 0.14 * cm), t_cli, Spacer(1, 0.16 * cm), t_bulto]
    meta_parts: list[str] = []
    if solicitud.logistica:
        meta_parts.append(f"<b>Transporte:</b> {escape(solicitud.logistica)}")
    if solicitud.fecha_retiro:
        meta_parts.append(f"<b>Fecha:</b> {escape(solicitud.fecha_retiro)}")
    if meta_parts:
        bloques_izq.extend([Spacer(1, 0.14 * cm), Paragraph("  |  ".join(meta_parts), est_meta)])

    t_contenido = Table(
        [
            [Paragraph("CONTENIDO DE ESTA CAJA", est_cont_lbl)],
            [Paragraph(_html_multilinea(contenido_caja), est_cont_val)],
        ],
        colWidths=[ancho_izq],
    )
    t_contenido.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
                ("BOX", (0, 0), (-1, -1), 1.0, colors.HexColor("#94a3b8")),
                ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.HexColor("#cbd5e1")),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    bloques_izq.extend([Spacer(1, 0.18 * cm), t_contenido])

    t_qr = Table(
        [
            [crear_qr_grande(qr_payload, tamano_cm=QR_TAMANO_A4_CM)],
            [Paragraph(f"ESCANEAR QR · CAJA {bulto_idx}/{solicitud.cantidad_bultos}", est_qr_pie)],
        ],
        colWidths=[ancho_qr_col],
    )
    t_qr.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )

    cuerpo = Table([[bloques_izq, t_qr]], colWidths=[ancho_izq + 0.3 * cm, ancho_qr_col], rowHeights=[12.6 * cm])
    cuerpo.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (0, 0), "TOP"),
                ("VALIGN", (1, 0), (1, 0), "MIDDLE"),
                ("ALIGN", (1, 0), (1, 0), "CENTER"),
                ("BOX", (0, 0), (-1, -1), 1.2, colors.HexColor("#0f172a")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return cuerpo


def compilar_a4_manual(
    solicitud: SolicitudEtiquetaManual,
    ruta_pdf: Path,
    payload_fn: Any,
) -> Path:
    """Maqueta exactamente 2 etiquetas grandes por página A4."""
    tarjetas = [
        _construir_tarjeta_a4_manual(solicitud, idx, payload_fn(solicitud, idx))
        for idx in range(1, solicitud.cantidad_bultos + 1)
    ]
    story: list[Any] = []
    for i in range(0, len(tarjetas), ETIQUETAS_MANUALES_POR_HOJA_A4):
        chunk = tarjetas[i : i + ETIQUETAS_MANUALES_POR_HOJA_A4]
        while len(chunk) < ETIQUETAS_MANUALES_POR_HOJA_A4:
            chunk.append("")  # type: ignore[arg-type]
        grilla = Table([[chunk[0]], [chunk[1]]], colWidths=[19.4 * cm], rowHeights=[13.4 * cm, 13.4 * cm])
        grilla.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(grilla)
        if i + ETIQUETAS_MANUALES_POR_HOJA_A4 < len(tarjetas):
            story.append(PageBreak())

    doc = SimpleDocTemplate(
        str(ruta_pdf),
        pagesize=A4,
        leftMargin=0.8 * cm,
        rightMargin=0.8 * cm,
        topMargin=0.6 * cm,
        bottomMargin=0.6 * cm,
    )
    doc.build(story)
    return ruta_pdf


def _construir_elementos_termica_manual(
    solicitud: SolicitudEtiquetaManual,
    bulto_idx: int,
    qr_payload: str,
    ancho_util: float,
    styles: Any,
) -> list[Any]:
    uid = f"MTR_{bulto_idx}_{id(solicitud)}"
    contenido_caja = _contenido_caja(solicitud, bulto_idx)
    cli_sz, cli_lead = _tamano_cliente(solicitud.cliente, base=14.0)

    est_hi = ParagraphStyle(f"{uid}_hi", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.5, leading=10, textColor=colors.HexColor("#dc2626"))
    est_hd = ParagraphStyle(f"{uid}_hd", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=9.5, leading=11, alignment=2, textColor=colors.HexColor("#0f172a"))
    est_cli = ParagraphStyle(f"{uid}_cli", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=cli_sz, leading=cli_lead, alignment=1, textColor=colors.black)
    est_dir = ParagraphStyle(f"{uid}_dir", parent=styles["Normal"], fontName="Helvetica", fontSize=8, leading=10, alignment=1, textColor=colors.HexColor("#334155"))
    est_bulto = ParagraphStyle(f"{uid}_bul", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=15, leading=18, alignment=1, textColor=colors.white)
    est_clbl = ParagraphStyle(f"{uid}_clbl", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.5, leading=9, textColor=colors.HexColor("#475569"))
    est_cval = ParagraphStyle(f"{uid}_cval", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=9, leading=11.5, textColor=colors.HexColor("#0f172a"))
    est_pie = ParagraphStyle(f"{uid}_pie", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.5, leading=9.5, alignment=1, textColor=colors.HexColor("#334155"))

    rem_term = f"Rem: {escape(solicitud.numero_remito)}"
    if solicitud.numero_envio:
        rem_term += f" · E#{solicitud.numero_envio}"
    t_hdr = Table(
        [[Paragraph("ETIQUETA DESPACHO", est_hi), Paragraph(rem_term, est_hd)]],
        colWidths=[ancho_util * 0.45, ancho_util * 0.55],
    )
    t_hdr.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))

    filas_cli = [[Paragraph(escape(solicitud.cliente), est_cli)]]
    if solicitud.direccion:
        filas_cli.append([Paragraph(escape(solicitud.direccion), est_dir)])
    t_cli = Table(filas_cli, colWidths=[ancho_util])
    t_cli.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1.0, colors.HexColor("#94a3b8")), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]))

    t_bulto = Table([[Paragraph(f"CAJA {bulto_idx} DE {solicitud.cantidad_bultos}", est_bulto)]], colWidths=[ancho_util])
    t_bulto.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#dc2626")), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))

    t_cont = Table(
        [
            [Paragraph("CONTENIDO DE ESTA CAJA", est_clbl)],
            [Paragraph(_html_multilinea(contenido_caja[:210]), est_cval)],
        ],
        colWidths=[ancho_util],
    )
    t_cont.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.9, colors.HexColor("#94a3b8")), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")), ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))

    t_qr = Table(
        [
            [crear_qr_grande(qr_payload, tamano_cm=QR_TAMANO_TERMICO_CM)],
            [Paragraph(f"ESCANEAR QR · CAJA {bulto_idx}/{solicitud.cantidad_bultos}", est_pie)],
        ],
        colWidths=[ancho_util],
    )
    t_qr.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))

    return [t_hdr, Spacer(1, 0.14 * cm), t_cli, Spacer(1, 0.14 * cm), t_bulto, Spacer(1, 0.14 * cm), t_cont, Spacer(1, 0.16 * cm), t_qr]


def compilar_termica_manual(
    solicitud: SolicitudEtiquetaManual,
    ruta_pdf: Path,
    payload_fn: Any,
) -> Path:
    """Maqueta 1 etiqueta térmica continua 100x150 mm por página."""
    ancho_pt = 10.0 * cm
    alto_pt = 15.0 * cm
    margen_pt = 0.38 * cm
    ancho_util = ancho_pt - (margen_pt * 2)
    styles = getSampleStyleSheet()
    story: list[Any] = []
    for idx in range(1, solicitud.cantidad_bultos + 1):
        story.extend(
            _construir_elementos_termica_manual(
                solicitud, idx, payload_fn(solicitud, idx), ancho_util, styles
            )
        )
        if idx < solicitud.cantidad_bultos:
            story.append(PageBreak())

    doc = SimpleDocTemplate(
        str(ruta_pdf),
        pagesize=(ancho_pt, alto_pt),
        leftMargin=margen_pt,
        rightMargin=margen_pt,
        topMargin=margen_pt,
        bottomMargin=margen_pt,
    )
    doc.build(story)
    return ruta_pdf

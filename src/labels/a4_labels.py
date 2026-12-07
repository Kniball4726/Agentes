"""Generación de rótulos A4 limpios en formato vertical apilado (1×3, 3 etiquetas por hoja) con QR discreto."""

from __future__ import annotations

from datetime import datetime
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

from .utils import (
    ETIQUETAS_POR_HOJA,
    _crear_qr_drawing,
    compilar_grilla_a4_pdf,
    construir_lineas_etiqueta,
    construir_payload_qr_etiqueta,
)

if TYPE_CHECKING:
    from ..orders import Pedido


def _tamano_fuente_cliente(texto: str, base: float = 28.0) -> tuple[float, float]:
    largo = len(texto)
    if largo > 36:
        size = max(16.0, base - 10.0)
    elif largo > 24:
        size = max(19.0, base - 6.0)
    else:
        size = base
    return size, size * 1.18


def _construir_tarjeta_etiqueta(
    pedido: Pedido,
    bulto_idx: int,
    total_bultos: int,
    fecha_emision: str,
    fecha_retiro: str,
    ancho_card: float = 19.2 * cm,
) -> Table:
    """Construye una etiqueta limpia centrada en texto grande negro con QR discreto en la esquina."""
    _ = fecha_emision
    styles = getSampleStyleSheet()
    uid = f"{bulto_idx}_{id(pedido)}"
    lineas = construir_lineas_etiqueta(pedido, bulto_idx, total_bultos)

    cli_size, cli_lead = _tamano_fuente_cliente(lineas["cliente"], base=28.0)
    estilo_cliente = ParagraphStyle(
        f"A4_Cli_{uid}",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=cli_size,
        leading=cli_lead,
        alignment=1,
        textColor=colors.black,
    )
    estilo_linea = ParagraphStyle(
        f"A4_Lin_{uid}",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=24.0,
        leading=28.5,
        alignment=1,
        textColor=colors.black,
    )
    estilo_guia = ParagraphStyle(
        f"A4_Guia_{uid}",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11.0,
        leading=13.5,
        alignment=1,
        textColor=colors.HexColor("#334155"),
    )

    bloque_texto: list = [Paragraph(escape(lineas["cliente"]), estilo_cliente)]
    if lineas["pedido"]:
        bloque_texto.extend([Spacer(1, 0.12 * cm), Paragraph(escape(lineas["pedido"]), estilo_linea)])
    if lineas["remito"]:
        bloque_texto.extend([Spacer(1, 0.12 * cm), Paragraph(escape(lineas["remito"]), estilo_linea)])
    bloque_texto.extend([Spacer(1, 0.12 * cm), Paragraph(escape(lineas["caja"]), estilo_linea)])
    if lineas["guia"]:
        bloque_texto.extend([Spacer(1, 0.12 * cm), Paragraph(escape(lineas["guia"]), estilo_guia)])

    contenido_qr = construir_payload_qr_etiqueta(pedido, bulto_idx, total_bultos, fecha_retiro=fecha_retiro)
    qr_drawing = _crear_qr_drawing(contenido_qr, tamano_cm=2.1)

    # 3 columnas simétricas (izq vacía = ancho QR) para mantener el texto 100% centrado y QR discreto en esquina
    col_lateral = 2.4 * cm
    col_centro = ancho_card - (col_lateral * 2) - (0.6 * cm)
    t_interior = Table(
        [["", bloque_texto, qr_drawing]],
        colWidths=[col_lateral, col_centro, col_lateral],
        rowHeights=[8.6 * cm],
    )
    t_interior.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (1, 0), "MIDDLE"),
                ("ALIGN", (1, 0), (1, 0), "CENTER"),
                ("VALIGN", (2, 0), (2, 0), "BOTTOM"),
                ("ALIGN", (2, 0), (2, 0), "RIGHT"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )

    tarjeta_exterior = Table([[t_interior]], colWidths=[ancho_card], rowHeights=[9.1 * cm])
    tarjeta_exterior.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, -1), 0.6, colors.HexColor("#cbd5e1")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return tarjeta_exterior


def generar_etiquetas_bultos_pdf(
    pedido: Pedido,
    carpeta_destino: Path,
    llenar_hoja: bool = False,
) -> Path:
    """Genera el PDF con las etiquetas A4 (1×3, 3 por hoja) de todos los bultos de un pedido."""
    carpeta_destino.mkdir(parents=True, exist_ok=True)
    remito_limpio = "".join(c if c.isalnum() or c in "-_" else "_" for c in pedido.nota_pedido)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ruta_pdf = carpeta_destino / f"Rotulos_{remito_limpio}_{timestamp}.pdf"

    total_bultos = max(1, pedido.bultos)
    fecha_emision = datetime.now().strftime("%d/%m/%Y %H:%M")
    fecha_retiro = pedido.fecha_retiro.strip() if pedido.fecha_retiro else "Inmediato"

    tarjetas = [
        _construir_tarjeta_etiqueta(pedido, idx, total_bultos, fecha_emision, fecha_retiro)
        for idx in range(1, total_bultos + 1)
    ]

    if llenar_hoja and tarjetas:
        resto = len(tarjetas) % ETIQUETAS_POR_HOJA
        if resto != 0:
            for k in range(ETIQUETAS_POR_HOJA - resto):
                tarjetas.append(
                    _construir_tarjeta_etiqueta(pedido, (k % total_bultos) + 1, total_bultos, fecha_emision, fecha_retiro)
                )

    return compilar_grilla_a4_pdf(tarjetas, ruta_pdf)


def generar_etiquetas_lote_pedidos_pdf(
    pedidos: list[Pedido],
    carpeta_destino: Path,
    llenar_hoja: bool = False,
) -> Path:
    """Genera un PDF combinando rótulos de múltiples pedidos en hojas A4 (1×3, 3 por hoja)."""
    carpeta_destino.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ruta_pdf = carpeta_destino / f"Rotulos_Lote_{timestamp}.pdf"
    fecha_emision = datetime.now().strftime("%d/%m/%Y %H:%M")

    todas_tarjetas: list[Table] = []
    lista_pedidos_bultos: list[tuple[Pedido, int, int, str]] = []

    for ped in pedidos:
        total_bultos = max(1, ped.bultos)
        fecha_retiro = ped.fecha_retiro.strip() if ped.fecha_retiro else "Inmediato"
        for idx in range(1, total_bultos + 1):
            todas_tarjetas.append(_construir_tarjeta_etiqueta(ped, idx, total_bultos, fecha_emision, fecha_retiro))
            lista_pedidos_bultos.append((ped, idx, total_bultos, fecha_retiro))

    if not todas_tarjetas:
        raise ValueError("No hay bultos para generar rótulos en el lote.")

    if llenar_hoja:
        resto = len(todas_tarjetas) % ETIQUETAS_POR_HOJA
        if resto != 0:
            for k in range(ETIQUETAS_POR_HOJA - resto):
                ped_ref, b_idx, tot_b, f_ret = lista_pedidos_bultos[k % len(lista_pedidos_bultos)]
                todas_tarjetas.append(_construir_tarjeta_etiqueta(ped_ref, b_idx, tot_b, fecha_emision, f_ret))

    return compilar_grilla_a4_pdf(todas_tarjetas, ruta_pdf)

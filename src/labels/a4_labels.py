"""Generación de rótulos A4 híbridos en formato vertical apilado (1×3, 3 etiquetas por hoja) con QR y ficha operativa."""

from __future__ import annotations

from datetime import datetime
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING, Any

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


def _tamano_fuente_cliente(texto: str, base: float = 23.0) -> tuple[float, float]:
    largo = len(texto)
    if largo > 36:
        size = max(15.0, base - 8.0)
    elif largo > 24:
        size = max(18.0, base - 5.0)
    else:
        size = base
    return size, size * 1.15


def _formatear_fecha_creacion_etiqueta(created_at: str, fallback: str = "") -> str:
    """Convierte `created_at` (ISO/SQLite) a `dd/mm/yyyy HH:MM` o usa `fallback` si está vacío."""
    bruto = str(created_at or "").strip()
    if not bruto:
        return fallback
    normalizado = bruto.replace("T", " ").split(".")[0].strip()
    for fmt_in, fmt_out in (
        ("%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M"),
        ("%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M"),
        ("%Y-%m-%d", "%d/%m/%Y"),
    ):
        try:
            return datetime.strptime(normalizado, fmt_in).strftime(fmt_out)
        except ValueError:
            continue
    return bruto


def _construir_header_etiqueta(
    uid: str,
    fecha_creacion: str,
    ancho_inner: float,
    styles: Any,
) -> Table:
    """Construye el encabezado superior con título y fecha de creación del pedido."""
    est_izq = ParagraphStyle(
        f"A4_HdrI_{uid}",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=10.5,
        textColor=colors.HexColor("#475569"),
    )
    est_der = ParagraphStyle(
        f"A4_HdrD_{uid}",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=10.5,
        alignment=2,
        textColor=colors.HexColor("#334155"),
    )
    emision_txt = f"Emisión: <b>{escape(fecha_creacion)}</b>" if fecha_creacion else ""
    tabla = Table(
        [[Paragraph("RÓTULO DE DESPACHO", est_izq), Paragraph(emision_txt, est_der)]],
        colWidths=[ancho_inner * 0.45, ancho_inner * 0.55],
    )
    tabla.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return tabla


def _construir_bloque_central_etiqueta(
    uid: str,
    lineas: dict[str, str],
    styles: Any,
) -> list[Any]:
    """Construye el bloque tipográfico central grande (cliente, pedido, remito, caja)."""
    cli_size, cli_lead = _tamano_fuente_cliente(lineas["cliente"], base=23.0)
    est_cliente = ParagraphStyle(
        f"A4_Cli_{uid}",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=cli_size,
        leading=cli_lead,
        alignment=1,
        textColor=colors.black,
    )
    est_linea = ParagraphStyle(
        f"A4_Lin_{uid}",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=18.0,
        leading=21.0,
        alignment=1,
        textColor=colors.black,
    )
    est_caja = ParagraphStyle(
        f"A4_Caja_{uid}",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=19.0,
        leading=22.0,
        alignment=1,
        textColor=colors.black,
    )

    bloque: list[Any] = [Paragraph(escape(lineas["cliente"]), est_cliente)]
    if lineas["pedido"]:
        bloque.extend([Spacer(1, 0.06 * cm), Paragraph(escape(lineas["pedido"]), est_linea)])
    if lineas["remito"]:
        bloque.extend([Spacer(1, 0.06 * cm), Paragraph(escape(lineas["remito"]), est_linea)])
    bloque.extend([Spacer(1, 0.06 * cm), Paragraph(escape(lineas["caja"]), est_caja)])
    return bloque


def _construir_ficha_inferior_etiqueta(
    pedido: Pedido,
    uid: str,
    fecha_retiro: str,
    contenido_qr: str,
    ancho_inner: float,
    styles: Any,
) -> Table:
    """Construye la franja inferior con ficha operativa (izquierda) y QR de control (derecha)."""
    est_k = ParagraphStyle(
        f"A4_FK_{uid}",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9.0,
        leading=11.5,
        textColor=colors.HexColor("#334155"),
    )
    est_v = ParagraphStyle(
        f"A4_FV_{uid}",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=11.5,
        textColor=colors.HexColor("#0f172a"),
    )
    est_qr_pie = ParagraphStyle(
        f"A4_QRP_{uid}",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.0,
        leading=8.5,
        alignment=1,
        textColor=colors.HexColor("#64748b"),
    )

    logistica_txt = escape((getattr(pedido, "logistica", "") or "").strip() or "-")
    armador_txt = escape((getattr(pedido, "armador", "") or "").strip() or "-")
    retiro_txt = escape(fecha_retiro or "Inmediato")
    n_guia = str(getattr(pedido, "numero_guia", "") or "").strip()

    ancho_qr_col = 3.2 * cm
    ancho_ficha = ancho_inner - ancho_qr_col - (0.3 * cm)
    w_k1, w_k2 = 2.0 * cm, 1.8 * cm
    w_v1 = (ancho_ficha - w_k1 - w_k2) * 0.52
    w_v2 = ancho_ficha - w_k1 - w_k2 - w_v1

    filas_ficha: list[list[Any]] = [
        [
            Paragraph("Logística:", est_k),
            Paragraph(f"<b>{logistica_txt}</b>", est_v),
            Paragraph("Retiro:", est_k),
            Paragraph(f"<b>{retiro_txt}</b>", est_v),
        ],
    ]
    estilos_ficha: list[tuple[Any, ...]] = [
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#cbd5e1")),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f8fafc")),
    ]
    if n_guia:
        filas_ficha.append(
            [
                Paragraph("Armador:", est_k),
                Paragraph(armador_txt, est_v),
                Paragraph("N° Guía:", est_k),
                Paragraph(f"<font color='#dc2626'><b>{escape(n_guia)}</b></font>", est_v),
            ]
        )
        estilos_ficha.append(("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#f8fafc")))
    else:
        filas_ficha.append([Paragraph("Armador:", est_k), Paragraph(armador_txt, est_v), "", ""])
        estilos_ficha.append(("BACKGROUND", (2, 0), (2, 0), colors.HexColor("#f8fafc")))
        estilos_ficha.append(("SPAN", (1, 1), (3, 1)))

    t_ficha = Table(filas_ficha, colWidths=[w_k1, w_v1, w_k2, w_v2])
    t_ficha.setStyle(TableStyle(estilos_ficha))

    t_qr = Table(
        [[_crear_qr_drawing(contenido_qr, tamano_cm=2.35)], [Paragraph("CONTROL QR", est_qr_pie)]],
        colWidths=[ancho_qr_col],
    )
    t_qr.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )

    t_inferior = Table([[t_ficha, "", t_qr]], colWidths=[ancho_ficha, 0.3 * cm, ancho_qr_col])
    t_inferior.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return t_inferior


def _construir_tarjeta_etiqueta(
    pedido: Pedido,
    bulto_idx: int,
    total_bultos: int,
    fecha_emision: str,
    fecha_retiro: str,
    ancho_card: float = 19.2 * cm,
) -> Table:
    """Construye una etiqueta híbrida A4: texto grande central + ficha operativa y QR de control."""
    styles = getSampleStyleSheet()
    uid = f"{bulto_idx}_{id(pedido)}"
    ancho_inner = ancho_card - (0.6 * cm)
    lineas = construir_lineas_etiqueta(pedido, bulto_idx, total_bultos)
    fecha_creacion = _formatear_fecha_creacion_etiqueta(
        getattr(pedido, "created_at", ""),
        fallback=fecha_emision,
    )
    contenido_qr = construir_payload_qr_etiqueta(pedido, bulto_idx, total_bultos, fecha_retiro=fecha_retiro)

    t_header = _construir_header_etiqueta(uid, fecha_creacion, ancho_inner, styles)
    bloque_centro = _construir_bloque_central_etiqueta(uid, lineas, styles)
    t_inferior = _construir_ficha_inferior_etiqueta(pedido, uid, fecha_retiro, contenido_qr, ancho_inner, styles)

    contenido_tarjeta: list[Any] = [
        t_header,
        Spacer(1, 0.10 * cm),
        *bloque_centro,
        Spacer(1, 0.14 * cm),
        t_inferior,
    ]
    tarjeta_exterior = Table([[contenido_tarjeta]], colWidths=[ancho_card], rowHeights=[9.1 * cm])
    tarjeta_exterior.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, -1), 0.6, colors.HexColor("#cbd5e1")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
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

"""Utilidades compartidas de QR, formateo de rótulos limpios y maquetación A4 (3 por hoja)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, SimpleDocTemplate, Table, TableStyle

ETIQUETAS_POR_HOJA = 3
FILAS_POR_HOJA = 3
COLUMNAS_POR_HOJA = 1


def _crear_qr_drawing(contenido: str, tamano_cm: float = 2.1) -> Drawing:
    """Genera un componente visual ReportLab con el código QR vectorizado."""
    qr_widget = QrCodeWidget(contenido)
    bounds = qr_widget.getBounds()
    ancho_orig = bounds[2] - bounds[0]
    alto_orig = bounds[3] - bounds[1]
    tam_puntos = tamano_cm * cm
    sx = tam_puntos / max(ancho_orig, 1)
    sy = tam_puntos / max(alto_orig, 1)
    d = Drawing(tam_puntos, tam_puntos, transform=[sx, 0, 0, sy, 0, 0])
    d.add(qr_widget)
    return d


def _es_pedido_agregado(pedido: Any) -> bool:
    """Determina si un pedido corresponde a un agregado."""
    val = getattr(pedido, "agregado", False)
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    if isinstance(val, str):
        return val.strip().lower() in ("true", "1", "si", "sí", "t", "agregado")
    return False


def _formatear_cliente_etiqueta(pedido: Any) -> str:
    """Formatea el nombre del cliente añadiendo `'Agregado'` y `'Nro ...'` si corresponde."""
    cliente_base = (getattr(pedido, "cliente", "") or "").strip()
    if _es_pedido_agregado(pedido):
        if not re.search(r"\bagregado\b", cliente_base, re.IGNORECASE):
            cliente_base = f"{cliente_base} Agregado"

    num_ped = str(getattr(pedido, "numero_pedido", "") or "").strip()
    if num_ped:
        if not re.search(r"\b(nro|n°|nº|numero)\b", num_ped, re.IGNORECASE):
            sufijo_pedido = f"Nro {num_ped}"
        else:
            sufijo_pedido = num_ped
        return f"{cliente_base} {sufijo_pedido}"
    return cliente_base


def construir_lineas_etiqueta(
    pedido: Any,
    bulto_idx: int,
    total_bultos: int,
) -> dict[str, str]:
    """Construye las líneas limpias de texto grande para rótulos A4 y térmicos.

    Formato de referencia:
        Ruben Blale
        Agregado Pedido Nro 2
        Remito 42145
        Caja 1/2
    """
    cliente_raw = (getattr(pedido, "cliente", "") or "").strip()
    es_agregado = _es_pedido_agregado(pedido)
    cliente_limpio = cliente_raw
    if es_agregado and re.search(r"\bagregado\b", cliente_limpio, re.IGNORECASE):
        cliente_limpio = re.sub(r"\s*\bagregado\b\s*", " ", cliente_limpio, flags=re.IGNORECASE).strip()

    num_ped = str(getattr(pedido, "numero_pedido", "") or "").strip()
    ped_txt = ""
    if num_ped:
        if re.match(r"^pedido\b", num_ped, re.IGNORECASE):
            ped_txt = num_ped
        elif re.search(r"\b(nro|n°|nº|numero)\b", num_ped, re.IGNORECASE):
            ped_txt = f"Pedido {num_ped}"
        else:
            ped_txt = f"Pedido Nro {num_ped}"

    if es_agregado and ped_txt:
        linea_pedido = f"Agregado {ped_txt}"
    elif es_agregado:
        linea_pedido = "Agregado"
    else:
        linea_pedido = ped_txt

    nota = (getattr(pedido, "nota_pedido", "") or "").strip()
    if re.match(r"^remito\b", nota, re.IGNORECASE):
        linea_remito = nota
    else:
        linea_remito = f"Remito {nota}" if nota else ""

    linea_caja = f"Caja {bulto_idx}/{total_bultos}"
    numero_guia = str(getattr(pedido, "numero_guia", "") or "").strip()

    return {
        "cliente": cliente_limpio or cliente_raw,
        "pedido": linea_pedido,
        "remito": linea_remito,
        "caja": linea_caja,
        "guia": f"Guía: {numero_guia}" if numero_guia else "",
    }


def construir_payload_qr_etiqueta(
    pedido: Any,
    bulto_idx: int,
    total_bultos: int,
    fecha_retiro: str = "",
) -> str:
    """Construye el payload estándar del QR compatible con el escáner de despacho móvil y PC."""
    cliente_qr = _formatear_cliente_etiqueta(pedido)
    n_guia = str(getattr(pedido, "numero_guia", "") or "").strip()
    guia_part = f"|GUIA:{n_guia}" if n_guia else ""
    fecha_part = f"|FECHA:{fecha_retiro}" if fecha_retiro else ""
    armador = str(getattr(pedido, "armador", "") or "").strip()
    armador_part = f"|ARMADOR:{armador}" if armador else ""
    return (
        f"REMITO:{pedido.nota_pedido}|CLIENTE:{cliente_qr}|"
        f"BULTO:{bulto_idx}/{total_bultos}|LOGISTICA:{pedido.logistica}"
        f"{fecha_part}{armador_part}{guia_part}"
    )


def compilar_grilla_a4_pdf(tarjetas: list[Table], ruta_pdf: Path) -> Path:
    """Maqueta una lista de etiquetas en páginas A4 apiladas verticalmente (1×3, 3 rótulos por hoja)."""
    story: list = []
    for i in range(0, len(tarjetas), ETIQUETAS_POR_HOJA):
        chunk = tarjetas[i : i + ETIQUETAS_POR_HOJA]
        while len(chunk) < ETIQUETAS_POR_HOJA:
            chunk.append("")  # type: ignore[arg-type]

        grid_data = [[chunk[0]], [chunk[1]], [chunk[2]]]
        grid_table = Table(
            grid_data,
            colWidths=[19.4 * cm],
            rowHeights=[9.3 * cm, 9.3 * cm, 9.3 * cm],
        )
        grid_table.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        story.append(grid_table)
        if i + ETIQUETAS_POR_HOJA < len(tarjetas):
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

"""Subpaquete modular para la generación de rótulos A4 y etiquetas térmicas con QR."""

from .a4_labels import (
    _construir_tarjeta_etiqueta,
    generar_etiquetas_bultos_pdf,
    generar_etiquetas_lote_pedidos_pdf,
)
from .manual_labels import (
    AsignacionProductoCaja,
    MAX_BULTOS_ETIQUETA_MANUAL,
    MAX_BYTES_PAYLOAD_QR_MANUAL,
    QR_TAMANO_A4_CM,
    QR_TAMANO_TERMICO_CM,
    ProductoRemitoEtiquetable,
    ROLES_AUTORIZADOS_ETIQUETAS_MANUALES,
    SolicitudEtiquetaManual,
    construir_payload_qr_manual,
    generar_etiquetas_manuales_pdf,
    validar_solicitud_etiqueta_manual,
)
from .thermal_labels import generar_etiquetas_termicas_pdf
from .utils import (
    COLUMNAS_POR_HOJA,
    ETIQUETAS_POR_HOJA,
    FILAS_POR_HOJA,
    _crear_qr_drawing,
    _es_pedido_agregado,
    _formatear_cliente_etiqueta,
    compilar_grilla_a4_pdf,
    construir_lineas_etiqueta,
    construir_payload_qr_etiqueta,
)

__all__ = [
    "ETIQUETAS_POR_HOJA",
    "FILAS_POR_HOJA",
    "COLUMNAS_POR_HOJA",
    "AsignacionProductoCaja",
    "_crear_qr_drawing",
    "_es_pedido_agregado",
    "_formatear_cliente_etiqueta",
    "_construir_tarjeta_etiqueta",
    "compilar_grilla_a4_pdf",
    "construir_lineas_etiqueta",
    "construir_payload_qr_etiqueta",
    "generar_etiquetas_bultos_pdf",
    "generar_etiquetas_lote_pedidos_pdf",
    "generar_etiquetas_manuales_pdf",
    "generar_etiquetas_termicas_pdf",
    "construir_payload_qr_manual",
    "validar_solicitud_etiqueta_manual",
    "SolicitudEtiquetaManual",
    "MAX_BULTOS_ETIQUETA_MANUAL",
    "MAX_BYTES_PAYLOAD_QR_MANUAL",
    "ProductoRemitoEtiquetable",
    "QR_TAMANO_A4_CM",
    "QR_TAMANO_TERMICO_CM",
    "ROLES_AUTORIZADOS_ETIQUETAS_MANUALES",
]

"""Subpaquete modular para la gestión de inventario, stock y sincronización Excel."""

from .excel_exporter import exportar_catalogo_a_excel
from .manager import StockManager
from .remito_catalog_onboarding import (
    ProductoDetectadoRemito,
    ResultadoAltaRemito,
    SolicitudProductoRemito,
    detectar_productos_no_catalogados,
    procesar_alta_productos_desde_remito,
)

__all__ = [
    "ProductoDetectadoRemito",
    "ResultadoAltaRemito",
    "SolicitudProductoRemito",
    "StockManager",
    "detectar_productos_no_catalogados",
    "exportar_catalogo_a_excel",
    "procesar_alta_productos_desde_remito",
]

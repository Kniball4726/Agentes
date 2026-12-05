"""Paquete modular de Ayuda Interactiva por Botón y Modo Inspector '?' para StockAgent."""

from .button_help_catalog import (
    ALIAS_BOTONES,
    FICHAS_AYUDA_BOTONES,
    TODOS_LOS_ROLES,
    FichaAyudaBoton,
    listar_fichas_por_rol,
    normalizar_nombre_boton,
    obtener_ficha_boton,
    obtener_tooltip_boton,
    resolver_accion_boton,
)
from .inspector_mode import (
    alternar_modo_ayuda_interactiva,
    crear_boton_modo_ayuda_header,
    desactivar_modo_ayuda_interactiva,
    envolver_accion_con_ayuda,
    esta_modo_ayuda_activo,
    invocar_callback_ui,
)

__all__ = [
    "ALIAS_BOTONES",
    "FICHAS_AYUDA_BOTONES",
    "FichaAyudaBoton",
    "TODOS_LOS_ROLES",
    "alternar_modo_ayuda_interactiva",
    "crear_boton_modo_ayuda_header",
    "desactivar_modo_ayuda_interactiva",
    "envolver_accion_con_ayuda",
    "esta_modo_ayuda_activo",
    "invocar_callback_ui",
    "listar_fichas_por_rol",
    "normalizar_nombre_boton",
    "obtener_ficha_boton",
    "obtener_tooltip_boton",
    "resolver_accion_boton",
]

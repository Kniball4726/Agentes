"""Botones con jerarquía visual coherente (primario · peligro · neutro).

Regla del sistema de diseño:
- **Neutro** (Cancelar / Cerrar / Omitir / Volver): botón contorneado sin relleno,
  nunca rojo, para no competir con la acción principal ni sugerir peligro.
- **Primario**: rojo de marca sólido; una sola acción principal por diálogo.
- **Peligro**: rojo oscuro con ícono de advertencia, reservado a acciones
  destructivas o irreversibles (eliminar, revocar, anular, purgar).
"""

from __future__ import annotations

from dataclasses import dataclass
import unicodedata
from typing import Any, Callable, Literal

import flet as ft

from ..theme import ROJO

VarianteBoton = Literal["auto", "primario", "peligro", "neutro"]
TamanoBoton = Literal["sm", "md", "lg"]


@dataclass(frozen=True)
class EspecificacionTamanoBoton:
    """Tokens canónicos de tamaño estilo Syncfusion (Small / Normal / Large)."""

    height: int
    height_movil: int
    font_size: float
    icon_size: int
    radius: int
    padding_h: int


RADIO_BOTON_ESTANDAR = 8

ESCALA_BOTONES: dict[TamanoBoton, EspecificacionTamanoBoton] = {
    "sm": EspecificacionTamanoBoton(
        height=34,
        height_movil=44,
        font_size=11.5,
        icon_size=15,
        radius=RADIO_BOTON_ESTANDAR,
        padding_h=10,
    ),
    "md": EspecificacionTamanoBoton(
        height=38,
        height_movil=44,
        font_size=12.5,
        icon_size=17,
        radius=RADIO_BOTON_ESTANDAR,
        padding_h=12,
    ),
    "lg": EspecificacionTamanoBoton(
        height=44,
        height_movil=46,
        font_size=13.5,
        icon_size=19,
        radius=RADIO_BOTON_ESTANDAR,
        padding_h=14,
    ),
}


def tamano_boton(tamano: TamanoBoton = "md") -> EspecificacionTamanoBoton:
    """Devuelve la especificación canónica para la talla solicitada (`sm`, `md` o `lg`)."""
    return ESCALA_BOTONES.get(tamano, ESCALA_BOTONES["md"])


def altura_boton(tamano: TamanoBoton = "md", *, es_movil: bool = False) -> int:
    """Devuelve la altura estándar del botón respetando el target táctil móvil (>= 44 px)."""
    spec = tamano_boton(tamano)
    return spec.height_movil if es_movil else spec.height

MARCA_NEUTRO = "ds:neutro"
MARCA_PRIMARIO = "ds:primario"
MARCA_PELIGRO = "ds:peligro"

# Prefijos inequívocamente neutros ("Cancelar y Revisar", "Cerrar (Esc)", "Volver al listado").
# "Cancelar pedido" o "Cerrar jornada" NO son neutros: ejecutan una operación.
_PREFIJOS_NEUTROS = (
    "cancelar y ",
    "cerrar (",
    "volver a",
    "salir sin",
)
_TEXTOS_NEUTROS_EXACTOS = {
    "no",
    "atras",
    "cancelar",
    "cerrar",
    "cerrar menu",
    "cerrar ventana",
    "omitir",
    "volver",
    "descartar",
    "ahora no",
    "mas tarde",
    "entendido",
}
_PREFIJOS_PELIGRO = (
    "eliminar",
    "borrar",
    "revocar",
    "anular",
    "purgar",
    "si, revocar",
    "si, eliminar",
    "si, anular",
    "desactivar",
    "restaurar",
)

COLOR_PELIGRO = ft.Colors.RED_900
_RADIO = RADIO_BOTON_ESTANDAR


def _normalizar(texto: Any) -> str:
    base = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode("ascii")
    return " ".join(base.strip().lower().split())


def es_accion_neutra(texto: Any) -> bool:
    """Indica si el rótulo corresponde a una acción de cierre/cancelación sin efectos."""
    norm = _normalizar(texto)
    if not norm:
        return False
    return norm in _TEXTOS_NEUTROS_EXACTOS or norm.startswith(_PREFIJOS_NEUTROS)


def es_accion_peligrosa(texto: Any) -> bool:
    """Indica si el rótulo describe una acción destructiva o irreversible."""
    norm = _normalizar(texto)
    return bool(norm) and norm.startswith(_PREFIJOS_PELIGRO)


def _forma() -> ft.RoundedRectangleBorder:
    return ft.RoundedRectangleBorder(radius=_RADIO)


def boton_cancelar(
    texto: str,
    accion: Callable[..., Any] | None,
    *,
    tamano: TamanoBoton = "md",
    es_movil: bool = False,
    **kwargs: Any,
) -> ft.Button:
    """Botón neutro contorneado con tamaño estándar Syncfusion."""
    spec = tamano_boton(tamano)
    kwargs.setdefault("height", altura_boton(tamano, es_movil=es_movil))
    return ft.Button(
        content=texto,
        on_click=accion,
        bgcolor=ft.Colors.TRANSPARENT,
        color=ft.Colors.ON_SURFACE,
        elevation=0,
        style=ft.ButtonStyle(
            shape=_forma(),
            icon_size=spec.icon_size,
            padding=ft.Padding.symmetric(horizontal=spec.padding_h, vertical=0),
            side=ft.BorderSide(1, ft.Colors.with_opacity(0.45, ft.Colors.ON_SURFACE)),
            overlay_color=ft.Colors.with_opacity(0.08, ft.Colors.ON_SURFACE),
        ),
        data=MARCA_NEUTRO,
        **kwargs,
    )


def boton_primario(
    texto: str,
    accion: Callable[..., Any] | None,
    icono: ft.IconData | None = None,
    *,
    tamano: TamanoBoton = "md",
    es_movil: bool = False,
    **kwargs: Any,
) -> ft.Button:
    """Acción principal del diálogo en rojo de marca con tamaño estándar Syncfusion."""
    spec = tamano_boton(tamano)
    kwargs.setdefault("height", altura_boton(tamano, es_movil=es_movil))
    return ft.Button(
        content=texto,
        icon=icono,
        on_click=accion,
        bgcolor=ROJO,
        color=ft.Colors.WHITE,
        style=ft.ButtonStyle(
            shape=_forma(),
            icon_size=spec.icon_size,
            padding=ft.Padding.symmetric(horizontal=spec.padding_h, vertical=0),
        ),
        data=MARCA_PRIMARIO,
        **kwargs,
    )


def boton_peligro(
    texto: str,
    accion: Callable[..., Any] | None,
    icono: ft.IconData | None = ft.Icons.WARNING_AMBER_ROUNDED,
    *,
    tamano: TamanoBoton = "md",
    es_movil: bool = False,
    **kwargs: Any,
) -> ft.Button:
    """Acción destructiva: rojo oscuro + ícono de advertencia con tamaño estándar Syncfusion."""
    spec = tamano_boton(tamano)
    kwargs.setdefault("height", altura_boton(tamano, es_movil=es_movil))
    return ft.Button(
        content=texto,
        icon=icono,
        on_click=accion,
        bgcolor=COLOR_PELIGRO,
        color=ft.Colors.WHITE,
        style=ft.ButtonStyle(
            shape=_forma(),
            icon_size=spec.icon_size,
            padding=ft.Padding.symmetric(horizontal=spec.padding_h, vertical=0),
        ),
        data=MARCA_PELIGRO,
        **kwargs,
    )


def boton_dialogo_semantico(
    texto: str,
    accion: Callable[..., Any] | None,
    variante: VarianteBoton = "auto",
) -> ft.Button:
    """Crea el botón adecuado según la variante o, en ``auto``, según el rótulo."""
    if variante == "auto":
        if es_accion_neutra(texto):
            variante = "neutro"
        elif es_accion_peligrosa(texto):
            variante = "peligro"
        else:
            variante = "primario"
    if variante == "neutro":
        return boton_cancelar(texto, accion)
    if variante == "peligro":
        return boton_peligro(texto, accion)
    return boton_primario(texto, accion)


def fijar_ocupado(boton: Any, ocupado: bool, texto_ocupado: str | None = None) -> None:
    """Deshabilita un botón mientras corre una operación para evitar doble envío.

    Guarda el contenido original para restaurarlo al finalizar.
    """
    if boton is None:
        return
    try:
        if ocupado:
            if not hasattr(boton, "_ds_contenido_original"):
                boton._ds_contenido_original = getattr(boton, "content", None)
            boton.disabled = True
            if texto_ocupado:
                boton.content = texto_ocupado
        else:
            boton.disabled = False
            if hasattr(boton, "_ds_contenido_original"):
                boton.content = boton._ds_contenido_original
                delattr(boton, "_ds_contenido_original")
    except Exception:
        pass

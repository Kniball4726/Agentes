"""Estado, envoltura de acciones y botón de cabecera del Modo Inspector de Ayuda ('?')."""

from __future__ import annotations

import inspect
from typing import Any, Callable

import flet as ft

from ..theme import ROJO


def invocar_callback_ui(accion: Callable[..., Any] | None, evento: Any = None) -> Any:
    """Invoca de forma segura callbacks de Flet que acepten 0 o 1 parámetro."""
    if not callable(accion):
        return None
    try:
        firma = inspect.signature(accion)
        params = list(firma.parameters.values())
        acepta_arg = any(
            p.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
            for p in params
        )
        if acepta_arg:
            return accion(evento)
        return accion()
    except (TypeError, ValueError):
        try:
            return accion(evento)
        except TypeError:
            return accion()


def esta_modo_ayuda_activo(interfaz: Any) -> bool:
    """Indica si el Modo Inspector de Ayuda ('?') se encuentra activo en la interfaz."""
    return bool(getattr(interfaz, "modo_ayuda_interactiva", False))


def _refrescar_botones_modo_ayuda(interfaz: Any) -> None:
    activo = esta_modo_ayuda_activo(interfaz)
    modo_oscuro = bool(getattr(interfaz, "modo_oscuro", False))
    botones = getattr(interfaz, "_botones_modo_ayuda", None)
    if not isinstance(botones, list):
        return
    for btn in botones:
        btn.icon = ft.Icons.HELP if activo else ft.Icons.HELP_OUTLINE
        if activo:
            btn.bgcolor = ft.Colors.AMBER_600
            btn.icon_color = ft.Colors.BLACK
            btn.tooltip = "Modo Ayuda Interactiva ACTIVO: tocá cualquier botón para ver su guía (clic para salir)"
        else:
            btn.bgcolor = ft.Colors.BLUE_GREY_700 if not modo_oscuro else getattr(interfaz, "fondo_acento", ROJO)
            btn.icon_color = ft.Colors.WHITE
            btn.tooltip = "Activar Modo Ayuda Interactiva ('?'): tocá cualquier botón para ver qué hace sin ejecutarlo"


def desactivar_modo_ayuda_interactiva(interfaz: Any, *, actualizar_ui: bool = True) -> None:
    """Desactiva el Modo Inspector de Ayuda sin notificar ruido innecesario."""
    if not esta_modo_ayuda_activo(interfaz):
        return
    interfaz.modo_ayuda_interactiva = False
    _refrescar_botones_modo_ayuda(interfaz)
    if actualizar_ui and hasattr(interfaz, "page") and interfaz.page:
        try:
            interfaz.page.update()
        except Exception:
            pass


def alternar_modo_ayuda_interactiva(interfaz: Any, _evento: Any = None) -> bool:
    """Activa o desactiva el Modo Inspector '?' y actualiza el indicador visual del encabezado."""
    nuevo_estado = not esta_modo_ayuda_activo(interfaz)
    interfaz.modo_ayuda_interactiva = nuevo_estado
    _refrescar_botones_modo_ayuda(interfaz)

    if hasattr(interfaz, "notificar") and callable(interfaz.notificar):
        if nuevo_estado:
            interfaz.notificar(
                "Modo Ayuda Interactiva ACTIVADO: tocá cualquier botón del menú para ver qué hace sin ejecutarlo."
            )
        else:
            interfaz.notificar("Modo Ayuda Interactiva desactivado.")

    if hasattr(interfaz, "page") and interfaz.page:
        try:
            interfaz.page.update()
        except Exception:
            pass
    return nuevo_estado


def envolver_accion_con_ayuda(
    interfaz: Any,
    nombre_boton: str,
    accion: Callable[..., Any] | None,
) -> Callable[..., Any]:
    """Intercepta el clic del botón cuando el Modo Ayuda '?' está activo para abrir su ficha SOP."""
    if accion is None:
        return lambda _ev=None: None

    def _wrapper(evento: Any = None) -> Any:
        if esta_modo_ayuda_activo(interfaz):
            from ..dialogs.dlg_ayuda_interactiva import mostrar_ficha_ayuda_boton

            mostrar_ficha_ayuda_boton(interfaz, nombre_boton, accion_ejecutar=accion)
            return None
        return invocar_callback_ui(accion, evento)

    return _wrapper


def crear_boton_modo_ayuda_header(interfaz: Any, *, compacto: bool = False) -> ft.IconButton:
    """Construye el botón '?' del encabezado (desktop o móvil) sincronizado con el estado activo."""
    activo = esta_modo_ayuda_activo(interfaz)
    modo_oscuro = bool(getattr(interfaz, "modo_oscuro", False))
    btn = ft.IconButton(
        icon=ft.Icons.HELP if activo else ft.Icons.HELP_OUTLINE,
        icon_size=18 if compacto else 20,
        tooltip=(
            "Modo Ayuda Interactiva ACTIVO: tocá cualquier botón para ver su guía (clic para salir)"
            if activo
            else "Activar Modo Ayuda Interactiva ('?'): tocá cualquier botón para ver qué hace sin ejecutarlo"
        ),
        icon_color=ft.Colors.BLACK if activo else ft.Colors.WHITE,
        bgcolor=(
            ft.Colors.AMBER_600
            if activo
            else (ft.Colors.BLUE_GREY_700 if not modo_oscuro else getattr(interfaz, "fondo_acento", ROJO))
        ),
        on_click=lambda ev: alternar_modo_ayuda_interactiva(interfaz, ev),
    )
    if not isinstance(getattr(interfaz, "_botones_modo_ayuda", None), list):
        interfaz._botones_modo_ayuda = []
    interfaz._botones_modo_ayuda.append(btn)
    return btn


__all__ = [
    "alternar_modo_ayuda_interactiva",
    "crear_boton_modo_ayuda_header",
    "desactivar_modo_ayuda_interactiva",
    "envolver_accion_con_ayuda",
    "esta_modo_ayuda_activo",
    "invocar_callback_ui",
]

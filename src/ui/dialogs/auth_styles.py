"""Estilos y helpers visuales efecto espejo/cristal (Glassmorphism) para autenticación."""

from __future__ import annotations

import itertools
from typing import Any, Callable

import flet as ft

from ..design import altura_boton, tamano_boton
from ..theme import ROJO, estilo_texto_menu

_SP_LOGIN_BG_KEY = "__sa_login_bg_state"
_BG_SEQ = itertools.count(1)


def notificar_fondo_3d_login(
    interfaz: Any,
    activo: bool,
    modo_oscuro: bool = True,
    *,
    pausado: bool = False,
) -> None:
    """Enciende, pausa o apaga el fondo 3D de depósito en modo Web vía SharedPreferences/localStorage."""
    try:
        page = getattr(interfaz, "page", None)
        if page is None or getattr(page, "web", False) is not True:
            return
        from ..components.audio_manager import _obtener_shared_prefs

        sp = _obtener_shared_prefs(interfaz, page)
        run_task = getattr(page, "run_task", None)
        if sp is None or not callable(run_task):
            return
        tema = "dark" if modo_oscuro else "light"
        estado = ("pause" if pausado else "on") if activo else "off"
        payload = f"{estado}:{tema}:{next(_BG_SEQ)}"

        async def _emitir_bg() -> None:
            try:
                await sp.set(_SP_LOGIN_BG_KEY, payload)
            except Exception:
                pass

        run_task(_emitir_bg)
    except Exception:
        pass


def _borde_espejo(modo_oscuro: bool) -> ft.Border:
    """Borde biselado con brillo especular superior-izquierdo tipo espejo/cristal."""
    brillo_alto = ft.Colors.with_opacity(0.38 if modo_oscuro else 0.85, ft.Colors.WHITE)
    brillo_bajo = ft.Colors.with_opacity(0.12 if modo_oscuro else 0.35, ft.Colors.WHITE)
    return ft.Border(
        top=ft.BorderSide(1.5, brillo_alto),
        left=ft.BorderSide(1.5, brillo_alto),
        right=ft.BorderSide(1, brillo_bajo),
        bottom=ft.BorderSide(1, brillo_bajo),
    )


def _sombra_espejo(modo_oscuro: bool) -> list[ft.BoxShadow]:
    """Sombra profunda multicapa con resplandor especular sutil."""
    return [
        ft.BoxShadow(
            spread_radius=1,
            blur_radius=38,
            color=ft.Colors.with_opacity(0.55 if modo_oscuro else 0.18, ft.Colors.BLACK),
            offset=ft.Offset(0, 16),
        ),
        ft.BoxShadow(
            spread_radius=0,
            blur_radius=24,
            color=ft.Colors.with_opacity(0.16 if modo_oscuro else 0.10, ROJO),
            offset=ft.Offset(0, 4),
        ),
    ]


def _gradiente_fondo_espejo(modo_oscuro: bool) -> ft.LinearGradient:
    """Fondo ambiental para potenciar el desenfoque y reflejo del cristal."""
    if modo_oscuro:
        return ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=["#080B11", "#151C28", "#241118", "#0B0F17"],
            stops=[0.0, 0.4, 0.75, 1.0],
        )
    return ft.LinearGradient(
        begin=ft.Alignment.TOP_LEFT,
        end=ft.Alignment.BOTTOM_RIGHT,
        colors=["#ECEFF4", "#F8FAFC", "#FCE8E8", "#E2E8F0"],
        stops=[0.0, 0.45, 0.78, 1.0],
    )


def _gradiente_tarjeta_espejo(modo_oscuro: bool) -> ft.LinearGradient:
    """Gradiente translúcido estilo cristal claro para dejar ver el fondo 3D con contraste WCAG AA."""
    if modo_oscuro:
        return ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=[
                ft.Colors.with_opacity(0.62, "#243247"),
                ft.Colors.with_opacity(0.56, "#1B2638"),
                ft.Colors.with_opacity(0.68, "#2F3F57"),
                ft.Colors.with_opacity(0.58, "#162032"),
            ],
            stops=[0.0, 0.38, 0.54, 1.0],
        )
    return ft.LinearGradient(
        begin=ft.Alignment.TOP_LEFT,
        end=ft.Alignment.BOTTOM_RIGHT,
        colors=[
            ft.Colors.with_opacity(0.80, ft.Colors.WHITE),
            ft.Colors.with_opacity(0.72, "#F8FAFC"),
            ft.Colors.with_opacity(0.84, ft.Colors.WHITE),
            ft.Colors.with_opacity(0.74, "#F1F5F9"),
        ],
        stops=[0.0, 0.4, 0.56, 1.0],
    )


def _estilizar_campo_espejo(campo: ft.TextField, modo_oscuro: bool) -> None:
    """Aplica acabado translúcido legible y borde definido sobre cristal claro."""
    campo.bgcolor = (
        ft.Colors.with_opacity(0.11, ft.Colors.WHITE)
        if modo_oscuro
        else ft.Colors.with_opacity(0.78, ft.Colors.WHITE)
    )
    campo.border_radius = 10
    campo.border_color = (
        ft.Colors.with_opacity(0.28, ft.Colors.WHITE)
        if modo_oscuro
        else ft.Colors.with_opacity(0.24, ft.Colors.BLUE_GREY_400)
    )
    campo.focused_border_color = ROJO


def limpiar_chrome_auth(interfaz: Any) -> None:
    """Limpia botones flotantes, drawers, barra móvil y overlays antes de mostrar una pantalla de acceso."""
    interfaz.chat_visible = False
    interfaz.page.floating_action_button = None
    if hasattr(interfaz.page, "navigation_bar"):
        interfaz.page.navigation_bar = None
    if hasattr(interfaz.page, "drawer"):
        interfaz.page.drawer = None
    if hasattr(interfaz.page, "overlay") and interfaz.page.overlay is not None:
        interfaz.page.overlay.clear()
    interfaz.page.controls.clear()


def renderizar_en_fondo_espejo(interfaz: Any, content: ft.Control, es_movil: bool, modo_oscuro: bool) -> None:
    """Envuelve una vista de autenticación en fondo 3D transparente (Web) o degradado (Desktop)."""
    es_web = getattr(getattr(interfaz, "page", None), "web", False) is True
    pausado = bool(getattr(interfaz, "_login_bg_pausado", False))
    if es_web:
        interfaz.page.bgcolor = ft.Colors.TRANSPARENT
        notificar_fondo_3d_login(interfaz, True, modo_oscuro, pausado=pausado)
        fondo_cont = ft.Colors.TRANSPARENT
        gradiente_cont = ft.LinearGradient(
            begin=ft.Alignment.TOP_CENTER,
            end=ft.Alignment.BOTTOM_CENTER,
            colors=(
                [ft.Colors.with_opacity(0.06, "#080B11"), ft.Colors.with_opacity(0.14, "#080B11")]
                if modo_oscuro
                else [ft.Colors.with_opacity(0.04, "#FFFFFF"), ft.Colors.with_opacity(0.10, "#E2E8F0")]
            ),
        )
    else:
        fondo_cont = interfaz.fondo
        gradiente_cont = _gradiente_fondo_espejo(modo_oscuro)

    interfaz.page.add(
        ft.Container(
            expand=True,
            alignment=ft.Alignment.CENTER,
            bgcolor=fondo_cont,
            gradient=gradiente_cont,
            padding=12 if es_movil else 24,
            content=content,
        )
    )
    interfaz.page.update()


def boton_cta_auth(
    texto: str,
    icono: ft.IconData,
    *,
    width: int,
    es_movil: bool,
    on_click: Callable[..., Any] | None = None,
) -> ft.Button:
    """Botón CTA principal talla `lg` (44 px / 46 px móvil, radio 8 px) para vistas de autenticación."""
    spec_lg = tamano_boton("lg")
    return ft.Button(
        texto,
        icon=icono,
        on_click=on_click,
        bgcolor=ROJO,
        color=ft.Colors.WHITE,
        width=width,
        height=altura_boton("lg", es_movil=es_movil),
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=spec_lg.radius),
            icon_size=spec_lg.icon_size,
            padding=ft.Padding.symmetric(horizontal=spec_lg.padding_h, vertical=0),
            text_style=estilo_texto_menu("bold", size=spec_lg.font_size),
        ),
    )

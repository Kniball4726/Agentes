"""Paneles visuales y utilidades de cabecera para la pantalla de inicio de sesión."""

from __future__ import annotations

from typing import Any

import flet as ft

from ..theme import ROJO
from .auth_styles import notificar_fondo_3d_login


def _construir_controles_utilidad_login(interfaz: Any, modo_oscuro: bool) -> ft.Row:
    """Botones discretos de tema Claro/Oscuro y pausa de animación 3D (WCAG 2.2.2)."""
    es_web = getattr(getattr(interfaz, "page", None), "web", False) is True
    botones: list[ft.Control] = []

    if es_web:
        pausado_inicial = bool(getattr(interfaz, "_login_bg_pausado", False))
        btn_pausa = ft.IconButton(
            icon=ft.Icons.PLAY_CIRCLE_OUTLINE if pausado_inicial else ft.Icons.PAUSE_CIRCLE_OUTLINE,
            icon_size=19,
            icon_color=interfaz.secundario,
            tooltip="Reanudar animación 3D del fondo" if pausado_inicial else "Pausar animación 3D del fondo",
        )

        def _alternar_pausa(_e: Any) -> None:
            nuevo = not bool(getattr(interfaz, "_login_bg_pausado", False))
            interfaz._login_bg_pausado = nuevo
            btn_pausa.icon = ft.Icons.PLAY_CIRCLE_OUTLINE if nuevo else ft.Icons.PAUSE_CIRCLE_OUTLINE
            btn_pausa.tooltip = "Reanudar animación 3D del fondo" if nuevo else "Pausar animación 3D del fondo"
            notificar_fondo_3d_login(interfaz, True, bool(getattr(interfaz, "modo_oscuro", True)), pausado=nuevo)
            try:
                interfaz.page.update()
            except Exception:
                pass

        btn_pausa.on_click = _alternar_pausa
        botones.append(btn_pausa)

    if callable(getattr(interfaz, "alternar_tema", None)):
        botones.append(
            ft.IconButton(
                icon=ft.Icons.WB_SUNNY_OUTLINED if modo_oscuro else ft.Icons.DARK_MODE_OUTLINED,
                icon_size=19,
                icon_color=ft.Colors.AMBER_300 if modo_oscuro else interfaz.secundario,
                tooltip="Cambiar a modo claro" if modo_oscuro else "Cambiar a modo oscuro",
                on_click=lambda e: interfaz.alternar_tema(e),
            )
        )

    return ft.Row(botones, spacing=2, tight=True, alignment=ft.MainAxisAlignment.END)


def _logo_badge(
    logo_bytes: bytes,
    container_size: int,
    image_size: int,
    radius: int,
    with_shadow: bool = False,
) -> ft.Container:
    """Insignia de logotipo institucional para login móvil y escritorio."""
    return ft.Container(
        width=container_size,
        height=container_size,
        border_radius=radius,
        bgcolor=ft.Colors.with_opacity(0.92, ft.Colors.RED_50),
        border=ft.Border.all(1.5, ft.Colors.with_opacity(0.65, ft.Colors.WHITE)),
        shadow=(
            ft.BoxShadow(blur_radius=12, color=ft.Colors.with_opacity(0.25, ROJO), offset=ft.Offset(0, 4))
            if with_shadow
            else None
        ),
        alignment=ft.Alignment.CENTER,
        content=ft.Image(src=logo_bytes, width=image_size, height=image_size, fit=ft.BoxFit.CONTAIN),
    )


def _construir_panel_izquierdo_login(
    interfaz: Any,
    modo_oscuro: bool,
    logo_bytes: bytes,
    ancho_panel_izq: int,
    alto_tarjeta: int,
) -> ft.Container:
    """Panel institucional izquierdo de la tarjeta de inicio de sesión desktop."""
    gradiente_izq = (
        ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=[
                ft.Colors.with_opacity(0.18, ROJO),
                ft.Colors.with_opacity(0.08, ROJO),
                ft.Colors.with_opacity(0.06, ft.Colors.WHITE),
                ft.Colors.with_opacity(0.12, ROJO),
            ],
            stops=[0.0, 0.45, 0.62, 1.0],
        )
        if modo_oscuro
        else ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=[
                ft.Colors.with_opacity(0.68, ft.Colors.RED_50),
                ft.Colors.with_opacity(0.78, ft.Colors.WHITE),
                ft.Colors.with_opacity(0.58, ft.Colors.RED_100),
            ],
            stops=[0.0, 0.5, 1.0],
        )
    )

    items_branding = [
        (ft.Icons.INVENTORY_2_OUTLINED, "Control de stock y remitos en vivo"),
        (ft.Icons.QR_CODE_SCANNER, "Etiquetado QR y trazabilidad de bultos"),
        (ft.Icons.SHIELD_OUTLINED, "Acceso multi-equipo y auditoría por rol"),
    ]
    features_col = ft.Column(
        [
            ft.Row(
                [ft.Icon(icono, color=ROJO, size=18), ft.Text(label, size=12, color=interfaz.texto, expand=True)],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
            for icono, label in items_branding
        ],
        spacing=10,
        tight=True,
    )

    return ft.Container(
        width=ancho_panel_izq,
        height=alto_tarjeta,
        padding=28,
        alignment=ft.Alignment.CENTER_LEFT,
        gradient=gradiente_izq,
        border=ft.Border(right=ft.BorderSide(1, ft.Colors.with_opacity(0.22 if modo_oscuro else 0.45, ft.Colors.WHITE))),
        content=ft.Column(
            [
                ft.Column(
                    [
                        ft.Row(
                            [
                                _logo_badge(logo_bytes, 48, 38, 12, with_shadow=True),
                                ft.Column(
                                    [
                                        ft.Text("StockAgent", size=21, weight=ft.FontWeight.BOLD, color=interfaz.texto),
                                        ft.Text("Depósito Pasteur", size=12, color=interfaz.secundario),
                                    ],
                                    spacing=2,
                                    tight=True,
                                ),
                            ],
                            spacing=12,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        ft.Divider(
                            height=18,
                            color=ft.Colors.with_opacity(0.20, ft.Colors.WHITE) if modo_oscuro else interfaz.borde,
                        ),
                        ft.Text("Sistema de Gestión de Inventario, Pedidos y Despacho", size=14.5, weight=ft.FontWeight.BOLD, color=interfaz.texto),
                        ft.Text(
                            "Plataforma centralizada para control de stock en tiempo real, preparación de remitos, canjes y sincronización logística.",
                            size=12,
                            color=interfaz.secundario,
                        ),
                        ft.Container(height=2),
                        features_col,
                    ],
                    spacing=10,
                    tight=True,
                ),
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=12, vertical=6),
                    border_radius=20,
                    bgcolor=ft.Colors.with_opacity(0.08 if modo_oscuro else 0.55, ft.Colors.WHITE),
                    border=ft.Border.all(1, ft.Colors.with_opacity(0.18 if modo_oscuro else 0.4, ft.Colors.WHITE)),
                    content=ft.Row(
                        [
                            ft.Icon(ft.Icons.CIRCLE, color=ft.Colors.GREEN_400, size=10),
                            ft.Text("Servidor web activo en red local", size=12, color=interfaz.secundario),
                        ],
                        spacing=8,
                        tight=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            horizontal_alignment=ft.CrossAxisAlignment.START,
        ),
    )

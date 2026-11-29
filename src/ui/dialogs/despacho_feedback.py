"""Componentes visuales y controladores de feedback para el módulo Despacho."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ...orders import Pedido
from ..theme import ROJO

COLORES_FEEDBACK = {
    "ok": (ft.Colors.GREEN_500, ft.Icons.CHECK_CIRCLE),
    "parcial": (ft.Colors.AMBER_500, ft.Icons.QR_CODE_SCANNER),
    "alerta": (ft.Colors.ORANGE_500, ft.Icons.WARNING_AMBER_ROUNDED),
    "error": (ft.Colors.RED_400, ft.Icons.ERROR_OUTLINE),
    "info": (ROJO, ft.Icons.INFO_OUTLINE),
}


def construir_banner_feedback(
    interfaz: Any,
    puede_despachar: bool,
    estado_ui: dict[str, Any],
) -> tuple[ft.Container, Callable[[str, str, Pedido | None], None], ft.Button]:
    """Construye el banner de información en tiempo real para lecturas con pistola lectora QR."""
    txt_feedback = ft.Text(
        "Listo para escanear. Apunte la pistola lectora al código QR de cada bulto para verificar y pasar a DESPACHADO.",
        size=12,
        color=interfaz.secundario,
    )
    icono_feedback = ft.Icon(ft.Icons.QR_CODE_SCANNER, size=18, color=ROJO)
    btn_manual_desde_scan = ft.Button(
        content="Confirmar bultos manual",
        icon=ft.Icons.EDIT_NOTE,
        bgcolor=ft.Colors.AMBER_700,
        color=ft.Colors.WHITE,
        visible=False,
    )

    banner_feedback = ft.Container(
        bgcolor=ft.Colors.with_opacity(0.06, interfaz.texto),
        border=ft.Border.all(1, interfaz.borde),
        border_radius=8,
        padding=ft.Padding.symmetric(horizontal=12, vertical=8),
        content=ft.Row(
            [icono_feedback, ft.Container(content=txt_feedback, expand=True), btn_manual_desde_scan],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        visible=puede_despachar,
    )

    def fijar_feedback(texto: str, tipo: str = "info", pedido_manual: Pedido | None = None) -> None:
        col, ico = COLORES_FEEDBACK.get(tipo, COLORES_FEEDBACK["info"])
        txt_feedback.value = texto
        txt_feedback.color = col if tipo != "info" else interfaz.secundario
        icono_feedback.icon = ico
        icono_feedback.color = col
        banner_feedback.bgcolor = ft.Colors.with_opacity(0.12 if tipo != "info" else 0.06, col)
        banner_feedback.border = ft.Border.all(1, ft.Colors.with_opacity(0.5 if tipo != "info" else 0.2, col))
        estado_ui["pedido_requiere_manual"] = pedido_manual
        btn_manual_desde_scan.visible = bool(puede_despachar and pedido_manual is not None)

    return banner_feedback, fijar_feedback, btn_manual_desde_scan


def construir_banner_solo_lectura(interfaz: Any) -> ft.Container:
    """Construye el indicador visual superior para el rol Administrador (solo consulta)."""
    return ft.Container(
        bgcolor=ft.Colors.with_opacity(0.10, ft.Colors.BLUE_500),
        border=ft.Border.all(1, ft.Colors.with_opacity(0.35, ft.Colors.BLUE_500)),
        border_radius=8,
        padding=ft.Padding.symmetric(horizontal=12, vertical=8),
        content=ft.Row(
            [
                ft.Icon(ft.Icons.VISIBILITY, color=ft.Colors.BLUE_400, size=18),
                ft.Text(
                    "Vista de solo lectura (Administrador): consulta únicamente de pedidos ya despachados.",
                    size=12,
                    weight=ft.FontWeight.W_500,
                    color=interfaz.texto,
                    expand=True,
                ),
            ],
            spacing=8,
        ),
    )


def actualizar_estilos_tabs(
    btn_pendientes: ft.Button,
    btn_despachados: ft.Button,
    vista_actual: str,
    interfaz: Any,
) -> None:
    """Actualiza la apariencia y color de selección de las pestañas Pendientes / Despachados."""
    es_pend = vista_actual == "pendientes"
    btn_pendientes.bgcolor = ROJO if es_pend else ft.Colors.TRANSPARENT
    btn_pendientes.color = ft.Colors.WHITE if es_pend else interfaz.texto
    btn_despachados.bgcolor = ROJO if not es_pend else ft.Colors.TRANSPARENT
    btn_despachados.color = ft.Colors.WHITE if not es_pend else interfaz.texto

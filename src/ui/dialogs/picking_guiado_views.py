"""Componentes visuales y constructores para la preparación guiada de Mercado Envíos Full."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..theme import ROJO


def formatear_progreso_plan_full(
    porcentaje: float, articulos_pickeados: int, articulos_totales: int
) -> tuple[str, float]:
    """Calcula y formatea el texto de avance y la fracción normalizada para la barra de progreso."""
    texto_progreso = f"{porcentaje:.1f}% ({articulos_pickeados} / {articulos_totales} un.)"
    valor_normalizado = min(1.0, max(0.0, porcentaje / 100.0))
    return texto_progreso, valor_normalizado


def construir_fila_lector_full(
    txt_lector: ft.TextField,
    txt_cantidad: ft.TextField,
    on_escanear: Callable[[Any], None],
) -> ft.Row:
    """Construye la fila con campos de texto y botón de escaneo de código de barras / SKU."""
    return ft.Row(
        [
            txt_lector,
            txt_cantidad,
            ft.IconButton(
                ft.Icons.QR_CODE_SCANNER,
                tooltip="Registrar escaneo",
                on_click=on_escanear,
            ),
        ],
        spacing=6,
    )


def construir_dialogo_picking_full(
    interfaz: Any,
    *,
    ancho_dlg: int,
    selector_planes: ft.Dropdown,
    lbl_plan_titulo: ft.Text,
    lbl_progreso_txt: ft.Text,
    barra_progreso: ft.ProgressBar,
    banner_feedback: ft.Control,
    fila_lector: ft.Row,
    lista_items: ft.ListView,
    btn_cierre_parcial: ft.Button,
    btn_finalizar: ft.Button,
    on_pausar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo para el picking guiado de Mercado Envíos Full."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.LOCAL_SHIPPING, color=ROJO, size=24),
                ft.Text("Preparación Guiada - Mercado Envíos Full", size=16, weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=ancho_dlg,
            content=ft.Column(
                [
                    ft.Row([selector_planes], spacing=8),
                    ft.Row([lbl_plan_titulo, lbl_progreso_txt], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    barra_progreso,
                    banner_feedback,
                    fila_lector,
                    ft.Text("Artículos del Envío:", size=12, weight=ft.FontWeight.BOLD),
                    lista_items,
                ],
                spacing=8,
                tight=True,
            ),
        ),
        actions=[
            ft.TextButton("Pausar (Guardar progreso)", on_click=on_pausar),
            ft.Row([btn_cierre_parcial, btn_finalizar], spacing=6),
        ],
        actions_alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
    )


__all__ = [
    "formatear_progreso_plan_full",
    "construir_fila_lector_full",
    "construir_dialogo_picking_full",
]

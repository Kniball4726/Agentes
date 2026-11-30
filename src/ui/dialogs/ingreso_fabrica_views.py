"""Componentes visuales y ensamblado de diálogos para recepción de fábrica."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..theme import ROJO
from .ingreso_fabrica_scanner import construir_fila_multiplos


def construir_vista_escaner(
    interfaz: Any,
    *,
    input_cant: ft.TextField,
    input_codigo: ft.TextField,
    texto_feedback: ft.Text,
    lista_escaneo_view: ft.ListView,
    resumen_escaneo_texto: ft.Text,
    on_fijar_cant: Callable[[int], None],
    on_ajustar_cant: Callable[[int], None],
    on_procesar_codigo: Callable[[], None],
) -> ft.Container:
    """Construye el contenedor principal de la vista de escaneo rápido de productos."""
    return ft.Container(
        padding=10,
        visible=True,
        content=ft.Column(
            [
                construir_fila_multiplos(interfaz, on_fijar_cant),
                ft.Row(
                    [
                        ft.Text("Cantidad por lectura:", size=11, weight=ft.FontWeight.BOLD),
                        ft.IconButton(
                            icon=ft.Icons.REMOVE_CIRCLE_OUTLINE,
                            icon_size=20,
                            tooltip="Restar 1 unidad (-1)",
                            on_click=lambda _e: on_ajustar_cant(-1),
                        ),
                        input_cant,
                        ft.IconButton(
                            icon=ft.Icons.ADD_CIRCLE_OUTLINE,
                            icon_size=20,
                            tooltip="Sumar 1 unidad (+1)",
                            on_click=lambda _e: on_ajustar_cant(1),
                        ),
                        ft.Text("unidades", size=11, color=interfaz.secundario),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=4,
                ),
                ft.Row(
                    [
                        input_codigo,
                        ft.Button(
                            "Ingresar",
                            icon=ft.Icons.ADD,
                            bgcolor=ROJO,
                            color=ft.Colors.WHITE,
                            on_click=lambda _e: on_procesar_codigo(),
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=8,
                ),
                texto_feedback,
                ft.Divider(height=10),
                ft.Text(
                    "Productos escaneados para ingresar a stock:",
                    weight=ft.FontWeight.BOLD,
                    size=12,
                ),
                lista_escaneo_view,
                ft.Divider(height=6),
                resumen_escaneo_texto,
            ],
            tight=True,
            spacing=6,
        ),
    )


def construir_dialogo_operador(
    interfaz: Any,
    *,
    vista_escaner: ft.Container,
    btn_confirmar_escaner: ft.Button,
    on_limpiar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el modal simplificado de recepción para operarios y pickers."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.INVENTORY_2, color=ROJO, size=24),
                ft.Text("Ingreso de Fábrica (Escáner de Recepción)", weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Container(content=vista_escaner, width=580),
        actions=[
            interfaz.boton_dialogo("Cancelar", lambda _e: interfaz.page.pop_dialog()),
            interfaz.boton_dialogo("Limpiar", on_limpiar),
            btn_confirmar_escaner,
        ],
    )


def construir_dialogo_admin(
    interfaz: Any,
    *,
    modo_sobrescribir: ft.Checkbox,
    vista_escaner: ft.Container,
    vista_archivo: ft.Container,
    btn_tab_escaner: ft.Button,
    btn_tab_archivo: ft.Button,
    on_limpiar: Callable[[Any], None],
    on_aplicar: Callable[[ft.Event], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo de administración con pestañas de escáner y archivo."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.INVENTORY_2, color=ROJO, size=24),
                ft.Text("Ingreso de Fábrica / Ajustar Stock", weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Column(
            [
                modo_sobrescribir,
                ft.Row([btn_tab_escaner, btn_tab_archivo], spacing=10),
                ft.Divider(height=1),
                vista_escaner,
                vista_archivo,
            ],
            tight=True,
            width=580,
        ),
        actions=[
            interfaz.boton_dialogo("Cancelar", lambda _e: interfaz.page.pop_dialog()),
            interfaz.boton_dialogo("Limpiar", on_limpiar),
            interfaz.boton_dialogo("Aplicar a stock", on_aplicar),
        ],
    )


__all__ = [
    "construir_vista_escaner",
    "construir_dialogo_operador",
    "construir_dialogo_admin",
]

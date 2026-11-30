"""Componentes visuales y tarjetas para la sincronización con Excel."""

from __future__ import annotations

from typing import Any

import flet as ft


def construir_header_entorno(
    ruta_excel: Any,
    es_qa: bool,
    color_secundario: Any,
) -> tuple[ft.Row, ft.Row]:
    """Construye las filas indicadoras de la ruta activa y el entorno (QA o Producción)."""
    env_label = "QA (Pruebas)" if es_qa else "PRODUCCIÓN"
    env_color = ft.Colors.AMBER_400 if es_qa else ft.Colors.GREEN_400

    fila_ruta = ft.Row(
        [
            ft.Icon(ft.Icons.FOLDER_OPEN, size=18, color=color_secundario),
            ft.Text(f"Ruta activa: {ruta_excel}", size=11, color=color_secundario, selectable=True),
        ],
        spacing=6,
    )
    fila_entorno = ft.Row(
        [
            ft.Text("Entorno activo:", size=12, weight=ft.FontWeight.BOLD),
            ft.Container(
                content=ft.Text(env_label, size=11, weight=ft.FontWeight.BOLD, color=ft.Colors.BLACK),
                bgcolor=env_color,
                border_radius=4,
                padding=ft.Padding(8, 2, 8, 2),
            ),
        ],
        spacing=8,
    )
    return fila_ruta, fila_entorno


def construir_banner_advertencia_excel(modo_oscuro: bool) -> ft.Container:
    """Construye el banner de advertencia para recordar cerrar el archivo Excel."""
    return ft.Container(
        bgcolor=ft.Colors.AMBER_900 if modo_oscuro else ft.Colors.AMBER_50,
        border=ft.Border.all(1, ft.Colors.AMBER_600),
        border_radius=8,
        padding=10,
        content=ft.Row(
            [
                ft.Icon(ft.Icons.WARNING_AMBER_ROUNDED, color=ft.Colors.AMBER_400, size=24),
                ft.Column(
                    [
                        ft.Text(
                            "Asegúrate de que 'Productos.xlsx' esté cerrado",
                            weight=ft.FontWeight.BOLD,
                            size=12,
                            color=ft.Colors.AMBER_300 if modo_oscuro else ft.Colors.AMBER_900,
                        ),
                        ft.Text(
                            "Si el archivo está abierto en Microsoft Excel, Windows bloqueará la escritura con un error de permisos.",
                            size=11,
                            color=ft.Colors.AMBER_200 if modo_oscuro else ft.Colors.AMBER_800,
                        ),
                    ],
                    spacing=2,
                    expand=True,
                ),
            ],
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def construir_tarjeta_accion_sincronizacion(
    titulo: str,
    descripcion: str,
    icono: Any,
    icono_color: Any,
    boton: ft.Control,
    color_secundario: Any,
) -> ft.Card:
    """Construye una tarjeta explicativa para una de las operaciones de sincronización."""
    return ft.Card(
        elevation=1,
        content=ft.Container(
            padding=12,
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(icono, color=icono_color),
                            ft.Text(titulo, weight=ft.FontWeight.BOLD, size=13),
                        ],
                        spacing=8,
                    ),
                    ft.Text(
                        descripcion,
                        size=11,
                        color=color_secundario,
                    ),
                    ft.Row([boton], alignment=ft.MainAxisAlignment.END),
                ],
                spacing=6,
            ),
        ),
    )


def construir_dialogo_sincronizar_excel(
    interfaz: Any,
    ancho_dlg: int,
    contenido: ft.Container,
) -> ft.AlertDialog:
    """Construye el diálogo modal principal de sincronización con Excel."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.SYNC, color=ft.Colors.BLUE_400),
                ft.Text("Sincronización con Productos.xlsx", weight=ft.FontWeight.BOLD),
            ],
            spacing=10,
        ),
        content=contenido,
        actions=[
            interfaz.boton_dialogo("Cerrar", lambda _e: interfaz.page.pop_dialog()),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )


__all__ = [
    "construir_header_entorno",
    "construir_banner_advertencia_excel",
    "construir_tarjeta_accion_sincronizacion",
    "construir_dialogo_sincronizar_excel",
]

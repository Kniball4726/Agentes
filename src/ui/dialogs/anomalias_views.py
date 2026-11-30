"""Componentes visuales y constructores para el radar analítico de anomalías de consumo."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ...anomaly_detector import AlertaConsumoAnomalo
from ..theme import ROJO


def crear_tarjeta_alerta(
    alerta: AlertaConsumoAnomalo,
    *,
    modo_oscuro: bool,
    color_secundario: str,
) -> ft.Container:
    """Construye una tarjeta visual detallando el artículo anómalo, severidad y stock."""
    color_sev = ft.Colors.RED_400 if alerta.severidad == "CRITICA" else (
        ft.Colors.AMBER_400 if alerta.severidad == "ALTA" else ft.Colors.BLUE_400
    )
    bg_sev = ft.Colors.RED_900 if alerta.severidad == "CRITICA" else (
        ft.Colors.AMBER_900 if alerta.severidad == "ALTA" else ft.Colors.BLUE_900
    )

    return ft.Container(
        bgcolor=ft.Colors.WHITE_10 if modo_oscuro else ft.Colors.GREY_100,
        border=ft.Border.all(1, ft.Colors.WHITE_24 if modo_oscuro else ft.Colors.GREY_300),
        border_radius=8,
        padding=10,
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Row(
                            [
                                ft.Text(f"[{alerta.codigo}]", weight=ft.FontWeight.BOLD, size=12),
                                ft.Text(
                                    alerta.nombre,
                                    weight=ft.FontWeight.W_500,
                                    size=12,
                                    expand=True,
                                    max_lines=2,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                            ],
                            expand=True,
                            spacing=6,
                        ),
                        ft.Container(
                            content=ft.Text(alerta.severidad, size=10, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                            bgcolor=bg_sev,
                            padding=ft.Padding(6, 2, 6, 2),
                            border_radius=4,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Text(alerta.mensaje, size=11, color=color_secundario),
                ft.Row(
                    [
                        ft.Text(
                            f"Consumo: {alerta.consumo_detectado} un. | Stock actual: {alerta.stock_actual} un.",
                            size=11,
                            weight=ft.FontWeight.BOLD,
                            color=color_sev,
                        ),
                        ft.Text(
                            f"Cobertura: {alerta.dias_cobertura} días" if alerta.dias_cobertura is not None else "",
                            size=11,
                            color=color_secundario,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    wrap=True,
                    run_spacing=4,
                ),
            ],
            spacing=4,
        ),
    )


def crear_caja_kpi(
    titulo: str,
    control_val: ft.Text,
    icon_name: str,
    color_ico: str,
    *,
    modo_oscuro: bool,
    color_secundario: str,
) -> ft.Container:
    """Construye un bloque KPI de resumen analítico con icono temático."""
    return ft.Container(
        bgcolor=ft.Colors.WHITE_10 if modo_oscuro else ft.Colors.GREY_100,
        border=ft.Border.all(1, ft.Colors.WHITE_24 if modo_oscuro else ft.Colors.GREY_300),
        border_radius=8,
        padding=8,
        expand=True,
        content=ft.Row(
            [
                ft.Icon(icon_name, color=color_ico, size=24),
                ft.Column(
                    [
                        ft.Text(
                            titulo,
                            size=11,
                            color=color_secundario,
                            max_lines=2,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        control_val,
                    ],
                    spacing=1,
                    expand=True,
                ),
            ],
            spacing=8,
        ),
    )


def crear_estado_vacio_anomalias(mensaje: str, color_secundario: str) -> ft.Container:
    """Construye un banner visual indicando ausencia de anomalías para una categoría."""
    return ft.Container(
        padding=20,
        alignment=ft.Alignment.CENTER,
        content=ft.Text(mensaje, color=color_secundario),
    )


def construir_dialogo_anomalias(
    interfaz: Any,
    *,
    ancho_dlg: int,
    alto_dlg: int,
    fila_kpis: ft.Control,
    tabs: ft.Tabs,
    on_telegram: Callable[[Any], None],
    on_actualizar: Callable[[Any], None],
    on_cerrar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo del radar de anomalías."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.AUTO_GRAPH, color=ROJO),
                ft.Text(
                    "Radar de Consumo Anómalo y Desvíos de Demanda",
                    size=16,
                    weight=ft.FontWeight.BOLD,
                    expand=True,
                    max_lines=2,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            spacing=8,
        ),
        content=ft.Container(
            content=ft.Column(
                [
                    fila_kpis,
                    ft.Divider(height=10, color=interfaz.borde),
                    tabs,
                ],
                spacing=6,
                expand=True,
            ),
            width=ancho_dlg,
            height=alto_dlg,
        ),
        actions=[
            ft.OutlinedButton(
                "Notificar por Telegram",
                icon=ft.Icons.SEND,
                on_click=on_telegram,
            ),
            ft.Button(
                "Actualizar",
                icon=ft.Icons.REFRESH,
                bgcolor=ROJO,
                color=ft.Colors.WHITE,
                on_click=on_actualizar,
            ),
            ft.TextButton("Cerrar", on_click=on_cerrar),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )


__all__ = [
    "crear_tarjeta_alerta",
    "crear_caja_kpi",
    "crear_estado_vacio_anomalias",
    "construir_dialogo_anomalias",
]

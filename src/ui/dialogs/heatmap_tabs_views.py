"""Componentes visuales, pestañas y diálogo para el Mapa de Calor y Slotting."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..design import grilla_tarjetas_responsiva
from ..theme import ROJO
from .heatmap_render import kpi_heatmap_card, leyenda_termica_heatmap


def construir_kpis_heatmap(
    interfaz: Any,
    kpi_eficiencia: ft.Text,
    kpi_picks: ft.Text,
    kpi_clases: ft.Text,
    kpi_sugerencias: ft.Text,
) -> ft.Control:
    """Construye la grilla responsiva de tarjetas KPI del depósito."""
    return grilla_tarjetas_responsiva(
        [
            kpi_heatmap_card(interfaz, "Eficiencia Slotting", kpi_eficiencia),
            kpi_heatmap_card(interfaz, "Picks Analizados", kpi_picks),
            kpi_heatmap_card(interfaz, "Pareto (A / B / C)", kpi_clases),
            kpi_heatmap_card(interfaz, "Reubicaciones", kpi_sugerencias),
        ],
        interfaz=interfaz,
        compacto=True,
        spacing=8,
        run_spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )


def construir_tabs_heatmap(
    interfaz: Any,
    *,
    layout_heatmap_container: ft.Column,
    info_slot_seleccionado: ft.Text,
    filtro_abc_row: ft.Control,
    lista_abc_container: ft.ListView,
    lista_sugerencias_container: ft.ListView,
    reposicion_fefo_container: ft.ListView,
    filtro_fefo_nivel: ft.Dropdown,
) -> ft.Tabs:
    """Construye las 4 pestañas de navegación: layout térmico, matriz ABC, reubicaciones y FEFO."""
    return ft.Tabs(
        length=4,
        expand=True,
        content=ft.Column(
            expand=True,
            controls=[
                ft.TabBar(
                    tabs=[
                        ft.Tab(label="Mapa Térmico (Layout)", icon=ft.Icons.GRID_VIEW_ROUNDED),
                        ft.Tab(label="Matriz Rotación ABC", icon=ft.Icons.ANALYTICS_OUTLINED),
                        ft.Tab(label="Plan de Reubicación", icon=ft.Icons.ALT_ROUTE_ROUNDED),
                        ft.Tab(label="Reposición y FEFO", icon=ft.Icons.INVENTORY_2_OUTLINED),
                    ]
                ),
                ft.TabBarView(
                    expand=True,
                    controls=[
                        ft.Column(
                            [
                                leyenda_termica_heatmap(interfaz),
                                info_slot_seleccionado,
                                ft.Container(content=layout_heatmap_container, height=320),
                            ],
                            spacing=8,
                            expand=True,
                        ),
                        ft.Column(
                            [filtro_abc_row, lista_abc_container],
                            spacing=8,
                            expand=True,
                        ),
                        ft.Column(
                            [
                                ft.Text(
                                    "Sugerencias automáticas para eliminar sobre-recorridos y fatiga física de operarios:",
                                    size=11,
                                    color=interfaz.secundario,
                                ),
                                lista_sugerencias_container,
                            ],
                            spacing=8,
                            expand=True,
                        ),
                        ft.Column(
                            [
                                ft.Row(
                                    [
                                        ft.Text(
                                            "Reposición entre zonas y control de vencimientos FEFO:",
                                            size=11,
                                            color=interfaz.secundario,
                                            expand=True,
                                        ),
                                        filtro_fefo_nivel,
                                    ],
                                    spacing=8,
                                ),
                                reposicion_fefo_container,
                            ],
                            spacing=8,
                            expand=True,
                        ),
                    ],
                ),
            ],
        ),
    )


def construir_dialogo_heatmap(
    interfaz: Any,
    *,
    ancho_dlg: int,
    alto_dlg: int,
    fila_kpis: ft.Control,
    tabs: ft.Tabs,
    on_actualizar: Callable[[Any], None],
    on_cerrar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo del Mapa de Calor y Slotting."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.WAREHOUSE_ROUNDED, color=ROJO, size=24),
                ft.Column(
                    [
                        ft.Text(
                            "Mapa de Calor y Rotación de Picking (Slotting)",
                            size=16,
                            weight=ft.FontWeight.BOLD,
                            max_lines=2,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.Text(
                            "Análisis ABC de Pareto, flujo térmico de estanterías y ergonomía de depósito",
                            size=11,
                            color=interfaz.secundario,
                            max_lines=2,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                    spacing=1,
                    expand=True,
                ),
            ],
            spacing=8,
        ),
        content=ft.Container(
            content=ft.Column(
                [
                    fila_kpis,
                    ft.Divider(height=1, color=interfaz.borde),
                    tabs,
                ],
                spacing=10,
                expand=True,
            ),
            width=ancho_dlg,
            height=alto_dlg,
        ),
        actions=[
            ft.TextButton(
                "Actualizar Análisis",
                icon=ft.Icons.REFRESH,
                on_click=on_actualizar,
            ),
            ft.Button("Cerrar", on_click=on_cerrar),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )


__all__ = [
    "construir_kpis_heatmap",
    "construir_tabs_heatmap",
    "construir_dialogo_heatmap",
]

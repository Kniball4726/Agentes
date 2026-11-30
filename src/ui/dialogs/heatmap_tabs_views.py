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


def construir_controles_heatmap(
    interfaz: Any,
) -> tuple[
    tuple[ft.Text, ft.Text, ft.Text, ft.Text],
    tuple[ft.Column, ft.ListView, ft.ListView, ft.ListView],
    tuple[ft.Dropdown, ft.Dropdown, ft.TextField, ft.Text],
]:
    """Construye las etiquetas KPI, contenedores de pestañas y controles de filtro para el mapa de calor."""
    kpi_eficiencia = ft.Text("0%", size=20, weight=ft.FontWeight.BOLD, color=ft.Colors.GREEN_400)
    kpi_picks = ft.Text("0", size=20, weight=ft.FontWeight.BOLD, color=ft.Colors.CYAN_400)
    kpi_clases = ft.Text("0 / 0 / 0", size=18, weight=ft.FontWeight.BOLD, color=ft.Colors.AMBER_400)
    kpi_sugerencias = ft.Text("0", size=20, weight=ft.FontWeight.BOLD, color=ft.Colors.ORANGE_400)

    layout_heatmap_container = ft.Column(scroll=ft.ScrollMode.ADAPTIVE, expand=True, spacing=12)
    lista_abc_container = ft.ListView(expand=True, spacing=6, height=340)
    lista_sugerencias_container = ft.ListView(expand=True, spacing=8, height=340)
    reposicion_fefo_container = ft.ListView(expand=True, spacing=8, height=310)

    filtro_fefo_nivel = ft.Dropdown(
        label="Alerta FEFO",
        value="TODOS",
        options=[
            ft.dropdown.Option("TODOS", "Todas las alertas"),
            ft.dropdown.Option("VENCIDO", "Solo vencidos"),
            ft.dropdown.Option("CRITICO", "Críticos (<= 7 días)"),
            ft.dropdown.Option("PROXIMO", "Próximos (<= 30 días)"),
        ],
        width=210,
        dense=True,
    )

    filtro_abc_categoria = ft.Dropdown(
        label="Categoría ABC",
        value="TODAS",
        options=[
            ft.dropdown.Option("TODAS", "Todas las categorías"),
            ft.dropdown.Option("A", "Clase A (Alta Rotación)"),
            ft.dropdown.Option("B", "Clase B (Rotación Media)"),
            ft.dropdown.Option("C", "Clase C (Baja / Reposición)"),
        ],
        width=200,
        dense=True,
    )
    buscador_abc = ft.TextField(
        label="Buscar SKU o nombre...",
        prefix_icon=ft.Icons.SEARCH,
        dense=True,
        expand=True,
    )
    info_slot_seleccionado = ft.Text(
        "Haz clic en cualquier ubicación del mapa para ver los productos almacenados.",
        size=11,
        italic=True,
        color=interfaz.secundario,
    )

    return (
        (kpi_eficiencia, kpi_picks, kpi_clases, kpi_sugerencias),
        (layout_heatmap_container, lista_abc_container, lista_sugerencias_container, reposicion_fefo_container),
        (filtro_fefo_nivel, filtro_abc_categoria, buscador_abc, info_slot_seleccionado),
    )


def actualizar_etiquetas_metricas_heatmap(
    metrics: Any,
    kpi_eficiencia: ft.Text,
    kpi_picks: ft.Text,
    kpi_clases: ft.Text,
    kpi_sugerencias: ft.Text,
) -> None:
    """Actualiza los textos y colores reactivos de las tarjetas KPI del depósito."""
    kpi_eficiencia.value = f"{metrics.eficiencia_slotting_pct}%"
    kpi_eficiencia.color = (
        ft.Colors.GREEN_400
        if metrics.eficiencia_slotting_pct >= 85.0
        else (ft.Colors.AMBER_400 if metrics.eficiencia_slotting_pct >= 70.0 else ft.Colors.RED_400)
    )
    kpi_picks.value = str(getattr(metrics, "total_picks", getattr(metrics, "total_picks_historicos", 0)))
    kpi_clases.value = f"{metrics.skus_clase_a}A · {metrics.skus_clase_b}B · {metrics.skus_clase_c}C"
    kpi_sugerencias.value = str(getattr(metrics, "reubicaciones_sugeridas", getattr(metrics, "sugerencias_pendientes", 0)))


__all__ = [
    "actualizar_etiquetas_metricas_heatmap",
    "construir_controles_heatmap",
    "construir_dialogo_heatmap",
    "construir_kpis_heatmap",
    "construir_tabs_heatmap",
]

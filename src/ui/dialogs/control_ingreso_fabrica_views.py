"""Componentes de presentación y maquetación para el control de remitos de fábrica."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft


def formatear_progreso_remito(
    porcentaje: float,
    articulos_controlados: int,
    articulos_esperados: int,
    articulos_ingresados: int = 0,
) -> tuple[str, float]:
    """Genera la leyenda de avance de verificación y la fracción normalizada para la barra."""
    txt_progreso = f"{porcentaje:.1f}% ({articulos_controlados} / {articulos_esperados} un. verificadas)"
    if articulos_ingresados > 0:
        txt_progreso += f" • {articulos_ingresados} un. ya en stock"
    valor_barra = min(1.0, max(0.0, porcentaje / 100.0))
    return txt_progreso, valor_barra


def formatear_etiqueta_cierre_parcial(pend_ingreso: int) -> str:
    """Devuelve la leyenda para el botón de cierre parcial diario según unidades pendientes."""
    if pend_ingreso > 0:
        return f"📅 Cierre Parcial ({pend_ingreso} un.)"
    return "📅 Cierre Parcial del Día"


def construir_fila_lector(
    txt_lector: ft.TextField,
    txt_cantidad: ft.TextField,
    on_escanear: Callable[[Any], None],
) -> ft.Row:
    """Construye la fila con el input lector de códigos, selector de cantidad y botón disparador."""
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


def construir_dialogo_control_fabrica(
    interfaz: Any,
    *,
    ancho: int,
    selector_planes: ft.Dropdown,
    lbl_plan_titulo: ft.Text,
    lbl_progreso_txt: ft.Text,
    barra_progreso: ft.ProgressBar,
    banner_feedback: ft.Control,
    fila_lector: ft.Row,
    lista_items: ft.ListView,
    btn_cierre_parcial: ft.Button,
    btn_confirmar_stock: ft.Button,
    on_pausar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo de control de recepción de fábrica."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.INVENTORY_2, color=ft.Colors.GREEN_500, size=24),
                ft.Text("Control de Ingreso - Fábrica", size=16, weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=ancho,
            content=ft.Column(
                [
                    ft.Row([selector_planes], spacing=8),
                    ft.Row(
                        [lbl_plan_titulo, lbl_progreso_txt],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    barra_progreso,
                    banner_feedback,
                    fila_lector,
                    ft.Text("Artículos del Remito:", size=12, weight=ft.FontWeight.BOLD),
                    lista_items,
                ],
                spacing=8,
                tight=True,
            ),
        ),
        actions=[
            ft.TextButton(
                "Pausar (Guardar avance)",
                on_click=on_pausar,
            ),
            ft.Row([btn_cierre_parcial, btn_confirmar_stock], spacing=8),
        ],
        actions_alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
    )


def construir_selector_planes_fabrica(
    candidatos: list[dict[str, Any]],
    plan_actual_id: int | None,
    on_select: Callable[[Any], None],
) -> ft.Dropdown:
    """Construye el dropdown selector de planes de remito de fábrica."""
    return ft.Dropdown(
        label="Remito de Fábrica a Controlar",
        options=[
            ft.dropdown.Option(
                key=str(p["id"]),
                text=f"#{p['id']} - {p['nombre_remito']} ({p.get('porcentaje', 0.0)}%)",
            )
            for p in candidatos
        ],
        value=str(plan_actual_id) if plan_actual_id else None,
        dense=True,
        expand=True,
        on_select=on_select,
    )


def construir_controles_estado_control_fabrica(
    interfaz: Any,
    on_cierre_parcial: Callable[[Any], None],
    on_confirmar: Callable[[Any], None],
) -> tuple[ft.Text, ft.Text, ft.ProgressBar, ft.Button, ft.Button]:
    """Construye las etiquetas de avance, barra de progreso y botones de cierre."""
    lbl_plan_titulo = ft.Text(
        "Control de Recepción de Fábrica",
        size=15,
        weight=ft.FontWeight.BOLD,
        color=interfaz.texto,
    )
    lbl_progreso_txt = ft.Text(
        "0.0% (0 / 0 un.)",
        size=13,
        weight=ft.FontWeight.BOLD,
        color=ft.Colors.GREEN_400,
    )
    barra_progreso = ft.ProgressBar(
        value=0.0,
        color=ft.Colors.GREEN_600,
        bgcolor=ft.Colors.GREY_300,
        height=10,
    )
    btn_cierre_parcial = ft.Button(
        "📅 Cierre Parcial del Día",
        icon=ft.Icons.SAVE,
        bgcolor=ft.Colors.AMBER_800,
        color=ft.Colors.WHITE,
        disabled=True,
        on_click=on_cierre_parcial,
    )
    btn_confirmar_stock = ft.Button(
        "✔ Finalizar Cierre Definitivo",
        icon=ft.Icons.CHECK_CIRCLE,
        bgcolor=ft.Colors.GREEN_700,
        color=ft.Colors.WHITE,
        disabled=True,
        on_click=on_confirmar,
    )
    return lbl_plan_titulo, lbl_progreso_txt, barra_progreso, btn_cierre_parcial, btn_confirmar_stock


__all__ = [
    "construir_controles_estado_control_fabrica",
    "construir_dialogo_control_fabrica",
    "construir_fila_lector",
    "construir_selector_planes_fabrica",
    "formatear_etiqueta_cierre_parcial",
    "formatear_progreso_remito",
]

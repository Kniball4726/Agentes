"""Componentes visuales y constructores para el conmutador y gestión de ambientes (Producción / QA)."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..design import tono_legible
from ..theme import ROJO


def construir_banner_ambiente(
    *,
    es_qa: bool,
    es_oscuro: bool,
    color_texto: str,
) -> ft.Container:
    """Construye el banner visual que detalla el estado actual del ambiente y su aislamiento."""
    color_banner = tono_legible("AMBER" if es_qa else "GREEN", es_oscuro)
    texto_banner = "AMBIENTE QA / PRUEBAS ACTIVO" if es_qa else "AMBIENTE DE PRODUCCIÓN ACTIVO"
    desc_banner = (
        "Trabajando en modo aislado con base de datos 'data_qa/' y planillas 'Descuentos_QA/'. Las operaciones no afectan stock real."
        if es_qa
        else "Trabajando sobre la base de datos central 'data/' y planillas 'Descuentos/'. Operación comercial real."
    )

    return ft.Container(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.BUG_REPORT if es_qa else ft.Icons.VERIFIED, color=color_banner, size=24),
                ft.Column(
                    [
                        ft.Text(texto_banner, size=13, weight=ft.FontWeight.BOLD, color=color_banner),
                        ft.Text(desc_banner, size=11, color=color_texto, expand=True),
                    ],
                    spacing=2,
                    expand=True,
                ),
            ],
            spacing=10,
        ),
        bgcolor=ft.Colors.with_opacity(0.12, color_banner),
        border=ft.Border.all(1, ft.Colors.with_opacity(0.4, color_banner)),
        border_radius=8,
        padding=12,
    )


def construir_opcion_radio_ambiente(
    *,
    valor: str,
    titulo: str,
    descripcion: str,
    es_oscuro: bool,
    color_secundario: str,
) -> ft.Container:
    """Construye una tarjeta con radio button para la selección de entorno."""
    return ft.Container(
        padding=10,
        border_radius=8,
        bgcolor=ft.Colors.WHITE_10 if es_oscuro else ft.Colors.GREY_100,
        content=ft.Row(
            [
                ft.Radio(value=valor, label=""),
                ft.Column(
                    [
                        ft.Text(titulo, size=12, weight=ft.FontWeight.BOLD),
                        ft.Text(
                            descripcion,
                            size=10,
                            color=color_secundario,
                            max_lines=2,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                    spacing=2,
                    expand=True,
                ),
            ],
            spacing=8,
        ),
    )


def construir_selector_ambientes(
    env_actual: str,
    *,
    es_oscuro: bool,
    color_secundario: str,
    on_change: Callable[[Any], None] | None = None,
) -> ft.RadioGroup:
    """Construye el grupo de opciones de radio con opciones de Producción y QA."""
    opcion_prod = construir_opcion_radio_ambiente(
        valor="production",
        titulo="🟢 Producción (Datos Reales de Empresa)",
        descripcion="Bases: data/ | Planillas: Descuentos/ | Operación regular",
        es_oscuro=es_oscuro,
        color_secundario=color_secundario,
    )
    opcion_qa = construir_opcion_radio_ambiente(
        valor="qa",
        titulo="🟡 Ambiente de Pruebas / QA (Aislado)",
        descripcion="Bases: data_qa/ | Planillas: Descuentos_QA/ | Seguro para capacitación y test",
        es_oscuro=es_oscuro,
        color_secundario=color_secundario,
    )
    return ft.RadioGroup(
        value=env_actual,
        content=ft.Column([opcion_prod, opcion_qa], spacing=8),
        on_change=on_change,
    )


def construir_dialogo_gestion_ambientes(
    interfaz: Any,
    *,
    ancho_dlg: int,
    banner_estado: ft.Container,
    radio_group: ft.RadioGroup,
    btn_reseed: ft.Button,
    btn_aplicar: ft.Button,
    on_cancelar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo de gestión de ambientes."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.TUNE, color=ROJO, size=24),
                ft.Text("Gestión de Ambientes de Ejecución", size=16, weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=ancho_dlg,
            content=ft.Column(
                [
                    banner_estado,
                    ft.Text(
                        "Selecciona el ambiente en el cual operará el sistema. Los cambios aplican de forma inmediata y persisten entre reinicios.",
                        size=11,
                        color=interfaz.secundario,
                    ),
                    radio_group,
                    ft.Divider(height=1),
                    ft.Row(
                        [
                            ft.Text("Mantenimiento de QA:", size=11, weight=ft.FontWeight.BOLD),
                            btn_reseed,
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        wrap=True,
                        run_spacing=6,
                    ),
                ],
                spacing=10,
                tight=True,
            ),
        ),
        actions=[
            ft.TextButton("Cancelar", on_click=on_cancelar),
            btn_aplicar,
        ],
        actions_alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
    )


__all__ = [
    "construir_banner_ambiente",
    "construir_opcion_radio_ambiente",
    "construir_selector_ambientes",
    "construir_dialogo_gestion_ambientes",
]

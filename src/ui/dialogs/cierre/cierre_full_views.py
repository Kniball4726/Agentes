"""Componentes visuales y constructores para el cierre parcial y final de Mercado Full."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ...theme import ROJO


def construir_fila_item_cierre_full(
    cod: str,
    descr: str,
    sol: int,
    pck: int,
    des_it: int,
    *,
    es_oscuro: bool,
    color_sec: str,
) -> ft.Container:
    """Construye una fila individual de resumen para cada ítem en el cierre de Mercado Full."""
    delta_it = max(0, pck - des_it)
    detalle_txt = f"{pck}/{sol} pick."
    if des_it > 0:
        detalle_txt += f" • {des_it} desc."
    if delta_it > 0:
        detalle_txt += f" • +{delta_it} hoy"

    color_texto_delta = (
        ft.Colors.BLUE_300 if delta_it > 0 and es_oscuro
        else (ft.Colors.BLUE_700 if delta_it > 0 else color_sec)
    )

    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=10, vertical=6),
        border_radius=6,
        bgcolor=ft.Colors.WHITE_10 if es_oscuro else ft.Colors.GREY_100,
        content=ft.Row(
            [
                ft.Text(f"[{cod}]", weight=ft.FontWeight.BOLD, size=11, width=80),
                ft.Text(descr, size=11, expand=True, no_wrap=True),
                ft.Text(
                    detalle_txt,
                    size=11,
                    weight=ft.FontWeight.W_600,
                    color=color_texto_delta,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
    )


def construir_tarjeta_resumen_cierre_full(
    lbl_resumen: ft.Text,
    lbl_aviso: ft.Text,
    *,
    es_oscuro: bool,
) -> ft.Container:
    """Construye la tarjeta de aviso y resumen superior del estado del envío."""
    return ft.Container(
        padding=ft.Padding.all(10),
        border_radius=8,
        bgcolor=ft.Colors.WHITE_10 if es_oscuro else ft.Colors.GREY_100,
        content=ft.Column([lbl_resumen, lbl_aviso], spacing=4, tight=True),
    )


def construir_dialogo_cierre_full(
    interfaz: Any,
    *,
    ancho_dlg: int,
    es_final: bool,
    selector_plan: ft.Dropdown,
    tarjeta_resumen: ft.Container,
    lista_items: ft.ListView,
    btn_confirmar: ft.Button,
    on_cancelar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo para el cierre parcial o final de Mercado Full."""
    titulo_texto = "Cierre Final Mercado Full" if es_final else "Cierre Parcial Mercado Full"
    icono_titulo = ft.Icons.FACT_CHECK if es_final else ft.Icons.SAVE
    color_icono = ROJO if es_final else ft.Colors.BLUE_700

    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(icono_titulo, color=color_icono, size=24),
                ft.Text(titulo_texto, size=16, weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=ancho_dlg,
            content=ft.Column(
                [
                    ft.Row([selector_plan]),
                    tarjeta_resumen,
                    ft.Text("Detalle por Artículo:", size=12, weight=ft.FontWeight.BOLD),
                    lista_items,
                ],
                spacing=10,
                tight=True,
            ),
        ),
        actions=[
            ft.TextButton("Cancelar", on_click=on_cancelar),
            btn_confirmar,
        ],
        actions_alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
    )


__all__ = [
    "construir_fila_item_cierre_full",
    "construir_tarjeta_resumen_cierre_full",
    "construir_dialogo_cierre_full",
]

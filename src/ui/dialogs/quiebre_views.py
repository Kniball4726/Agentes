"""Componentes visuales y constructores para el modal de productos en quiebre de stock."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft


def construir_tarjeta_item_quiebre(
    cod: str,
    nom: str,
    stk: int,
    s_min: int,
    pedir: int,
    *,
    es_movil: bool,
    ancho_modal: int,
    modo_oscuro: bool,
    color_borde: str,
    color_superficie: str,
    color_secundario: str,
) -> ft.Container:
    """Construye una tarjeta individual para un artículo en quiebre o agotado."""
    es_ag = stk <= 0
    tag_txt = "AGOTADO" if es_ag else f"QUIEBRE (Mín: {s_min})"
    tag_color = ft.Colors.RED_400 if es_ag else ft.Colors.AMBER_400
    tag_bg = ft.Colors.RED_900 if es_ag else ft.Colors.AMBER_900

    if es_movil or ancho_modal < 520:
        contenido_card = ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(cod, weight=ft.FontWeight.BOLD, size=12),
                        ft.Container(
                            content=ft.Text(
                                tag_txt,
                                size=10,
                                weight=ft.FontWeight.BOLD,
                                color=ft.Colors.WHITE,
                            ),
                            bgcolor=tag_bg,
                            border_radius=4,
                            padding=ft.Padding(5, 2, 5, 2),
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Text(nom, size=11, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                ft.Row(
                    [
                        ft.Text(
                            f"Stock: {stk} un.",
                            size=11,
                            color=tag_color,
                            weight=ft.FontWeight.BOLD,
                        ),
                        ft.Text(f"Mín: {s_min} un.", size=11, color=color_secundario),
                        ft.Text(
                            f"Pedir: +{pedir} un.",
                            size=11,
                            weight=ft.FontWeight.BOLD,
                            color=ft.Colors.BLUE_400,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
            ],
            spacing=4,
            tight=True,
        )
    else:
        contenido_card = ft.Row(
            [
                ft.Text(cod, width=75, weight=ft.FontWeight.BOLD, size=12),
                ft.Text(nom, expand=True, size=12, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                ft.Text(f"{stk} un.", width=65, color=tag_color, weight=ft.FontWeight.BOLD, size=12),
                ft.Container(
                    content=ft.Text(
                        tag_txt, size=10, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE
                    ),
                    bgcolor=tag_bg,
                    border_radius=4,
                    padding=ft.Padding(6, 2, 6, 2),
                    width=120,
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Text(
                    f"Pedir: +{pedir} un.",
                    width=95,
                    color=ft.Colors.BLUE_300 if modo_oscuro else ft.Colors.BLUE_700,
                    size=11,
                    weight=ft.FontWeight.BOLD,
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
        )

    return ft.Container(
        padding=8,
        border=ft.Border.all(1, color_borde),
        border_radius=8,
        bgcolor=color_superficie,
        content=contenido_card,
    )


def construir_banner_resumen_quiebre(total_pedir: int, modo_oscuro: bool) -> ft.Container:
    """Construye el banner superior que resume las unidades sugeridas a fabricar."""
    return ft.Container(
        bgcolor=ft.Colors.BLUE_900 if modo_oscuro else ft.Colors.BLUE_50,
        border=ft.Border.all(1, ft.Colors.BLUE_700 if modo_oscuro else ft.Colors.BLUE_200),
        border_radius=8,
        padding=8,
        content=ft.Row(
            [
                ft.Icon(ft.Icons.AUTO_AWESOME, color=ft.Colors.BLUE_400, size=18),
                ft.Text(
                    f"Volumen sugerido a fabricar para restablecer stock de seguridad: {total_pedir:,} unidades.",
                    size=11,
                    weight=ft.FontWeight.W_500,
                    color=ft.Colors.BLUE_200 if modo_oscuro else ft.Colors.BLUE_900,
                    expand=True,
                ),
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def construir_dialogo_quiebre(
    interfaz: Any,
    *,
    ancho_modal: int,
    total_criticos: int,
    banner_resumen: ft.Container,
    fila_busqueda: ft.Row,
    fila_filtros: ft.Row,
    lbl_conteo: ft.Text,
    col_items: ft.Column,
    on_cerrar: Callable[[Any], None],
    on_pedido_excel: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo de productos en quiebre."""
    contenido_modal = ft.Container(
        width=ancho_modal,
        content=ft.Column(
            [
                banner_resumen,
                fila_busqueda,
                fila_filtros,
                lbl_conteo,
                ft.Divider(height=1),
                col_items,
            ],
            tight=True,
            spacing=8,
        ),
    )

    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.WARNING_AMBER_ROUNDED, color=ft.Colors.RED_400, size=24),
                ft.Text(
                    f"Productos en quiebre de stock ({total_criticos})",
                    weight=ft.FontWeight.BOLD,
                ),
            ],
            spacing=8,
        ),
        content=contenido_modal,
        actions=[
            interfaz.boton_dialogo("Cerrar", on_cerrar),
            interfaz.boton_dialogo("Generar pedido Excel", on_pedido_excel),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )


__all__ = [
    "construir_tarjeta_item_quiebre",
    "construir_banner_resumen_quiebre",
    "construir_dialogo_quiebre",
]

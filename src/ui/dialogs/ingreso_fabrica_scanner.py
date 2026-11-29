"""Componentes de UI y búsqueda de productos para el escáner de ingreso de fábrica."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import suppress
from typing import Any

import flet as ft

from ..theme import ROJO


def buscar_sku_fabrica(stock_manager: Any, codigo_limpio: str) -> tuple[str | None, str | None, int]:
    """Busca un producto en SQLite o catálogo en memoria para ingreso de fábrica."""
    prod_encontrado = None
    if hasattr(stock_manager, "product_store"):
        with suppress(Exception):
            prod_encontrado = stock_manager.product_store.find_product_by_code_or_barcode(
                codigo_limpio
            )
            if not prod_encontrado:
                res_busq = stock_manager.product_store.buscar_productos(codigo_limpio, limite=1)
                if res_busq:
                    prod_encontrado = res_busq[0]

    if prod_encontrado:
        return (
            str(prod_encontrado["code"]).strip(),
            str(prod_encontrado["name"]).strip(),
            int(prod_encontrado["stock"]),
        )
    if codigo_limpio in stock_manager.catalogo:
        _, nombre, stk = stock_manager.catalogo[codigo_limpio]
        return codigo_limpio, nombre, stk
    for k, v in stock_manager.catalogo.items():
        if k.upper() == codigo_limpio.upper():
            _, nombre, stk = v
            return k, nombre, stk
    return None, None, 0


def resolver_info_sku(stock_manager: Any, sku: str) -> tuple[str, int]:
    """Obtiene el nombre y stock actual de un SKU desde ProductStore o catálogo."""
    prod = None
    if hasattr(stock_manager, "product_store"):
        with suppress(Exception):
            prod = stock_manager.product_store.get_product(sku)
    nombre = prod["name"] if prod else stock_manager.catalogo.get(sku, ("", "Producto", 0))[1]
    stk_act = int(prod["stock"]) if prod else stock_manager.catalogo.get(sku, ("", "", 0))[2]
    return nombre, stk_act


def construir_placeholder_escaner(interfaz: Any) -> ft.Container:
    """Construye el estado visual vacío cuando la lista de escaneo no contiene ítems."""
    return ft.Container(
        alignment=ft.Alignment.CENTER,
        padding=28,
        content=ft.Column(
            [
                ft.Icon(ft.Icons.QR_CODE_SCANNER, size=36, color=interfaz.secundario),
                ft.Text(
                    "Pasa la pistola sobre el código de barras o escribe el SKU para ingresar mercadería.",
                    color=interfaz.secundario,
                    size=12,
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=6,
        ),
    )


def construir_fila_sku_escaneado(
    interfaz: Any,
    sku: str,
    nombre: str,
    stk_act: int,
    cant: int,
    on_ajustar: Callable[[str, int], None],
    on_eliminar: Callable[[str], None],
) -> ft.Container:
    """Construye la tarjeta de un producto escaneado con sus steppers de ajuste numérico."""
    nuevo_stk = stk_act + cant
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=8, vertical=4),
        border_radius=6,
        bgcolor=ft.Colors.WHITE_10 if interfaz.modo_oscuro else ft.Colors.GREY_100,
        border=ft.Border.all(1, ft.Colors.WHITE_24 if interfaz.modo_oscuro else ft.Colors.GREY_300),
        content=ft.Row(
            [
                ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(f"[{sku}]", weight=ft.FontWeight.BOLD, size=11, color=ROJO),
                                ft.Text(
                                    nombre,
                                    size=11,
                                    weight=ft.FontWeight.BOLD,
                                    expand=True,
                                    no_wrap=True,
                                ),
                            ],
                            spacing=6,
                        ),
                        ft.Text(
                            f"Stock actual: {stk_act} → Con ingreso: {nuevo_stk} (+{cant} un.)",
                            size=10,
                            color=ft.Colors.GREEN_400 if nuevo_stk > stk_act else interfaz.secundario,
                        ),
                    ],
                    expand=True,
                    spacing=2,
                ),
                ft.Row(
                    [
                        ft.IconButton(
                            icon=ft.Icons.KEYBOARD_DOUBLE_ARROW_DOWN,
                            icon_size=18,
                            tooltip="Restar 12 un. (-12)",
                            on_click=lambda _e, s=sku: on_ajustar(s, -12),
                        ),
                        ft.IconButton(
                            icon=ft.Icons.REMOVE_CIRCLE_OUTLINE,
                            icon_size=18,
                            tooltip="Restar 1 un. (-1)",
                            on_click=lambda _e, s=sku: on_ajustar(s, -1),
                        ),
                        ft.Text(f"{cant} un.", weight=ft.FontWeight.BOLD, size=12),
                        ft.IconButton(
                            icon=ft.Icons.ADD_CIRCLE_OUTLINE,
                            icon_size=18,
                            tooltip="Sumar 1 un. (+1)",
                            on_click=lambda _e, s=sku: on_ajustar(s, 1),
                        ),
                        ft.IconButton(
                            icon=ft.Icons.KEYBOARD_DOUBLE_ARROW_UP,
                            icon_size=18,
                            tooltip="Sumar 12 un. (+12)",
                            on_click=lambda _e, s=sku: on_ajustar(s, 12),
                        ),
                        ft.IconButton(
                            icon=ft.Icons.DELETE_OUTLINE,
                            icon_size=18,
                            icon_color=ft.Colors.RED_400,
                            tooltip="Quitar producto",
                            on_click=lambda _e, s=sku: on_eliminar(s),
                        ),
                    ],
                    spacing=0,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def construir_fila_multiplos(
    interfaz: Any,
    on_fijar_cant: Callable[[int], None],
) -> ft.Row:
    """Construye la fila con botones de múltiplos rápidos (12, 24, 36, etc.)."""
    return ft.Row(
        [
            ft.Text(
                "Lotes x12:",
                size=11,
                weight=ft.FontWeight.BOLD,
                color=interfaz.secundario,
            ),
            *[
                ft.Button(
                    str(m),
                    style=ft.ButtonStyle(
                        padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                        color=ft.Colors.WHITE if interfaz.modo_oscuro else ft.Colors.BLACK87,
                        bgcolor=(
                            ft.Colors.WHITE_10
                            if interfaz.modo_oscuro
                            else ft.Colors.GREY_200
                        ),
                    ),
                    on_click=lambda _e, val=m: on_fijar_cant(val),
                )
                for m in (12, 24, 36, 48, 60, 120)
            ],
        ],
        spacing=6,
        wrap=True,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

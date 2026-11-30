"""Controles y búsqueda para el relevamiento de inventario en vivo."""

from __future__ import annotations

import sqlite3
from typing import Any, Callable

import flet as ft

from ..theme import ROJO


def buscar_producto_en_cache_o_db(
    sm: Any,
    cache_productos: dict[str, dict[str, Any]],
    termino: str,
) -> sqlite3.Row | dict[str, Any] | None:
    """Busca un producto por código SKU o código de barras en caché local y luego SQLite."""
    from src.products.barcode_utils import (
        coincide_codigo_o_barras,
        generar_variantes_codigo_lector,
        normalizar_codigo_lector,
    )

    t = normalizar_codigo_lector(termino)
    if not t:
        return None
    for cand in generar_variantes_codigo_lector(termino):
        if cand in cache_productos:
            return cache_productos[cand]
    for p in cache_productos.values():
        if coincide_codigo_o_barras(p, termino):
            return p

    row = sm.product_store.find_product_by_code_or_barcode(t)
    if row is not None:
        c = str(row["code"]).strip()
        cache_productos[c] = {
            "code": c,
            "name": str(row["name"]).strip(),
            "stock": int(row["stock"]),
            "cod_barras": (
                str(row["cod_barras"] or "").strip() if "cod_barras" in row.keys() else ""
            ),
        }
        return cache_productos[c]
    return None


def construir_fila_acciones_inventario(
    input_cantidad: ft.TextField,
    btn_sumar: ft.Button,
    btn_camara: ft.IconButton,
    on_ajustar_cant: Callable[[int], None],
) -> ft.Row:
    """Construye los controles de ajuste de cantidad con botones decremento/incremento y disparadores."""
    return ft.Row(
        [
            ft.Row(
                [
                    ft.IconButton(
                        icon=ft.Icons.REMOVE_CIRCLE_OUTLINE,
                        icon_size=24,
                        tooltip="Restar cantidad",
                        on_click=lambda _e: on_ajustar_cant(-1),
                    ),
                    input_cantidad,
                    ft.IconButton(
                        icon=ft.Icons.ADD_CIRCLE_OUTLINE,
                        icon_size=24,
                        tooltip="Aumentar cantidad",
                        on_click=lambda _e: on_ajustar_cant(1),
                    ),
                ],
                spacing=0,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            btn_sumar,
            btn_camara,
        ],
        spacing=6,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def construir_fila_chips_cantidad(
    interfaz: Any,
    on_fijar_cant: Callable[[int], None],
    valores: tuple[int, ...] = (1, 5, 10, 24, 50),
) -> ft.Row:
    """Construye la hilera de botones de cantidad rápida (+1, +5, +10, etc.)."""
    return ft.Row(
        [
            ft.Text(
                "Cant. rápida:",
                size=11,
                color=interfaz.secundario,
                weight=ft.FontWeight.BOLD,
            ),
            *[
                ft.TextButton(
                    f"+{v}",
                    on_click=lambda _e, val=v: on_fijar_cant(val),
                )
                for v in valores
            ],
        ],
        spacing=2,
        wrap=True,
    )


def construir_dialogo_inventario_vivo(
    interfaz: Any,
    *,
    ancho_modal: int,
    input_escaneo: ft.TextField,
    fila_acciones: ft.Row,
    fila_chips_cantidad: ft.Row,
    texto_feedback: ft.Text,
    badge_resumen: ft.Text,
    lista_contados: ft.ListView,
    on_limpiar: Callable[[Any], None],
    on_finalizar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal principal de inventario en vivo."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.DOCUMENT_SCANNER, color=ROJO, size=24),
                ft.Text("Inventario en Vivo", weight=ft.FontWeight.BOLD, size=16),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=ancho_modal,
            content=ft.Column(
                [
                    ft.Row([input_escaneo], spacing=8),
                    fila_acciones,
                    fila_chips_cantidad,
                    texto_feedback,
                    ft.Divider(height=10),
                    ft.Row(
                        [
                            badge_resumen,
                            ft.TextButton(
                                "Limpiar Sesión",
                                icon=ft.Icons.CLEAR_ALL,
                                on_click=on_limpiar,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    lista_contados,
                ],
                tight=True,
                spacing=8,
            ),
        ),
        actions=[
            interfaz.boton_dialogo("Cancelar", lambda _e: interfaz.page.pop_dialog()),
            ft.Button(
                "Finalizar y Comparar Stock",
                icon=ft.Icons.CHECK_CIRCLE,
                bgcolor=ROJO,
                color=ft.Colors.WHITE,
                on_click=on_finalizar,
            ),
        ],
    )


__all__ = [
    "buscar_producto_en_cache_o_db",
    "construir_fila_acciones_inventario",
    "construir_fila_chips_cantidad",
    "construir_dialogo_inventario_vivo",
]

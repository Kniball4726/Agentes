"""Tarjetas, cabeceras y maquetación para la gestión del catálogo de productos."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..theme import ROJO
from .dlg_ubicaciones_lotes import mostrar_dialogo_ubicaciones_lotes
from .productos_modales import (
    confirmar_cambio_estado_producto,
    mostrar_dialogo_editar_producto,
)


def determinar_estado_stock(stk: int, stk_min: int = 5, stk_max: int = 100) -> tuple[str, str]:
    """Calcula la etiqueta y color representativo según los umbrales de existencias."""
    if stk <= 0:
        return "Agotado", ft.Colors.RED_400
    if stk <= stk_min:
        return f"Bajo (mín {stk_min})", ft.Colors.AMBER_400
    if stk > stk_max:
        return f"Sobrestock (máx {stk_max})", ft.Colors.PURPLE_300
    return "Óptimo", ft.Colors.GREEN_400


def construir_tarjeta_producto_catalogo(
    interfaz: Any,
    producto: Any,
    stock_manager: Any,
    on_recargar: Callable[[], None],
    es_estrecho: bool,
) -> ft.Container:
    """Construye la fila o tarjeta interactiva de un producto con sus acciones operativas."""
    codigo = str(producto["code"])
    nombre = str(producto["name"])
    activo = bool(producto["active"])
    barras = str(producto["cod_barras"] or "").strip() if "cod_barras" in producto.keys() else ""
    stk = int(producto["stock"])
    try:
        stk_min = int(producto["stock_minimo"])
    except Exception:
        stk_min = 5
    try:
        stk_max = int(producto["stock_maximo"])
    except Exception:
        stk_max = 100

    estado_texto, estado_color = determinar_estado_stock(stk, stk_min, stk_max)

    btn_hist = ft.IconButton(
        icon=ft.Icons.HISTORY,
        tooltip="Ver historial de movimientos de este producto",
        icon_size=18,
        on_click=lambda _e, code=codigo: interfaz.mostrar_historial_movimientos_stock(code),
    )
    btn_ubic_lotes = ft.IconButton(
        icon=ft.Icons.WAREHOUSE_OUTLINED,
        tooltip="Gestionar ubicaciones multi-zona y lotes FEFO",
        icon_size=18,
        on_click=lambda _e, item=producto: mostrar_dialogo_ubicaciones_lotes(
            interfaz, stock_manager, item, on_recargar
        ),
    )
    btn_edit = ft.TextButton(
        "Editar",
        on_click=lambda _e, item=producto: mostrar_dialogo_editar_producto(
            interfaz, stock_manager, item, on_recargar
        ),
    )
    btn_estado = ft.TextButton(
        "Desactivar" if activo else "Reactivar",
        on_click=lambda _e, code=codigo, status=activo: confirmar_cambio_estado_producto(
            interfaz, stock_manager, code, not status, on_recargar
        ),
    )

    if es_estrecho:
        contenido_prod: ft.Control = ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(codigo, color=interfaz.texto, weight=ft.FontWeight.BOLD, size=12),
                        ft.Text(
                            "Activo" if activo else "Inactivo",
                            size=11,
                            color=ft.Colors.GREEN_400 if activo else interfaz.secundario,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Text(
                    nombre,
                    color=interfaz.texto,
                    size=13,
                    weight=ft.FontWeight.W_500,
                    max_lines=2,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                ft.Row(
                    [
                        ft.Text(f"Stock: {stk} un.", size=11, color=interfaz.texto),
                        ft.Text(
                            estado_texto,
                            size=11,
                            color=estado_color,
                            weight=ft.FontWeight.BOLD if stk <= stk_min else ft.FontWeight.NORMAL,
                        ),
                        *([ft.Text(f"🏷️ {barras}", size=11, color=interfaz.secundario)] if barras else []),
                    ],
                    spacing=10,
                    wrap=True,
                    run_spacing=4,
                ),
                ft.Row(
                    [btn_ubic_lotes, btn_hist, btn_edit, btn_estado],
                    spacing=4,
                    wrap=True,
                    alignment=ft.MainAxisAlignment.END,
                ),
            ],
            spacing=4,
            tight=True,
        )
    else:
        contenido_prod = ft.Row(
            [
                ft.Text(codigo, width=90, color=interfaz.texto, weight=ft.FontWeight.BOLD),
                ft.Text(
                    nombre,
                    expand=True,
                    color=interfaz.texto,
                    max_lines=2,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                ft.Text(f"🏷️ {barras}" if barras else "-", width=110, size=11, color=interfaz.secundario),
                ft.Text(f"{stk} un.", width=70, color=interfaz.texto),
                ft.Text(
                    estado_texto,
                    width=130,
                    size=12,
                    color=estado_color,
                    weight=ft.FontWeight.BOLD if stk <= stk_min else ft.FontWeight.NORMAL,
                ),
                ft.Text(
                    "Activo" if activo else "Inactivo",
                    width=70,
                    size=12,
                    color=ft.Colors.GREEN_400 if activo else interfaz.secundario,
                ),
                btn_ubic_lotes,
                btn_hist,
                btn_edit,
                btn_estado,
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    return ft.Container(
        padding=8,
        border=ft.Border.all(1, interfaz.borde),
        border_radius=8,
        content=contenido_prod,
    )


def construir_fila_acciones_catalogo(
    interfaz: Any,
    busqueda: ft.TextField,
    on_agregar: Callable[[Any], None],
    on_historial: Callable[[str], None],
    es_estrecho: bool,
) -> ft.Control:
    """Construye la barra de búsqueda y botones superiores de acciones sobre el catálogo."""
    botones = [
        ft.Button(
            "Historial movimientos",
            icon=ft.Icons.HISTORY,
            on_click=lambda _e: on_historial(busqueda.value or ""),
        ),
        ft.Button(
            "Agregar producto",
            icon=ft.Icons.ADD,
            on_click=on_agregar,
            bgcolor=ROJO,
            color=ft.Colors.WHITE,
        ),
    ]
    if es_estrecho:
        return ft.Column(
            [
                busqueda,
                ft.Row(botones, spacing=8, wrap=True, run_spacing=6),
            ],
            spacing=8,
            tight=True,
        )
    return ft.Row(
        [
            busqueda,
            *botones,
        ],
        spacing=8,
    )


def construir_cabecera_catalogo(es_estrecho: bool) -> ft.Control:
    """Construye las cabeceras de columnas para vistas de escritorio."""
    if es_estrecho:
        return ft.Container(visible=False, height=0)
    return ft.Row(
        [
            ft.Text("Código", width=100, weight=ft.FontWeight.BOLD),
            ft.Text("Nombre", expand=True, weight=ft.FontWeight.BOLD),
            ft.Text("Stock", width=70, weight=ft.FontWeight.BOLD),
            ft.Text("Estado", width=80, weight=ft.FontWeight.BOLD),
            ft.Container(width=185),
        ]
    )


def construir_dialogo_catalogo_productos(
    interfaz: Any,
    *,
    ancho: int,
    fila_acciones: ft.Control,
    cabecera: ft.Control,
    contenedor_productos: ft.Container,
) -> ft.AlertDialog:
    """Construye el diálogo modal de gestión de productos."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Text("Gestión de productos"),
        content=ft.Column(
            [
                ft.Text("Las bajas son lógicas: el producto se conserva, pero no aparece en futuros informes."),
                fila_acciones,
                cabecera,
                contenedor_productos,
            ],
            tight=True,
            width=ancho,
        ),
        actions=[interfaz.boton_dialogo("Cerrar", lambda _e: interfaz.page.pop_dialog())],
    )


__all__ = [
    "determinar_estado_stock",
    "construir_tarjeta_producto_catalogo",
    "construir_fila_acciones_catalogo",
    "construir_cabecera_catalogo",
    "construir_dialogo_catalogo_productos",
]

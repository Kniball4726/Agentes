"""Diálogo modal para la Búsqueda Rápida Global y Paleta de Comandos (Ctrl+K / F2)."""

from __future__ import annotations

import logging
import sys
from typing import Any, Callable

import flet as ft

from ..commands import (
    buscar_clientes_palette,
    buscar_comandos,
    buscar_pedidos_palette,
    buscar_productos_palette,
    obtener_catalogo_completo_comandos,
)
from ..components.debounce import Debouncer
from ..design import colores_de, tono_legible
from ..theme import FUENTE_MENU, FUENTE_MENU_BOLD, ROJO, estilo_texto_menu
from .palette_item_cards import (
    crear_item_acceso_rapido,
    crear_item_cliente,
    crear_item_comando,
    crear_item_pedido,
    crear_item_producto,
)

logger = logging.getLogger("stockagent.ui.palette")

# Compatibilidad interna
_crear_item_acceso_rapido = crear_item_acceso_rapido
_crear_item_comando = crear_item_comando
_crear_item_producto = crear_item_producto
_crear_item_cliente = crear_item_cliente
_crear_item_pedido = crear_item_pedido


def _crear_placeholder_sin_resultados(interfaz: Any, query: str) -> ft.Control:
    """Construye el estado visual cuando no se encontraron resultados."""
    return ft.Container(
        padding=25,
        alignment=ft.Alignment.CENTER,
        content=ft.Column(
            [
                ft.Icon(ft.Icons.SEARCH_OFF, size=32, color=interfaz.secundario),
                ft.Text(f"No se encontraron resultados para '{query}'.", size=12, color=interfaz.secundario, font_family=FUENTE_MENU),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=6,
        ),
    )


def _crear_titulo_palette() -> ft.Row:
    """Construye el encabezado de la paleta con atajos de teclado visuales."""
    return ft.Row(
        [
            ft.Icon(ft.Icons.TERMINAL, color=ROJO, size=20),
            ft.Text("Menú Rápido y Buscador Global", weight=ft.FontWeight.BOLD, size=15, font_family=FUENTE_MENU_BOLD),
            ft.Container(
                content=ft.Text("F2 / Ctrl+K", size=10, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE, font_family=FUENTE_MENU_BOLD),
                bgcolor=ROJO,
                padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                border_radius=4,
            ),
        ],
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def _poblar_resultados_busqueda(
    *,
    interfaz: Any,
    colores: Any,
    rol: str,
    es_oscuro: bool,
    accesos_rapidos: list[Any],
    resultados_lista: ft.ListView,
    indicador_estado: ft.Text,
    query: str,
    ejecutar_accion: Callable[[Any], None],
) -> Any:
    """Construye los controles de resultado para `query` y devuelve la primera acción ejecutable."""
    q = (query or "").strip().lower()
    resultados_lista.controls.clear()
    primer_accion: Any = None

    if not q:
        indicador_estado.value = "Accesos rápidos sugeridos (escribe para buscar en profundidad):"
        for titulo, desc, icono, col, cb in accesos_rapidos:
            if primer_accion is None:
                primer_accion = cb
            resultados_lista.controls.append(
                crear_item_acceso_rapido(interfaz, titulo, desc, icono, col, cb, ejecutar_accion)
            )
        return primer_accion

    total_encontrados = 0

    comandos_match = buscar_comandos(q, accesos_rapidos)
    if comandos_match:
        resultados_lista.controls.append(
            ft.Text("ACCIONES Y MÓDULOS", size=10, weight=ft.FontWeight.BOLD, color=interfaz.secundario, font_family=FUENTE_MENU_BOLD)
        )
        for titulo, desc, icono, col, cb in comandos_match:
            if primer_accion is None:
                primer_accion = cb
            total_encontrados += 1
            resultados_lista.controls.append(crear_item_comando(interfaz, titulo, desc, icono, col, cb, ejecutar_accion))

    if rol not in ("master", "despachador") and hasattr(interfaz, "product_store"):
        prods = buscar_productos_palette(q, getattr(interfaz, "product_store", None))
        if prods:
            resultados_lista.controls.append(
                ft.Text("PRODUCTOS EN STOCK", size=10, weight=ft.FontWeight.BOLD, color=tono_legible("BLUE", es_oscuro), font_family=FUENTE_MENU_BOLD)
            )
            for prod in prods:
                total_encontrados += 1
                resultados_lista.controls.append(crear_item_producto(interfaz, colores, prod))

    if rol not in ("master", "despachador") and hasattr(interfaz, "order_store"):
        clis = buscar_clientes_palette(q, getattr(interfaz, "order_store", None))
        if clis:
            resultados_lista.controls.append(
                ft.Text("CLIENTES", size=10, weight=ft.FontWeight.BOLD, color=tono_legible("TEAL", es_oscuro), font_family=FUENTE_MENU_BOLD)
            )
            for cli in clis:
                if primer_accion is None:
                    primer_accion = interfaz.mostrar_gestion_clientes
                total_encontrados += 1
                resultados_lista.controls.append(crear_item_cliente(interfaz, cli, ejecutar_accion))

    if rol != "master" and hasattr(interfaz, "order_store"):
        peds = buscar_pedidos_palette(q, getattr(interfaz, "order_store", None))
        if peds:
            resultados_lista.controls.append(
                ft.Text("PEDIDOS Y REMITOS", size=10, weight=ft.FontWeight.BOLD, color=tono_legible("AMBER", es_oscuro), font_family=FUENTE_MENU_BOLD)
            )
            for p in peds:
                total_encontrados += 1
                resultados_lista.controls.append(crear_item_pedido(interfaz, rol, p))

    if total_encontrados == 0:
        resultados_lista.controls.append(_crear_placeholder_sin_resultados(interfaz, query))
        indicador_estado.value = "Sin coincidencias."
    else:
        indicador_estado.value = f"Mostrando {total_encontrados} resultado(s) encontrado(s):"
    return primer_accion


def mostrar_command_palette(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Abre la paleta de comandos universal para búsqueda instantánea en todo el sistema."""
    if not interfaz.usuario_actual or not interfaz.page:
        return
    if getattr(interfaz, "_command_palette_abierto", False) is True:
        return
    interfaz._command_palette_abierto = True

    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    colores = colores_de(interfaz)
    rol = getattr(interfaz.usuario_actual, "role", "consulta")
    accesos_rapidos = obtener_catalogo_completo_comandos(rol, interfaz)
    primer_accion: list[Any] = [None]

    resultados_lista = ft.ListView(expand=True, spacing=6, height=360)
    indicador_estado = ft.Text(
        "Escribe para buscar productos, clientes, pedidos o comandos...",
        size=11,
        color=interfaz.secundario,
        font_family=FUENTE_MENU,
    )

    def _cerrar_palette() -> None:
        interfaz._command_palette_abierto = False
        try:
            interfaz.page.pop_dialog()
        except Exception as exc:
            logger.debug("No se pudo cerrar el diálogo de paleta: %s", exc)

    def ejecutar_accion(callback: Any) -> None:
        _cerrar_palette()
        if callable(callback):
            callback()

    def renderizar_resultados(query: str = "") -> None:
        primer_accion[0] = _poblar_resultados_busqueda(
            interfaz=interfaz,
            colores=colores,
            rol=rol,
            es_oscuro=es_oscuro,
            accesos_rapidos=accesos_rapidos,
            resultados_lista=resultados_lista,
            indicador_estado=indicador_estado,
            query=query,
            ejecutar_accion=ejecutar_accion,
        )
        if interfaz.page:
            interfaz.page.update()

    es_test = getattr(interfaz, "_is_mock", False) or "pytest" in sys.modules
    debouncer_cmd = Debouncer(0.0 if es_test else 0.2)

    def _on_submit_busqueda(e: ft.Event) -> None:
        debouncer_cmd.cancel()
        renderizar_resultados(e.control.value)
        if callable(primer_accion[0]):
            ejecutar_accion(primer_accion[0])

    campo_busqueda = ft.TextField(
        hint_text="Buscar productos, clientes, remitos o acciones...",
        prefix_icon=ft.Icons.SEARCH,
        autofocus=True,
        dense=True,
        text_style=estilo_texto_menu(),
        hint_style=estilo_texto_menu(),
        on_change=lambda e: debouncer_cmd.debounce(lambda val=e.control.value: renderizar_resultados(val)),
        on_submit=_on_submit_busqueda,
    )

    btn_cerrar_palette = interfaz.boton_dialogo("Cerrar (Esc)", lambda _e: _cerrar_palette())
    if isinstance(getattr(btn_cerrar_palette, "style", None), ft.ButtonStyle):
        btn_cerrar_palette.style = btn_cerrar_palette.style.copy(text_style=estilo_texto_menu("medium"))

    w_calc = interfaz.ancho_adaptable(580) if hasattr(interfaz, "ancho_adaptable") else 580
    ancho_dlg = int(w_calc) if isinstance(w_calc, (int, float)) else 580
    dialogo = ft.AlertDialog(
        modal=True,
        on_dismiss=lambda _e: setattr(interfaz, "_command_palette_abierto", False),
        title=_crear_titulo_palette(),
        content=ft.Container(
            width=ancho_dlg,
            content=ft.Column([campo_busqueda, indicador_estado, ft.Divider(height=10), resultados_lista], tight=True, spacing=8),
        ),
        actions=[btn_cerrar_palette],
    )

    renderizar_resultados("")
    interfaz.page.show_dialog(dialogo)


__all__ = [
    "_crear_item_acceso_rapido",
    "_crear_item_cliente",
    "_crear_item_comando",
    "_crear_item_pedido",
    "_crear_item_producto",
    "mostrar_command_palette",
]

"""Diálogos modales para gestión del catálogo de productos y su stock."""

from __future__ import annotations

import sys
from typing import Any

import flet as ft

from ..components.debounce import Debouncer
from ..design import es_viewport_estrecho
from ._shared import resolve_stock_manager
from .productos_catalogo_cards import (
    construir_cabecera_catalogo,
    construir_dialogo_catalogo_productos,
    construir_fila_acciones_catalogo,
    construir_tarjeta_producto_catalogo,
)
from .productos_modales import (
    mostrar_dialogo_formulario_producto,
    mostrar_dialogo_historial_movimientos_stock,
)


def _get_stock_manager_cls(interfaz: Any = None):
    """Devuelve StockManager vigente mediante inyección desde `interfaz`."""
    return resolve_stock_manager(interfaz)


def mostrar_dialogo_gestion_productos(interfaz: Any) -> None:
    """Abre el catálogo interactivo para listar, buscar, editar y activar/desactivar productos."""
    if not interfaz.exigir_roles("administrador"):
        return
    stock_manager = _get_stock_manager_cls(interfaz)(interfaz.menu.ruta_excel_base)
    busqueda = ft.TextField(
        label="Buscar por código, nombre o código de barras",
        hint_text="Escribe o escanea un código para filtrar...",
        expand=True,
    )
    productos = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO)
    cache_productos: list[Any] = []
    limite_visibles = [80]

    def mostrar_mas_productos(_e: ft.Event | None = None) -> None:
        limite_visibles[0] += 100
        actualizar_lista(recargar=False, mantener_limite=True)

    def actualizar_lista(
        _evento: ft.Event | None = None,
        recargar: bool = False,
        mantener_limite: bool = False,
    ) -> None:
        if not mantener_limite:
            limite_visibles[0] = 80
        if recargar or not cache_productos:
            cache_productos.clear()
            cache_productos.extend(stock_manager.listar_productos())
        productos.controls.clear()
        consulta = (busqueda.value or "").strip().casefold()
        filtrados = []
        for producto in cache_productos:
            codigo = str(producto["code"])
            nombre = str(producto["name"])
            barras = (
                str(producto["cod_barras"] or "").strip()
                if "cod_barras" in producto.keys()
                else ""
            )
            if consulta and consulta not in f"{codigo} {nombre} {barras}".casefold():
                continue
            filtrados.append(producto)

        es_estrecho = es_viewport_estrecho(interfaz, umbral=760.0)
        for producto in filtrados[: limite_visibles[0]]:
            productos.controls.append(
                construir_tarjeta_producto_catalogo(
                    interfaz,
                    producto,
                    stock_manager,
                    on_recargar=lambda: actualizar_lista(recargar=True),
                    es_estrecho=es_estrecho,
                )
            )

        restantes = len(filtrados) - limite_visibles[0]
        if restantes > 0:
            productos.controls.append(
                ft.Container(
                    alignment=ft.Alignment.CENTER,
                    padding=6,
                    content=ft.TextButton(
                        f"Mostrar más productos ({restantes} restantes)...",
                        icon=ft.Icons.EXPAND_MORE,
                        on_click=mostrar_mas_productos,
                    ),
                )
            )
        if not productos.controls:
            productos.controls.append(
                ft.Text("No se encontraron productos.", color=interfaz.secundario)
            )
        interfaz.page.update()

    def agregar(_evento: ft.Event) -> None:
        if not interfaz.exigir_roles("administrador"):
            return
        interfaz.mostrar_formulario_producto(lambda: actualizar_lista(recargar=True))

    es_estrecho_prod = es_viewport_estrecho(interfaz, umbral=760.0)
    fila_acciones_prod = construir_fila_acciones_catalogo(
        interfaz,
        busqueda=busqueda,
        on_agregar=agregar,
        on_historial=lambda code: interfaz.mostrar_historial_movimientos_stock(code),
        es_estrecho=es_estrecho_prod,
    )
    cabecera_prod = construir_cabecera_catalogo(es_estrecho_prod)

    ancho_dlg = (
        interfaz.ancho_adaptable(900) if hasattr(interfaz, "ancho_adaptable") else 900
    )
    dialogo = construir_dialogo_catalogo_productos(
        interfaz,
        ancho=ancho_dlg,
        fila_acciones=fila_acciones_prod,
        cabecera=cabecera_prod,
        contenedor_productos=ft.Container(height=420, content=productos),
    )

    es_test = getattr(interfaz, "_is_mock", False) or "pytest" in sys.modules
    debouncer = Debouncer(0.0 if es_test else 0.25)

    def _al_escribir_busqueda(_e: Any = None) -> None:
        debouncer.debounce(actualizar_lista)

    def _al_enviar_busqueda(_e: Any = None) -> None:
        debouncer.cancel()
        actualizar_lista()

    busqueda.on_change = _al_escribir_busqueda
    busqueda.on_submit = _al_enviar_busqueda
    actualizar_lista()
    interfaz.page.show_dialog(dialogo)


__all__ = [
    "_get_stock_manager_cls",
    "mostrar_dialogo_formulario_producto",
    "mostrar_dialogo_gestion_productos",
    "mostrar_dialogo_historial_movimientos_stock",
]

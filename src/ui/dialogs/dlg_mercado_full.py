"""Diálogo para procesamiento de comprobantes y descuentos de Mercado Libre Full."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import flet as ft

from ...parsers.mercado_full_parser import parsear_archivo_mercado_full
from ._shared import resolve_stock_manager
from .mercado_full_helpers import (
    archivar_y_registrar_full,
    construir_dialogo_mercado_full,
    construir_fila_preview_full,
    listar_planillas_full,
)

# Compatibilidad interna
_construir_fila_preview_full = construir_fila_preview_full
_archivar_y_registrar_full = archivar_y_registrar_full
_listar_planillas_full = listar_planillas_full


def _get_stock_manager(interfaz: Any = None):
    return resolve_stock_manager(interfaz)


def mostrar_descuento_mercado_full(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Ventana para procesar comprobantes de Mercado Envíos Full (.xlsx / .xls)."""
    if not interfaz.exigir_roles("administrador", "operador", "picker"):
        return

    carpeta_full = getattr(interfaz.menu, "carpeta_mercado_full", None) or (
        getattr(interfaz.menu, "base_dir", Path(".")) / "Descuentos" / "MercadoFull"
    )
    carpeta_full.mkdir(parents=True, exist_ok=True)
    archivos_pendientes = _listar_planillas_full(interfaz, carpeta_full)

    lista_previsualizacion = ft.ListView(expand=True, spacing=4, height=260)
    resumen_texto = ft.Text(
        "Selecciona un archivo para previsualizar los productos a descontar."
        if archivos_pendientes
        else "No hay planillas de Mercado Full (.xlsx o .xls) en la carpeta Descuentos/MercadoFull.",
        size=12,
        color=interfaz.secundario,
    )

    sm = _get_stock_manager(interfaz)(interfaz.menu.ruta_excel_base)
    items_a_descontar: dict[str, int] = {}
    archivo_seleccionado: list[Path | None] = [
        archivos_pendientes[0] if archivos_pendientes else None
    ]

    def cargar_previsualizacion_archivo(arch: Path) -> None:
        items_a_descontar.clear()
        lista_previsualizacion.controls.clear()
        try:
            totales, _ = parsear_archivo_mercado_full(arch)
        except Exception as e:
            resumen_texto.value = f"Error al leer {arch.name}: {e}"
            resumen_texto.color = ft.Colors.RED_400
            interfaz.page.update()
            return

        if not totales:
            resumen_texto.value = (
                f"El archivo {arch.name} no contiene productos o columnas reconocidas."
            )
            resumen_texto.color = ft.Colors.AMBER_400
            interfaz.page.update()
            return

        items_a_descontar.update(totales)
        total_unidades = sum(totales.values())
        resumen_texto.value = (
            f"Archivo: {arch.name} | {len(totales)} productos a descontar ({total_unidades} unidades en total)."
        )
        resumen_texto.color = interfaz.texto

        for cod, cant in totales.items():
            lista_previsualizacion.controls.append(
                _construir_fila_preview_full(interfaz, cod, cant, sm.catalogo)
            )
        interfaz.page.update()

    selector_archivo = ft.Dropdown(
        label="Planilla Mercado Full (.xlsx / .xls)",
        options=[ft.dropdown.Option(arch.name) for arch in archivos_pendientes],
        value=archivos_pendientes[0].name if archivos_pendientes else None,
        expand=True,
        dense=True,
    )

    def cambiar_archivo_dropdown(_e: ft.Event) -> None:
        nombre = selector_archivo.value
        for arch in archivos_pendientes:
            if arch.name == nombre:
                archivo_seleccionado[0] = arch
                cargar_previsualizacion_archivo(arch)
                break

    selector_archivo.on_change = cambiar_archivo_dropdown
    selector_archivo.on_select = cambiar_archivo_dropdown
    if archivo_seleccionado[0] is not None:
        cargar_previsualizacion_archivo(archivo_seleccionado[0])

    def al_subir_mercado_full(guardados: list[Path]) -> None:
        nonlocal archivos_pendientes
        archivos_pendientes = _listar_planillas_full(interfaz, carpeta_full)
        for g in guardados:
            if g not in archivos_pendientes:
                archivos_pendientes.append(g)
        selector_archivo.options = [ft.dropdown.Option(arch.name) for arch in archivos_pendientes]
        ultimo = guardados[-1]
        archivo_seleccionado[0] = ultimo
        selector_archivo.value = ultimo.name
        cargar_previsualizacion_archivo(ultimo)

    async def subir_full_desde_pc(_e: ft.Event) -> None:
        await interfaz.subir_archivos_desde_pc(
            carpeta_destino=carpeta_full,
            extensiones=["xlsx", "xls"],
            titulo="Seleccionar planilla de Mercado Full (.xlsx, .xls)",
            al_terminar=al_subir_mercado_full,
        )

    async def confirmar_descuento_full(_e: ft.Event) -> None:
        if not interfaz.exigir_roles("administrador", "operador", "picker"):
            return
        if not archivo_seleccionado[0] or not items_a_descontar:
            interfaz.notificar("No hay un archivo válido con productos para descontar.")
            return

        arch = archivo_seleccionado[0]
        interfaz.page.pop_dialog()
        await interfaz.ejecutar_tarea(
            f"Descuento Mercado Full ({arch.name})",
            lambda: _archivar_y_registrar_full(
                interfaz,
                arch,
                items_a_descontar,
                lambda: _get_stock_manager(interfaz),
            ),
        )
        interfaz.actualizar_estado()
        interfaz.notificar(
            f"Se descontaron exitosamente los productos de {arch.name} para Mercado Full."
        )

    ancho_modal = (
        interfaz.ancho_adaptable(650) if hasattr(interfaz, "ancho_adaptable") else 650
    )
    dialogo = construir_dialogo_mercado_full(
        interfaz,
        ancho=ancho_modal,
        selector_archivo=selector_archivo,
        resumen_texto=resumen_texto,
        lista_previsualizacion=lista_previsualizacion,
        carpeta_full=carpeta_full,
        on_subir_pc=subir_full_desde_pc,
        on_confirmar=confirmar_descuento_full,
    )
    interfaz.page.show_dialog(dialogo)


__all__ = [
    "_archivar_y_registrar_full",
    "_construir_fila_preview_full",
    "_get_stock_manager",
    "_listar_planillas_full",
    "mostrar_descuento_mercado_full",
]

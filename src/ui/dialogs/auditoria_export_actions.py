"""Helpers de filtrado y exportación forense para el diálogo de auditoría Master."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import flet as ft

from ...core.exceptions import OrderValidationError
from ...orders.audit_exporter import (
    exportar_auditoria_forense,
    guardar_exportacion_auditoria_local,
)


def construir_barra_filtros_auditoria(
    on_change: Callable[[Any], None],
) -> tuple[ft.TextField, ft.TextField, ft.TextField, ft.Row]:
    """Construye buscador libre y campos opcionales de rango de fechas (AAAA-MM-DD)."""
    input_busqueda = ft.TextField(
        hint_text="Filtrar eventos por usuario, acción o detalle...",
        prefix_icon=ft.Icons.SEARCH,
        dense=True,
        expand=True,
        on_change=on_change,
    )
    input_desde = ft.TextField(
        label="Desde",
        hint_text="AAAA-MM-DD",
        width=130,
        dense=True,
        on_change=on_change,
    )
    input_hasta = ft.TextField(
        label="Hasta",
        hint_text="AAAA-MM-DD",
        width=130,
        dense=True,
        on_change=on_change,
    )
    fila_filtros = ft.Row(
        [input_busqueda, input_desde, input_hasta],
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    return input_busqueda, input_desde, input_hasta, fila_filtros


def _notificar_si_posible(interfaz: Any, mensaje: str) -> None:
    if hasattr(interfaz, "notificar"):
        interfaz.notificar(mensaje)


def ejecutar_exportacion_auditoria_ui(
    interfaz: Any,
    *,
    formato: str,
    texto: str = "",
    fecha_desde: str | None = None,
    fecha_hasta: str | None = None,
    data_dir: Path | None = None,
) -> Path | None:
    """Revalida rol Master, exporta auditoría filtrada y notifica resultado en la UI."""
    if not interfaz.exigir_roles("master"):
        return None

    actor = getattr(getattr(interfaz, "usuario_actual", None), "username", None) or "Auditoria"
    try:
        resultado = exportar_auditoria_forense(
            interfaz.order_store,
            exportado_por=actor,
            formato=formato,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            texto=texto,
        )
        ruta = guardar_exportacion_auditoria_local(resultado, data_dir=data_dir)
    except OrderValidationError as exc:
        _notificar_si_posible(interfaz, f"Filtro de auditoría inválido: {exc.mensaje}")
        return None
    except OSError as exc:
        _notificar_si_posible(interfaz, f"No se pudo guardar la exportación de auditoría: {exc}")
        return None

    sufijo_truncado = " (truncado al límite máximo)" if resultado.truncado else ""
    _notificar_si_posible(
        interfaz,
        f"Auditoría exportada ({resultado.formato.upper()}): "
        f"{resultado.total_registros} registro(s){sufijo_truncado} -> {ruta}",
    )
    return ruta


def construir_botones_exportacion_auditoria(
    interfaz: Any,
    *,
    obtener_filtros: Callable[[], tuple[str, str | None, str | None]],
    on_despues_exportar: Callable[[], None] | None = None,
) -> list[ft.Control]:
    """Devuelve los botones de exportación CSV y JSON para el diálogo de auditoría Master."""

    def _crear_handler(fmt: str) -> Callable[[Any], None]:
        def _handler(_ev: Any = None) -> None:
            texto, desde, hasta = obtener_filtros()
            ruta = ejecutar_exportacion_auditoria_ui(
                interfaz,
                formato=fmt,
                texto=texto,
                fecha_desde=desde,
                fecha_hasta=hasta,
            )
            if ruta is not None and on_despues_exportar is not None:
                on_despues_exportar()

        return _handler

    return [
        ft.TextButton("Exportar CSV", icon=ft.Icons.TABLE_VIEW, on_click=_crear_handler("csv")),
        ft.TextButton("Exportar JSON", icon=ft.Icons.DATA_OBJECT, on_click=_crear_handler("json")),
    ]

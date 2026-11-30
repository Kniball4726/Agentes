"""Generador de vistas, lista de pedidos y diálogo para el módulo Despacho."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..theme import ROJO
from .despacho_acciones import construir_estado_vacio_despacho
from .despacho_componentes import (
    construir_tarjeta_pedido_despachado,
    construir_tarjeta_pedido_pendiente,
)


def construir_lista_pedidos_render(
    interfaz: Any,
    filtrados: list[Any],
    mapa_bultos: dict[int, list[int]],
    *,
    solo_lectura: bool,
    vista: str,
    destacado_id: int | None,
    on_despachar_manual: Callable[[Any], None],
) -> list[ft.Control]:
    """Genera la lista de controles para los pedidos despachados o pendientes de despacho."""
    controles: list[ft.Control] = []
    if not filtrados:
        controles.append(
            construir_estado_vacio_despacho(interfaz, solo_lectura=solo_lectura, vista=vista)
        )
        return controles

    if solo_lectura or vista == "despachados":
        for p in filtrados:
            controles.append(construir_tarjeta_pedido_despachado(interfaz, p))
        return controles

    # Vista pendientes: ordenamos destacando el pedido recién escaneado al inicio
    filtrados.sort(key=lambda p: (0 if p.id == destacado_id else 1, -p.id))
    for p in filtrados:
        controles.append(
            construir_tarjeta_pedido_pendiente(
                interfaz,
                p,
                bultos_escaneados=mapa_bultos.get(p.id, []),
                on_despachar_manual=on_despachar_manual,
                destacado=(p.id == destacado_id),
            )
        )
    return controles


def construir_dialogo_modulo_despacho(
    interfaz: Any,
    *,
    vista_contenido: ft.Control,
    es_solo_lectura: bool,
    ancho_dlg: int,
    alto_dlg: int,
) -> ft.AlertDialog:
    """Construye el diálogo modal de consulta o control operativo de despacho."""
    titulo = (
        "Despacho · Pedidos Despachados (Solo Lectura)"
        if es_solo_lectura
        else "Módulo Despacho · Control QR y Bultos"
    )
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.LOCAL_SHIPPING, color=ROJO),
                ft.Text(
                    titulo,
                    weight=ft.FontWeight.BOLD,
                    size=16,
                    expand=True,
                    max_lines=2,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            spacing=8,
        ),
        content=ft.Container(width=ancho_dlg, height=alto_dlg, content=vista_contenido),
        actions=[interfaz.boton_dialogo("Cerrar", lambda _e: interfaz.page.pop_dialog())],
    )


__all__ = [
    "construir_lista_pedidos_render",
    "construir_dialogo_modulo_despacho",
]

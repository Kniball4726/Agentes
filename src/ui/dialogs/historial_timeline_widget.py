"""Widget compacto de línea de tiempo cronológica de eventos OMS para detalle de pedido."""

from __future__ import annotations

from typing import Any

import flet as ft


def _color_estado(estado: str) -> str:
    est = (estado or "").strip().lower()
    if est in ("entregado", "armado"):
        return ft.Colors.GREEN_500
    if est == "despachado":
        return ft.Colors.BLUE_400
    if est == "reservado":
        return ft.Colors.AMBER_500
    if est in ("anulado", "devuelto"):
        return ft.Colors.RED_400
    return ft.Colors.GREY_400


def construir_linea_tiempo_pedido(interfaz: Any, pedido_id: int) -> ft.Container:
    """Construye una lista compacta de eventos OMS registrados para `pedido_id`."""
    store = getattr(interfaz, "order_store", None)
    eventos: list[dict[str, Any]] = []
    if store is not None and hasattr(store, "listar_eventos_pedido"):
        eventos = store.listar_eventos_pedido(pedido_id, limit=30)

    if not eventos:
        return ft.Container(
            bgcolor=interfaz.fondo if interfaz.modo_oscuro else ft.Colors.WHITE,
            border=ft.Border.all(1, interfaz.borde),
            border_radius=8,
            padding=8,
            content=ft.Text(
                "Sin eventos OMS registrados aún (pedido previo a la migración v6).",
                size=11,
                color=interfaz.secundario,
            ),
        )

    filas: list[ft.Control] = []
    for ev in eventos:
        est_ant = str(ev.get("estado_anterior") or "")
        est_nvo = str(ev.get("estado_nuevo") or "")
        flecha = f"{est_ant} → {est_nvo}" if est_ant else est_nvo
        fecha = str(ev.get("created_at") or "")[:16]
        usuario = str(ev.get("usuario") or "Sistema")
        motivo = str(ev.get("motivo") or "").strip()
        detalle = f"{ev['tipo_evento']} ({flecha}) · {usuario}" + (f" · {motivo}" if motivo else "")
        filas.append(
            ft.Row(
                [
                    ft.Icon(ft.Icons.CIRCLE, size=8, color=_color_estado(est_nvo)),
                    ft.Text(fecha, size=10, color=interfaz.secundario, width=102),
                    ft.Text(detalle, size=11, color=interfaz.texto, expand=True),
                ],
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )

    return ft.Container(
        bgcolor=interfaz.fondo if interfaz.modo_oscuro else ft.Colors.WHITE,
        border=ft.Border.all(1, interfaz.borde),
        border_radius=8,
        padding=8,
        height=115,
        content=ft.ListView(controls=filas, spacing=4),
    )


__all__ = ["construir_linea_tiempo_pedido"]

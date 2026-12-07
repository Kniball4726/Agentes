"""Diálogo modal compacto para revisar y resolver compensaciones cross-DB pendientes (Admin/Master)."""

from __future__ import annotations

from typing import Any

import flet as ft

from ..theme import ROJO
from ._shared import resolve_stock_manager


def mostrar_compensaciones_pendientes(interfaz: Any, _evento: Any = None) -> None:
    """Muestra la cola de compensaciones cross-DB pendientes exclusivamente a administrador y master."""
    if not interfaz.exigir_roles("administrador", "master"):
        return

    rol = interfaz.usuario_actual.role if interfaz.usuario_actual else ""
    usuario = interfaz.usuario_actual.username if interfaz.usuario_actual else "Sistema"
    lista = ft.ListView(expand=True, spacing=8)

    def _refrescar() -> None:
        lista.controls.clear()
        comps = interfaz.order_store.listar_compensaciones_pendientes(estado="pendiente", limit=50)
        if not comps:
            lista.controls.append(
                ft.Text(
                    "🟢 No hay compensaciones pendientes de reconciliación entre Stock y Pedidos.",
                    size=12,
                    color=interfaz.secundario,
                )
            )
        else:
            for comp in comps:
                cid = comp["id"]
                items_txt = ", ".join(f"{k} x{v}" for k, v in comp["items"].items()) or "Sin ítems"

                def _marcar_resuelta(_ev: Any, comp_id: int = cid) -> None:
                    try:
                        interfaz.order_store.marcar_compensacion_resuelta(
                            comp_id,
                            usuario=usuario,
                            nota_resolucion=f"Resuelta desde panel ({rol})",
                        )
                        interfaz.notificar(f"Compensación #{comp_id} marcada como resuelta.")
                    except Exception as exc:
                        interfaz.notificar(f"Error al resolver compensación #{comp_id}: {exc}")
                    _refrescar()

                def _reintentar(_ev: Any, comp_id: int = cid) -> None:
                    try:
                        sm = resolve_stock_manager(interfaz)(interfaz.menu.ruta_excel_base)
                        interfaz.order_store.reintentar_compensacion_pendiente(comp_id, sm, usuario=usuario)
                        interfaz.notificar(f"Compensación #{comp_id} reintentada y resuelta.")
                    except Exception as exc:
                        interfaz.notificar(f"Error al reintentar compensación #{comp_id}: {exc}")
                    _refrescar()

                acciones_fila: list[ft.Control] = [
                    ft.TextButton("Marcar resuelta", icon=ft.Icons.CHECK_CIRCLE_OUTLINE, on_click=_marcar_resuelta)
                ]
                if rol == "administrador":
                    acciones_fila.insert(
                        0,
                        ft.Button(
                            "Reintentar ajuste",
                            icon=ft.Icons.REPLAY,
                            bgcolor=ROJO,
                            color=ft.Colors.WHITE,
                            on_click=_reintentar,
                        ),
                    )

                lista.controls.append(
                    ft.Container(
                        bgcolor=interfaz.fondo_acento if interfaz.modo_oscuro else ft.Colors.GREY_100,
                        border=ft.Border.all(1, interfaz.borde),
                        border_radius=8,
                        padding=10,
                        content=ft.Column(
                            [
                                ft.Text(
                                    f"#{cid} · {comp['tipo_operacion']} · Remito {comp['nota_pedido']}",
                                    size=12,
                                    weight=ft.FontWeight.BOLD,
                                    color=interfaz.texto,
                                ),
                                ft.Text(f"SKUs: {items_txt}", size=11, color=interfaz.texto),
                                ft.Text(f"Error original: {comp['error_detalle'][:180]}", size=11, color=ft.Colors.AMBER_500),
                                ft.Row(acciones_fila, spacing=8, wrap=True),
                            ],
                            spacing=4,
                        ),
                    )
                )
        interfaz.page.update()

    _refrescar()
    dialogo = ft.AlertDialog(
        title=ft.Row(
            [
                ft.Icon(ft.Icons.SYNC_PROBLEM, color=ROJO),
                ft.Text("Compensaciones Cross-DB Pendientes", weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Container(width=620, height=360, content=lista),
        actions=[interfaz.boton_dialogo("Cerrar", lambda _e: interfaz.page.pop_dialog())],
    )
    interfaz.page.show_dialog(dialogo)


__all__ = ["mostrar_compensaciones_pendientes"]

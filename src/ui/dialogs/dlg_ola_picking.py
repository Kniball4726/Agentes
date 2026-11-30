"""Diálogo modal interactivo para la visualización y ejecución de Ola de Picking (Wave Picking)."""

from __future__ import annotations

from typing import Any
import flet as ft

from ...orders.picking_wave import consolidar_ola_picking, crear_y_reservar_ola_picking
from .ola_picking_views import (
    construir_dialogo_ola_picking,
    construir_tarjeta_item_ola,
)


def mostrar_dialogo_ola_picking(
    interfaz: Any,
    pedidos: list[Any] | None = None,
) -> None:
    """Abre el diálogo de Ola de Picking consolidada por pasillos/estanterías."""
    if not interfaz.exigir_roles("picker", "operador", "administrador"):
        return

    order_store = getattr(interfaz, "order_store", None)
    if order_store is None:
        interfaz.notificar("El módulo de pedidos no está inicializado.")
        return

    pedidos_target = pedidos
    if pedidos_target is None:
        try:
            pedidos_target = order_store.listar_pedidos_pendientes_cierre()
        except Exception:
            pedidos_target = []

    if not pedidos_target:
        interfaz.notificar("No hay pedidos activos para agrupar en ola de picking.")
        return

    product_store = None
    if hasattr(interfaz, "stock_manager") and hasattr(interfaz.stock_manager, "product_store"):
        product_store = interfaz.stock_manager.product_store

    items_ola = consolidar_ola_picking(order_store, pedidos_target, product_store=product_store)

    if not items_ola:
        interfaz.notificar("Los pedidos seleccionados no contienen artículos para recolectar.")
        return

    total_unidades = sum(it["total_unidades"] for it in items_ola)
    total_pedidos = len(pedidos_target)

    lista_controles: list[ft.Control] = [
        construir_tarjeta_item_ola(interfaz, it) for it in items_ola
    ]

    acciones: list[ft.Control] = []
    if product_store is not None and hasattr(product_store, "reservar_stock"):

        def _reservar_ola(_e: ft.Event) -> None:
            usuario_actual = str(
                getattr(interfaz, "usuario_actual", "")
                or getattr(interfaz, "username", "")
                or "operario"
            ).strip()
            try:
                res = crear_y_reservar_ola_picking(
                    order_store,
                    pedidos_target,
                    product_store,
                    usuario=usuario_actual,
                )
                total_res = int(res.get("reserva", {}).get("total_unidades_reservadas", 0))
                interfaz.notificar(
                    f"Stock reservado para ola {res['referencia_id']} ({total_res} u.)."
                )
                interfaz.page.pop_dialog()
            except Exception as exc:
                interfaz.notificar(f"No se pudo reservar la ola: {exc}")

        acciones.append(ft.Button("Reservar Stock de la Ola", on_click=_reservar_ola))
    acciones.append(ft.TextButton("Cerrar", on_click=lambda _: interfaz.page.pop_dialog()))

    ancho_dlg = interfaz.ancho_adaptable(540) if hasattr(interfaz, "ancho_adaptable") else 540
    alto_dlg = interfaz.alto_adaptable(380) if hasattr(interfaz, "alto_adaptable") else 380
    dialogo = construir_dialogo_ola_picking(
        interfaz,
        ancho_dlg=ancho_dlg,
        alto_dlg=alto_dlg,
        total_pedidos=total_pedidos,
        total_skus=len(items_ola),
        total_unidades=total_unidades,
        lista_controles=lista_controles,
        acciones=acciones,
    )
    interfaz.page.show_dialog(dialogo)


__all__ = ["mostrar_dialogo_ola_picking"]

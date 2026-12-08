"""Diálogo modular de Cola de Backorders FIFO (filtros, prioridad y liberación manual)."""

from __future__ import annotations

from typing import Any

import flet as ft

from ...core.backorder_allocator import asignar_backorders_fifo_por_ingreso
from ..theme import ROJO
from ._shared import resolve_stock_manager
from .dlg_aviso_cliente_oms import mostrar_aviso_cliente_oms


def _color_prioridad(prioridad: str) -> str:
    p = (prioridad or "normal").strip().lower()
    if p == "urgente":
        return ft.Colors.RED_500
    if p == "alta":
        return ft.Colors.AMBER_600
    return ft.Colors.BLUE_GREY_400


def mostrar_backorders_pendientes(interfaz: Any, _evento: Any = None) -> None:
    """Muestra la cola FIFO de backorders filtrable con acciones de gestión según SoD."""
    if not interfaz.exigir_roles("administrador", "operador", "picker", "consulta"):
        return

    rol = interfaz.usuario_actual.role if interfaz.usuario_actual else "consulta"
    usuario = interfaz.usuario_actual.username if interfaz.usuario_actual else "Sistema"
    es_admin = rol == "administrador"

    campo_filtro = ft.TextField(
        hint_text="Filtrar por SKU, remito o cliente...",
        dense=True,
        expand=True,
    )
    lista = ft.ListView(expand=True, spacing=8)

    def _refrescar(_ev: Any = None) -> None:
        lista.controls.clear()
        q = (campo_filtro.value or "").strip().casefold()
        backorders = interfaz.order_store.listar_backorders(solo_activos=True, limit=100)
        if q:
            backorders = [
                b
                for b in backorders
                if q in b["product_code"].casefold()
                or q in b["nota_pedido"].casefold()
                or q in b["cliente"].casefold()
                or q in b["descripcion"].casefold()
            ]

        if not backorders:
            lista.controls.append(
                ft.Text(
                    "🟢 No hay backorders activos que coincidan con el filtro.",
                    size=12,
                    color=interfaz.secundario,
                )
            )
            interfaz.page.update()
            return

        for bo in backorders:
            bo_id = bo["id"]
            sku = bo["product_code"]
            pend = bo["cantidad_pendiente"]

            def _cambiar_prio(_e: Any, bid: int = bo_id, nueva: str = "urgente") -> None:
                try:
                    interfaz.order_store.actualizar_backorder(
                        bid,
                        prioridad=nueva,
                        usuario=usuario,
                        rol=rol,
                    )
                    interfaz.notificar(f"Backorder #{bid} actualizado a prioridad {nueva.upper()}.")
                except Exception as exc:
                    interfaz.notificar(f"Error al actualizar prioridad: {exc}")
                _refrescar()

            def _liberar_fifo(_e: Any, codigo_sku: str = sku, cant_pend: int = pend) -> None:
                try:
                    sm = resolve_stock_manager(interfaz)(interfaz.menu.ruta_excel_base)
                    p_store = getattr(sm, "product_store", None)
                    res = asignar_backorders_fifo_por_ingreso(
                        order_store=interfaz.order_store,
                        items_ingresados={codigo_sku: cant_pend},
                        product_store=p_store,
                        usuario=usuario,
                        rol=rol,
                    )
                    asig = res.get("total_unidades_asignadas", 0)
                    interfaz.notificar(
                        f"Asignación FIFO para {codigo_sku}: {asig} unidad(es) asignadas."
                        if asig
                        else f"Sin stock disponible neto para asignar {codigo_sku}."
                    )
                except Exception as exc:
                    interfaz.notificar(f"Error en asignación FIFO: {exc}")
                _refrescar()

            acciones_admin: list[ft.Control] = []
            if rol in ("administrador", "operador"):
                def _abrir_aviso(_e: Any, pid: int = bo["pedido_id"]) -> None:
                    ped_obj = interfaz.order_store.obtener_pedido_por_id(pid)
                    if ped_obj is not None:
                        interfaz.page.pop_dialog()
                        mostrar_aviso_cliente_oms(interfaz, ped_obj, tipo_inicial="backorder")

                acciones_admin.append(
                    ft.TextButton(
                        "Aviso Cliente",
                        icon=ft.Icons.MARK_CHAT_READ,
                        on_click=_abrir_aviso,
                    )
                )
            if es_admin:
                sig_prio = "urgente" if bo["prioridad"] != "urgente" else "normal"
                acciones_admin.extend([
                    ft.TextButton(
                        f"Pasar a {sig_prio.upper()}",
                        icon=ft.Icons.PRIORITY_HIGH,
                        on_click=lambda _e, bid=bo_id, np=sig_prio: _cambiar_prio(_e, bid, np),
                    ),
                    ft.Button(
                        "Asignar FIFO ahora",
                        icon=ft.Icons.BOLT,
                        bgcolor=ROJO,
                        color=ft.Colors.WHITE,
                        on_click=_liberar_fifo,
                    ),
                ])

            eta_txt = f" · ETA: {bo['eta_estimada']}" if bo["eta_estimada"] else ""
            lista.controls.append(
                ft.Container(
                    bgcolor=interfaz.fondo_acento if interfaz.modo_oscuro else ft.Colors.GREY_100,
                    border=ft.Border.all(1, interfaz.borde),
                    border_radius=8,
                    padding=10,
                    content=ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Container(
                                        bgcolor=_color_prioridad(bo["prioridad"]),
                                        border_radius=4,
                                        padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                                        content=ft.Text(
                                            bo["prioridad"].upper(),
                                            size=9,
                                            weight=ft.FontWeight.BOLD,
                                            color=ft.Colors.WHITE,
                                        ),
                                    ),
                                    ft.Text(
                                        f"#{bo['nota_pedido']} · {bo['cliente']}",
                                        size=12,
                                        weight=ft.FontWeight.BOLD,
                                        color=interfaz.texto,
                                        expand=True,
                                    ),
                                    ft.Text(bo["created_at"][:16], size=10, color=interfaz.secundario),
                                ],
                                spacing=6,
                            ),
                            ft.Text(
                                f"SKU [{sku}] {bo['descripcion']} → Pendiente: {pend} un. "
                                f"(Asignadas: {bo['cantidad_asignada']}){eta_txt}",
                                size=11,
                                color=interfaz.texto,
                            ),
                            *(
                                [ft.Row(acciones_admin, spacing=8, wrap=True)]
                                if acciones_admin
                                else []
                            ),
                        ],
                        spacing=4,
                    ),
                )
            )
        interfaz.page.update()

    campo_filtro.on_change = _refrescar
    _refrescar()

    dialogo = ft.AlertDialog(
        title=ft.Row(
            [
                ft.Icon(ft.Icons.HOURGLASS_TOP, color=ROJO),
                ft.Text("Cola de Backorders (Orden FIFO)", weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=640,
            height=410,
            content=ft.Column([campo_filtro, lista], spacing=8, expand=True),
        ),
        actions=[interfaz.boton_dialogo("Cerrar", lambda _e: interfaz.page.pop_dialog())],
    )
    interfaz.page.show_dialog(dialogo)


__all__ = ["mostrar_backorders_pendientes"]

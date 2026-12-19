"""Modales de confirmación operativa para el módulo de Despacho."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ...orders import Pedido
from ..design import boton_cancelar, boton_primario
from ..theme import ROJO


def abrir_modal_confirmar_despacho_manual(
    interfaz: Any,
    pedido: Pedido,
    on_confirmado: Callable[[bool, str], None],
) -> None:
    """Abre un diálogo modal para confirmar la cantidad exacta de bultos antes de despachar manualmente."""
    if not interfaz.exigir_roles("despachador"):
        return

    campo_bultos = ft.TextField(
        label="Cantidad de bultos verificados físicamente *",
        hint_text=f"Ingrese la cantidad de bultos (esperados: {pedido.bultos})",
        value="",
        keyboard_type=ft.KeyboardType.NUMBER,
        autofocus=True,
        prefix_icon=ft.Icons.INVENTORY_2,
    )
    txt_error = ft.Text("", size=12, color=ft.Colors.RED_400)

    def _confirmar(_e: ft.Event | None = None) -> None:
        if not interfaz.exigir_roles("despachador"):
            return
        raw_val = (campo_bultos.value or "").strip()
        if not raw_val.isdigit():
            txt_error.value = "Ingrese un número entero válido de bultos."
            interfaz.page.update()
            return
        cant = int(raw_val)
        usuario_nom = (
            interfaz.usuario_actual.nombre_identificador
            if interfaz.usuario_actual
            else "Despachador"
        )
        ok, msg, _ped_upd = interfaz.order_store.despachar_pedido_manual(
            pedido_id=pedido.id,
            cantidad_bultos=cant,
            usuario=usuario_nom,
            rol="despachador",
        )
        if not ok:
            txt_error.value = msg
            interfaz.page.update()
            return

        try:
            interfaz.page.pop_dialog()
        except Exception:
            pass
        on_confirmado(True, msg)

    campo_bultos.on_submit = _confirmar

    dlg = ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.LOCAL_SHIPPING, color=ROJO),
                ft.Text(f"Confirmar despacho · Remito #{pedido.nota_pedido}", weight=ft.FontWeight.BOLD, size=15),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=440,
            content=ft.Column(
                [
                    ft.Text(f"Cliente: {pedido.cliente}", size=13, weight=ft.FontWeight.BOLD, color=interfaz.texto),
                    ft.Text(
                        f"Logística: {pedido.logistica} · Bultos registrados en remito: {pedido.bultos}",
                        size=12,
                        color=interfaz.secundario,
                    ),
                    ft.Divider(height=8),
                    campo_bultos,
                    txt_error,
                    ft.Text(
                        "Al confirmar, el estado del pedido pasará a DESPACHADO con tu usuario y horario actual.",
                        size=11,
                        color=interfaz.secundario,
                    ),
                ],
                tight=True,
                spacing=8,
            ),
        ),
        actions=[
            boton_cancelar("Cancelar", lambda _e: interfaz.page.pop_dialog()),
            boton_primario("Confirmar Despacho", _confirmar, icono=ft.Icons.CHECK_CIRCLE),
        ],
    )
    interfaz.page.show_dialog(dlg)

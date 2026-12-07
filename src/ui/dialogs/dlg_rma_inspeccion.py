"""Diálogo modular de inspección de devoluciones RMA (vendible vs. cuarentena/merma)."""

from __future__ import annotations

from typing import Any

import flet as ft

from ...orders import Pedido
from ..theme import ROJO
from ._shared import resolve_stock_manager


def _parse_int_nonneg(raw: str | None) -> int:
    try:
        return max(0, int((raw or "0").strip() or "0"))
    except ValueError:
        return 0


def mostrar_inspeccion_rma(interfaz: Any, ped: Pedido) -> None:
    """Abre el formulario de inspección RMA por línea exclusivo para el rol administrador."""
    if not interfaz.exigir_roles("administrador"):
        return

    store = getattr(interfaz, "order_store", None)
    if store is None or not hasattr(store, "obtener_lineas_pedido"):
        interfaz.notificar("El almacén de pedidos no soporta inspección RMA.")
        return

    lineas = store.obtener_lineas_pedido(ped.id)
    if not lineas:
        interfaz.notificar("El pedido no posee líneas registradas para inspeccionar.")
        return

    motivo_input = ft.TextField(
        label="Motivo de la devolución RMA *",
        hint_text="ej: Caja golpeada en transporte / cliente rechazó bulto",
        multiline=True,
        min_lines=2,
        max_lines=3,
    )
    ubic_cuar_input = ft.TextField(
        label="Ubicación destino Cuarentena",
        value="CUARENTENA",
        dense=True,
        width=200,
    )
    mensaje_error = ft.Text("", color=ft.Colors.RED_400, size=12)

    campos_por_linea: list[tuple[dict[str, Any], ft.TextField, ft.TextField, ft.TextField]] = []
    filas_ui: list[ft.Control] = []

    for ln in lineas:
        desp = int(ln.get("cantidad_despachada", 0) or 0)
        max_ret = desp if desp > 0 else max(0, int(ln["cantidad_solicitada"]) - int(ln["cantidad_cancelada"]))
        if max_ret <= 0:
            continue
        f_vend = ft.TextField(label="Vendible", value="0", width=90, dense=True, keyboard_type=ft.KeyboardType.NUMBER)
        f_cuar = ft.TextField(label="Cuarentena", value="0", width=95, dense=True, keyboard_type=ft.KeyboardType.NUMBER)
        f_merm = ft.TextField(label="Merma", value="0", width=85, dense=True, keyboard_type=ft.KeyboardType.NUMBER)
        campos_por_linea.append((ln, f_vend, f_cuar, f_merm))
        filas_ui.append(
            ft.Container(
                padding=8,
                border=ft.Border.all(1, interfaz.borde),
                border_radius=8,
                content=ft.Column(
                    [
                        ft.Text(
                            f"[{ln['codigo']}] {ln['descripcion']} (Máx. retornable: {max_ret} un.)",
                            size=12,
                            weight=ft.FontWeight.BOLD,
                            color=interfaz.texto,
                        ),
                        ft.Row([f_vend, f_cuar, f_merm], spacing=8),
                    ],
                    spacing=6,
                ),
            )
        )

    def _confirmar_rma(_e: Any) -> None:
        motivo_val = (motivo_input.value or "").strip()
        if not motivo_val:
            mensaje_error.value = "Debes ingresar el motivo de la devolución RMA."
            interfaz.page.update()
            return

        payload_items: list[dict[str, Any]] = []
        for ln, f_vend, f_cuar, f_merm in campos_por_linea:
            cv = _parse_int_nonneg(f_vend.value)
            cc = _parse_int_nonneg(f_cuar.value)
            cm = _parse_int_nonneg(f_merm.value)
            if cv + cc + cm > 0:
                payload_items.append(
                    {
                        "pedido_item_id": int(ln["id"]),
                        "cantidad_vendible": cv,
                        "cantidad_cuarentena": cc,
                        "cantidad_merma": cm,
                    }
                )

        if not payload_items:
            mensaje_error.value = "Ingresa al menos 1 unidad en Vendible, Cuarentena o Merma."
            interfaz.page.update()
            return

        try:
            sm_cls = resolve_stock_manager(interfaz)
            stock_mgr = (
                sm_cls(ruta_excel_base=interfaz.menu.ruta_excel_base)
                if getattr(interfaz, "menu", None) and getattr(interfaz.menu, "ruta_excel_base", None)
                else None
            )
            p_store = getattr(stock_mgr, "product_store", None) or getattr(interfaz, "product_store", None)
            usr = getattr(interfaz, "usuario_actual", None)
            res = store.registrar_inspeccion_rma(
                ped.id,
                payload_items,
                motivo=motivo_val,
                usuario=getattr(usr, "username", "administrador") if usr else "administrador",
                rol=getattr(usr, "role", "administrador") if usr else "administrador",
                ubicacion_cuarentena=(ubic_cuar_input.value or "CUARENTENA").strip(),
                stock_mgr=stock_mgr,
                product_store=p_store,
            )
            interfaz.page.pop_dialog()
            if hasattr(interfaz, "actualizar_listas"):
                interfaz.actualizar_listas()
            interfaz.notificar(
                f"RMA #{ped.nota_pedido} registrado: +{res['total_vendible']} vendible, "
                f"{res['total_cuarentena']} cuarentena, {res['total_merma']} merma."
            )
        except Exception as exc:
            mensaje_error.value = str(exc)
            interfaz.page.update()

    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.ASSIGNMENT_RETURN, color=ROJO),
                ft.Text(f"Inspección RMA · Remito #{ped.nota_pedido}", weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=580,
            height=410,
            content=ft.Column(
                [
                    ft.Text(
                        "Clasifica las unidades recibidas: Vendible suma al stock comercial; "
                        "Cuarentena se aísla sin inflar stock vendible; Merma registra descarte.",
                        size=11,
                        color=interfaz.secundario,
                    ),
                    ft.Row([ubic_cuar_input], spacing=8),
                    ft.ListView(controls=filas_ui, expand=True, spacing=8),
                    motivo_input,
                    mensaje_error,
                ],
                spacing=8,
                expand=True,
            ),
        ),
        actions=[
            ft.Button("Confirmar Inspección RMA", icon=ft.Icons.CHECK_CIRCLE, bgcolor=ROJO, color=ft.Colors.WHITE, on_click=_confirmar_rma),
            interfaz.boton_dialogo("Cancelar", lambda _e: interfaz.page.pop_dialog()),
        ],
    )
    interfaz.page.show_dialog(dialogo)


__all__ = ["mostrar_inspeccion_rma"]

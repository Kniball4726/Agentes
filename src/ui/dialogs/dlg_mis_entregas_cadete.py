"""Panel y diálogo Web operativo del rol `cadete`: mis entregas asignadas, aceptación QR y mapa GPS."""

from __future__ import annotations

import uuid
from typing import Any, Callable

import flet as ft

from ...core.exceptions import OrderStoreError
from ..design import boton_cancelar, boton_primario
from ..theme import ROJO
from .reparto_cadete_views import construir_tarjeta_parada_cadete


def construir_vista_mis_entregas_cadete(
    interfaz: Any,
    *,
    modo_dialogo: bool = False,
) -> tuple[ft.Control, Callable[[], None]]:
    """Construye la vista operativa exclusiva de `cadete` mostrando solo sus paradas asignadas."""
    usuario_actual = getattr(interfaz, "usuario_actual", None)
    username = str(getattr(usuario_actual, "username", "") or "").strip()

    campo_qr = ft.TextField(
        label="Escanear QR o ingresar remito asignado",
        hint_text="REMITO:12345 o número de remito...",
        dense=True,
        expand=True,
        prefix_icon=ft.Icons.QR_CODE_SCANNER,
    )
    txt_estado = ft.Text(
        "Solo visualizás tus pedidos asignados (Domicilio / Transporte). "
        "Para confirmar entregas con GPS abrí el Mapa de Reparto.",
        size=12,
        color=interfaz.secundario,
    )
    kpi_pend = ft.Text("0", size=20, weight=ft.FontWeight.BOLD, color=ft.Colors.AMBER_600)
    kpi_rep = ft.Text("0", size=20, weight=ft.FontWeight.BOLD, color=ft.Colors.BLUE_500)
    lista_pendientes = ft.ListView(spacing=6, height=190)
    lista_en_reparto = ft.ListView(spacing=6, height=220)

    def _abrir_mapa(_e: Any = None) -> None:
        fn = getattr(interfaz, "mostrar_mapa_clientes", None)
        if callable(fn):
            fn()

    def _aceptar_ids(pedido_ids: list[int] | None = None, codigos: list[str] | None = None) -> None:
        order_store = getattr(interfaz, "order_store", None)
        if order_store is None or not username:
            return
        tx_id = f"web-acep-{uuid.uuid4().hex[:12]}"
        try:
            res = order_store.aceptar_lote_reparto(
                cadete_username=username,
                pedido_ids=pedido_ids or [],
                codigos_o_remitos=codigos or [],
                client_tx_id=tx_id,
                rol="cadete",
            )
            n_ok = len(res.get("aceptados", []))
            rech = res.get("rechazados", [])
            if n_ok > 0:
                txt_estado.value = f"{n_ok} pedido(s) aceptado(s) en tu reparto activo."
            elif rech:
                txt_estado.value = str(rech[0].get("motivo", "No se pudo aceptar el pedido."))
            else:
                txt_estado.value = "El pedido ya figuraba en tu reparto."
        except (OrderStoreError, PermissionError) as exc:
            txt_estado.value = str(exc)
        _refrescar()

    def _procesar_qr(_e: Any = None) -> None:
        raw = (campo_qr.value or "").strip()
        if not raw:
            return
        campo_qr.value = ""
        _aceptar_ids(codigos=[raw])

    def _refrescar(_e: Any = None) -> None:
        order_store = getattr(interfaz, "order_store", None)
        if order_store is None or not username:
            return
        filas = order_store.listar_asignaciones_reparto(
            cadete_username=username,
            estados=("pendiente_aceptacion", "aceptado"),
            limit=200,
        )
        pend = [f for f in filas if f.get("estado_asignacion") == "pendiente_aceptacion"]
        activos = [f for f in filas if f.get("estado_asignacion") == "aceptado"]
        kpi_pend.value = str(len(pend))
        kpi_rep.value = str(len(activos))

        lista_pendientes.controls = [
            construir_tarjeta_parada_cadete(
                interfaz,
                it,
                on_aceptar=lambda pid: _aceptar_ids(pedido_ids=[pid]),
                on_abrir_mapa=_abrir_mapa,
            )
            for it in pend
        ] or [ft.Text("No tenés pedidos pendientes de aceptación.", size=12, color=interfaz.secundario)]

        lista_en_reparto.controls = [
            construir_tarjeta_parada_cadete(
                interfaz,
                it,
                on_aceptar=None,
                on_abrir_mapa=_abrir_mapa,
            )
            for it in activos
        ] or [ft.Text("Todavía no tenés paradas en reparto activo.", size=12, color=interfaz.secundario)]

        if getattr(interfaz, "page", None):
            try:
                interfaz.page.update()
            except Exception:
                pass

    campo_qr.on_submit = _procesar_qr

    resumen_row = ft.Row(
        [
            ft.Container(
                content=ft.Column([ft.Text("Pendientes QR", size=11, color=interfaz.secundario), kpi_pend], spacing=2),
                padding=10,
                border_radius=10,
                border=ft.Border.all(1, interfaz.borde),
                bgcolor=interfaz.superficie,
                expand=True,
            ),
            ft.Container(
                content=ft.Column([ft.Text("En Reparto", size=11, color=interfaz.secundario), kpi_rep], spacing=2),
                padding=10,
                border_radius=10,
                border=ft.Border.all(1, interfaz.borde),
                bgcolor=interfaz.superficie,
                expand=True,
            ),
            boton_primario("Abrir Mapa GPS", _abrir_mapa, icono=ft.Icons.MAP),
        ],
        spacing=8,
        wrap=True,
    )

    contenido = ft.Column(
        [
            resumen_row,
            ft.Row(
                [
                    campo_qr,
                    ft.Button(
                        content="Aceptar QR",
                        icon=ft.Icons.QR_CODE_SCANNER,
                        bgcolor=ROJO,
                        color=ft.Colors.WHITE,
                        height=44,
                        on_click=_procesar_qr,
                    ),
                    ft.IconButton(ft.Icons.REFRESH, tooltip="Actualizar", on_click=_refrescar),
                ],
                spacing=8,
            ),
            txt_estado,
            ft.Text("Pendientes de aceptación", size=13, weight=ft.FontWeight.BOLD, color=interfaz.texto),
            lista_pendientes,
            ft.Divider(height=10),
            ft.Text("En reparto activo (confirmá entrega por GPS en el Mapa)", size=13, weight=ft.FontWeight.BOLD, color=interfaz.texto),
            lista_en_reparto,
        ],
        spacing=8,
        scroll=ft.ScrollMode.AUTO,
        expand=not modo_dialogo,
    )
    _refrescar()

    contenedor = ft.Container(
        expand=not modo_dialogo,
        bgcolor=interfaz.superficie if not modo_dialogo else None,
        border=ft.Border.all(1, interfaz.borde) if not modo_dialogo else None,
        border_radius=14 if not modo_dialogo else 0,
        padding=16 if not modo_dialogo else 0,
        content=contenido,
    )
    return contenedor, _refrescar


def mostrar_mis_entregas_cadete(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Abre el diálogo modal de entregas asignadas (exclusivo rol `cadete`)."""
    if not interfaz.exigir_roles("cadete"):
        return
    vista, refrescar = construir_vista_mis_entregas_cadete(interfaz, modo_dialogo=True)
    dlg = ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.DELIVERY_DINING, color=ROJO),
                ft.Text("Mis Entregas Asignadas", weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Container(width=720, height=520, content=vista),
        actions=[
            boton_cancelar("Actualizar", lambda _e: refrescar(), icono=ft.Icons.REFRESH),
            boton_cancelar("Cerrar", lambda _e: interfaz.page.pop_dialog()),
        ],
    )
    interfaz.page.show_dialog(dlg)


__all__ = [
    "construir_vista_mis_entregas_cadete",
    "mostrar_mis_entregas_cadete",
]

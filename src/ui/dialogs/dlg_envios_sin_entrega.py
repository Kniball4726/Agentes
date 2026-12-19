"""Bandeja Flet de envíos despachados sin confirmación de entrega (feature 016)."""

from __future__ import annotations

import os
from typing import Any

import flet as ft

from ...orders import leer_umbrales_sin_entrega
from ..theme import ROJO
from .envios_sin_entrega_views import construir_dialogo_demora, construir_tarjeta

VARIABLE_KILL_SWITCH = "STOCKAGENT_UI_ENVIOS_SIN_ENTREGA"
_ROLES_VER_PEDIDO = ("administrador", "logistica", "operador", "consulta")


def envios_sin_entrega_habilitado() -> bool:
    """Kill switch de la bandeja: cualquier valor tipo `0/false/no/off` la deshabilita."""
    valor = os.environ.get(VARIABLE_KILL_SWITCH, "1").strip().lower()
    return valor not in ("0", "false", "no", "off")


def _umbrales_actuales() -> dict[str, int]:
    try:
        from ...integrations.email_sender import obtener_config_email

        cfg = obtener_config_email().get("alertas", {})
    except Exception:
        cfg = {}
    umbrales = leer_umbrales_sin_entrega(cfg)
    return {"alerta": umbrales.alerta, "critico": umbrales.critico}


def _abrir_recordatorio(interfaz: Any, fila: dict[str, Any]) -> None:
    """Abre el borrador de `recordatorio_entrega` sin enviar nada automáticamente."""
    from .dlg_aviso_cliente_oms import mostrar_aviso_cliente_oms

    pedido = {
        "id": int(fila.get("pedido_id", 0) or 0),
        "nota_pedido": str(fila.get("nota_pedido", "")),
        "cliente": str(fila.get("cliente", "")),
        "logistica": str(fila.get("logistica", "")),
        "bultos": int(fila.get("bultos", 1) or 1),
    }
    mostrar_aviso_cliente_oms(interfaz, pedido, tipo_inicial="recordatorio_entrega")


def _ver_pedido(interfaz: Any, store: Any, fila: dict[str, Any]) -> None:
    """Abre el detalle del pedido relacionado con el envío (1-clic)."""
    pedido = None
    obtener = getattr(store, "obtener_pedido_por_id", None)
    if callable(obtener):
        try:
            pedido = obtener(int(fila.get("pedido_id", 0) or 0))
        except Exception:
            pedido = None
    if pedido is None:
        interfaz.notificar("No se pudo abrir el pedido asociado al envío.")
        return
    interfaz.mostrar_detalle_pedido_modal(pedido)


def _acciones_fila(
    interfaz: Any,
    store: Any,
    fila: dict[str, Any],
    *,
    usuario: str,
    rol: str,
    puede_accionar: bool,
    puede_demora: bool,
    al_recargar: Any,
) -> list[ft.Control]:
    """Compone las acciones disponibles según rol SoD."""
    acciones: list[ft.Control] = []
    detalle_modal = getattr(interfaz, "mostrar_detalle_pedido_modal", None)
    if rol in _ROLES_VER_PEDIDO and callable(detalle_modal):
        acciones.append(
            ft.TextButton(
                "Ver pedido",
                icon=ft.Icons.RECEIPT_LONG,
                on_click=lambda _e, item=fila: _ver_pedido(interfaz, store, item),
            )
        )
    if puede_accionar:

        def _entregar(_e: Any, item: dict[str, Any] = fila) -> None:
            try:
                store.avanzar_estado_envio(
                    int(item["envio_id"]),
                    "entregado",
                    usuario=usuario,
                    rol=rol,
                )
            except Exception as exc:
                interfaz.notificar(f"No se pudo registrar la entrega: {exc}")
                al_recargar()
                return
            interfaz.notificar(f"Entrega confirmada para el envío #{item['numero_envio']}.")
            al_recargar()

        acciones.append(
            ft.TextButton(
                "Confirmar entrega",
                icon=ft.Icons.CHECK_CIRCLE_OUTLINE,
                on_click=_entregar,
            )
        )
    if puede_demora:
        acciones.append(
            ft.TextButton(
                "Demora",
                icon=ft.Icons.SCHEDULE,
                on_click=lambda _e, item=fila: interfaz.page.show_dialog(
                    construir_dialogo_demora(interfaz, item, usuario, rol, al_recargar)
                ),
            )
        )
    if puede_accionar:
        acciones.append(
            ft.TextButton(
                "Recordar entrega",
                icon=ft.Icons.MARK_CHAT_UNREAD,
                on_click=lambda _e, item=fila: _abrir_recordatorio(interfaz, item),
            )
        )
    return acciones


def mostrar_envios_sin_entrega(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Abre la bandeja de solo lectura con acciones de entrega, demora y recordatorio manual."""
    if not envios_sin_entrega_habilitado():
        interfaz.notificar("La bandeja de envíos sin entrega está deshabilitada por configuración.")
        return
    store = getattr(interfaz, "order_store", None)
    if store is None:
        interfaz.notificar("No se encontró el almacenamiento de pedidos.")
        return

    rol = interfaz.usuario_actual.role if getattr(interfaz, "usuario_actual", None) else "consulta"
    usuario = (
        interfaz.usuario_actual.username
        if getattr(interfaz, "usuario_actual", None)
        else "Sistema"
    )
    puede_accionar = rol in ("administrador", "operador", "despachador")
    puede_demora = rol in ("administrador", "logistica", "despachador")

    filtro = ft.Dropdown(
        label="Nivel",
        value="",
        dense=True,
        width=180,
        options=[
            ft.dropdown.Option("", "Todos"),
            ft.dropdown.Option("alerta", "Alerta temprana"),
            ft.dropdown.Option("critico", "Crítico"),
        ],
    )
    resumen = ft.Text("", size=12, color=interfaz.secundario)
    lista = ft.ListView(expand=True, spacing=6, height=400)

    def _recargar() -> None:
        umbrales = _umbrales_actuales()
        nivel = str(filtro.value or "").strip() or None
        try:
            filas = store.listar_envios_despachados_sin_entrega(
                horas_sla=umbrales["alerta"],
                horas_critico=umbrales["critico"],
                limit=200,
                nivel=nivel,
            )
        except Exception as exc:
            resumen.value = f"No se pudo cargar la bandeja: {exc}"
            lista.controls.clear()
            interfaz.page.update()
            return

        total_critico = sum(1 for f in filas if f.get("nivel") == "critico")
        resumen.value = (
            f"{len(filas)} envío(s) sin confirmar · alerta >{umbrales['alerta']} h · "
            f"crítico >{umbrales['critico']} h · {total_critico} crítico(s)"
        )
        lista.controls.clear()
        if not filas:
            lista.controls.append(
                ft.Text(
                    "Sin envíos despachados pendientes de confirmación de entrega.",
                    size=12,
                    color=interfaz.secundario,
                )
            )

        for indice, fila in enumerate(filas, start=1):
            acciones = _acciones_fila(
                interfaz,
                store,
                fila,
                usuario=usuario,
                rol=rol,
                puede_accionar=puede_accionar,
                puede_demora=puede_demora,
                al_recargar=_recargar,
            )
            lista.controls.append(construir_tarjeta(interfaz, fila, indice, acciones))
        interfaz.page.update()

    filtro.on_change = lambda _e: _recargar()

    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.PENDING_ACTIONS, color=ROJO),
                ft.Text("Envíos despachados sin entrega", weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=720,
            content=ft.Column(
                [ft.Row([filtro, resumen], spacing=12, wrap=True), lista],
                tight=True,
                spacing=10,
            ),
        ),
        actions=[
            ft.TextButton("Actualizar", icon=ft.Icons.REFRESH, on_click=lambda _e: _recargar()),
            ft.Button("Cerrar", on_click=lambda _e: interfaz.page.pop_dialog()),
        ],
    )
    interfaz.page.show_dialog(dialogo)
    _recargar()


__all__ = ["envios_sin_entrega_habilitado", "mostrar_envios_sin_entrega"]

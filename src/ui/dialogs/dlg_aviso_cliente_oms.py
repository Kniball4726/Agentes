"""Diálogo modular 1-clic para generar y auditar avisos OMS al cliente (WhatsApp / Correo)."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

import flet as ft

from ...orders.customer_notifications import (
    ETIQUETAS_TIPO_AVISO,
    TIPOS_AVISO_CLIENTE,
    construir_mensaje_cliente_oms,
    detectar_tipo_aviso_sugerido,
    registrar_notificacion_cliente_oms,
)
from ..theme import ROJO


def _abrir_url_whatsapp(interfaz: Any, url: str) -> None:
    page = getattr(interfaz, "page", None)
    if page is not None and hasattr(page, "launch_url"):
        try:
            page.launch_url(url)
            return
        except Exception:
            pass
    import webbrowser

    webbrowser.open(url)


def mostrar_aviso_cliente_oms(
    interfaz: Any,
    pedido: Any,
    *,
    tipo_inicial: str | None = None,
) -> None:
    """Abre el generador 1-clic de aviso al cliente y registra `CLIENTE_NOTIFICADO` en el timeline."""
    if not interfaz.exigir_roles("administrador", "operador", "despachador"):
        return

    store = getattr(interfaz, "order_store", None)
    if store is None:
        interfaz.notificar("No se encontró el almacenamiento de pedidos.")
        return

    rol = interfaz.usuario_actual.role if getattr(interfaz, "usuario_actual", None) else "consulta"
    usuario = interfaz.usuario_actual.username if getattr(interfaz, "usuario_actual", None) else "Sistema"
    ped_id = int(getattr(pedido, "id", 0) or (pedido.get("id", 0) if isinstance(pedido, dict) else 0))

    envios = store.listar_envios_pedido(ped_id) if hasattr(store, "listar_envios_pedido") else []
    backorders = [
        b
        for b in (store.listar_backorders(solo_activos=True, limit=100) if hasattr(store, "listar_backorders") else [])
        if int(b.get("pedido_id", 0)) == ped_id
    ]
    tipo_sug = tipo_inicial or detectar_tipo_aviso_sugerido(pedido, envios=envios, backorders=backorders)
    datos_init = construir_mensaje_cliente_oms(pedido, tipo_aviso=tipo_sug, envios=envios, backorders=backorders)

    dd_tipo = ft.Dropdown(
        label="Escenario de aviso OMS",
        value=datos_init["tipo_aviso"],
        options=[ft.dropdown.Option(k, ETIQUETAS_TIPO_AVISO[k]) for k in TIPOS_AVISO_CLIENTE],
        dense=True,
    )
    campo_asunto = ft.TextField(label="Asunto (Correo)", value=datos_init["asunto"], dense=True)
    campo_cuerpo = ft.TextField(
        label="Mensaje para el cliente (editable)",
        value=datos_init["cuerpo"],
        multiline=True,
        min_lines=7,
        max_lines=12,
        text_size=12,
    )

    def _al_cambiar_tipo(_e: Any) -> None:
        nuevo = construir_mensaje_cliente_oms(
            pedido, tipo_aviso=dd_tipo.value, envios=envios, backorders=backorders
        )
        campo_asunto.value = nuevo["asunto"]
        campo_cuerpo.value = nuevo["cuerpo"]
        interfaz.page.update()

    dd_tipo.on_change = _al_cambiar_tipo

    def _registrar(canal: str) -> None:
        try:
            registrar_notificacion_cliente_oms(
                store,
                ped_id,
                canal=canal,
                tipo_aviso=dd_tipo.value or "despacho_completo",
                usuario=usuario,
                rol=rol,
                detalle=campo_asunto.value or "",
            )
        except Exception as exc:
            interfaz.notificar(f"Aviso emitido, pero no se pudo auditar el evento: {exc}")

    def _enviar_whatsapp(_e: Any) -> None:
        texto = (campo_cuerpo.value or "").strip()
        url = f"https://wa.me/?text={quote(texto, safe='')}"
        _registrar("whatsapp")
        _abrir_url_whatsapp(interfaz, url)
        interfaz.notificar("Aviso WhatsApp abierto y registrado en el historial del pedido.")

    def _enviar_correo(_e: Any) -> None:
        from .dlg_email import mostrar_dialogo_enviar_correo

        _registrar("email")
        interfaz.page.pop_dialog()
        mostrar_dialogo_enviar_correo(
            interfaz,
            asunto_inicial=campo_asunto.value or "",
            cuerpo_inicial=campo_cuerpo.value or "",
            titulo_dialogo="Aviso OMS al Cliente por Correo",
        )

    def _copiar_texto(_e: Any) -> None:
        texto = (campo_cuerpo.value or "").strip()
        if hasattr(interfaz.page, "set_clipboard"):
            try:
                interfaz.page.set_clipboard(texto)
            except Exception:
                pass
        _registrar("copiado")
        interfaz.notificar("Texto copiado y registrado como CLIENTE_NOTIFICADO en el pedido.")

    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.MARK_CHAT_READ, color=ROJO),
                ft.Text("Aviso al Cliente (Hitos OMS)", weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=600,
            content=ft.Column([dd_tipo, campo_asunto, campo_cuerpo], tight=True, spacing=10),
        ),
        actions=[
            interfaz.boton("WhatsApp", ft.Icons.CHAT, _enviar_whatsapp),
            interfaz.boton("Correo", ft.Icons.EMAIL, _enviar_correo),
            ft.TextButton("Copiar texto", icon=ft.Icons.CONTENT_COPY, on_click=_copiar_texto),
            interfaz.boton_dialogo("Cerrar", lambda _e: interfaz.page.pop_dialog()),
        ],
    )
    interfaz.page.show_dialog(dialogo)


__all__ = ["mostrar_aviso_cliente_oms"]

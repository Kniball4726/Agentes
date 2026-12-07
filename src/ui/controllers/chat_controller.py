"""Controlador independiente para el chat asistente flotante, acciones en burbujas y handoff."""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any, Callable, Sequence

import flet as ft

from ...auth import USER_ROLES
from ...chat import ChatQuickAction, obtener_mensaje_bienvenida
from ..components import crear_ventana_chat_flotante, procesar_mensaje_chat_agente
from ..help.button_help_catalog import resolver_accion_boton

logger = logging.getLogger(__name__)


class ChatAssistantController:
    """Gestiona visibilidad, burbujas interactivas, comandos rápidos, handoff y envío al agente."""

    def __init__(
        self,
        host: Any,
        check_roles_fn: Callable[..., bool] | None = None,
    ) -> None:
        self._host = host
        self._check_roles_fn = check_roles_fn

    def _exigir_roles(self, *roles: Any) -> bool:
        fn = self._check_roles_fn or getattr(self._host, "exigir_roles", None)
        return bool(fn(*roles)) if callable(fn) else True

    def enriquecer_mensaje_con_pedidos(self, texto: str) -> str:
        """Si el mensaje menciona #remito o #nota, adjunta el resumen del pedido."""
        referencias = re.findall(r"#([A-Za-z0-9_-]{2,40})", texto)
        if not referencias:
            return texto
        resumenes: list[str] = []
        vistos: set[str] = set()
        for ref in referencias:
            ref_norm = ref.upper()
            if ref_norm in vistos:
                continue
            vistos.add(ref_norm)
            res = self._host.order_store.obtener_pedido_resumen_chat(ref)
            if res:
                resumenes.append(res)
        if resumenes:
            return texto + "\n" + "\n".join(resumenes)
        return texto

    def alternar_chat_flotante(self, _evento: ft.Event | None = None) -> None:
        self._host.chat_visible = not bool(self._host.chat_visible)
        ventana = getattr(self._host, "ventana_chat_flotante", None)
        if ventana is not None:
            ventana.visible = self._host.chat_visible
        if self._host.chat_visible:
            modo = getattr(self._host, "modo_chat_activo", "bot")
            if modo == "equipo":
                refrescar = getattr(self._host, "refrescar_usuarios_chat_equipo", None)
                cargar = getattr(self._host, "cargar_mensajes_equipo", None)
                if callable(refrescar):
                    refrescar()
                if callable(cargar):
                    cargar()
            marcar = getattr(self._host, "marcar_mensajes_chat_leidos", None)
            if callable(marcar):
                marcar(solo_tab=modo)
                return
        self._host.page.update()

    def cerrar_chat_flotante(self, _evento: ft.Event | None = None) -> None:
        self._host.chat_visible = False
        ventana = getattr(self._host, "ventana_chat_flotante", None)
        if ventana is not None:
            ventana.visible = False
            self._host.page.update()

    def limpiar_chat(self, _evento: ft.Event | None = None) -> None:
        self._host.conversacion.controls.clear()
        self._host._mensajes_bot_no_leidos = 0
        estado = getattr(self._host, "_chat_conversation_state", None)
        usuario = getattr(self._host, "usuario_actual", None)
        rol_actual = usuario.role if usuario else "operador"
        nom_actual = usuario.username if usuario else ""
        if estado is not None and hasattr(estado, "reset"):
            estado.reset(username=nom_actual, role=rol_actual)
        self.escribir_chat(
            "Agente",
            f"Conversación reiniciada.\n\n{obtener_mensaje_bienvenida(rol_actual, nom_actual)}",
        )
        actualizar_badge = getattr(self._host, "actualizar_badge_chat", None)
        if callable(actualizar_badge):
            actualizar_badge()
        else:
            self._host.page.update()

    def ejecutar_comando_rapido(self, comando: str) -> None:
        if comando == "/stock":
            self._host.entrada_chat.value = "/stock "
            self._host.entrada_chat.focus()
            self._host.page.update()
            return
        self._host.entrada_chat.value = comando
        asyncio.create_task(self.enviar_chat(None))

    def cambiar_pestana_chat(self, modo: str) -> None:
        self._host.modo_chat_activo = modo
        ventana = getattr(self._host, "ventana_chat_flotante", None)
        if ventana is not None:
            ventana.visible = True
            self._host.chat_visible = True
        cambiar_fn = getattr(self._host, "_cambiar_tab_fn", None)
        if callable(cambiar_fn):
            cambiar_fn(modo)
        else:
            self._host.page.update()

    def preparar_handoff_chat_equipo(self, destinatario: str, borrador: str) -> None:
        """Abre Chat Equipo, preselecciona destinatario sugerido y precarga borrador editable."""
        self.cambiar_pestana_chat("equipo")
        selector = getattr(self._host, "selector_destinatario_equipo", None)
        if selector is not None:
            opciones_keys = {getattr(opt, "key", None) for opt in (selector.options or [])}
            selector.value = destinatario if destinatario in opciones_keys else "Todos"
        entrada_eq = getattr(self._host, "entrada_chat_equipo", None)
        if entrada_eq is not None:
            entrada_eq.value = borrador
            try:
                entrada_eq.focus()
            except Exception:
                pass
        if getattr(self._host, "page", None) is not None:
            self._host.page.update()

    def crear_ventana_chat_flotante(self) -> ft.Container:
        return crear_ventana_chat_flotante(self._host)

    def panel_chat(self) -> ft.Control:
        if getattr(self._host, "ventana_chat_flotante", None) is None:
            self.crear_ventana_chat_flotante()
        return self._host.ventana_chat_flotante  # type: ignore[return-value]

    def _ejecutar_accion_burbuja(self, accion: ChatQuickAction) -> None:
        if accion.action_type in ("command", "confirm", "cancel"):
            self.ejecutar_comando_rapido(accion.payload)
            return
        if accion.action_type == "escalate_draft":
            self.preparar_handoff_chat_equipo(accion.destinatario or "Todos", accion.payload)
            return
        if accion.action_type == "open_help_center":
            from ..dialogs.dlg_ayuda_interactiva import mostrar_centro_ayuda_interactiva

            mostrar_centro_ayuda_interactiva(self._host)
            return
        if accion.action_type == "open_button":
            usuario = getattr(self._host, "usuario_actual", None)
            rol = usuario.role if usuario else "consulta"
            cb = resolver_accion_boton(self._host, accion.payload, rol)
            if callable(cb):
                cb()
                return
            from ..dialogs.dlg_ayuda_interactiva import mostrar_centro_ayuda_interactiva

            mostrar_centro_ayuda_interactiva(self._host)

    def _construir_fila_feedback(self, evento_id: int) -> ft.Row:
        estado_lbl = ft.Text("¿Fue útil?", size=10, color=self._host.secundario)
        fila = ft.Row(spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER)

        def _votar(valor: str) -> None:
            try:
                store = getattr(self._host, "order_store", None)
                if store is not None and hasattr(store, "actualizar_feedback_chatbot"):
                    store.actualizar_feedback_chatbot(evento_id, valor)
            except Exception as exc:
                logger.warning("No se pudo guardar feedback del chatbot: %s", exc)
            estado_lbl.value = "Gracias por tu valoración (Útil)" if valor == "util" else "Gracias, lo registraremos para mejorar"
            fila.controls = [estado_lbl]
            if getattr(self._host, "page", None) is not None:
                self._host.page.update()

        fila.controls = [
            estado_lbl,
            ft.IconButton(
                icon=ft.Icons.THUMB_UP_ALT_OUTLINED,
                icon_size=14,
                tooltip="Respuesta útil",
                on_click=lambda _e: _votar("util"),
            ),
            ft.IconButton(
                icon=ft.Icons.THUMB_DOWN_ALT_OUTLINED,
                icon_size=14,
                tooltip="No resolvió mi consulta",
                on_click=lambda _e: _votar("no_util"),
            ),
        ]
        return fila

    def escribir_chat(
        self,
        emisor: str,
        mensaje: str,
        *,
        actions: Sequence[ChatQuickAction] = (),
        evento_id: int | None = None,
    ) -> None:
        modo_oscuro = bool(getattr(self._host, "modo_oscuro", True))
        from ..design import colores_de

        colores = colores_de(self._host)
        if emisor == "Tú":
            color = colores.etiqueta_emisor
            bgcolor = ft.Colors.RED_900 if modo_oscuro else ft.Colors.RED_50
        else:
            color = ft.Colors.CYAN_200 if modo_oscuro else ft.Colors.TEAL_900
            bgcolor = ft.Colors.BLUE_GREY_800 if modo_oscuro else ft.Colors.GREY_100

        contenido: list[ft.Control] = [
            ft.Text(emisor, size=10, weight=ft.FontWeight.BOLD, color=color),
            ft.Text(mensaje, size=12, color=self._host.texto),
        ]

        if emisor != "Tú" and actions:
            botones_accion = [
                ft.OutlinedButton(
                    content=ft.Text(acc.label, size=11),
                    on_click=lambda _e, a=acc: self._ejecutar_accion_burbuja(a),
                )
                for acc in actions
            ]
            contenido.append(ft.Row(botones_accion, wrap=True, spacing=6, run_spacing=4))

        if emisor != "Tú" and evento_id is not None:
            contenido.append(self._construir_fila_feedback(evento_id))

        self._host.conversacion.controls.append(
            ft.Container(
                bgcolor=bgcolor,
                border_radius=10,
                padding=10,
                content=ft.Column(contenido, spacing=4),
            )
        )

    async def enviar_chat(self, _evento: ft.Event | None = None) -> None:
        if not self._exigir_roles(*USER_ROLES):
            return
        mensaje = (self._host.entrada_chat.value or "").strip()
        if not mensaje:
            return
        self._host.entrada_chat.value = ""
        self.escribir_chat("Tú", mensaje)
        await procesar_mensaje_chat_agente(self._host, mensaje)

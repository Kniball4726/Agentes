"""Orquestador delgado del turno conversacional del chatbot flotante (estado, SoD, fallback y analítica)."""

from __future__ import annotations

import inspect
import logging
import time
from typing import Any

from ...chat import (
    DEFAULT_CLASSIFIER,
    BotTurnResponse,
    ConversationState,
    construir_respuesta_escalamiento,
    construir_respuesta_fallback,
    es_intencion_autorizada,
    extraer_confirmacion,
    extraer_indice_seleccion,
    validar_permiso_intencion,
)
from ...chat.intent_engine import normalizar_codigo_o_termino
from .floating_chat_handlers import (
    despachar_intencion_operativa,
    responder_stock,
)

logger = logging.getLogger(__name__)
_validar_permiso_intencion = validar_permiso_intencion


def obtener_estado_chat(interfaz: Any) -> ConversationState:
    """Obtiene o inicializa el estado conversacional acotado en `interfaz`."""
    estado = getattr(interfaz, "_chat_conversation_state", None)
    if not isinstance(estado, ConversationState):
        estado = ConversationState()
        interfaz._chat_conversation_state = estado
    usuario = getattr(interfaz, "usuario_actual", None)
    username = usuario.username if usuario else ""
    rol = usuario.role if usuario else "operador"
    estado.sync_user(username=username, role=rol)
    return estado


def _obtener_usuarios_activos(interfaz: Any) -> list[tuple[str, str]]:
    user_store = getattr(interfaz, "user_store", None)
    if user_store is None or not hasattr(user_store, "list_users"):
        return []
    try:
        return [
            (u.username, u.role)
            for u in user_store.list_users(include_master=True)
            if getattr(u, "active", True)
        ]
    except Exception as exc:
        logger.debug("No se pudieron listar usuarios para sugerencia de handoff: %s", exc)
        return []


def _notificar_respuesta_chatbot(interfaz: Any, marcar_no_leido: bool = True) -> None:
    """Emite campana breve al responder el chatbot y activa el punto si no está visible."""
    try:
        if bool(getattr(interfaz, "sonido_chat_activo", True)):
            sonido_fn = getattr(interfaz, "reproducir_sonido", None)
            if callable(sonido_fn):
                sonido_fn("campana")
    except Exception:
        pass

    if not marcar_no_leido:
        return

    chat_abierto_en_bot = (
        bool(getattr(interfaz, "chat_visible", False))
        and getattr(interfaz, "modo_chat_activo", "bot") == "bot"
    )
    if not chat_abierto_en_bot:
        actual = getattr(interfaz, "_mensajes_bot_no_leidos", 0)
        interfaz._mensajes_bot_no_leidos = (actual if isinstance(actual, int) else 0) + 1
        badge_fn = getattr(interfaz, "actualizar_badge_chat", None)
        if callable(badge_fn):
            badge_fn()


def _registrar_analitica_segura(
    interfaz: Any,
    *,
    usuario: str,
    rol: str,
    resp: BotTurnResponse,
    latencia_ms: int,
) -> int | None:
    store = getattr(interfaz, "order_store", None)
    fn = getattr(store, "registrar_evento_chatbot", None)
    if not callable(fn):
        return None
    try:
        return int(
            fn(
                usuario=usuario,
                rol=rol,
                intencion=resp.intent,
                confianza=resp.confidence,
                resultado=resp.outcome,
                turnos=resp.turns,
                latencia_ms=latencia_ms,
                consulta_muestra=resp.sample_query,
            )
        )
    except Exception as exc:
        logger.warning("No se pudo registrar analítica del chatbot: %s", exc)
        return None


def _emitir_burbuja_bot(
    interfaz: Any,
    resp: BotTurnResponse,
    evento_id: int | None,
) -> None:
    """Invoca `interfaz.escribir_chat` preservando compatibilidad con mocks de 2 argumentos."""
    escribir = interfaz.escribir_chat
    try:
        params = inspect.signature(escribir).parameters
        acepta_kwargs = "actions" in params or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
        )
    except (TypeError, ValueError):
        acepta_kwargs = False

    if acepta_kwargs:
        escribir(
            "Agente",
            resp.text,
            actions=resp.actions,
            evento_id=evento_id if resp.allow_feedback else None,
        )
    else:
        escribir("Agente", resp.text)


async def _resolver_flujo_pendiente(
    interfaz: Any,
    mensaje: str,
    rol: str,
    estado: ConversationState,
) -> BotTurnResponse | None:
    """Resuelve confirmaciones, slots pendientes o selección sobre resultados recientes."""
    limpio = mensaje.strip()
    if limpio.startswith("/"):
        estado.clear_pending_flow()
        return None

    # 1. Confirmación pendiente (ej. /simular)
    if estado.pending_confirmation is not None:
        decision = extraer_confirmacion(limpio)
        pendiente = estado.pending_confirmation
        if decision is True:
            estado.clear_pending_flow()
            if pendiente.intent == "simular":
                aviso = validar_permiso_intencion(rol, "simular")
                if aviso:
                    return BotTurnResponse(text=aviso, intent="simular", confidence=1.0, outcome="denegado_sod", allow_feedback=False)
                await interfaz.simular(None)
                return BotTurnResponse(
                    text="✅ Simulación de solo lectura iniciada correctamente.",
                    intent="simular",
                    confidence=1.0,
                    outcome="confirmado",
                    turns=2,
                    allow_feedback=True,
                )
        if decision is False:
            estado.clear_pending_flow()
            return BotTurnResponse(
                text=f"❎ Operación cancelada ({pendiente.summary}). ¿En qué más puedo ayudarte?",
                intent=pendiente.intent,
                confidence=1.0,
                outcome="cancelado",
                turns=2,
                allow_feedback=False,
            )
        estado.clear_pending_flow()
        return None

    # 2. Slot pendiente para `/stock`
    if estado.pending_slot == "buscar_stock":
        if not es_intencion_autorizada(rol, "buscar_stock"):
            estado.clear_pending_flow()
            return None
        turno = estado.advance_flow_turn()
        termino = normalizar_codigo_o_termino(limpio)
        resp = responder_stock(interfaz, termino, estado, confidence=0.95)
        return BotTurnResponse(
            text=resp.text,
            intent=resp.intent,
            confidence=resp.confidence,
            outcome=resp.outcome,
            actions=resp.actions,
            allow_feedback=resp.allow_feedback,
            turns=max(2, turno),
        )

    # 3. Selección por índice de resultados/sustitutos recientes (`1`, `el segundo`, ...)
    idx = extraer_indice_seleccion(limpio)
    if idx is not None and estado.last_stock_options and es_intencion_autorizada(rol, "buscar_stock"):
        codigo = estado.resolve_stock_selection(idx)
        if codigo:
            turno = estado.advance_flow_turn()
            resp = responder_stock(interfaz, codigo, estado, confidence=0.95)
            return BotTurnResponse(
                text=resp.text,
                intent=resp.intent,
                confidence=resp.confidence,
                outcome=resp.outcome,
                actions=resp.actions,
                allow_feedback=resp.allow_feedback,
                turns=max(2, turno),
            )

    return None


async def procesar_mensaje_chat_agente(interfaz: Any, mensaje: str) -> BotTurnResponse:
    """Procesa un turno del usuario y devuelve el `BotTurnResponse` ya emitido en la UI."""
    inicio = time.perf_counter()
    usuario = getattr(interfaz, "usuario_actual", None)
    rol = usuario.role if usuario else "operador"
    nom = usuario.username if usuario else ""
    estado = obtener_estado_chat(interfaz)

    resp = await _resolver_flujo_pendiente(interfaz, mensaje, rol, estado)

    if resp is None:
        clasificador = getattr(interfaz, "chat_classifier", DEFAULT_CLASSIFIER)
        match = clasificador.classify(mensaje, rol=rol)
        notas = match.entities.get("notas_pedido")
        if notas:
            estado.tracked_entities["nota_pedido"] = str(notas[0])

        aviso_permiso = validar_permiso_intencion(rol, match.intent)
        if aviso_permiso:
            resp = BotTurnResponse(
                text=aviso_permiso,
                intent=match.intent,
                confidence=match.confidence,
                outcome="denegado_sod",
                allow_feedback=False,
            )
        elif match.intent == "escalar_humano":
            resp = construir_respuesta_escalamiento(
                rol=rol,
                motivo=match.escalation_reason or "solicitud_humana",
                mensaje_actual=mensaje,
                estado=estado,
                usuarios_activos=_obtener_usuarios_activos(interfaz),
                usuario_actual=nom,
            )
        elif match.intent == "desconocido":
            resp = construir_respuesta_fallback(
                mensaje=mensaje,
                rol=rol,
                match=match,
                estado=estado,
                usuarios_activos=_obtener_usuarios_activos(interfaz),
                usuario_actual=nom,
            )
        else:
            resp = await despachar_intencion_operativa(
                interfaz,
                intencion=match.intent,
                mensaje=mensaje,
                rol=rol,
                nombre_usuario=nom,
                entidades=match.entities,
                confidence=match.confidence,
                estado=estado,
            )

    latencia_ms = int((time.perf_counter() - inicio) * 1000)

    if resp.clear_chat:
        estado.reset(username=nom, role=rol)
        interfaz.limpiar_chat()
        _registrar_analitica_segura(interfaz, usuario=nom, rol=rol, resp=resp, latencia_ms=latencia_ms)
        return resp

    estado.record_turn(mensaje, resp.intent, resp.outcome)
    evento_id = _registrar_analitica_segura(interfaz, usuario=nom, rol=rol, resp=resp, latencia_ms=latencia_ms)
    _emitir_burbuja_bot(interfaz, resp, evento_id)

    solo_cambio_a_equipo = resp.switched_to_team and getattr(interfaz, "modo_chat_activo", "bot") == "equipo"
    _notificar_respuesta_chatbot(interfaz, marcar_no_leido=not solo_cambio_a_equipo)
    interfaz.page.update()
    return resp


__all__ = [
    "obtener_estado_chat",
    "procesar_mensaje_chat_agente",
]

"""Motor de fallback progresivo en 4 capas y constructor de handoff contextual al Chat de Equipo."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .conversation_state import ConversationState
from .intent_registry import (
    INTENT_BY_NAME,
    es_intencion_autorizada,
    generar_chips_rol,
    normalizar_rol,
)
from .knowledge_grounding import buscar_fichas_grounding
from .protocols import BotTurnResponse, ChatQuickAction, IntentMatch

_ETIQUETA_MOTIVO: dict[str, str] = {
    "solicitud_humana": "Solicitud explícita de atención humana",
    "frustracion": "Dificultad o bloqueo operativo reportado",
    "tema_critico": "Incidente operativo sensible (inventario/stock)",
    "seguridad_acceso": "Incidente de acceso o seguridad IAM",
    "fallback_repetido": "Consulta sin resolver tras intentos de clarificación",
}


@dataclass(frozen=True, slots=True)
class HandoffPlan:
    """Resumen contextual editable y enrutamiento sugerido para derivar al Chat de Equipo."""

    destinatario_sugerido: str
    rol_destino: str
    borrador_editable: str
    disponibilidad_texto: str


def sugerir_rol_destino(motivo: str, mensaje: str, rol_origen: str) -> str:
    """Determina el rol destinatario más apropiado según la temática del escalamiento."""
    txt = (mensaje or "").casefold()
    if motivo == "seguridad_acceso" or any(
        kw in txt for kw in ("clave", "password", "acceso", "bloquead", "auditoria", "permiso", "usuario")
    ):
        return "master"
    if any(kw in txt for kw in ("despacho", "bulto", "envio", "guia", "transporte", "retiro")):
        return "despachador" if rol_origen != "despachador" else "administrador"
    if rol_origen == "administrador":
        return "master"
    return "administrador"


def resolver_destinatario_disponible(
    rol_destino: str,
    usuarios_activos: Iterable[tuple[str, str]] | None = None,
    usuario_actual: str = "",
) -> tuple[str, str]:
    """Busca un usuario activo del rol objetivo y redacta aviso honesto de disponibilidad."""
    actual_norm = (usuario_actual or "").strip().casefold()
    candidatos: list[str] = []
    if usuarios_activos:
        for uname, urol in usuarios_activos:
            if uname.strip().casefold() == actual_norm:
                continue
            if normalizar_rol(urol) == rol_destino:
                candidatos.append(uname.strip())

    if candidatos:
        dest = candidatos[0]
        return (
            dest,
            f"Destinatario sugerido: @{dest} (rol {rol_destino.capitalize()}). "
            "Si no está conectado en este momento, el mensaje quedará registrado de forma asíncrona en el canal.",
        )

    return (
        "Todos",
        f"No detecto un usuario específico conectado con rol {rol_destino.capitalize()} en este momento. "
        "El resumen se pre-cargará para el canal general (Todos) de forma asíncrona.",
    )


def construir_handoff_equipo(
    *,
    rol_origen: str,
    motivo: str,
    mensaje_actual: str,
    estado: ConversationState,
    usuarios_activos: Iterable[tuple[str, str]] | None = None,
    usuario_actual: str = "",
) -> HandoffPlan:
    """Genera un borrador estructurado y editable con contexto previo para evitar repeticiones."""
    rol_destino = sugerir_rol_destino(motivo, mensaje_actual, normalizar_rol(rol_origen))
    destinatario, disp_txt = resolver_destinatario_disponible(
        rol_destino,
        usuarios_activos=usuarios_activos,
        usuario_actual=usuario_actual,
    )
    motivo_txt = _ETIQUETA_MOTIVO.get(motivo, "Consulta derivada desde el asistente")

    contexto_partes: list[str] = []
    if estado.tracked_entities.get("sku"):
        contexto_partes.append(f"SKU {estado.tracked_entities['sku']}")
    if estado.tracked_entities.get("nota_pedido"):
        contexto_partes.append(f"Pedido #{estado.tracked_entities['nota_pedido']}")
    if estado.recent_turns:
        ultimos = [t.user_message for t in estado.recent_turns[-2:] if t.user_message]
        if ultimos:
            contexto_partes.append("Consultas previas: " + " | ".join(ultimos))

    linea_ctx = " · ".join(contexto_partes) if contexto_partes else "Sin entidades previas"
    ultima = " ".join((mensaje_actual or "").strip().split())[:140]
    borrador = (
        f"[Escalamiento Asistente · Rol: {normalizar_rol(rol_origen) or 'usuario'}]\n"
        f"Motivo: {motivo_txt}\n"
        f"Contexto: {linea_ctx}\n"
        f"Consulta actual: {ultima}"
    )
    return HandoffPlan(
        destinatario_sugerido=destinatario,
        rol_destino=rol_destino,
        borrador_editable=borrador,
        disponibilidad_texto=disp_txt,
    )


def construir_respuesta_escalamiento(
    *,
    rol: str,
    motivo: str,
    mensaje_actual: str,
    estado: ConversationState,
    usuarios_activos: Iterable[tuple[str, str]] | None = None,
    usuario_actual: str = "",
) -> BotTurnResponse:
    """Construye la respuesta de Capa 4 (escalamiento inmediato con borrador editable)."""
    plan = construir_handoff_equipo(
        rol_origen=rol,
        motivo=motivo,
        mensaje_actual=mensaje_actual,
        estado=estado,
        usuarios_activos=usuarios_activos,
        usuario_actual=usuario_actual,
    )
    texto = (
        "🤝 Entendido, esto conviene resolverlo con una persona del equipo.\n"
        f"• {plan.disponibilidad_texto}\n"
        "• Preparé un borrador con el contexto de tu consulta para que no tengas que repetirlo.\n\n"
        "Pulsa **'Escalar al Chat Equipo'** para abrir el canal con el resumen listo para revisar y enviar."
    )
    return BotTurnResponse(
        text=texto,
        intent="escalar_humano",
        confidence=0.94,
        outcome="escalado",
        actions=(
            ChatQuickAction(
                label="Escalar al Chat Equipo",
                action_type="escalate_draft",
                payload=plan.borrador_editable,
                destinatario=plan.destinatario_sugerido,
                icon="FORUM",
            ),
            ChatQuickAction(
                label="Ver comandos /ayuda",
                action_type="command",
                payload="/ayuda",
                icon="HELP_OUTLINE",
            ),
        ),
        allow_feedback=True,
        sample_query=mensaje_actual,
    )


def _sugerir_acciones_por_rol(rol: str, match: IntentMatch) -> tuple[ChatQuickAction, ...]:
    acciones: list[ChatQuickAction] = []
    usados: set[str] = set()

    for cand_intent, _score in match.candidates:
        if cand_intent in usados or not es_intencion_autorizada(rol, cand_intent):
            continue
        defn = INTENT_BY_NAME.get(cand_intent)
        if defn and defn.chip_label and defn.chip_command:
            acciones.append(
                ChatQuickAction(
                    label=defn.chip_label,
                    action_type="command",
                    payload=defn.chip_command,
                    icon=defn.chip_icon,
                )
            )
            usados.add(cand_intent)
        if len(acciones) >= 3:
            break

    if len(acciones) < 3:
        for etiqueta, comando, icono in generar_chips_rol(rol):
            if comando in ("/equipo", "/ayuda"):
                continue
            if any(a.payload == comando for a in acciones):
                continue
            acciones.append(
                ChatQuickAction(label=etiqueta, action_type="command", payload=comando, icon=icono)
            )
            if len(acciones) >= 3:
                break

    return tuple(acciones)


def construir_respuesta_fallback(
    *,
    mensaje: str,
    rol: str,
    match: IntentMatch,
    estado: ConversationState,
    usuarios_activos: Iterable[tuple[str, str]] | None = None,
    usuario_actual: str = "",
) -> BotTurnResponse:
    """Ejecuta el fallback progresivo anti-bucle (Capas 1, 2 y 3)."""
    # Capa 3: tras 1 o más fallbacks previos consecutivos, cortar el bucle y ofrecer escalamiento
    if estado.consecutive_fallbacks >= 1:
        plan = construir_handoff_equipo(
            rol_origen=rol,
            motivo="fallback_repetido",
            mensaje_actual=mensaje,
            estado=estado,
            usuarios_activos=usuarios_activos,
            usuario_actual=usuario_actual,
        )
        texto = (
            "🤔 Sigo sin estar seguro de poder resolver esto de forma automática y no quiero hacerte perder tiempo.\n"
            f"• {plan.disponibilidad_texto}\n"
            "• Puedes abrir el Centro de Ayuda oficial o derivar tu consulta con contexto al Chat de Equipo."
        )
        return BotTurnResponse(
            text=texto,
            intent="desconocido",
            confidence=match.confidence,
            outcome="fallback_c3",
            actions=(
                ChatQuickAction(
                    label="Escalar al Chat Equipo",
                    action_type="escalate_draft",
                    payload=plan.borrador_editable,
                    destinatario=plan.destinatario_sugerido,
                    icon="FORUM",
                ),
                ChatQuickAction(
                    label="Abrir Centro de Ayuda",
                    action_type="open_help_center",
                    payload=mensaje,
                    icon="HELP_OUTLINE",
                ),
            ),
            allow_feedback=True,
            sample_query=mensaje,
        )

    # Capa 2: búsqueda de auto-ayuda en fichas oficiales autorizadas para el rol (resource handoff)
    coincidencias_ayuda = buscar_fichas_grounding(mensaje, rol, limite=1)
    if coincidencias_ayuda:
        mejor = coincidencias_ayuda[0]
        texto = (
            "No reconocí un comando exacto, pero encontré esta guía oficial habilitada para tu rol:\n\n"
            f"{mejor.respuesta}"
        )
        return BotTurnResponse(
            text=texto,
            intent="ayuda_procedimiento",
            confidence=mejor.score,
            outcome="fallback_c2",
            actions=(
                ChatQuickAction(
                    label=f"Abrir {mejor.nombre_boton}",
                    action_type="open_button",
                    payload=mejor.nombre_boton,
                    icon="OPEN_IN_NEW",
                ),
                ChatQuickAction(
                    label="Ver Centro de Ayuda",
                    action_type="open_help_center",
                    payload=mejor.nombre_boton,
                    icon="HELP_OUTLINE",
                ),
            ),
            allow_feedback=True,
            sample_query=mensaje,
        )

    # Capa 1: clarificación honesta con sugerencias concretas del rol
    sugerencias = _sugerir_acciones_por_rol(rol, match)
    lista_sug = ", ".join(f"{a.label} ({a.payload})" for a in sugerencias) if sugerencias else "/ayuda"
    texto = (
        "No logré identificar con certeza qué necesitas.\n"
        f"Con tu rol puedo ayudarte con: {lista_sug}.\n"
        "¿Te referías a alguna de estas opciones o prefieres escribir tu duda como '¿cómo hago ...?'?"
    )
    return BotTurnResponse(
        text=texto,
        intent="desconocido",
        confidence=match.confidence,
        outcome="fallback_c1",
        actions=sugerencias
        + (
            ChatQuickAction(
                label="Centro de Ayuda",
                action_type="open_help_center",
                payload="",
                icon="HELP_OUTLINE",
            ),
        ),
        allow_feedback=True,
        sample_query=mensaje,
    )


__all__ = [
    "HandoffPlan",
    "construir_handoff_equipo",
    "construir_respuesta_escalamiento",
    "construir_respuesta_fallback",
    "resolver_destinatario_disponible",
    "sugerir_rol_destino",
]

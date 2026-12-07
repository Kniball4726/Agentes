"""Despachador modular de intenciones interactivas (stock, grounding, simulación y planes)."""

from __future__ import annotations

from typing import Any

from ...chat import (
    BotTurnResponse,
    ChatQuickAction,
    ConversationState,
    PendingConfirmation,
    buscar_fichas_grounding,
    buscar_y_formatear_stock,
    formatear_backorders,
    formatear_diagnostico_archivos,
    formatear_metricas_chatbot,
    formatear_pedidos_estancados,
    formatear_planes_fabrica,
    formatear_planes_full,
    formatear_respuesta_criticos,
    formatear_ultimo_informe,
    obtener_comandos_ayuda,
    obtener_mensaje_bienvenida,
)
from ..dialogs._shared import resolve_stock_manager
from .floating_chat_operational import (
    responder_backup,
    responder_chat_equipo,
    responder_cierre,
    responder_estado,
    responder_pedidos,
    responder_reposicion,
)


def responder_stock(
    interfaz: Any,
    termino: str,
    estado: ConversationState,
    *,
    confidence: float,
) -> BotTurnResponse:
    """Consulta stock y ubicación, gestionando slot pendiente y selección multi-turno."""
    if not termino.strip():
        estado.pending_slot = "buscar_stock"
        return BotTurnResponse(
            text=(
                "📦 ¿Qué producto quieres consultar?\n"
                "Responde directamente con el **código o nombre** (ej. `1002` o `filtro`) "
                "sin necesidad de repetir `/stock`."
            ),
            intent="buscar_stock",
            confidence=confidence,
            outcome="slot_pendiente",
            allow_feedback=False,
        )

    productos = resolve_stock_manager(interfaz)(interfaz.menu.ruta_excel_base).listar_productos()
    texto, opciones, sku_principal = buscar_y_formatear_stock(termino, productos)
    estado.pending_slot = None
    estado.set_stock_options(opciones)
    if sku_principal:
        estado.tracked_entities["sku"] = sku_principal

    acciones = tuple(
        ChatQuickAction(label=f"Ver [{cod}]", action_type="command", payload=f"/stock {cod}", icon="SEARCH")
        for cod, _nom in opciones[:3]
    )
    return BotTurnResponse(
        text=texto,
        intent="buscar_stock",
        confidence=confidence,
        outcome="resuelto",
        actions=acciones,
        allow_feedback=True,
    )


def responder_grounding_ayuda(query: str, rol: str) -> BotTurnResponse:
    """Resuelve consultas de procedimiento usando exclusivamente fichas autorizadas del rol."""
    matches = buscar_fichas_grounding(query, rol, limite=2)
    if matches:
        principal = matches[0]
        acciones: list[ChatQuickAction] = [
            ChatQuickAction(
                label=f"Abrir {principal.nombre_boton}",
                action_type="open_button",
                payload=principal.nombre_boton,
                icon="OPEN_IN_NEW",
            ),
            ChatQuickAction(
                label="Ver Centro de Ayuda",
                action_type="open_help_center",
                payload=principal.nombre_boton,
                icon="HELP_OUTLINE",
            ),
        ]
        if len(matches) > 1:
            acciones.append(
                ChatQuickAction(
                    label=f"También: {matches[1].nombre_boton}",
                    action_type="open_button",
                    payload=matches[1].nombre_boton,
                    icon="HELP_OUTLINE",
                )
            )
        return BotTurnResponse(
            text=principal.respuesta,
            intent="ayuda_procedimiento",
            confidence=principal.score,
            outcome="grounding_ayuda",
            actions=tuple(acciones),
            allow_feedback=True,
        )

    return BotTurnResponse(
        text=(
            "📘 No encontré una guía autorizada para tu rol que coincida con esa pregunta.\n"
            "No puedo mostrar procedimientos de otros roles por segregación de funciones (SoD).\n"
            "Puedes explorar todas las guías habilitadas en el **Centro de Ayuda** o consultar `/ayuda`."
        ),
        intent="ayuda_procedimiento",
        confidence=0.35,
        outcome="fallback_c1",
        actions=(
            ChatQuickAction(label="Abrir Centro de Ayuda", action_type="open_help_center", payload="", icon="HELP_OUTLINE"),
            ChatQuickAction(label="Ver /ayuda", action_type="command", payload="/ayuda", icon="HELP_OUTLINE"),
        ),
        allow_feedback=True,
        sample_query=query,
    )


def preparar_confirmacion_simular(interfaz: Any, estado: ConversationState, confidence: float) -> BotTurnResponse:
    """Solicita confirmación explícita antes de disparar `interfaz.simular(None)`."""
    if getattr(interfaz, "ocupado", False):
        return BotTurnResponse(
            text="⏳ Ya hay una operación en curso. Inténtalo de nuevo al finalizar.",
            intent="simular",
            confidence=confidence,
            outcome="resuelto",
            allow_feedback=False,
        )
    fuentes = list(interfaz.fuentes_seleccionadas()) if hasattr(interfaz, "fuentes_seleccionadas") else []
    if not any(fuentes):
        return BotTurnResponse(
            text="⚠️ Selecciona al menos una fuente en el panel principal antes de iniciar una simulación.",
            intent="simular",
            confidence=confidence,
            outcome="resuelto",
            allow_feedback=False,
        )
    resumen_fuentes = ", ".join(str(f) for f in fuentes)
    estado.pending_confirmation = PendingConfirmation(
        intent="simular",
        summary=f"Simulación de solo lectura sobre: {resumen_fuentes}",
        payload={"fuentes": resumen_fuentes},
    )
    return BotTurnResponse(
        text=(
            "🧪 **Confirmación requerida antes de simular:**\n"
            f"• Fuentes seleccionadas: {resumen_fuentes}\n"
            "• Modo: Solo lectura (no descuenta stock real).\n\n"
            "¿Deseas iniciar la simulación ahora?"
        ),
        intent="simular",
        confidence=confidence,
        outcome="confirmacion_pendiente",
        actions=(
            ChatQuickAction(label="Confirmar simulación", action_type="confirm", payload="confirmar", icon="SCIENCE"),
            ChatQuickAction(label="Cancelar", action_type="cancel", payload="cancelar", icon="CLOSE"),
        ),
        allow_feedback=False,
    )


async def despachar_intencion_operativa(
    interfaz: Any,
    *,
    intencion: str,
    mensaje: str,
    rol: str,
    nombre_usuario: str,
    entidades: dict[str, Any],
    confidence: float,
    estado: ConversationState,
) -> BotTurnResponse:
    """Despacha una intención ya autorizada por SoD a su handler correspondiente."""
    if intencion == "limpiar":
        return BotTurnResponse(text="", intent="limpiar", confidence=confidence, outcome="resuelto", clear_chat=True, allow_feedback=False)
    if intencion == "saludo":
        return BotTurnResponse(text=obtener_mensaje_bienvenida(rol, nombre_usuario), intent="saludo", confidence=confidence, outcome="resuelto", allow_feedback=False)
    if intencion == "ayuda":
        return BotTurnResponse(text=obtener_comandos_ayuda(rol), intent="ayuda", confidence=confidence, outcome="resuelto", allow_feedback=False)
    if intencion == "ayuda_procedimiento":
        return responder_grounding_ayuda(str(entidades.get("query_ayuda") or mensaje), rol)
    if intencion == "buscar_stock":
        return responder_stock(interfaz, str(entidades.get("termino_stock") or ""), estado, confidence=confidence)
    if intencion == "simular":
        return preparar_confirmacion_simular(interfaz, estado, confidence)
    if intencion == "chat_equipo":
        txt, cambio_tab = responder_chat_equipo(interfaz, mensaje)
        return BotTurnResponse(text=txt, intent="chat_equipo", confidence=confidence, outcome="resuelto", switched_to_team=cambio_tab, allow_feedback=False)

    acciones: tuple[ChatQuickAction, ...] = ()
    if intencion == "estado":
        texto = responder_estado(interfaz, rol)
    elif intencion == "informes":
        texto = interfaz.resumen_informes()
    elif intencion == "pedidos":
        texto = responder_pedidos(interfaz, rol)
    elif intencion == "estancados":
        from ...orders import DEFAULT_SLA_ESTANCADOS_HORAS

        est = interfaz.order_store.listar_pedidos_estancados(horas_sla=DEFAULT_SLA_ESTANCADOS_HORAS, limit=25)
        texto = formatear_pedidos_estancados(est, horas_sla=DEFAULT_SLA_ESTANCADOS_HORAS)
    elif intencion == "backorders":
        bos = interfaz.order_store.listar_backorders(solo_activos=True, limit=25)
        texto = formatear_backorders(bos)
    elif intencion == "cierre":
        texto = responder_cierre(interfaz)
        acciones = (ChatQuickAction(label="Abrir Cierre de Jornada", action_type="open_button", payload="Cierre de Jornada", icon="POINT_OF_SALE"),)
    elif intencion == "mercadolibre":
        texto = (
            "🟡 **Descuento Mercado Libre (DOCX):**\n"
            "• Permite descontar stock cargando etiquetas o remitos en formato `.docx`.\n"
            "• Empareja productos automáticamente contra el catálogo oficial y actualiza SQLite + Excel.\n\n"
            "👉 Usa el botón 'Descontar Mercado Libre' para abrir el módulo."
        )
        acciones = (ChatQuickAction(label="Abrir Mercado Libre", action_type="open_button", payload="Descontar Mercado Libre", icon="STOREFRONT"),)
    elif intencion == "full":
        texto = formatear_planes_full(interfaz.order_store.listar_planes_mercado_full())
        acciones = (ChatQuickAction(label="Abrir Mercado Full", action_type="open_button", payload="Preparar Mercado Full", icon="LOCAL_SHIPPING"),)
    elif intencion == "fabrica":
        texto = formatear_planes_fabrica(interfaz.order_store.listar_planes_ingreso_fabrica())
        acciones = (ChatQuickAction(label="Abrir Ingreso Fábrica", action_type="open_button", payload="Ingreso de Fábrica", icon="INVENTORY_2"),)
    elif intencion == "metricas":
        m = interfaz.order_store.obtener_metricas_dashboard()
        prom = (m["total_bultos"] / m["total_pedidos"]) if m["total_pedidos"] > 0 else 0
        texto = (
            "📊 **Métricas del Depósito:**\n"
            f"• Total Pedidos: {m['total_pedidos']}\n"
            f"• Total Bultos: {m['total_bultos']} (promedio: {prom:.1f} bultos/pedido)\n"
            f"• Pedidos cerrados: {m['pedidos_cerrados']} | Pendientes: {m['pedidos_pendientes']}\n"
            f"• Cierres de jornada: {m['total_cierres']}\n\n"
            "💡 Abre 'Métricas y Rendimiento' para ver el dashboard completo y la analítica del bot."
        )
        acciones = (ChatQuickAction(label="Abrir Métricas", action_type="open_button", payload="Métricas y Rendimiento", icon="ANALYTICS"),)
    elif intencion == "metricas_bot":
        texto = formatear_metricas_chatbot(interfaz.order_store.obtener_metricas_chatbot(dias=30))
    elif intencion == "auditoria":
        logs = interfaz.order_store.listar_auditoria(limit=5)
        lineas = ["🛡️ **Últimos 5 Eventos de Auditoría:**\n"]
        for log_entry in logs:
            lineas.append(f"• [{log_entry.created_at[11:16]}] {log_entry.usuario} ({log_entry.accion}): {log_entry.detalle}")
        lineas.append("\n💡 Accede a 'Registro de Auditoría' en el menú lateral para buscar, filtrar y exportar.")
        texto = "\n".join(lineas)
        acciones = (ChatQuickAction(label="Abrir Auditoría", action_type="open_button", payload="Registro de Auditoría", icon="SECURITY"),)
    elif intencion == "backup":
        texto = responder_backup(interfaz)
    elif intencion == "criticos":
        productos = resolve_stock_manager(interfaz)(interfaz.menu.ruta_excel_base).listar_productos()
        texto = formatear_respuesta_criticos(productos)
    elif intencion == "reposicion":
        texto = responder_reposicion(interfaz)
    elif intencion == "diagnostico":
        mayoristas, canjes, ml = interfaz.menu._obtener_pendientes()
        fab = interfaz.menu._obtener_pendientes_fabrica()
        full = getattr(interfaz.menu, "_obtener_pendientes_mercado_full", lambda: [])()
        texto = formatear_diagnostico_archivos(mayoristas, canjes, ml, fab, full)
    elif intencion == "ultimo_informe":
        texto = formatear_ultimo_informe(interfaz.informes)
    else:
        texto = "No encontré un manejador activo para esa intención."

    return BotTurnResponse(text=texto, intent=intencion, confidence=confidence, outcome="resuelto", actions=acciones, allow_feedback=True)


__all__ = [
    "despachar_intencion_operativa",
    "preparar_confirmacion_simular",
    "responder_grounding_ayuda",
    "responder_stock",
]

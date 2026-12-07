"""Subpaquete modular para el motor conversacional, grounding, fallback y respuestas del asistente interno."""

from .conversation_state import (
    ConversationState,
    PendingConfirmation,
    TurnSnapshot,
)
from .fallback_handoff import (
    HandoffPlan,
    construir_handoff_equipo,
    construir_respuesta_escalamiento,
    construir_respuesta_fallback,
)
from .formatters import (
    buscar_sustitutos_disponibles,
    buscar_y_formatear_stock,
    formatear_backorders,
    formatear_diagnostico_archivos,
    formatear_metricas_chatbot,
    formatear_pedidos_estancados,
    formatear_planes_fabrica,
    formatear_planes_full,
    formatear_respuesta_criticos,
    formatear_respuesta_stock,
    formatear_ultimo_informe,
)
from .intent_engine import (
    DEFAULT_CLASSIFIER,
    LocalIntentClassifier,
    clasificar_mensaje,
    extraer_confirmacion,
    extraer_entidades_basicas,
    extraer_indice_seleccion,
    extraer_termino_busqueda,
    normalizar_texto,
)
from .intent_parser import detectar_intencion
from .intent_registry import (
    INTENT_BY_NAME,
    INTENT_CATALOG,
    IntentDefinition,
    es_intencion_autorizada,
    obtener_intenciones_rol,
    validar_permiso_intencion,
)
from .knowledge_grounding import (
    GroundingMatch,
    buscar_fichas_grounding,
    formatear_respuesta_grounding,
)
from .protocols import (
    BotTurnResponse,
    ChatAnalyticsProtocol,
    ChatQuickAction,
    IntentClassifierProtocol,
    IntentMatch,
    ResultadoInteraccion,
)
from .role_help import (
    obtener_chips_configuracion,
    obtener_comandos_ayuda,
    obtener_mensaje_bienvenida,
    obtener_pie_ayuda,
)

__all__ = [
    "BotTurnResponse",
    "ChatAnalyticsProtocol",
    "ChatQuickAction",
    "ConversationState",
    "DEFAULT_CLASSIFIER",
    "GroundingMatch",
    "HandoffPlan",
    "INTENT_BY_NAME",
    "INTENT_CATALOG",
    "IntentClassifierProtocol",
    "IntentDefinition",
    "IntentMatch",
    "LocalIntentClassifier",
    "PendingConfirmation",
    "ResultadoInteraccion",
    "TurnSnapshot",
    "buscar_fichas_grounding",
    "buscar_sustitutos_disponibles",
    "buscar_y_formatear_stock",
    "clasificar_mensaje",
    "construir_handoff_equipo",
    "construir_respuesta_escalamiento",
    "construir_respuesta_fallback",
    "detectar_intencion",
    "es_intencion_autorizada",
    "extraer_confirmacion",
    "extraer_entidades_basicas",
    "extraer_indice_seleccion",
    "extraer_termino_busqueda",
    "formatear_backorders",
    "formatear_diagnostico_archivos",
    "formatear_metricas_chatbot",
    "formatear_pedidos_estancados",
    "formatear_planes_fabrica",
    "formatear_planes_full",
    "formatear_respuesta_criticos",
    "formatear_respuesta_grounding",
    "formatear_respuesta_stock",
    "formatear_ultimo_informe",
    "normalizar_texto",
    "obtener_chips_configuracion",
    "obtener_comandos_ayuda",
    "obtener_intenciones_rol",
    "obtener_mensaje_bienvenida",
    "obtener_pie_ayuda",
    "validar_permiso_intencion",
]

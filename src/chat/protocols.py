"""Contratos tipados y protocolos extensibles del subsistema de chatbot interno."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, runtime_checkable

ResultadoInteraccion = Literal[
    "resuelto",
    "confirmacion_pendiente",
    "confirmado",
    "cancelado",
    "fallback_c1",
    "fallback_c2",
    "fallback_c3",
    "escalado",
    "denegado_sod",
    "grounding_ayuda",
    "slot_pendiente",
]


@dataclass(frozen=True, slots=True)
class IntentMatch:
    """Resultado estructurado del motor de clasificación de intenciones."""

    intent: str
    confidence: float
    entities: dict[str, Any] = field(default_factory=dict)
    candidates: tuple[tuple[str, float], ...] = ()
    escalation_reason: str = ""
    via_command: bool = False


@dataclass(frozen=True, slots=True)
class ChatQuickAction:
    """Botón interactivo embebido en una burbuja de respuesta del asistente."""

    label: str
    action_type: Literal["command", "open_button", "open_help_center", "escalate_draft", "confirm", "cancel"]
    payload: str = ""
    destinatario: str = ""
    icon: str = ""


@dataclass(frozen=True, slots=True)
class BotTurnResponse:
    """Respuesta enriquecida producida por un turno del asistente interno."""

    text: str
    intent: str
    confidence: float
    outcome: ResultadoInteraccion
    actions: tuple[ChatQuickAction, ...] = ()
    allow_feedback: bool = True
    turns: int = 1
    switched_to_team: bool = False
    clear_chat: bool = False
    sample_query: str = ""


@runtime_checkable
class IntentClassifierProtocol(Protocol):
    """Puerto extensible para inyectar un clasificador determinista o LLM opcional."""

    def classify(self, mensaje: str, rol: str = "") -> IntentMatch:
        """Clasifica un mensaje en una intención estructurada con confianza y entidades."""
        ...


@runtime_checkable
class ChatAnalyticsProtocol(Protocol):
    """Puerto de persistencia para eventos y métricas conversacionales del chatbot."""

    def registrar_evento_chatbot(
        self,
        usuario: str,
        rol: str,
        intencion: str,
        confianza: float,
        resultado: str,
        turnos: int = 1,
        latencia_ms: int = 0,
        consulta_muestra: str = "",
    ) -> int: ...

    def actualizar_feedback_chatbot(self, evento_id: int, feedback: str) -> bool: ...

    def obtener_metricas_chatbot(self, dias: int = 30) -> dict[str, Any]: ...


__all__ = [
    "BotTurnResponse",
    "ChatAnalyticsProtocol",
    "ChatQuickAction",
    "IntentClassifierProtocol",
    "IntentMatch",
    "ResultadoInteraccion",
]

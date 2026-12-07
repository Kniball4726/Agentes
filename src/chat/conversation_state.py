"""Máquina de estado conversacional acotada por sesión/usuario (máx. 5 turnos)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

MAX_ACTIVE_TURNS = 5
DEFAULT_TTL_SECONDS = 600.0


@dataclass(slots=True)
class PendingConfirmation:
    """Acción operativa que requiere confirmación explícita antes de ejecutarse."""

    intent: str
    summary: str
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class TurnSnapshot:
    """Resumen liviano de un turno para construir handoff contextual al equipo."""

    user_message: str
    intent: str
    outcome: str


@dataclass(slots=True)
class ConversationState:
    """Estado conversacional acotado en memoria por sesión y usuario."""

    username: str = ""
    role: str = ""
    pending_slot: str | None = None
    pending_confirmation: PendingConfirmation | None = None
    last_stock_options: list[tuple[str, str]] = field(default_factory=list)
    consecutive_fallbacks: int = 0
    active_flow_turns: int = 0
    recent_turns: list[TurnSnapshot] = field(default_factory=list)
    tracked_entities: dict[str, str] = field(default_factory=dict)
    last_activity_ts: float = field(default_factory=time.monotonic)
    max_turns: int = MAX_ACTIVE_TURNS
    ttl_seconds: float = DEFAULT_TTL_SECONDS

    def sync_user(self, username: str, role: str, now: float | None = None) -> None:
        """Reinicia el contexto automáticamente si cambia el usuario, rol o vence el TTL."""
        ts = time.monotonic() if now is None else now
        u_norm = (username or "").strip().casefold()
        r_norm = (role or "").strip().casefold()
        user_changed = (self.username and self.username != u_norm) or (self.role and self.role != r_norm)
        ttl_expired = (ts - self.last_activity_ts) > self.ttl_seconds
        if user_changed or ttl_expired:
            self.reset(username=u_norm, role=r_norm, now=ts)
            return
        self.username = u_norm
        self.role = r_norm
        self.last_activity_ts = ts

    def reset(self, username: str = "", role: str = "", now: float | None = None) -> None:
        """Limpia todo estado multi-turno y contadores de fallback."""
        self.username = (username or "").strip().casefold()
        self.role = (role or "").strip().casefold()
        self.pending_slot = None
        self.pending_confirmation = None
        self.last_stock_options.clear()
        self.consecutive_fallbacks = 0
        self.active_flow_turns = 0
        self.recent_turns.clear()
        self.tracked_entities.clear()
        self.last_activity_ts = time.monotonic() if now is None else now

    def clear_pending_flow(self) -> None:
        """Descarta slots/confirmaciones en curso sin perder entidades útiles para handoff."""
        self.pending_slot = None
        self.pending_confirmation = None
        self.active_flow_turns = 0

    def advance_flow_turn(self) -> int:
        """Incrementa el turno del flujo activo respetando el límite de 5 turnos."""
        self.active_flow_turns += 1
        if self.active_flow_turns > self.max_turns:
            self.clear_pending_flow()
            return 1
        return self.active_flow_turns

    def record_turn(
        self,
        user_message: str,
        intent: str,
        outcome: str,
        *,
        entities: dict[str, str] | None = None,
    ) -> None:
        """Registra un turno reciente acotado a los últimos 5 intercambios."""
        resumen_msg = " ".join((user_message or "").strip().split())[:140]
        self.recent_turns.append(TurnSnapshot(user_message=resumen_msg, intent=intent, outcome=outcome))
        if len(self.recent_turns) > self.max_turns:
            self.recent_turns = self.recent_turns[-self.max_turns :]
        if entities:
            for k, v in entities.items():
                if v:
                    self.tracked_entities[k] = v

        if outcome.startswith("fallback_"):
            self.consecutive_fallbacks += 1
        elif outcome in ("resuelto", "grounding_ayuda", "confirmado", "cancelado", "escalado"):
            self.consecutive_fallbacks = 0

    def set_stock_options(self, options: list[tuple[str, str]]) -> None:
        """Guarda opciones recientes de productos/sustitutos para selección por índice en el siguiente turno."""
        self.last_stock_options = list(options[:5])

    def resolve_stock_selection(self, index: int) -> str | None:
        """Devuelve el código SKU correspondiente a un índice base-0 de resultados previos."""
        if 0 <= index < len(self.last_stock_options):
            return self.last_stock_options[index][0]
        return None


__all__ = [
    "ConversationState",
    "DEFAULT_TTL_SECONDS",
    "MAX_ACTIVE_TURNS",
    "PendingConfirmation",
    "TurnSnapshot",
]

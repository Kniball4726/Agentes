"""Despacho multicanal de respaldo para alertas SLA (Telegram + Chat de Equipo, QA-safe)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Callable

from .core.environment import get_data_dir
from .core.sanitize_utils import escapar_html_telegram
from .integrations.telegram_notifier import cargar_config_telegram, enviar_mensaje_telegram
from .orders import OrderStore

logger = logging.getLogger("stockagent.alertas.canales")


def _resumen_compacto_chat(asunto: str, cuerpo: str, max_chars: int = 900) -> str:
    """Compacta el resumen SLA para publicarlo de forma legible en el Chat de Equipo."""
    lineas_utiles = [ln.strip() for ln in (cuerpo or "").splitlines() if ln.strip()]
    bloque = f"🔔 {asunto}\n" + "\n".join(lineas_utiles[:14])
    if len(bloque) > max_chars:
        return bloque[: max_chars - 1].rstrip() + "…"
    return bloque


def despachar_alertas_respaldo(
    *,
    asunto: str,
    cuerpo: str,
    total_alertas: int,
    ruta_pedidos_db: Path | None = None,
    order_store: Any | None = None,
    cargar_tg_fn: Callable[[], dict[str, Any]] | None = None,
    enviar_tg_fn: Callable[..., tuple[bool, str]] | None = None,
) -> dict[str, Any]:
    """Envía alertas SLA a Chat de Equipo y Telegram cuando SMTP no está configurado o falla.

    Respeta el aislamiento Prod vs. QA resolviendo `pedidos.sqlite3` desde `get_data_dir()`
    cuando no se inyecta `order_store` ni `ruta_pedidos_db`.
    """
    resultado: dict[str, Any] = {
        "chat_equipo": False,
        "telegram": False,
        "canales_exitosos": [],
    }
    if int(total_alertas or 0) <= 0:
        return resultado

    # 1) Canal interno garantizado: Chat de Equipo del ambiente activo
    try:
        store = order_store or OrderStore(ruta_pedidos_db or (get_data_dir() / "pedidos.sqlite3"))
        if hasattr(store, "enviar_mensaje_chat"):
            store.enviar_mensaje_chat(
                emisor="Alertas SLA",
                mensaje=_resumen_compacto_chat(asunto, cuerpo),
                destinatario="Todos",
            )
            resultado["chat_equipo"] = True
            resultado["canales_exitosos"].append("Chat Equipo")
    except Exception as exc_chat:
        logger.warning("No se pudo publicar respaldo SLA en Chat de Equipo: %s", exc_chat)

    # 2) Canal externo de respaldo: Telegram (solo si está activo y con credenciales)
    try:
        cfg_loader = cargar_tg_fn or cargar_config_telegram
        cfg_tg = cfg_loader() or {}
        if cfg_tg.get("activo") and cfg_tg.get("bot_token") and cfg_tg.get("chat_id"):
            sender = enviar_tg_fn or enviar_mensaje_telegram
            texto_html = (
                f"<b>{escapar_html_telegram(asunto)}</b>\n\n"
                f"<pre>{escapar_html_telegram(cuerpo[:2500])}</pre>"
            )
            ok_tg, msg_tg = sender(texto_html, config=cfg_tg, sync=True)
            if ok_tg:
                resultado["telegram"] = True
                resultado["canales_exitosos"].append("Telegram")
            else:
                logger.warning("Respaldo SLA por Telegram no pudo enviarse: %s", msg_tg)
    except Exception as exc_tg:
        logger.warning("Error inesperado en respaldo SLA por Telegram: %s", exc_tg)

    return resultado


__all__ = ["despachar_alertas_respaldo"]

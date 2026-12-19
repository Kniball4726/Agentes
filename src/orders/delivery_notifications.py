"""Despacho inmediato de notificaciones de entrega de reparto (campanita admin + Chat Equipo)."""

from __future__ import annotations

import logging
from typing import Any

from ..core.sanitize_utils import limpiar_texto_seguro

logger = logging.getLogger("stockagent.orders.delivery_notifications")


def notificar_entrega_reparto_admin(
    *,
    order_store: Any,
    product_store: Any | None,
    user_store: Any | None,
    nota_pedido: str,
    cliente: str,
    cadete_username: str,
    entregado_at: str,
    sincronizacion_tardia: bool = False,
    geofence_estado: str = "",
    distancia_m: float | None = None,
    es_excepcion: bool = False,
    motivo_excepcion: str = "",
) -> dict[str, bool]:
    """Notifica de inmediato al rol `administrador` vía campanita interna y Chat Equipo.

    Es tolerante a fallos parciales: nunca revierte una entrega ya confirmada en SQLite.
    """
    nota_safe = limpiar_texto_seguro(nota_pedido, max_len=80)
    cliente_safe = limpiar_texto_seguro(cliente, max_len=120)
    cadete_safe = limpiar_texto_seguro(cadete_username, max_len=80)
    hora_safe = limpiar_texto_seguro(entregado_at, max_len=40)
    motivo_safe = limpiar_texto_seguro(motivo_excepcion, max_len=240)
    estado_geo = limpiar_texto_seguro(geofence_estado, max_len=40)
    sufijo_tardia = " (sincronizado al recuperar conexión)" if sincronizacion_tardia else ""
    dist_txt = f" a {int(round(distancia_m))} m" if distancia_m is not None else ""

    if es_excepcion:
        titulo = f"⚠️ Entrega con excepción · Remito #{nota_safe}"
        mensaje = (
            f"El cadete '{cadete_safe}' confirmó el remito #{nota_safe} ({cliente_safe}) "
            f"el {hora_safe}{sufijo_tardia} CON EXCEPCIÓN ({estado_geo or 'fuera_de_radio'}{dist_txt}). "
            f"Motivo: {motivo_safe}"
        )
        notif_type = "entrega_reparto_excepcion"
        prefijo_chat = "⚠️"
    else:
        titulo = f"Entrega confirmada · Remito #{nota_safe}"
        mensaje = (
            f"El cadete '{cadete_safe}' entregó el remito #{nota_safe} "
            f"({cliente_safe}) el {hora_safe}{sufijo_tardia}"
            + (f" (GPS verificado{dist_txt})." if dist_txt else ".")
        )
        notif_type = "entrega_reparto"
        prefijo_chat = "📦"

    detalles = f"Remito: {nota_safe} | Cliente: {cliente_safe} | Hora: {hora_safe}"
    if estado_geo:
        detalles += f" | Geofence: {estado_geo}{dist_txt}"
    if motivo_safe:
        detalles += f" | Motivo: {motivo_safe}"

    resultado = {"campanita": False, "chat_equipo": False}

    # 1) Campanita interna de administrador (productos.sqlite3 del ambiente activo)
    if product_store is not None and hasattr(product_store, "create_admin_notification"):
        try:
            product_store.create_admin_notification(
                title=titulo,
                message=mensaje,
                operator_username=cadete_safe,
                notification_type=notif_type,
                details=detalles,
            )
            resultado["campanita"] = True
        except Exception as exc:
            logger.warning("No se pudo crear notificación de campanita para entrega %s: %s", nota_safe, exc)

    # 2) Chat Equipo dirigido a cuentas `logistica` y `administrador` activas
    if order_store is not None and hasattr(order_store, "enviar_mensaje_chat"):
        try:
            receptores: list[str] = []
            if user_store is not None and hasattr(user_store, "list_users"):
                usuarios = user_store.list_users(include_master=False)
                receptores = [
                    u.username
                    for u in usuarios
                    if getattr(u, "active", False)
                    and str(getattr(u, "role", "")).lower() in ("administrador", "logistica")
                ]
            destinatarios = receptores or ["Todos"]
            texto_chat = f"{prefijo_chat} {titulo}\n{mensaje}"
            for dest in destinatarios:
                order_store.enviar_mensaje_chat(
                    emisor="Sistema Reparto",
                    mensaje=texto_chat,
                    destinatario=dest,
                )
            resultado["chat_equipo"] = True
        except Exception as exc:
            logger.warning("No se pudo publicar entrega %s en Chat Equipo: %s", nota_safe, exc)

    return resultado


__all__ = ["notificar_entrega_reparto_admin"]

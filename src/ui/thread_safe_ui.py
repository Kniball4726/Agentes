"""Utilidades thread-safe para despachar actualizaciones de UI al event loop de Flet."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable

logger = logging.getLogger(__name__)


def obtener_loop_pagina(page: Any) -> asyncio.AbstractEventLoop | None:
    """Obtiene el event loop activo asociado a una sesión Flet real, o None si no aplica."""
    if page is None:
        return None
    session = getattr(page, "session", None)
    conn = getattr(session, "connection", None) if session is not None else None
    loop = getattr(conn, "loop", None) if conn is not None else None
    if isinstance(loop, asyncio.AbstractEventLoop) and not loop.is_closed() and loop.is_running():
        return loop
    return None


def _esta_en_hilo_loop(loop: asyncio.AbstractEventLoop) -> bool:
    """Retorna True si el hilo actual es el dueño del event loop indicado."""
    try:
        return asyncio.get_running_loop() is loop
    except RuntimeError:
        return False


def ejecutar_en_loop_ui(
    page: Any,
    accion: Callable[[], Any],
    *,
    forzar_asincrono: bool = False,
    on_error: Callable[[Exception], None] | None = None,
) -> bool:
    """Ejecuta `accion` de forma segura en el hilo dueño del event loop de `page`.

    - Si se invoca desde un hilo trabajador (`asyncio.to_thread` / `threading.Thread`),
      despacha mediante `loop.call_soon_threadsafe` para evitar carreras sobre
      `Session.patch_control`, `ObjectPatch` y `asyncio.Queue` de Flet Web.
    - Si `forzar_asincrono=True` y existe un loop activo, encola sin bloquear al emisor.
    - En pruebas unitarias o páginas sin loop activo, ejecuta de forma síncrona.
    """
    loop = obtener_loop_pagina(page)

    def _invocar_seguro() -> None:
        try:
            accion()
        except Exception as exc:
            if callable(on_error):
                try:
                    on_error(exc)
                except Exception:
                    pass
            else:
                logger.debug("Error ejecutando callback en loop UI: %s", exc)

    if loop is not None:
        en_loop = _esta_en_hilo_loop(loop)
        if not en_loop:
            try:
                loop.call_soon_threadsafe(_invocar_seguro)
                return True
            except RuntimeError as exc:
                if callable(on_error):
                    on_error(exc)
                return False
        if forzar_asincrono:
            try:
                loop.call_soon(_invocar_seguro)
                return True
            except RuntimeError as exc:
                if callable(on_error):
                    on_error(exc)
                return False

    if callable(on_error):
        try:
            accion()
        except Exception as exc:
            on_error(exc)
            return False
        return True

    accion()
    return True

"""Normalización de texto y detección local de intenciones operativas.

Fachada retrocompatible sobre `src/chat/intent_engine.py`.
"""

from __future__ import annotations

from .intent_engine import (
    clasificar_mensaje,
    extraer_termino_busqueda,
    normalizar_texto,
)


def detectar_intencion(mensaje: str) -> str:
    """Detecta la intención operativa principal del usuario a partir de su mensaje."""
    return clasificar_mensaje(mensaje).intent


__all__ = [
    "detectar_intencion",
    "extraer_termino_busqueda",
    "normalizar_texto",
]

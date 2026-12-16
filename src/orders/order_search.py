"""Reglas puras de normalización, escape y autorización para búsqueda de pedidos."""

from __future__ import annotations

from dataclasses import dataclass
import re

from ..core.exceptions import OrderValidationError
from .models import Pedido

MAX_TERMINO_BUSQUEDA_CHARS = 120
DEFAULT_LIMIT_BUSQUEDA_PEDIDOS = 50
MAX_LIMIT_BUSQUEDA_PEDIDOS = 100
ROLES_BUSQUEDA_PANEL_OPERADOR: frozenset[str] = frozenset({"operador"})
ROLES_SEGREGADOS_BUSQUEDA_PEDIDOS: frozenset[str] = frozenset({"master", "picker"})

_RE_FECHA_LOCAL_COMPLETA = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
_RE_FECHA_LOCAL_PARCIAL = re.compile(r"\b(\d{1,2})/(\d{1,2})\b")
_RE_ESPACIOS = re.compile(r"\s+")


@dataclass(frozen=True)
class ResultadoBusquedaPedidos:
    """Resultado tipado e inmutable de una consulta paginada de pedidos."""

    pedidos: tuple[Pedido, ...]
    total: int
    termino_normalizado: str
    solo_turno_actual: bool
    truncado: bool


def normalizar_termino_busqueda(termino: str | None) -> str:
    """Recorta espacios, colapsa separadores repetidos y acota longitud segura."""
    if not termino:
        return ""
    limpio = _RE_ESPACIOS.sub(" ", str(termino)).strip()
    if len(limpio) > MAX_TERMINO_BUSQUEDA_CHARS:
        return limpio[:MAX_TERMINO_BUSQUEDA_CHARS].strip()
    return limpio


def escapar_like_sqlite(texto: str) -> str:
    """Escapa comodines de SQLite (`\\`, `%`, `_`) para usar con `ESCAPE '\\'`."""
    return texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def extraer_fecha_iso_desde_termino(termino: str) -> str | None:
    """Convierte fechas locales `DD/MM/AAAA` (o `DD/MM`) a fragmento ISO `AAAA-MM-DD` (o `-MM-DD`)."""
    texto = normalizar_termino_busqueda(termino)
    if not texto:
        return None
    m_full = _RE_FECHA_LOCAL_COMPLETA.search(texto)
    if m_full:
        dia, mes, anio = int(m_full.group(1)), int(m_full.group(2)), int(m_full.group(3))
        if 1 <= mes <= 12 and 1 <= dia <= 31:
            return f"{anio:04d}-{mes:02d}-{dia:02d}"
        return None
    m_parcial = _RE_FECHA_LOCAL_PARCIAL.search(texto)
    if m_parcial:
        dia, mes = int(m_parcial.group(1)), int(m_parcial.group(2))
        if 1 <= mes <= 12 and 1 <= dia <= 31:
            return f"-{mes:02d}-{dia:02d}"
    return None


def acotar_limite_busqueda(limit: int | None) -> int:
    """Acota el límite de filas devueltas al rango seguro `[1, MAX_LIMIT_BUSQUEDA_PEDIDOS]`."""
    if limit is None or isinstance(limit, bool):
        return DEFAULT_LIMIT_BUSQUEDA_PEDIDOS
    try:
        valor = int(limit)
    except (TypeError, ValueError):
        return DEFAULT_LIMIT_BUSQUEDA_PEDIDOS
    return max(1, min(valor, MAX_LIMIT_BUSQUEDA_PEDIDOS))


def validar_rol_busqueda_panel_operador(rol: str | None) -> None:
    """Exige estrictamente el rol `operador` para la barra buscadora del panel operador."""
    rol_norm = (rol or "").strip().lower()
    if rol_norm not in ROLES_BUSQUEDA_PANEL_OPERADOR:
        raise OrderValidationError(
            "La barra buscadora del panel principal está reservada exclusivamente al rol operador.",
            campo="rol",
        )


def validar_rol_consulta_pedidos(rol: str | None) -> None:
    """Rechaza roles segregados por SoD (`master`, `picker`) al consultar pedidos operativos."""
    if rol is None:
        return
    rol_norm = str(rol).strip().lower()
    if not rol_norm or rol_norm in ROLES_SEGREGADOS_BUSQUEDA_PEDIDOS:
        raise OrderValidationError(
            f"El rol '{rol_norm or 'sin_rol'}' no tiene permiso para consultar pedidos operativos.",
            campo="rol",
        )


__all__ = [
    "DEFAULT_LIMIT_BUSQUEDA_PEDIDOS",
    "MAX_LIMIT_BUSQUEDA_PEDIDOS",
    "MAX_TERMINO_BUSQUEDA_CHARS",
    "ROLES_BUSQUEDA_PANEL_OPERADOR",
    "ROLES_SEGREGADOS_BUSQUEDA_PEDIDOS",
    "ResultadoBusquedaPedidos",
    "acotar_limite_busqueda",
    "escapar_like_sqlite",
    "extraer_fecha_iso_desde_termino",
    "normalizar_termino_busqueda",
    "validar_rol_busqueda_panel_operador",
    "validar_rol_consulta_pedidos",
]

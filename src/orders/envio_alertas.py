"""Dominio puro de umbrales y niveles para envíos despachados sin confirmación de entrega.

Este módulo no depende de Flet ni de SQLite: solo normaliza la configuración de
alertas, valida los umbrales y clasifica la antigüedad de un envío. Es la única
fuente de verdad para que el resumen diario y la bandeja usen los mismos valores.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

UMBRAL_SIN_ENTREGA_HORAS = 72
UMBRAL_SIN_ENTREGA_CRITICO_HORAS = 120
MAX_UMBRAL_HORAS = 24 * 60

CLAVE_UMBRAL_ALERTA = "horas_sla_sin_entrega"
CLAVE_UMBRAL_CRITICO = "horas_sla_sin_entrega_critico"

NIVELES_SIN_ENTREGA: tuple[str, ...] = ("alerta", "critico")


@dataclass(frozen=True)
class UmbralesSinEntrega:
    """Par de umbrales (horas) que separa alerta temprana de crítico."""

    alerta: int = UMBRAL_SIN_ENTREGA_HORAS
    critico: int = UMBRAL_SIN_ENTREGA_CRITICO_HORAS


def _entero_positivo(valor: Any, defecto: int) -> int:
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return defecto
    return numero if numero > 0 else defecto


def leer_umbrales_sin_entrega(config_alertas: Mapping[str, Any] | None) -> UmbralesSinEntrega:
    """Lee y normaliza los umbrales de la sección ``alertas`` de la configuración.

    Una configuración previa sin las claves nuevas (o con valores inválidos) cae
    en los valores por defecto, sin lanzar excepciones.
    """
    cfg: Mapping[str, Any] = config_alertas or {}
    alerta = _entero_positivo(cfg.get(CLAVE_UMBRAL_ALERTA), UMBRAL_SIN_ENTREGA_HORAS)
    critico = _entero_positivo(cfg.get(CLAVE_UMBRAL_CRITICO), UMBRAL_SIN_ENTREGA_CRITICO_HORAS)
    if critico <= alerta:
        return UmbralesSinEntrega()
    return UmbralesSinEntrega(alerta=alerta, critico=critico)


def validar_umbrales(alerta: int, critico: int) -> list[str]:
    """Devuelve la lista de errores de validación (vacía si los umbrales son válidos)."""
    errores: list[str] = []
    try:
        valor_alerta = int(alerta)
    except (TypeError, ValueError):
        return ["El umbral de alerta debe ser un número entero de horas."]
    try:
        valor_critico = int(critico)
    except (TypeError, ValueError):
        return ["El umbral crítico debe ser un número entero de horas."]

    if valor_alerta <= 0 or valor_alerta > MAX_UMBRAL_HORAS:
        errores.append(
            f"El umbral de alerta debe estar entre 1 y {MAX_UMBRAL_HORAS} horas."
        )
    if valor_critico <= 0 or valor_critico > MAX_UMBRAL_HORAS:
        errores.append(
            f"El umbral crítico debe estar entre 1 y {MAX_UMBRAL_HORAS} horas."
        )
    if not errores and valor_critico <= valor_alerta:
        errores.append("El umbral crítico debe ser mayor que el umbral de alerta.")
    return errores


def clasificar_nivel(horas: float, umbrales: UmbralesSinEntrega) -> str:
    """Clasifica la antigüedad en ``"critico"`` o ``"alerta"`` (nunca ambos)."""
    try:
        horas_efectivas = float(horas)
    except (TypeError, ValueError):
        horas_efectivas = 0.0
    return "critico" if horas_efectivas >= umbrales.critico else "alerta"


def texto_nivel(nivel: str) -> str:
    """Etiqueta legible del nivel, accesible sin depender del color."""
    return "Crítico" if str(nivel or "").strip().lower() == "critico" else "Alerta temprana"


def formatear_antiguedad(horas: float) -> str:
    """Formatea la antigüedad en horas/días para mostrar en bandeja y resumen."""
    try:
        total = max(0.0, float(horas))
    except (TypeError, ValueError):
        total = 0.0
    if total >= 48:
        dias = total / 24.0
        return f"{dias:.1f} días ({total:.0f} h)"
    return f"{total:.0f} h"


__all__ = [
    "CLAVE_UMBRAL_ALERTA",
    "CLAVE_UMBRAL_CRITICO",
    "MAX_UMBRAL_HORAS",
    "NIVELES_SIN_ENTREGA",
    "UMBRAL_SIN_ENTREGA_CRITICO_HORAS",
    "UMBRAL_SIN_ENTREGA_HORAS",
    "UmbralesSinEntrega",
    "clasificar_nivel",
    "formatear_antiguedad",
    "leer_umbrales_sin_entrega",
    "texto_nivel",
    "validar_umbrales",
]

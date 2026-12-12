"""Dominio puro para el cálculo y decisión de ETA en backorders (feature 017)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

PLAZO_DEFAULT_DIAS = 15
PLAZO_MIN_DIAS = 1
PLAZO_MAX_DIAS = 365
ACCIONES_ETA: tuple[str, ...] = ("actualizada", "conservada", "marcada_revisar")


class PlazoInvalidoError(ValueError):
    """Excepción tipada cuando el plazo de reposición no es un entero positivo válido."""

    def __init__(self, mensaje: str, *, detalles: dict[str, Any] | None = None) -> None:
        super().__init__(mensaje)
        self.detalles = detalles or {}


@dataclass(frozen=True)
class PlazoConfig:
    """Configuración inmutable de plazos de reposición y modo de días hábiles."""

    global_dias: int
    por_producto: Mapping[str, int]
    usar_dias_habiles: bool = False


def validar_plazo(dias: Any) -> int:
    """Valida y devuelve el número de días del plazo, rechazando valores inválidos o fuera de rango."""
    if isinstance(dias, bool):
        raise PlazoInvalidoError(
            "El plazo de reposición debe ser un número entero.",
            detalles={"valor": dias},
        )
    try:
        val = int(dias)
    except (TypeError, ValueError) as exc:
        raise PlazoInvalidoError(
            f"El plazo de reposición '{dias}' no es un número entero válido.",
            detalles={"valor": dias},
        ) from exc

    if val < PLAZO_MIN_DIAS or val > PLAZO_MAX_DIAS:
        raise PlazoInvalidoError(
            f"El plazo de reposición debe estar entre {PLAZO_MIN_DIAS} y {PLAZO_MAX_DIAS} días.",
            detalles={"valor": val, "min": PLAZO_MIN_DIAS, "max": PLAZO_MAX_DIAS},
        )
    return val


def resolver_plazo(sku: str, config: PlazoConfig) -> int:
    """Resuelve el plazo de reposición para un SKU, priorizando el override específico sobre el global."""
    codigo = (sku or "").strip().upper()
    overrides = {str(k).strip().upper(): int(v) for k, v in config.por_producto.items()}
    if codigo in overrides:
        return max(PLAZO_MIN_DIAS, min(PLAZO_MAX_DIAS, overrides[codigo]))
    return max(PLAZO_MIN_DIAS, min(PLAZO_MAX_DIAS, int(config.global_dias)))


def calcular_eta(confirmacion: date, plazo_dias: int, *, dias_habiles: bool = False) -> date:
    """Calcula la fecha estimada de llegada sumando el plazo a la fecha de confirmación.

    Si ``dias_habiles=True``, excluye sábados y domingos (conteo simple de días laborables).
    """
    plazo = validar_plazo(plazo_dias)
    actual = confirmacion
    if not dias_habiles:
        return actual + timedelta(days=plazo)

    agregados = 0
    while agregados < plazo:
        actual += timedelta(days=1)
        if actual.weekday() < 5:  # Lunes a viernes
            agregados += 1
    return actual


def _parsear_fecha_iso(texto: str) -> date | None:
    txt = (texto or "").strip()[:10]
    if not txt:
        return None
    try:
        return date.fromisoformat(txt)
    except ValueError:
        return None


def decidir_eta(actual: str, calculada: date) -> tuple[str, str]:
    """Compara la ETA vigente con la calculada aplicando la regla de no empeorar silenciosamente (`RF-08`).

    Devuelve ``(eta_final_iso, accion)`` donde acción es:
    - ``'actualizada'``: no había ETA o la calculada es posterior a la vigente.
    - ``'conservada'``: la ETA vigente era posterior a la calculada; se conserva y se marca para revisión.
    """
    calc_iso = calculada.isoformat()
    vigente_dt = _parsear_fecha_iso(actual)
    if vigente_dt is None:
        return calc_iso, "actualizada"

    vigente_iso = vigente_dt.isoformat()
    if calc_iso >= vigente_iso:
        # La calculada es igual o posterior (más lejana): se actualiza o mantiene
        accion = "actualizada" if calc_iso > vigente_iso else "conservada"
        return calc_iso, accion

    # La calculada es anterior (más próxima) a una ETA que ya era posterior: REGLA DE NO EMPEORAR
    return vigente_iso, "marcada_revisar"


__all__ = [
    "ACCIONES_ETA",
    "PLAZO_DEFAULT_DIAS",
    "PLAZO_MAX_DIAS",
    "PLAZO_MIN_DIAS",
    "PlazoConfig",
    "PlazoInvalidoError",
    "calcular_eta",
    "decidir_eta",
    "resolver_plazo",
    "validar_plazo",
]

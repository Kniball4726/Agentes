"""Máquina de estados formal del ciclo de vida OMS de pedidos con validación SoD."""

from __future__ import annotations

from ..core.exceptions import OrderValidationError

ESTADOS_CICLO_OMS: tuple[str, ...] = (
    "reservado",
    "en_backorder",
    "armado",
    "parcialmente_despachado",
    "despachado",
    "entregado",
    "anulado",
    "devuelto",
)

ESTADOS_TERMINALES_OMS: frozenset[str] = frozenset({"anulado", "devuelto"})
ESTADOS_POST_DESPACHO_OMS: frozenset[str] = frozenset({
    "parcialmente_despachado",
    "despachado",
    "entregado",
    "devuelto",
})
ESTADOS_ESTANCABLES_SLA: tuple[str, ...] = ("reservado", "armado", "parcialmente_despachado")

TRANSICIONES_NORMALES_OMS: dict[str, frozenset[str]] = {
    "reservado": frozenset({"armado", "en_backorder", "parcialmente_despachado", "despachado", "anulado"}),
    "en_backorder": frozenset({"armado", "parcialmente_despachado", "despachado", "anulado"}),
    "armado": frozenset({"en_backorder", "parcialmente_despachado", "despachado", "anulado"}),
    "parcialmente_despachado": frozenset({"despachado", "devuelto"}),
    "despachado": frozenset({"entregado", "devuelto"}),
    "entregado": frozenset({"devuelto"}),
    "anulado": frozenset(),
    "devuelto": frozenset(),
}

TRANSICIONES_RETROCESO_ADMIN: dict[str, frozenset[str]] = {
    "despachado": frozenset({"armado", "parcialmente_despachado"}),
    "entregado": frozenset({"despachado", "armado"}),
}


def derivar_estado_ciclo(
    estado: str,
    estado_despacho: str,
    estado_ciclo_explicit: str = "",
) -> str:
    """Normaliza el estado de ciclo OMS preservando compatibilidad con filas heredadas."""
    ciclo = (estado_ciclo_explicit or "").strip().lower()
    if ciclo in ESTADOS_CICLO_OMS:
        return ciclo
    est = (estado or "").strip().lower()
    if est == "anulado":
        return "anulado"
    desp = (estado_despacho or "armado").strip().lower()
    if desp in ESTADOS_CICLO_OMS:
        return desp
    return "armado"


def validar_transicion_oms(
    estado_actual: str,
    estado_nuevo: str,
    *,
    rol: str = "",
    permitir_retroceso: bool = False,
    motivo: str = "",
) -> None:
    """Valida una transición OMS aplicando reglas de secuencia, SoD y motivo obligatorio."""
    actual = (estado_actual or "armado").strip().lower()
    nuevo = (estado_nuevo or "").strip().lower()
    rol_norm = (rol or "").strip().lower()
    motivo_limpio = (motivo or "").strip()

    if actual not in ESTADOS_CICLO_OMS:
        raise OrderValidationError(f"Estado de origen inválido: '{estado_actual}'.")
    if nuevo not in ESTADOS_CICLO_OMS:
        raise OrderValidationError(f"Estado de destino inválido: '{estado_nuevo}'.")
    if actual == nuevo:
        raise OrderValidationError(f"El pedido ya figura en estado '{actual}'.")

    if actual in ESTADOS_TERMINALES_OMS:
        raise OrderValidationError(
            f"El pedido se encuentra en estado terminal '{actual}' y no admite nuevas transiciones."
        )

    # Anulación bloqueada post-despacho (exige devolución formal RMA `devuelto` por administrador)
    if nuevo == "anulado" and actual in ESTADOS_POST_DESPACHO_OMS:
        raise OrderValidationError(
            f"No se puede anular un pedido que ya figura como '{actual}'. "
            "Un administrador debe registrar una devolución formal ('devuelto') indicando motivo."
        )

    # Devolución RMA exclusiva de administrador con motivo obligatorio
    if nuevo == "devuelto":
        if actual not in ("parcialmente_despachado", "despachado", "entregado"):
            raise OrderValidationError(
                f"Solo pueden devolverse pedidos despachados o entregados (actual: '{actual}')."
            )
        if rol_norm != "administrador":
            raise OrderValidationError(
                "Solo un administrador puede registrar la devolución ('devuelto') de un pedido despachado."
            )
        if not motivo_limpio:
            raise OrderValidationError(
                "Debes indicar un motivo obligatorio para registrar la devolución del pedido."
            )
        return

    # Transiciones normales hacia adelante
    if nuevo in TRANSICIONES_NORMALES_OMS.get(actual, frozenset()):
        return

    # Retrocesos controlados
    if nuevo in TRANSICIONES_RETROCESO_ADMIN.get(actual, frozenset()):
        if not permitir_retroceso and rol_norm != "administrador":
            raise OrderValidationError(
                "Solo un administrador puede retroceder el estado de un pedido."
            )
        return

    raise OrderValidationError(
        f"Transición OMS inválida: '{actual}' -> '{nuevo}'."
    )


__all__ = [
    "ESTADOS_CICLO_OMS",
    "ESTADOS_ESTANCABLES_SLA",
    "ESTADOS_POST_DESPACHO_OMS",
    "ESTADOS_TERMINALES_OMS",
    "TRANSICIONES_NORMALES_OMS",
    "TRANSICIONES_RETROCESO_ADMIN",
    "derivar_estado_ciclo",
    "validar_transicion_oms",
]

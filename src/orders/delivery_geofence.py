"""Validación pura de geofencing GPS y excepción auditada para entregas de cadete (Feature 029)."""

from __future__ import annotations

from dataclasses import dataclass
import math

from ..core.exceptions import OrderValidationError
from ..core.sanitize_utils import limpiar_texto_seguro
from ..integrations.maps_config_store import DEFAULT_RADIO_ENTREGA_METROS
from ..integrations.osm_routing_service import haversine_km

GEOFENCE_DENTRO_RADIO = "dentro_radio"
GEOFENCE_FUERA_DE_RADIO = "fuera_de_radio"
GEOFENCE_SIN_COORDENADAS = "sin_coordenadas_cliente"
GEOFENCE_SIN_GPS = "sin_gps"

MIN_MOTIVO_EXCEPCION_CHARS = 5
MAX_MOTIVO_EXCEPCION_CHARS = 240


@dataclass(frozen=True)
class ResultadoGeofence:
    """Resultado determinista de la validación server-side de proximidad GPS."""

    estado: str
    es_excepcion: bool
    distancia_m: float | None
    entrega_lat: float | None
    entrega_lng: float | None
    accuracy_m: float | None
    motivo_excepcion: str
    radio_metros: int


def _normalizar_coordenada(
    lat: float | None,
    lng: float | None,
) -> tuple[float | None, float | None]:
    if lat is None or lng is None:
        return None, None
    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (TypeError, ValueError) as exc:
        raise OrderValidationError("Las coordenadas GPS recibidas son inválidas.") from exc
    if not (math.isfinite(lat_f) and math.isfinite(lng_f)):
        raise OrderValidationError("Las coordenadas GPS deben ser valores finitos.")
    if not (-90.0 <= lat_f <= 90.0) or not (-180.0 <= lng_f <= 180.0):
        raise OrderValidationError("Las coordenadas GPS están fuera de rango geográfico válido.")
    if abs(lat_f) < 1e-6 and abs(lng_f) < 1e-6:
        raise OrderValidationError("Las coordenadas GPS (0, 0) no son válidas.")
    return round(lat_f, 6), round(lng_f, 6)


def _normalizar_accuracy(accuracy_m: float | None) -> float | None:
    if accuracy_m is None:
        return None
    try:
        acc = float(accuracy_m)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(acc) or acc < 0:
        return None
    return round(min(acc, 50_000.0), 1)


def evaluar_geofence_entrega(
    *,
    cliente_lat: float | None,
    cliente_lng: float | None,
    entrega_lat: float | None,
    entrega_lng: float | None,
    accuracy_m: float | None = None,
    radio_metros: int = DEFAULT_RADIO_ENTREGA_METROS,
    forzar_excepcion: bool = False,
    motivo_excepcion: str = "",
) -> ResultadoGeofence:
    """Evalúa proximidad GPS contra las coordenadas del cliente y exige excepción auditada si aplica."""
    radio_val = max(50, min(int(radio_metros or DEFAULT_RADIO_ENTREGA_METROS), 1000))
    lat_e, lng_e = _normalizar_coordenada(entrega_lat, entrega_lng)
    acc_e = _normalizar_accuracy(accuracy_m)
    motivo_limpio = limpiar_texto_seguro(motivo_excepcion, max_len=MAX_MOTIVO_EXCEPCION_CHARS)

    lat_c: float | None = None
    lng_c: float | None = None
    if cliente_lat is not None and cliente_lng is not None:
        try:
            lat_c = float(cliente_lat)
            lng_c = float(cliente_lng)
            if not (math.isfinite(lat_c) and math.isfinite(lng_c)):
                lat_c, lng_c = None, None
        except (TypeError, ValueError):
            lat_c, lng_c = None, None

    distancia_m: float | None = None
    if lat_c is None or lng_c is None:
        estado = GEOFENCE_SIN_COORDENADAS
    elif lat_e is None or lng_e is None:
        estado = GEOFENCE_SIN_GPS
    else:
        distancia_m = round(haversine_km(lat_c, lng_c, lat_e, lng_e) * 1000.0, 1)
        estado = GEOFENCE_DENTRO_RADIO if distancia_m <= float(radio_val) else GEOFENCE_FUERA_DE_RADIO

    if estado == GEOFENCE_DENTRO_RADIO:
        return ResultadoGeofence(
            estado=estado,
            es_excepcion=False,
            distancia_m=distancia_m,
            entrega_lat=lat_e,
            entrega_lng=lng_e,
            accuracy_m=acc_e,
            motivo_excepcion="",
            radio_metros=radio_val,
        )

    if not forzar_excepcion:
        if estado == GEOFENCE_FUERA_DE_RADIO and distancia_m is not None:
            raise OrderValidationError(
                f"Estás a {int(round(distancia_m))} m del domicilio del cliente "
                f"(radio permitido: {radio_val} m). Acercate al destino o usá 'Registrar con excepción'."
            )
        if estado == GEOFENCE_SIN_COORDENADAS:
            raise OrderValidationError(
                "El cliente no tiene coordenadas geolocalizadas en el mapa. "
                "Usá 'Registrar con excepción' indicando el motivo."
            )
        raise OrderValidationError(
            "No se recibió señal GPS válida del dispositivo. "
            "Activá la ubicación o usá 'Registrar con excepción' indicando el motivo."
        )

    if len(motivo_limpio) < MIN_MOTIVO_EXCEPCION_CHARS:
        raise OrderValidationError(
            f"Para registrar una entrega con excepción debés indicar un motivo de al menos "
            f"{MIN_MOTIVO_EXCEPCION_CHARS} caracteres."
        )

    return ResultadoGeofence(
        estado=estado,
        es_excepcion=True,
        distancia_m=distancia_m,
        entrega_lat=lat_e,
        entrega_lng=lng_e,
        accuracy_m=acc_e,
        motivo_excepcion=motivo_limpio,
        radio_metros=radio_val,
    )


__all__ = [
    "GEOFENCE_DENTRO_RADIO",
    "GEOFENCE_FUERA_DE_RADIO",
    "GEOFENCE_SIN_COORDENADAS",
    "GEOFENCE_SIN_GPS",
    "MAX_MOTIVO_EXCEPCION_CHARS",
    "MIN_MOTIVO_EXCEPCION_CHARS",
    "ResultadoGeofence",
    "evaluar_geofence_entrega",
]

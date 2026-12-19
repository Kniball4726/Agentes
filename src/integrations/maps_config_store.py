"""Configuración persistente y contratos puros del módulo Mapa de Clientes (OSM)."""

from __future__ import annotations

from dataclasses import dataclass
import json
import logging
import math
import os
from pathlib import Path
from typing import Protocol, runtime_checkable

from ..paths import get_data_dir

logger = logging.getLogger("stockagent.integrations.maps_config")

DEFAULT_REGION_BIAS = "Buenos Aires, Argentina"
DEFAULT_COUNTRY_CODE = "ar"
DEFAULT_DEPOSITO_NOMBRE = "Depósito Pasteur"
DEFAULT_DEPOSITO_DIRECCION = "Pasteur 731, Buenos Aires, Argentina"
DEFAULT_DEPOSITO_LAT = -34.60069
DEFAULT_DEPOSITO_LNG = -58.40195
DEFAULT_RADIO_ENTREGA_METROS = 200
MIN_RADIO_ENTREGA_METROS = 50
MAX_RADIO_ENTREGA_METROS = 1000


def _validar_radio_entrega(valor: object) -> int:
    """Valida el radio de proximidad GPS (geofence) en metros (`50..1000`)."""
    try:
        metros = int(round(float(valor)))  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValueError("El radio de entrega GPS debe ser un número entero en metros.") from exc
    if metros < MIN_RADIO_ENTREGA_METROS or metros > MAX_RADIO_ENTREGA_METROS:
        raise ValueError(
            f"El radio de entrega GPS debe estar entre {MIN_RADIO_ENTREGA_METROS} y {MAX_RADIO_ENTREGA_METROS} metros."
        )
    return metros


def _validar_coord_deposito(lat: float, lng: float) -> tuple[float, float]:
    """Valida coordenadas geográficas del depósito excluyendo NaN, Inf y (0, 0)."""
    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (TypeError, ValueError) as exc:
        raise ValueError("Latitud y longitud del depósito deben ser valores numéricos.") from exc
    if not (math.isfinite(lat_f) and math.isfinite(lng_f)):
        raise ValueError("Latitud y longitud del depósito deben ser números finitos.")
    if not (-90.0 <= lat_f <= 90.0) or not (-180.0 <= lng_f <= 180.0):
        raise ValueError("Coordenadas del depósito fuera de rango (lat [-90, 90], lng [-180, 180]).")
    if abs(lat_f) < 1e-6 and abs(lng_f) < 1e-6:
        raise ValueError("Las coordenadas (0, 0) no son válidas para el depósito.")
    return round(lat_f, 6), round(lng_f, 6)


@dataclass(frozen=True)
class MapsConfig:
    """Configuración persistente del módulo Mapa de Clientes."""

    habilitado: bool = True
    region_defecto: str = DEFAULT_REGION_BIAS
    country_code: str = DEFAULT_COUNTRY_CODE
    deposito_nombre: str = DEFAULT_DEPOSITO_NOMBRE
    deposito_direccion: str = DEFAULT_DEPOSITO_DIRECCION
    deposito_lat: float = DEFAULT_DEPOSITO_LAT
    deposito_lng: float = DEFAULT_DEPOSITO_LNG
    radio_entrega_metros: int = DEFAULT_RADIO_ENTREGA_METROS


@dataclass(frozen=True)
class ResultadoGeocodificacion:
    """Resultado normalizado de una consulta de geocodificación."""

    estado: str  # "ok" | "sin_resultados" | "error"
    lat: float | None = None
    lng: float | None = None
    direccion_normalizada: str = ""
    fuente: str = "nominatim"
    mensaje: str = ""


@runtime_checkable
class GeocoderProtocol(Protocol):
    """Contrato desacoplado de proveedor de geocodificación (permite mocks en tests)."""

    def geocode(
        self,
        direccion: str,
        *,
        region_defecto: str = DEFAULT_REGION_BIAS,
        country_code: str = DEFAULT_COUNTRY_CODE,
    ) -> ResultadoGeocodificacion: ...


class MapsConfigStore:
    """Almacén JSON atómico en `get_data_dir() / 'maps_config.json'` (respeta Prod vs. QA)."""

    def __init__(self, config_path: Path | None = None) -> None:
        self._config_path = Path(config_path) if config_path is not None else None

    @property
    def path(self) -> Path:
        if self._config_path is not None:
            return self._config_path
        return get_data_dir() / "maps_config.json"

    def cargar(self) -> MapsConfig:
        """Carga la configuración de mapas o devuelve los valores seguros por defecto."""
        ruta = self.path
        if not ruta.exists():
            return MapsConfig()
        try:
            raw = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            logger.warning("No se pudo leer %s; usando configuración por defecto: %s", ruta, exc)
            return MapsConfig()
        if not isinstance(raw, dict):
            return MapsConfig()
        habilitado = bool(raw.get("habilitado", True))
        region = str(raw.get("region_defecto", DEFAULT_REGION_BIAS) or "").strip()[:120]
        country = str(raw.get("country_code", DEFAULT_COUNTRY_CODE) or "").strip().lower()[:2]
        dep_nombre = str(raw.get("deposito_nombre", DEFAULT_DEPOSITO_NOMBRE) or "").strip()[:120]
        dep_dir = str(raw.get("deposito_direccion", DEFAULT_DEPOSITO_DIRECCION) or "").strip()[:240]
        try:
            dep_lat, dep_lng = _validar_coord_deposito(
                raw.get("deposito_lat", DEFAULT_DEPOSITO_LAT),
                raw.get("deposito_lng", DEFAULT_DEPOSITO_LNG),
            )
        except ValueError:
            dep_lat, dep_lng = DEFAULT_DEPOSITO_LAT, DEFAULT_DEPOSITO_LNG
        try:
            radio_m = _validar_radio_entrega(raw.get("radio_entrega_metros", DEFAULT_RADIO_ENTREGA_METROS))
        except ValueError:
            radio_m = DEFAULT_RADIO_ENTREGA_METROS
        return MapsConfig(
            habilitado=habilitado,
            region_defecto=region or DEFAULT_REGION_BIAS,
            country_code=country,
            deposito_nombre=dep_nombre or DEFAULT_DEPOSITO_NOMBRE,
            deposito_direccion=dep_dir or DEFAULT_DEPOSITO_DIRECCION,
            deposito_lat=dep_lat,
            deposito_lng=dep_lng,
            radio_entrega_metros=radio_m,
        )

    def guardar(
        self,
        *,
        habilitado: bool,
        region_defecto: str,
        country_code: str = DEFAULT_COUNTRY_CODE,
        deposito_nombre: str | None = None,
        deposito_direccion: str | None = None,
        deposito_lat: float | None = None,
        deposito_lng: float | None = None,
        radio_entrega_metros: int | None = None,
    ) -> MapsConfig:
        """Valida y persiste atómicamente `maps_config.json` preservando campos omitidos."""
        actual = self.cargar()
        region = (region_defecto or "").strip()
        if len(region) > 120:
            raise ValueError("La región por defecto no puede superar los 120 caracteres.")
        cc = (country_code or "").strip().lower()
        if cc and (len(cc) != 2 or not cc.isalpha()):
            raise ValueError("El código de país debe ser un código ISO-2 de dos letras (ej. 'ar') o vacío.")

        dep_nombre_val = actual.deposito_nombre if deposito_nombre is None else deposito_nombre.strip()
        if not dep_nombre_val:
            raise ValueError("El nombre del depósito no puede estar vacío.")
        if len(dep_nombre_val) > 120:
            raise ValueError("El nombre del depósito no puede superar los 120 caracteres.")

        dep_dir_val = actual.deposito_direccion if deposito_direccion is None else deposito_direccion.strip()
        if not dep_dir_val:
            raise ValueError("La dirección del depósito no puede estar vacía.")
        if len(dep_dir_val) > 240:
            raise ValueError("La dirección del depósito no puede superar los 240 caracteres.")

        lat_in = actual.deposito_lat if deposito_lat is None else deposito_lat
        lng_in = actual.deposito_lng if deposito_lng is None else deposito_lng
        dep_lat_val, dep_lng_val = _validar_coord_deposito(lat_in, lng_in)
        radio_val = (
            actual.radio_entrega_metros
            if radio_entrega_metros is None
            else _validar_radio_entrega(radio_entrega_metros)
        )

        cfg = MapsConfig(
            habilitado=bool(habilitado),
            region_defecto=region,
            country_code=cc,
            deposito_nombre=dep_nombre_val,
            deposito_direccion=dep_dir_val,
            deposito_lat=dep_lat_val,
            deposito_lng=dep_lng_val,
            radio_entrega_metros=radio_val,
        )
        ruta = self.path
        ruta.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {
                "habilitado": cfg.habilitado,
                "region_defecto": cfg.region_defecto,
                "country_code": cfg.country_code,
                "deposito_nombre": cfg.deposito_nombre,
                "deposito_direccion": cfg.deposito_direccion,
                "deposito_lat": cfg.deposito_lat,
                "deposito_lng": cfg.deposito_lng,
                "radio_entrega_metros": cfg.radio_entrega_metros,
            },
            ensure_ascii=False,
            indent=2,
        )
        tmp_path = ruta.with_suffix(ruta.suffix + ".tmp")
        tmp_path.write_text(payload, encoding="utf-8")
        os.replace(tmp_path, ruta)
        return cfg


def construir_query_con_sesgo(direccion: str, region_defecto: str) -> str:
    """Agrega la región geográfica por defecto si la dirección aún no incluye el contexto."""
    dir_limpia = " ".join((direccion or "").strip().split())
    reg_limpia = " ".join((region_defecto or "").strip().split())
    if not dir_limpia or not reg_limpia:
        return dir_limpia

    dir_lower = dir_limpia.lower()
    partes_region = [p.strip().lower() for p in reg_limpia.split(",") if p.strip()]
    if partes_region and all(p in dir_lower for p in partes_region):
        return dir_limpia
    faltantes = [p.strip() for p in reg_limpia.split(",") if p.strip() and p.strip().lower() not in dir_lower]
    if not faltantes:
        return dir_limpia
    return f"{dir_limpia}, {', '.join(faltantes)}"

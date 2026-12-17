"""Configuración persistente y contratos puros del módulo Mapa de Clientes (OSM)."""

from __future__ import annotations

from dataclasses import dataclass
import json
import logging
import os
from pathlib import Path
from typing import Protocol, runtime_checkable

from ..paths import get_data_dir

logger = logging.getLogger("stockagent.integrations.maps_config")

DEFAULT_REGION_BIAS = "Buenos Aires, Argentina"
DEFAULT_COUNTRY_CODE = "ar"


@dataclass(frozen=True)
class MapsConfig:
    """Configuración persistente del módulo Mapa de Clientes."""

    habilitado: bool = True
    region_defecto: str = DEFAULT_REGION_BIAS
    country_code: str = DEFAULT_COUNTRY_CODE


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
        return MapsConfig(
            habilitado=habilitado,
            region_defecto=region or DEFAULT_REGION_BIAS,
            country_code=country,
        )

    def guardar(
        self,
        *,
        habilitado: bool,
        region_defecto: str,
        country_code: str = DEFAULT_COUNTRY_CODE,
    ) -> MapsConfig:
        """Valida y persiste atómicamente `maps_config.json`."""
        region = (region_defecto or "").strip()
        if len(region) > 120:
            raise ValueError("La región por defecto no puede superar los 120 caracteres.")
        cc = (country_code or "").strip().lower()
        if cc and (len(cc) != 2 or not cc.isalpha()):
            raise ValueError("El código de país debe ser un código ISO-2 de dos letras (ej. 'ar') o vacío.")

        cfg = MapsConfig(
            habilitado=bool(habilitado),
            region_defecto=region,
            country_code=cc,
        )
        ruta = self.path
        ruta.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {
                "habilitado": cfg.habilitado,
                "region_defecto": cfg.region_defecto,
                "country_code": cfg.country_code,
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

"""Servicio modular de geolocalización de clientes vía OpenStreetMap / Nominatim."""

from __future__ import annotations

from dataclasses import dataclass
import json
import logging
import os
from pathlib import Path
import time
from typing import Any, Callable, Protocol, runtime_checkable
import urllib.error
import urllib.parse
import urllib.request

from ..core.network_security import (
    NoRedirectHandler,
    crear_contexto_tls_estricto,
    validar_url_externa_segura,
)
from ..orders.client_repo import validar_coordenadas_geograficas
from ..paths import get_data_dir

logger = logging.getLogger("stockagent.integrations.osm_geocoder")

NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_USER_AGENT = "StockAgent-Deposito/2.0 (geocoding-clientes)"
DEFAULT_REGION_BIAS = "Buenos Aires, Argentina"
DEFAULT_COUNTRY_CODE = "ar"
MAX_LOTE_GEOCODIFICACION = 25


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
    # Si ya contiene todos los tokens de la región (ej. "buenos aires" y "argentina"), no duplicar
    if partes_region and all(p in dir_lower for p in partes_region):
        return dir_limpia
    faltantes = [p.strip() for p in reg_limpia.split(",") if p.strip() and p.strip().lower() not in dir_lower]
    if not faltantes:
        return dir_limpia
    return f"{dir_limpia}, {', '.join(faltantes)}"


class NominatimGeocoder:
    """Cliente HTTPS estricto y anti-SSRF para OpenStreetMap Nominatim."""

    def __init__(
        self,
        *,
        timeout_seg: float = 8.0,
        user_agent: str = NOMINATIM_USER_AGENT,
    ) -> None:
        self._timeout = max(1.0, float(timeout_seg))
        self._user_agent = user_agent

    def geocode(
        self,
        direccion: str,
        *,
        region_defecto: str = DEFAULT_REGION_BIAS,
        country_code: str = DEFAULT_COUNTRY_CODE,
    ) -> ResultadoGeocodificacion:
        """Consulta exclusivamente `https://nominatim.openstreetmap.org/search`."""
        consulta = construir_query_con_sesgo(direccion, region_defecto)
        if not consulta:
            return ResultadoGeocodificacion(
                estado="sin_resultados",
                mensaje="Dirección vacía.",
            )

        params: dict[str, str] = {
            "q": consulta,
            "format": "jsonv2",
            "limit": "1",
            "addressdetails": "0",
        }
        cc = (country_code or "").strip().lower()
        if cc:
            params["countrycodes"] = cc

        url = f"{NOMINATIM_SEARCH_URL}?{urllib.parse.urlencode(params)}"
        validar_url_externa_segura(url, resolver_dns=False)

        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": self._user_agent,
                "Accept": "application/json",
                "Accept-Language": "es-AR,es;q=0.9",
            },
            method="GET",
        )
        opener = urllib.request.build_opener(
            NoRedirectHandler(),
            urllib.request.HTTPSHandler(context=crear_contexto_tls_estricto()),
        )

        try:
            with opener.open(req, timeout=self._timeout) as resp:
                raw_bytes = resp.read(262_144)
        except urllib.error.HTTPError as exc:
            logger.warning("Nominatim devolvió HTTP %s para '%s': %s", exc.code, consulta, exc.reason)
            return ResultadoGeocodificacion(
                estado="error",
                mensaje=f"Error HTTP {exc.code} al consultar Nominatim.",
            )
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            logger.warning("Error de red/timeout consultando Nominatim para '%s': %s", consulta, exc)
            return ResultadoGeocodificacion(
                estado="error",
                mensaje="No se pudo conectar con OpenStreetMap/Nominatim.",
            )

        try:
            datos = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            logger.warning("Respuesta JSON inválida desde Nominatim para '%s': %s", consulta, exc)
            return ResultadoGeocodificacion(
                estado="error",
                mensaje="Respuesta inválida recibida desde Nominatim.",
            )

        if not isinstance(datos, list) or not datos:
            return ResultadoGeocodificacion(
                estado="sin_resultados",
                mensaje="No se encontraron coincidencias para la dirección.",
            )

        primero = datos[0]
        if not isinstance(primero, dict):
            return ResultadoGeocodificacion(
                estado="sin_resultados",
                mensaje="Sin resultados utilizables.",
            )

        try:
            lat_ok, lng_ok = validar_coordenadas_geograficas(primero.get("lat"), primero.get("lon"))
        except ValueError as exc:
            logger.warning("Coordenadas inválidas de Nominatim para '%s': %s", consulta, exc)
            return ResultadoGeocodificacion(
                estado="error",
                mensaje="Coordenadas fuera de rango recibidas desde Nominatim.",
            )

        display_name = str(primero.get("display_name") or "").strip()[:300]
        return ResultadoGeocodificacion(
            estado="ok",
            lat=lat_ok,
            lng=lng_ok,
            direccion_normalizada=display_name,
            fuente="nominatim",
            mensaje="Dirección geocodificada correctamente.",
        )


def _serializar_cliente_geo(cliente: Any, *, desde_cache: bool, mensaje: str = "") -> dict[str, object]:
    return {
        "cliente_id": int(cliente.id),
        "nombre": cliente.nombre,
        "direccion": cliente.direccion,
        "direccion_normalizada": cliente.direccion_normalizada,
        "lat": cliente.lat,
        "lng": cliente.lng,
        "geocode_estado": cliente.geocode_estado,
        "geocode_fuente": cliente.geocode_fuente,
        "geocoded_at": cliente.geocoded_at,
        "desde_cache": desde_cache,
        "mensaje": mensaje,
    }


def geocodificar_cliente_individual(
    order_store: Any,
    cliente_id: int,
    *,
    geocoder: GeocoderProtocol | None = None,
    config_store: MapsConfigStore | None = None,
    forzar: bool = False,
    usuario: str = "Sistema",
) -> dict[str, object]:
    """Geocodifica un cliente respetando caché SQLite, sesgo regional y política anti-duplicados."""
    cliente = order_store.obtener_cliente_por_id(cliente_id)
    if not cliente or not cliente.activo:
        raise ValueError(f"No se encontró el cliente activo con ID {cliente_id}.")

    if not (cliente.direccion or "").strip():
        return _serializar_cliente_geo(
            cliente,
            desde_cache=True,
            mensaje="El cliente no tiene dirección cargada.",
        )

    if (
        not forzar
        and cliente.lat is not None
        and cliente.lng is not None
        and cliente.geocode_estado in ("ok", "manual")
    ):
        return _serializar_cliente_geo(
            cliente,
            desde_cache=True,
            mensaje="Coordenadas recuperadas desde caché local SQLite.",
        )

    cfg = (config_store or MapsConfigStore()).cargar()
    if not cfg.habilitado:
        raise RuntimeError("La geolocalización de clientes está deshabilitada por configuración.")

    proveedor = geocoder or NominatimGeocoder()
    res = proveedor.geocode(
        cliente.direccion,
        region_defecto=cfg.region_defecto,
        country_code=cfg.country_code,
    )

    if res.estado == "ok" and res.lat is not None and res.lng is not None:
        actualizado = order_store.actualizar_geolocalizacion_cliente(
            cliente.id,
            lat=res.lat,
            lng=res.lng,
            direccion_normalizada=res.direccion_normalizada,
            geocode_estado="ok",
            geocode_fuente=res.fuente or "nominatim",
        )
    else:
        estado_persist = res.estado if res.estado in ("sin_resultados", "error") else "error"
        actualizado = order_store.actualizar_geolocalizacion_cliente(
            cliente.id,
            lat=None,
            lng=None,
            direccion_normalizada="",
            geocode_estado=estado_persist,
            geocode_fuente=res.fuente or "nominatim",
        )

    order_store.registrar_auditoria(
        usuario,
        "CLIENTES_GEOCODIFICADOS",
        f"Cliente ID {cliente.id} ('{cliente.nombre}') geocodificado -> estado='{actualizado.geocode_estado}'",
    )
    return _serializar_cliente_geo(actualizado, desde_cache=False, mensaje=res.mensaje)


def geocodificar_lote_clientes(
    order_store: Any,
    *,
    limite: int = MAX_LOTE_GEOCODIFICACION,
    incluir_errores: bool = False,
    forzar: bool = False,
    pausa_seg: float = 1.0,
    geocoder: GeocoderProtocol | None = None,
    config_store: MapsConfigStore | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    usuario: str = "Sistema",
) -> dict[str, object]:
    """Geocodifica en lote hasta 25 clientes respetando rate-limit cortés (1 req/seg) y caché."""
    cfg = (config_store or MapsConfigStore()).cargar()
    if not cfg.habilitado:
        raise RuntimeError("La geolocalización de clientes está deshabilitada por configuración.")

    limite_seguro = max(1, min(int(limite), MAX_LOTE_GEOCODIFICACION))
    pausa = max(0.0, float(pausa_seg))
    proveedor = geocoder or NominatimGeocoder()

    if forzar:
        candidatos = [
            c for c in order_store.listar_clientes() if (c.direccion or "").strip()
        ][:limite_seguro]
    else:
        candidatos = order_store.listar_clientes_pendientes_geocodificacion(
            limite=limite_seguro,
            incluir_errores=incluir_errores,
        )

    ubicados = 0
    sin_resultados = 0
    errores = 0
    omitidos_cache = 0
    resultados: list[dict[str, object]] = []
    llamadas_externas = 0

    for cliente in candidatos:
        if (
            not forzar
            and cliente.lat is not None
            and cliente.lng is not None
            and cliente.geocode_estado in ("ok", "manual")
        ):
            omitidos_cache += 1
            resultados.append(
                _serializar_cliente_geo(cliente, desde_cache=True, mensaje="En caché local.")
            )
            continue

        if llamadas_externas > 0 and pausa > 0:
            sleep_fn(pausa)

        res = proveedor.geocode(
            cliente.direccion,
            region_defecto=cfg.region_defecto,
            country_code=cfg.country_code,
        )
        llamadas_externas += 1

        if res.estado == "ok" and res.lat is not None and res.lng is not None:
            actualizado = order_store.actualizar_geolocalizacion_cliente(
                cliente.id,
                lat=res.lat,
                lng=res.lng,
                direccion_normalizada=res.direccion_normalizada,
                geocode_estado="ok",
                geocode_fuente=res.fuente or "nominatim",
            )
            ubicados += 1
        elif res.estado == "sin_resultados":
            actualizado = order_store.actualizar_geolocalizacion_cliente(
                cliente.id,
                lat=None,
                lng=None,
                direccion_normalizada="",
                geocode_estado="sin_resultados",
                geocode_fuente=res.fuente or "nominatim",
            )
            sin_resultados += 1
        else:
            actualizado = order_store.actualizar_geolocalizacion_cliente(
                cliente.id,
                lat=None,
                lng=None,
                direccion_normalizada="",
                geocode_estado="error",
                geocode_fuente=res.fuente or "nominatim",
            )
            errores += 1

        resultados.append(_serializar_cliente_geo(actualizado, desde_cache=False, mensaje=res.mensaje))

    procesados = llamadas_externas
    if procesados > 0:
        order_store.registrar_auditoria(
            usuario,
            "CLIENTES_GEOCODIFICADOS",
            (
                f"Lote geocodificación OSM: procesados={procesados}, ubicados={ubicados}, "
                f"sin_resultados={sin_resultados}, errores={errores}"
            ),
        )

    return {
        "procesados": procesados,
        "ubicados": ubicados,
        "sin_resultados": sin_resultados,
        "errores": errores,
        "omitidos_cache": omitidos_cache,
        "resultados": resultados,
    }


__all__ = [
    "DEFAULT_COUNTRY_CODE",
    "DEFAULT_REGION_BIAS",
    "MAX_LOTE_GEOCODIFICACION",
    "NOMINATIM_SEARCH_URL",
    "NOMINATIM_USER_AGENT",
    "GeocoderProtocol",
    "MapsConfig",
    "MapsConfigStore",
    "NominatimGeocoder",
    "ResultadoGeocodificacion",
    "construir_query_con_sesgo",
    "geocodificar_cliente_individual",
    "geocodificar_lote_clientes",
    "validar_coordenadas_geograficas",
]

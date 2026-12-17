"""Servicio modular de geolocalización de clientes vía OpenStreetMap / Nominatim."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Callable
import urllib.error
import urllib.parse
import urllib.request

from ..core.network_security import (
    NoRedirectHandler,
    crear_contexto_tls_estricto,
    validar_url_externa_segura,
)
from ..orders.client_geo_repo import validar_coordenadas_geograficas
from .maps_config_store import (
    DEFAULT_COUNTRY_CODE,
    DEFAULT_REGION_BIAS,
    GeocoderProtocol,
    MapsConfig,
    MapsConfigStore,
    ResultadoGeocodificacion,
    construir_query_con_sesgo,
)

logger = logging.getLogger("stockagent.integrations.osm_geocoder")

NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_USER_AGENT = "StockAgent-Deposito/2.0 (geocoding-clientes)"
MAX_LOTE_GEOCODIFICACION = 25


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
            return ResultadoGeocodificacion(estado="sin_resultados", mensaje="Dirección vacía.")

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

        if not isinstance(datos, list) or not datos or not isinstance(datos[0], dict):
            return ResultadoGeocodificacion(
                estado="sin_resultados",
                mensaje="No se encontraron coincidencias para la dirección.",
            )

        primero = datos[0]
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


def _persistir_resultado_geo(order_store: Any, cliente_id: int, res: ResultadoGeocodificacion) -> Any:
    if res.estado == "ok" and res.lat is not None and res.lng is not None:
        return order_store.actualizar_geolocalizacion_cliente(
            cliente_id,
            lat=res.lat,
            lng=res.lng,
            direccion_normalizada=res.direccion_normalizada,
            geocode_estado="ok",
            geocode_fuente=res.fuente or "nominatim",
        )
    estado_persist = res.estado if res.estado in ("sin_resultados", "error") else "error"
    return order_store.actualizar_geolocalizacion_cliente(
        cliente_id,
        lat=None,
        lng=None,
        direccion_normalizada="",
        geocode_estado=estado_persist,
        geocode_fuente=res.fuente or "nominatim",
    )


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
            cliente, desde_cache=True, mensaje="El cliente no tiene dirección cargada."
        )

    if (
        not forzar
        and cliente.lat is not None
        and cliente.lng is not None
        and cliente.geocode_estado in ("ok", "manual")
    ):
        return _serializar_cliente_geo(
            cliente, desde_cache=True, mensaje="Coordenadas recuperadas desde caché local SQLite."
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
    actualizado = _persistir_resultado_geo(order_store, cliente.id, res)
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

    candidatos = (
        [c for c in order_store.listar_clientes() if (c.direccion or "").strip()][:limite_seguro]
        if forzar
        else order_store.listar_clientes_pendientes_geocodificacion(
            limite=limite_seguro, incluir_errores=incluir_errores
        )
    )

    ubicados = sin_resultados = errores = omitidos_cache = llamadas_externas = 0
    resultados: list[dict[str, object]] = []

    for cliente in candidatos:
        if (
            not forzar
            and cliente.lat is not None
            and cliente.lng is not None
            and cliente.geocode_estado in ("ok", "manual")
        ):
            omitidos_cache += 1
            resultados.append(_serializar_cliente_geo(cliente, desde_cache=True, mensaje="En caché local."))
            continue

        if llamadas_externas > 0 and pausa > 0:
            sleep_fn(pausa)

        res = proveedor.geocode(
            cliente.direccion,
            region_defecto=cfg.region_defecto,
            country_code=cfg.country_code,
        )
        llamadas_externas += 1
        actualizado = _persistir_resultado_geo(order_store, cliente.id, res)
        if actualizado.geocode_estado == "ok":
            ubicados += 1
        elif actualizado.geocode_estado == "sin_resultados":
            sin_resultados += 1
        else:
            errores += 1
        resultados.append(_serializar_cliente_geo(actualizado, desde_cache=False, mensaje=res.mensaje))

    if llamadas_externas > 0:
        order_store.registrar_auditoria(
            usuario,
            "CLIENTES_GEOCODIFICADOS",
            (
                f"Lote geocodificación OSM: procesados={llamadas_externas}, ubicados={ubicados}, "
                f"sin_resultados={sin_resultados}, errores={errores}"
            ),
        )

    return {
        "procesados": llamadas_externas,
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

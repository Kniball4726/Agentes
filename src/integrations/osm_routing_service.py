"""Cálculo puro de distancias Haversine y servicio de ruteo por calles OSRM con caché."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import json
import logging
import math
import threading
import time
from typing import Protocol, runtime_checkable
import urllib.error
import urllib.request

from ..core.network_security import (
    NoRedirectHandler,
    crear_contexto_tls_estricto,
    validar_url_externa_segura,
)

logger = logging.getLogger("stockagent.integrations.osm_routing")

RADIO_TIERRA_KM = 6371.0088
OSRM_ROUTE_URL_TEMPLATE = (
    "https://router.project-osrm.org/route/v1/driving/"
    "{orig_lng:.6f},{orig_lat:.6f};{dest_lng:.6f},{dest_lat:.6f}"
    "?overview=full&geometries=geojson"
)
OSRM_USER_AGENT = "StockAgent-Deposito/2.0 (routing-clientes)"
ROUTE_CACHE_TTL_SECONDS = 1800.0
ROUTE_CACHE_MAX_ITEMS = 256
MAX_OSRM_RESPONSE_BYTES = 524_288
MAX_GEOMETRY_POINTS = 2000


@dataclass(frozen=True)
class ResultadoRutaMapa:
    """Resultado normalizado de cálculo de ruta entre el depósito y un cliente."""

    modo: str  # "calles" | "linea_recta"
    distancia_km: float
    distancia_linea_recta_km: float
    duracion_min: float | None
    geometria: tuple[tuple[float, float], ...]
    desde_cache: bool = False
    fuente: str = "osrm"  # "osrm" | "haversine"
    mensaje: str = ""


@runtime_checkable
class RouteProviderProtocol(Protocol):
    """Contrato desacoplado de proveedor de ruteo vehicular (inyectable en API y tests)."""

    def calcular_ruta(
        self,
        origen_lat: float,
        origen_lng: float,
        destino_lat: float,
        destino_lng: float,
    ) -> ResultadoRutaMapa: ...


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calcula la distancia geodésica (línea recta) en kilómetros usando fórmula Haversine."""
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    dphi = math.radians(float(lat2) - float(lat1))
    dlambda = math.radians(float(lng2) - float(lng1))
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return RADIO_TIERRA_KM * c


def _submuestrear_geometria(puntos: list[tuple[float, float]]) -> tuple[tuple[float, float], ...]:
    """Acota la cantidad de vértices preservando inicio y fin exactos."""
    if len(puntos) <= MAX_GEOMETRY_POINTS:
        return tuple(puntos)
    paso = (len(puntos) - 1) / float(MAX_GEOMETRY_POINTS - 1)
    seleccion = [puntos[int(round(i * paso))] for i in range(MAX_GEOMETRY_POINTS - 1)]
    seleccion.append(puntos[-1])
    return tuple(seleccion)


def _clave_cache(
    origen_lat: float,
    origen_lng: float,
    destino_lat: float,
    destino_lng: float,
) -> tuple[float, float, float, float]:
    return (
        round(float(origen_lat), 5),
        round(float(origen_lng), 5),
        round(float(destino_lat), 5),
        round(float(destino_lng), 5),
    )


_CACHE_LOCK = threading.Lock()
_ROUTE_CACHE: OrderedDict[tuple[float, float, float, float], tuple[float, ResultadoRutaMapa]] = OrderedDict()


def limpiar_cache_rutas() -> None:
    """Invalida todas las rutas cacheadas en memoria (ej. al cambiar la ubicación del depósito)."""
    with _CACHE_LOCK:
        _ROUTE_CACHE.clear()


def _obtener_de_cache(clave: tuple[float, float, float, float]) -> ResultadoRutaMapa | None:
    ahora = time.monotonic()
    with _CACHE_LOCK:
        entrada = _ROUTE_CACHE.get(clave)
        if entrada is None:
            return None
        expira, resultado = entrada
        if ahora > expira:
            _ROUTE_CACHE.pop(clave, None)
            return None
        _ROUTE_CACHE.move_to_end(clave)
        return ResultadoRutaMapa(
            modo=resultado.modo,
            distancia_km=resultado.distancia_km,
            distancia_linea_recta_km=resultado.distancia_linea_recta_km,
            duracion_min=resultado.duracion_min,
            geometria=resultado.geometria,
            desde_cache=True,
            fuente=resultado.fuente,
            mensaje=resultado.mensaje,
        )


def _guardar_en_cache(clave: tuple[float, float, float, float], resultado: ResultadoRutaMapa) -> None:
    expira = time.monotonic() + ROUTE_CACHE_TTL_SECONDS
    with _CACHE_LOCK:
        _ROUTE_CACHE[clave] = (expira, resultado)
        _ROUTE_CACHE.move_to_end(clave)
        while len(_ROUTE_CACHE) > ROUTE_CACHE_MAX_ITEMS:
            _ROUTE_CACHE.popitem(last=False)


def _parsear_respuesta_osrm(
    raw_bytes: bytes,
    origen_lat: float,
    origen_lng: float,
    destino_lat: float,
    destino_lng: float,
) -> ResultadoRutaMapa:
    """Parsea la respuesta JSON de OSRM convirtiendo `[lng, lat]` a tuplas `(lat, lng)` seguras."""
    data = json.loads(raw_bytes.decode("utf-8", errors="replace"))
    if not isinstance(data, dict) or data.get("code") != "Ok":
        raise RuntimeError("OSRM no devolvió una ruta válida para este destino.")
    rutas = data.get("routes")
    if not isinstance(rutas, list) or not rutas or not isinstance(rutas[0], dict):
        raise RuntimeError("OSRM devolvió una lista de rutas vacía.")

    ruta0 = rutas[0]
    distancia_m = float(ruta0.get("distance", 0.0) or 0.0)
    duracion_s = float(ruta0.get("duration", 0.0) or 0.0)
    geom_obj = ruta0.get("geometry") or {}
    coords_raw = geom_obj.get("coordinates") if isinstance(geom_obj, dict) else None
    puntos: list[tuple[float, float]] = []
    if isinstance(coords_raw, list):
        for par in coords_raw:
            if isinstance(par, (list, tuple)) and len(par) >= 2:
                lng_p, lat_p = float(par[0]), float(par[1])
                if math.isfinite(lat_p) and math.isfinite(lng_p):
                    puntos.append((round(lat_p, 6), round(lng_p, 6)))
    if len(puntos) < 2:
        puntos = [
            (round(float(origen_lat), 6), round(float(origen_lng), 6)),
            (round(float(destino_lat), 6), round(float(destino_lng), 6)),
        ]

    recta_km = round(haversine_km(origen_lat, origen_lng, destino_lat, destino_lng), 2)
    return ResultadoRutaMapa(
        modo="calles",
        distancia_km=round(max(0.0, distancia_m / 1000.0), 2),
        distancia_linea_recta_km=recta_km,
        duracion_min=round(max(0.0, duracion_s / 60.0), 1),
        geometria=_submuestrear_geometria(puntos),
        desde_cache=False,
        fuente="osrm",
        mensaje="Ruta vehicular calculada por calles (OSRM).",
    )


class OsrmRouteService:
    """Cliente HTTPS estricto y anti-SSRF contra el servidor público gratuito de OSRM."""

    def __init__(
        self,
        *,
        timeout_seg: float = 8.0,
        user_agent: str = OSRM_USER_AGENT,
        usar_cache: bool = True,
    ) -> None:
        self._timeout = max(1.0, float(timeout_seg))
        self._user_agent = user_agent
        self._usar_cache = bool(usar_cache)

    def calcular_ruta(
        self,
        origen_lat: float,
        origen_lng: float,
        destino_lat: float,
        destino_lng: float,
    ) -> ResultadoRutaMapa:
        """Consulta `router.project-osrm.org` devolviendo distancia, duración y polilínea `(lat, lng)`."""
        clave = _clave_cache(origen_lat, origen_lng, destino_lat, destino_lng)
        if self._usar_cache:
            en_cache = _obtener_de_cache(clave)
            if en_cache is not None:
                return en_cache

        url = OSRM_ROUTE_URL_TEMPLATE.format(
            orig_lng=float(origen_lng),
            orig_lat=float(origen_lat),
            dest_lng=float(destino_lng),
            dest_lat=float(destino_lat),
        )
        validar_url_externa_segura(url, resolver_dns=False)

        req = urllib.request.Request(
            url,
            headers={"User-Agent": self._user_agent, "Accept": "application/json"},
            method="GET",
        )
        opener = urllib.request.build_opener(
            NoRedirectHandler(),
            urllib.request.HTTPSHandler(context=crear_contexto_tls_estricto()),
        )
        with opener.open(req, timeout=self._timeout) as resp:
            raw_bytes = resp.read(MAX_OSRM_RESPONSE_BYTES)

        resultado = _parsear_respuesta_osrm(raw_bytes, origen_lat, origen_lng, destino_lat, destino_lng)
        if self._usar_cache:
            _guardar_en_cache(clave, resultado)
        return resultado


def calcular_ruta_deposito_a_cliente(
    deposito_lat: float,
    deposito_lng: float,
    cliente_lat: float,
    cliente_lng: float,
    *,
    habilitado: bool = True,
    provider: RouteProviderProtocol | None = None,
) -> ResultadoRutaMapa:
    """Calcula la ruta por calles con caché y degradación elegante a línea recta Haversine."""
    recta_km = round(haversine_km(deposito_lat, deposito_lng, cliente_lat, cliente_lng), 2)
    geom_recta = (
        (round(float(deposito_lat), 6), round(float(deposito_lng), 6)),
        (round(float(cliente_lat), 6), round(float(cliente_lng), 6)),
    )

    if recta_km < 0.005:
        return ResultadoRutaMapa(
            modo="calles",
            distancia_km=0.0,
            distancia_linea_recta_km=0.0,
            duracion_min=0.0,
            geometria=geom_recta,
            desde_cache=False,
            fuente="haversine",
            mensaje="El cliente se encuentra en la misma ubicación que el depósito.",
        )

    if not habilitado:
        return ResultadoRutaMapa(
            modo="linea_recta",
            distancia_km=recta_km,
            distancia_linea_recta_km=recta_km,
            duracion_min=None,
            geometria=geom_recta,
            desde_cache=False,
            fuente="haversine",
            mensaje="Ruteo externo pausado por configuración; se muestra distancia en línea recta.",
        )

    srv = provider or OsrmRouteService()
    try:
        res = srv.calcular_ruta(deposito_lat, deposito_lng, cliente_lat, cliente_lng)
        if not res.geometria:
            return ResultadoRutaMapa(
                modo=res.modo,
                distancia_km=res.distancia_km,
                distancia_linea_recta_km=recta_km,
                duracion_min=res.duracion_min,
                geometria=geom_recta,
                desde_cache=res.desde_cache,
                fuente=res.fuente,
                mensaje=res.mensaje,
            )
        return res
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, RuntimeError) as exc:
        logger.warning("Fallo consultando ruta por calles OSRM; degradando a línea recta: %s", exc)
        return ResultadoRutaMapa(
            modo="linea_recta",
            distancia_km=recta_km,
            distancia_linea_recta_km=recta_km,
            duracion_min=None,
            geometria=geom_recta,
            desde_cache=False,
            fuente="haversine",
            mensaje="No se pudo consultar la ruta por calles (sin conexión o servicio ocupado); se muestra distancia en línea recta.",
        )


__all__ = [
    "OSRM_ROUTE_URL_TEMPLATE",
    "OSRM_USER_AGENT",
    "ROUTE_CACHE_MAX_ITEMS",
    "ROUTE_CACHE_TTL_SECONDS",
    "ResultadoRutaMapa",
    "RouteProviderProtocol",
    "OsrmRouteService",
    "calcular_ruta_deposito_a_cliente",
    "haversine_km",
    "limpiar_cache_rutas",
]

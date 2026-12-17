"""Endpoints API REST v1 para el Mapa Interactivo de Clientes (OpenStreetMap / Nominatim)."""

from __future__ import annotations

from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials

from ...auth import UserStore
from ...integrations.osm_geocoder_service import (
    GeocoderProtocol,
    MapsConfigStore,
    NominatimGeocoder,
    geocodificar_cliente_individual,
    geocodificar_lote_clientes,
)
from ...integrations.osm_routing_service import (
    OsrmRouteService,
    RouteProviderProtocol,
    calcular_ruta_deposito_a_cliente,
    haversine_km,
    limpiar_cache_rutas,
)
from ...orders import OrderStore
from ..deps import (
    get_current_user,
    get_order_store,
    get_user_store,
    require_exact_roles,
    security_bearer,
    validar_token_documento,
)
from ..schemas import (
    ActualizarDireccionClienteRequest,
    ClienteMapaItemResponse,
    ClientesMapaResponse,
    ClientesMapaResumenResponse,
    CoordenadasManualRequest,
    DepositoMapaResponse,
    GeocodificarClienteRequest,
    GeocodificarClienteResponse,
    GeocodificarLoteRequest,
    GeocodificarLoteResponse,
    MapsConfigResponse,
    MapsConfigUpdateRequest,
    RutaClienteMapaResponse,
)

router = APIRouter(prefix="/clientes", tags=["Clientes · Mapa"])

ROLES_LECTURA_MAPA = ("administrador", "operador", "despachador", "consulta")
ROLES_ESCRITURA_MAPA = ("administrador", "operador")
ROLES_CONFIG_MAPA = ("administrador", "master")
RECURSO_MAPA_CLIENTES = "mapa-clientes"


def get_geocoder_service() -> GeocoderProtocol:
    """Proveedor por defecto de geocodificación (inyectable vía dependency_overrides)."""
    return NominatimGeocoder()


def get_maps_config_store() -> MapsConfigStore:
    """Almacén por defecto de configuración de mapa (inyectable vía dependency_overrides)."""
    return MapsConfigStore()


def get_route_service() -> RouteProviderProtocol:
    """Proveedor por defecto de ruteo por calles OSRM (inyectable vía dependency_overrides)."""
    return OsrmRouteService()


def _deposito_response(cfg: Any) -> DepositoMapaResponse:
    return DepositoMapaResponse(
        nombre=cfg.deposito_nombre,
        direccion=cfg.deposito_direccion,
        lat=cfg.deposito_lat,
        lng=cfg.deposito_lng,
    )


async def _resolver_usuario_mapa(
    *,
    auth_header: Optional[HTTPAuthorizationCredentials],
    x_token: Optional[str],
    x_api_key: Optional[str],
    dt: Optional[str],
    user_store: UserStore,
    roles_permitidos: tuple[str, ...],
) -> Dict[str, Any]:
    """Resuelve sesión estándar o token `?dt=` acotado a `mapa-clientes` y valida SoD estricto."""
    if (auth_header and auth_header.credentials) or x_token or (x_api_key and x_api_key.strip()):
        user = await get_current_user(
            auth_header=auth_header,
            x_token=x_token,
            x_api_key=x_api_key,
            user_store=user_store,
        )
    elif dt:
        user = validar_token_documento(dt, recurso_solicitado=RECURSO_MAPA_CLIENTES, user_store=user_store)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token de vista de mapa inválido o expirado.",
            )
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Se requiere autenticación para acceder al Mapa de Clientes.",
        )

    rol = str(user.get("role", "")).strip().lower()
    if rol not in roles_permitidos:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Permisos insuficientes (SoD). Roles habilitados: {', '.join(roles_permitidos)}",
        )
    return user


async def _require_mapa_read_access(
    auth_header: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    x_token: Optional[str] = Header(None, alias="X-Auth-Token"),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    dt: Optional[str] = Query(None, alias="dt", description="Token efímero de vista mapa-clientes"),
    user_store: UserStore = Depends(get_user_store),
) -> Dict[str, Any]:
    """Autoriza lectura del mapa vía sesión estándar o token `?dt=` acotado a `mapa-clientes`."""
    return await _resolver_usuario_mapa(
        auth_header=auth_header,
        x_token=x_token,
        x_api_key=x_api_key,
        dt=dt,
        user_store=user_store,
        roles_permitidos=ROLES_LECTURA_MAPA,
    )


async def _require_mapa_write_access(
    auth_header: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    x_token: Optional[str] = Header(None, alias="X-Auth-Token"),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    dt: Optional[str] = Query(None, alias="dt", description="Token efímero de vista mapa-clientes"),
    user_store: UserStore = Depends(get_user_store),
) -> Dict[str, Any]:
    """Autoriza geocodificación y edición de dirección en mapa (`administrador`/`operador`)."""
    return await _resolver_usuario_mapa(
        auth_header=auth_header,
        x_token=x_token,
        x_api_key=x_api_key,
        dt=dt,
        user_store=user_store,
        roles_permitidos=ROLES_ESCRITURA_MAPA,
    )


@router.get("/mapa", response_model=ClientesMapaResponse)
def obtener_clientes_mapa(
    filtro: Literal["todos", "turno", "despacho"] = Query("todos"),
    q: str = Query("", max_length=120),
    user: Dict[str, Any] = Depends(_require_mapa_read_access),
    order_store: OrderStore = Depends(get_order_store),
    config_store: MapsConfigStore = Depends(get_maps_config_store),
) -> ClientesMapaResponse:
    """Retorna los clientes activos enriquecidos con coordenadas, depósito y distancia Haversine."""
    cfg = config_store.cargar()
    filas = order_store.listar_clientes_para_mapa(filtro=filtro, busqueda=q)
    resumen = order_store.contar_estados_geocodificacion_clientes()
    rol = str(user.get("role", "")).strip().lower()
    items: list[ClienteMapaItemResponse] = []
    for fila in filas:
        lat_c = fila.get("lat")
        lng_c = fila.get("lng")
        dist_km = (
            round(haversine_km(cfg.deposito_lat, cfg.deposito_lng, float(lat_c), float(lng_c)), 2)
            if lat_c is not None and lng_c is not None
            else None
        )
        items.append(ClienteMapaItemResponse(**fila, distancia_deposito_km=dist_km))
    return ClientesMapaResponse(
        filtro=filtro,
        busqueda=q.strip(),
        habilitado=cfg.habilitado,
        region_defecto=cfg.region_defecto,
        puede_editar=rol in ROLES_ESCRITURA_MAPA,
        deposito=_deposito_response(cfg),
        resumen=ClientesMapaResumenResponse(**resumen),
        clientes=items,
    )


@router.get("/{cliente_id}/ruta", response_model=RutaClienteMapaResponse)
def obtener_ruta_deposito_cliente(
    cliente_id: int,
    _user: Dict[str, Any] = Depends(_require_mapa_read_access),
    order_store: OrderStore = Depends(get_order_store),
    config_store: MapsConfigStore = Depends(get_maps_config_store),
    route_service: RouteProviderProtocol = Depends(get_route_service),
) -> RutaClienteMapaResponse:
    """Calcula la ruta por calles desde el depósito al cliente (OSRM con caché y fallback Haversine)."""
    cliente = order_store.obtener_cliente_por_id(cliente_id)
    if not cliente or not cliente.activo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró el cliente activo con ID {cliente_id}.",
        )
    if cliente.lat is None or cliente.lng is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"El cliente '{cliente.nombre}' no tiene coordenadas ubicadas en el mapa.",
        )

    cfg = config_store.cargar()
    res = calcular_ruta_deposito_a_cliente(
        cfg.deposito_lat,
        cfg.deposito_lng,
        cliente.lat,
        cliente.lng,
        habilitado=cfg.habilitado,
        provider=route_service,
    )
    return RutaClienteMapaResponse(
        cliente_id=cliente.id,
        cliente_nombre=cliente.nombre,
        deposito=_deposito_response(cfg),
        modo=res.modo,
        distancia_km=res.distancia_km,
        distancia_linea_recta_km=res.distancia_linea_recta_km,
        duracion_min=res.duracion_min,
        geometria=[[pt[0], pt[1]] for pt in res.geometria],
        desde_cache=res.desde_cache,
        fuente=res.fuente,
        mensaje=res.mensaje,
    )


@router.get("/mapa/config", response_model=MapsConfigResponse)
def obtener_config_mapa(
    _user: Dict[str, Any] = Depends(require_exact_roles(*ROLES_CONFIG_MAPA)),
    config_store: MapsConfigStore = Depends(get_maps_config_store),
) -> MapsConfigResponse:
    """Devuelve la configuración activa de geocodificación, región y depósito."""
    cfg = config_store.cargar()
    return MapsConfigResponse(
        habilitado=cfg.habilitado,
        region_defecto=cfg.region_defecto,
        country_code=cfg.country_code,
        deposito_nombre=cfg.deposito_nombre,
        deposito_direccion=cfg.deposito_direccion,
        deposito_lat=cfg.deposito_lat,
        deposito_lng=cfg.deposito_lng,
    )


@router.put("/mapa/config", response_model=MapsConfigResponse)
def actualizar_config_mapa(
    payload: MapsConfigUpdateRequest,
    user: Dict[str, Any] = Depends(require_exact_roles(*ROLES_CONFIG_MAPA)),
    order_store: OrderStore = Depends(get_order_store),
    config_store: MapsConfigStore = Depends(get_maps_config_store),
    geocoder: GeocoderProtocol = Depends(get_geocoder_service),
) -> MapsConfigResponse:
    """Actualiza configuración global de mapa y ubicación del depósito (`administrador`/`master`)."""
    dep_lat = payload.deposito_lat
    dep_lng = payload.deposito_lng
    if (
        payload.geocodificar_deposito
        and payload.deposito_direccion
        and payload.deposito_direccion.strip()
        and (dep_lat is None or dep_lng is None)
    ):
        geo = geocoder.geocode(
            payload.deposito_direccion.strip(),
            region_defecto=payload.region_defecto,
            country_code=payload.country_code,
        )
        if geo.estado != "ok" or geo.lat is None or geo.lng is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"No se pudo ubicar la dirección del depósito: {geo.mensaje or geo.estado}",
            )
        dep_lat, dep_lng = geo.lat, geo.lng

    try:
        cfg = config_store.guardar(
            habilitado=payload.habilitado,
            region_defecto=payload.region_defecto,
            country_code=payload.country_code,
            deposito_nombre=payload.deposito_nombre,
            deposito_direccion=payload.deposito_direccion,
            deposito_lat=dep_lat,
            deposito_lng=dep_lng,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    limpiar_cache_rutas()
    order_store.registrar_auditoria(
        str(user.get("username") or "Sistema"),
        "MAPS_CONFIG_ACTUALIZADA",
        (
            f"Config Mapa actualizada: habilitado={cfg.habilitado}, "
            f"region='{cfg.region_defecto}', country='{cfg.country_code}', "
            f"deposito='{cfg.deposito_nombre}' ({cfg.deposito_direccion}) "
            f"[{cfg.deposito_lat:.6f}, {cfg.deposito_lng:.6f}]"
        ),
    )
    return MapsConfigResponse(
        habilitado=cfg.habilitado,
        region_defecto=cfg.region_defecto,
        country_code=cfg.country_code,
        deposito_nombre=cfg.deposito_nombre,
        deposito_direccion=cfg.deposito_direccion,
        deposito_lat=cfg.deposito_lat,
        deposito_lng=cfg.deposito_lng,
    )


@router.post("/geocodificar-lote", response_model=GeocodificarLoteResponse)
def geocodificar_lote(
    payload: Optional[GeocodificarLoteRequest] = Body(default=None),
    user: Dict[str, Any] = Depends(_require_mapa_write_access),
    order_store: OrderStore = Depends(get_order_store),
    geocoder: GeocoderProtocol = Depends(get_geocoder_service),
    config_store: MapsConfigStore = Depends(get_maps_config_store),
) -> GeocodificarLoteResponse:
    """Geocodifica en lote clientes pendientes (máx. 25 por solicitud) respetando caché SQLite."""
    req = payload or GeocodificarLoteRequest()
    try:
        res = geocodificar_lote_clientes(
            order_store,
            limite=req.limite,
            incluir_errores=req.incluir_errores,
            forzar=req.forzar,
            geocoder=geocoder,
            config_store=config_store,
            usuario=str(user.get("username") or "Sistema"),
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    return GeocodificarLoteResponse(
        procesados=int(res["procesados"]),
        ubicados=int(res["ubicados"]),
        sin_resultados=int(res["sin_resultados"]),
        errores=int(res["errores"]),
        omitidos_cache=int(res["omitidos_cache"]),
        resultados=[GeocodificarClienteResponse(**item) for item in res["resultados"]],
    )


@router.post("/{cliente_id}/geocodificar", response_model=GeocodificarClienteResponse)
def geocodificar_cliente(
    cliente_id: int,
    payload: Optional[GeocodificarClienteRequest] = Body(default=None),
    user: Dict[str, Any] = Depends(_require_mapa_write_access),
    order_store: OrderStore = Depends(get_order_store),
    geocoder: GeocoderProtocol = Depends(get_geocoder_service),
    config_store: MapsConfigStore = Depends(get_maps_config_store),
) -> GeocodificarClienteResponse:
    """Geocodifica un cliente específico o devuelve sus coordenadas desde caché local."""
    req = payload or GeocodificarClienteRequest()
    try:
        res = geocodificar_cliente_individual(
            order_store,
            cliente_id,
            geocoder=geocoder,
            config_store=config_store,
            forzar=req.forzar,
            usuario=str(user.get("username") or "Sistema"),
        )
    except ValueError as exc:
        code = status.HTTP_404_NOT_FOUND if "No se encontró" in str(exc) else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=code, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    return GeocodificarClienteResponse(**res)


@router.put("/{cliente_id}/direccion", response_model=GeocodificarClienteResponse)
def actualizar_direccion_y_ubicar_cliente(
    cliente_id: int,
    payload: ActualizarDireccionClienteRequest,
    user: Dict[str, Any] = Depends(_require_mapa_write_access),
    order_store: OrderStore = Depends(get_order_store),
    geocoder: GeocoderProtocol = Depends(get_geocoder_service),
    config_store: MapsConfigStore = Depends(get_maps_config_store),
) -> GeocodificarClienteResponse:
    """Actualiza la dirección postal del cliente y opcionalmente lo ubica de inmediato en el mapa."""
    actual = order_store.obtener_cliente_por_id(cliente_id)
    if not actual or not actual.activo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró el cliente activo con ID {cliente_id}.",
        )

    usuario = str(user.get("username") or "Sistema")
    actualizado = order_store.actualizar_cliente(
        cliente_id,
        actual.nombre,
        actualizar_pedidos=False,
        usuario=usuario,
        direccion=payload.direccion.strip(),
    )

    if payload.geocodificar and actualizado.direccion.strip():
        try:
            res = geocodificar_cliente_individual(
                order_store,
                cliente_id,
                geocoder=geocoder,
                config_store=config_store,
                forzar=True,
                usuario=usuario,
            )
            return GeocodificarClienteResponse(**res)
        except RuntimeError as exc:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    return GeocodificarClienteResponse(
        cliente_id=actualizado.id,
        nombre=actualizado.nombre,
        direccion=actualizado.direccion,
        direccion_normalizada=actualizado.direccion_normalizada,
        lat=actualizado.lat,
        lng=actualizado.lng,
        geocode_estado=actualizado.geocode_estado,
        geocode_fuente=actualizado.geocode_fuente,
        geocoded_at=actualizado.geocoded_at,
        desde_cache=False,
        mensaje="Dirección guardada.",
    )


@router.put("/{cliente_id}/coordenadas", response_model=GeocodificarClienteResponse)
def fijar_coordenadas_manuales(
    cliente_id: int,
    payload: CoordenadasManualRequest,
    user: Dict[str, Any] = Depends(require_exact_roles(*ROLES_ESCRITURA_MAPA)),
    order_store: OrderStore = Depends(get_order_store),
) -> GeocodificarClienteResponse:
    """Fija manualmente coordenadas validadas para un cliente y audita el cambio."""
    try:
        cliente = order_store.fijar_coordenadas_manuales_cliente(
            cliente_id,
            payload.lat,
            payload.lng,
            usuario=str(user.get("username") or "Sistema"),
            direccion_normalizada=payload.direccion_normalizada,
        )
    except ValueError as exc:
        code = status.HTTP_404_NOT_FOUND if "No se encontró" in str(exc) else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=code, detail=str(exc)) from exc

    return GeocodificarClienteResponse(
        cliente_id=cliente.id,
        nombre=cliente.nombre,
        direccion=cliente.direccion,
        direccion_normalizada=cliente.direccion_normalizada,
        lat=cliente.lat,
        lng=cliente.lng,
        geocode_estado=cliente.geocode_estado,
        geocode_fuente=cliente.geocode_fuente,
        geocoded_at=cliente.geocoded_at,
        desde_cache=False,
        mensaje="Coordenadas manuales guardadas correctamente.",
    )

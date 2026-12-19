"""Endpoints API REST v1 para el Mapa Interactivo de Clientes (OpenStreetMap / Nominatim)."""

from __future__ import annotations

from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, Request, status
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
from ..rate_limit import SlidingWindowRateLimiter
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

ROLES_LECTURA_MAPA = ("administrador", "logistica", "operador", "despachador", "cadete", "consulta")
ROLES_ESCRITURA_MAPA = ("administrador", "logistica", "operador")
ROLES_CONFIG_MAPA = ("administrador", "master")
RECURSO_MAPA_CLIENTES = "mapa-clientes"

_geocodificar_lote_limiter = SlidingWindowRateLimiter(
    max_requests=10,
    window_seconds=60.0,
    max_keys=512,
    detail="Demasiadas solicitudes de geocodificación en lote desde esta IP. Espere 1 minuto.",
)
_ruta_cliente_limiter = SlidingWindowRateLimiter(
    max_requests=30,
    window_seconds=60.0,
    max_keys=512,
    detail="Demasiadas consultas de rutas desde esta IP. Espere 1 minuto.",
)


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


def _resolver_usuario_mapa(
    *,
    auth_header: Optional[HTTPAuthorizationCredentials],
    x_token: Optional[str],
    x_api_key: Optional[str],
    x_doc_token: Optional[str],
    dt: Optional[str],
    user_store: UserStore,
    roles_permitidos: tuple[str, ...],
) -> Dict[str, Any]:
    """Resuelve sesión estándar o token efímero (`X-Doc-Token` / `?dt=`) acotado a `mapa-clientes`."""
    token_doc = (x_doc_token or "").strip() or (dt or "").strip()
    if (auth_header and auth_header.credentials) or x_token or (x_api_key and x_api_key.strip()):
        user = get_current_user(
            auth_header=auth_header,
            x_token=x_token,
            x_api_key=x_api_key,
            user_store=user_store,
        )
    elif token_doc:
        user = validar_token_documento(token_doc, recurso_solicitado=RECURSO_MAPA_CLIENTES, user_store=user_store)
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


def _require_mapa_read_access(
    auth_header: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    x_token: Optional[str] = Header(None, alias="X-Auth-Token"),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    x_doc_token: Optional[str] = Header(None, alias="X-Doc-Token"),
    dt: Optional[str] = Query(None, alias="dt", description="Token efímero de vista mapa-clientes"),
    user_store: UserStore = Depends(get_user_store),
) -> Dict[str, Any]:
    """Autoriza lectura del mapa vía sesión estándar o token (`X-Doc-Token` / `?dt=`)."""
    return _resolver_usuario_mapa(
        auth_header=auth_header,
        x_token=x_token,
        x_api_key=x_api_key,
        x_doc_token=x_doc_token,
        dt=dt,
        user_store=user_store,
        roles_permitidos=ROLES_LECTURA_MAPA,
    )


def _require_mapa_write_access(
    auth_header: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    x_token: Optional[str] = Header(None, alias="X-Auth-Token"),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    x_doc_token: Optional[str] = Header(None, alias="X-Doc-Token"),
    dt: Optional[str] = Query(None, alias="dt", description="Token efímero de vista mapa-clientes"),
    user_store: UserStore = Depends(get_user_store),
) -> Dict[str, Any]:
    """Autoriza geocodificación y edición de dirección/coordenadas (`administrador`/`operador`)."""
    return _resolver_usuario_mapa(
        auth_header=auth_header,
        x_token=x_token,
        x_api_key=x_api_key,
        x_doc_token=x_doc_token,
        dt=dt,
        user_store=user_store,
        roles_permitidos=ROLES_ESCRITURA_MAPA,
    )


def _resumen_desde_filas_mapa(filas: list[dict[str, Any]]) -> dict[str, int]:
    """Calcula KPIs únicamente a partir de las filas visibles (evita filtrar totales globales al cadete)."""
    resumen = {
        "total": len(filas),
        "ubicados": 0,
        "sin_direccion": 0,
        "pendientes": 0,
        "sin_resultados": 0,
        "error": 0,
        "manual": 0,
    }
    for fila in filas:
        est = str(fila.get("geocode_estado") or "pendiente").lower()
        tiene_coord = fila.get("lat") is not None and fila.get("lng") is not None
        if tiene_coord and est in ("ok", "manual"):
            resumen["ubicados"] += 1
            if est == "manual":
                resumen["manual"] += 1
        elif not str(fila.get("direccion") or "").strip():
            resumen["sin_direccion"] += 1
        elif est in ("sin_resultados", "error"):
            resumen[est] += 1
        else:
            resumen["pendientes"] += 1
    return resumen


def _clientes_asignados_al_cadete(order_store: OrderStore, username: str) -> set[str]:
    """Devuelve nombres de clientes (normalizados en minúsculas) con pedidos activos del cadete."""
    if not username or not hasattr(order_store, "listar_asignaciones_reparto"):
        return set()
    asigs = order_store.listar_asignaciones_reparto(
        cadete_username=username,
        estados=("pendiente_aceptacion", "aceptado"),
        limit=200,
    )
    return {str(a.get("cliente") or "").strip().lower() for a in asigs if a.get("cliente")}


@router.get("/mapa", response_model=ClientesMapaResponse)
def obtener_clientes_mapa(
    filtro: Literal["todos", "turno", "despacho"] = Query("todos"),
    q: str = Query("", max_length=120),
    limit: int = Query(1000, ge=1, le=2000, description="Máximo de clientes a retornar"),
    offset: int = Query(0, ge=0, le=10000, description="Desplazamiento inicial para paginación"),
    user: Dict[str, Any] = Depends(_require_mapa_read_access),
    order_store: OrderStore = Depends(get_order_store),
    config_store: MapsConfigStore = Depends(get_maps_config_store),
) -> ClientesMapaResponse:
    """Retorna los clientes activos enriquecidos con coordenadas, depósito y distancia Haversine."""
    cfg = config_store.cargar()
    rol = str(user.get("role", "")).strip().lower()
    es_cadete = rol == "cadete"
    filas_todas = order_store.listar_clientes_para_mapa(
        filtro="todos" if es_cadete else filtro,
        busqueda=q,
    )
    if es_cadete:
        permitidos = _clientes_asignados_al_cadete(order_store, str(user.get("username") or ""))
        filas_todas = [
            f for f in filas_todas if str(f.get("nombre") or "").strip().lower() in permitidos
        ]
        resumen = _resumen_desde_filas_mapa(filas_todas)
    else:
        resumen = order_store.contar_estados_geocodificacion_clientes()
    filas = filas_todas[offset : offset + limit]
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
        puede_ver_cadetes=rol in ("administrador", "logistica"),
        es_cadete=es_cadete,
        radio_entrega_metros=cfg.radio_entrega_metros,
        deposito=_deposito_response(cfg),
        resumen=ClientesMapaResumenResponse(**resumen),
        clientes=items,
    )


@router.get("/{cliente_id}/ruta", response_model=RutaClienteMapaResponse)
def obtener_ruta_deposito_cliente(
    cliente_id: int,
    request: Request,
    user: Dict[str, Any] = Depends(_require_mapa_read_access),
    order_store: OrderStore = Depends(get_order_store),
    config_store: MapsConfigStore = Depends(get_maps_config_store),
    route_service: RouteProviderProtocol = Depends(get_route_service),
) -> RutaClienteMapaResponse:
    """Calcula la ruta por calles desde el depósito al cliente (OSRM con caché y fallback Haversine)."""
    _ruta_cliente_limiter.verificar_request(request)
    cliente = order_store.obtener_cliente_por_id(cliente_id)
    if not cliente or not cliente.activo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró el cliente activo con ID {cliente_id}.",
        )
    if str(user.get("role", "")).strip().lower() == "cadete":
        permitidos = _clientes_asignados_al_cadete(order_store, str(user.get("username") or ""))
        if cliente.nombre.strip().lower() not in permitidos:
            order_store.registrar_auditoria(
                str(user.get("username") or "cadete"),
                "REPARTO_ACCESO_DENEGADO",
                f"Cadete intentó consultar ruta hacia cliente ajeno ID={cliente_id} ({cliente.nombre}).",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Solo podés consultar rutas de clientes con pedidos asignados a tu cuenta.",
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
        radio_entrega_metros=cfg.radio_entrega_metros,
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
        try:
            geo = geocoder.geocode(
                payload.deposito_direccion.strip(),
                region_defecto=payload.region_defecto,
                country_code=payload.country_code,
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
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
            radio_entrega_metros=payload.radio_entrega_metros,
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
            f"[{cfg.deposito_lat:.6f}, {cfg.deposito_lng:.6f}], "
            f"radio_entrega_metros={cfg.radio_entrega_metros}"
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
        radio_entrega_metros=cfg.radio_entrega_metros,
    )


@router.post("/geocodificar-lote", response_model=GeocodificarLoteResponse)
def geocodificar_lote(
    request: Request,
    payload: Optional[GeocodificarLoteRequest] = Body(default=None),
    user: Dict[str, Any] = Depends(_require_mapa_write_access),
    order_store: OrderStore = Depends(get_order_store),
    geocoder: GeocoderProtocol = Depends(get_geocoder_service),
    config_store: MapsConfigStore = Depends(get_maps_config_store),
) -> GeocodificarLoteResponse:
    """Geocodifica en lote clientes pendientes (máx. 25 por solicitud) respetando caché SQLite."""
    _geocodificar_lote_limiter.verificar_request(request)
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
    user: Dict[str, Any] = Depends(_require_mapa_write_access),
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

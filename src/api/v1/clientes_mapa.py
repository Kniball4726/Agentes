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
    GeocodificarClienteRequest,
    GeocodificarClienteResponse,
    GeocodificarLoteRequest,
    GeocodificarLoteResponse,
    MapsConfigResponse,
    MapsConfigUpdateRequest,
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
    """Retorna los clientes activos enriquecidos con coordenadas en caché y conteos operativos."""
    cfg = config_store.cargar()
    filas = order_store.listar_clientes_para_mapa(filtro=filtro, busqueda=q)
    resumen = order_store.contar_estados_geocodificacion_clientes()
    rol = str(user.get("role", "")).strip().lower()
    return ClientesMapaResponse(
        filtro=filtro,
        busqueda=q.strip(),
        habilitado=cfg.habilitado,
        region_defecto=cfg.region_defecto,
        puede_editar=rol in ROLES_ESCRITURA_MAPA,
        resumen=ClientesMapaResumenResponse(**resumen),
        clientes=[ClienteMapaItemResponse(**f) for f in filas],
    )


@router.get("/mapa/config", response_model=MapsConfigResponse)
def obtener_config_mapa(
    _user: Dict[str, Any] = Depends(require_exact_roles(*ROLES_CONFIG_MAPA)),
    config_store: MapsConfigStore = Depends(get_maps_config_store),
) -> MapsConfigResponse:
    """Devuelve la configuración activa de geocodificación y región por defecto."""
    cfg = config_store.cargar()
    return MapsConfigResponse(
        habilitado=cfg.habilitado,
        region_defecto=cfg.region_defecto,
        country_code=cfg.country_code,
    )


@router.put("/mapa/config", response_model=MapsConfigResponse)
def actualizar_config_mapa(
    payload: MapsConfigUpdateRequest,
    user: Dict[str, Any] = Depends(require_exact_roles(*ROLES_CONFIG_MAPA)),
    order_store: OrderStore = Depends(get_order_store),
    config_store: MapsConfigStore = Depends(get_maps_config_store),
) -> MapsConfigResponse:
    """Actualiza configuración global de mapa (`administrador`/`master`) con auditoría."""
    try:
        cfg = config_store.guardar(
            habilitado=payload.habilitado,
            region_defecto=payload.region_defecto,
            country_code=payload.country_code,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    order_store.registrar_auditoria(
        str(user.get("username") or "Sistema"),
        "MAPS_CONFIG_ACTUALIZADA",
        (
            f"Config Mapa actualizada: habilitado={cfg.habilitado}, "
            f"region='{cfg.region_defecto}', country='{cfg.country_code}'"
        ),
    )
    return MapsConfigResponse(
        habilitado=cfg.habilitado,
        region_defecto=cfg.region_defecto,
        country_code=cfg.country_code,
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

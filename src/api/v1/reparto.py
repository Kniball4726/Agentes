"""Endpoints API REST v1 para Asignación de Reparto a Cadete, QR en Lote y GPS en Vivo (Feature 028)."""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials

from ...auth import UserStore
from ...core.exceptions import OrderNotFoundError, OrderStoreError, OrderValidationError
from ...integrations.osm_geocoder_service import MapsConfigStore
from ...orders import OrderStore, UMBRAL_GPS_DESACTUALIZADO_SEG, notificar_entrega_reparto_admin
from ...products import ProductStore
from ..deps import (
    get_current_user,
    get_order_store,
    get_product_store,
    get_user_store,
    security_bearer,
    validar_token_documento,
)
from ..rate_limit import SlidingWindowRateLimiter
from ..schemas_reparto import (
    AceptarLoteRepartoRequest,
    AceptarLoteRepartoResponse,
    AsignacionRepartoItemResponse,
    AsignarPedidosRepartoRequest,
    AsignarPedidosRepartoResponse,
    CadeteResumenResponse,
    DepositoRepartoResponse,
    DesasignarPedidoResponse,
    DetenerUbicacionResponse,
    EntregarPedidoRepartoRequest,
    EntregarPedidoRepartoResponse,
    ListarAsignacionesRepartoResponse,
    ListarCadetesResponse,
    ListarUbicacionesCadetesResponse,
    MisAsignacionesResponse,
    NotificacionesEntregaAdminStatus,
    ReportarUbicacionRequest,
    ReportarUbicacionResponse,
    UbicacionCadeteResponse,
)

logger = logging.getLogger("stockagent.api.reparto")
router = APIRouter(prefix="/reparto", tags=["Reparto con Cadete"])

_RECURSO_MAPA_CLIENTES = "mapa-clientes"

_aceptar_lote_limiter = SlidingWindowRateLimiter(
    max_requests=20,
    window_seconds=60.0,
    max_keys=512,
    detail="Demasiadas solicitudes de aceptación de reparto desde esta IP. Espere 1 minuto.",
)
_ubicacion_limiter = SlidingWindowRateLimiter(
    max_requests=30,
    window_seconds=60.0,
    max_keys=512,
    detail="Demasiadas actualizaciones de ubicación GPS desde esta IP. Espere 1 minuto.",
)


def get_reparto_maps_config_store() -> MapsConfigStore:
    """Proveedor de configuración del depósito (inyectable vía dependency_overrides)."""
    return MapsConfigStore()


def _registrar_denegacion(
    order_store: OrderStore,
    usuario: str,
    rol: str,
    detalle: str,
) -> None:
    try:
        order_store.registrar_auditoria(
            usuario=usuario or "Desconocido",
            accion="REPARTO_ACCESO_DENEGADO",
            detalle=f"[{rol}] {detalle}",
        )
    except Exception as exc:
        logger.warning("No se pudo registrar denegación SoD de reparto: %s", exc)


def _require_reparto_roles(*roles: str) -> Callable[..., Dict[str, Any]]:
    roles_ok = frozenset(r.strip().lower() for r in roles)

    def _checker(
        request: Request,
        user: Dict[str, Any] = Depends(get_current_user),
        order_store: OrderStore = Depends(get_order_store),
    ) -> Dict[str, Any]:
        rol = str(user.get("role", "")).strip().lower()
        if rol not in roles_ok:
            _registrar_denegacion(
                order_store,
                str(user.get("username", "")),
                rol,
                f"Acceso denegado a {request.method} {request.url.path}.",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tu rol no tiene permiso SoD para operar en este recurso de reparto.",
            )
        return user

    return _checker


def _resolver_usuario_reparto_o_mapa(
    *,
    auth_header: Optional[HTTPAuthorizationCredentials],
    x_token: Optional[str],
    x_api_key: Optional[str],
    x_doc_token: Optional[str],
    dt: Optional[str],
    user_store: UserStore,
    mensaje_401: str,
) -> Dict[str, Any]:
    token_doc = (x_doc_token or "").strip() or (dt or "").strip()
    if (auth_header and auth_header.credentials) or x_token or (x_api_key and x_api_key.strip()):
        return get_current_user(
            auth_header=auth_header,
            x_token=x_token,
            x_api_key=x_api_key,
            user_store=user_store,
        )
    if token_doc:
        user = validar_token_documento(
            token_doc, recurso_solicitado=_RECURSO_MAPA_CLIENTES, user_store=user_store
        )
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token de vista de mapa inválido o expirado.",
            )
        return user
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=mensaje_401)


def _require_admin_ubicaciones(
    request: Request,
    auth_header: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    x_token: Optional[str] = Header(None, alias="X-Auth-Token"),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    x_doc_token: Optional[str] = Header(None, alias="X-Doc-Token"),
    dt: Optional[str] = Query(None, alias="dt"),
    user_store: UserStore = Depends(get_user_store),
    order_store: OrderStore = Depends(get_order_store),
) -> Dict[str, Any]:
    """Permite leer GPS en vivo a `logistica` y `administrador` (sesión API o doc-token de `mapa-clientes`)."""
    user = _resolver_usuario_reparto_o_mapa(
        auth_header=auth_header,
        x_token=x_token,
        x_api_key=x_api_key,
        x_doc_token=x_doc_token,
        dt=dt,
        user_store=user_store,
        mensaje_401="Se requiere autenticación para consultar ubicaciones de cadetes.",
    )
    rol = str(user.get("role", "")).strip().lower()
    if rol not in ("administrador", "logistica"):
        _registrar_denegacion(
            order_store,
            str(user.get("username", "")),
            rol,
            f"Intento no autorizado de leer ubicaciones GPS en {request.url.path}.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo los roles logística y administrador pueden visualizar ubicaciones GPS de cadetes.",
        )
    return user


def _require_cadete(
    request: Request,
    auth_header: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    x_token: Optional[str] = Header(None, alias="X-Auth-Token"),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    x_doc_token: Optional[str] = Header(None, alias="X-Doc-Token"),
    dt: Optional[str] = Query(None, alias="dt"),
    user_store: UserStore = Depends(get_user_store),
    order_store: OrderStore = Depends(get_order_store),
) -> Dict[str, Any]:
    """Autoriza exclusivamente al rol `cadete` (sesión API o `X-Doc-Token` del Mapa Web)."""
    user = _resolver_usuario_reparto_o_mapa(
        auth_header=auth_header,
        x_token=x_token,
        x_api_key=x_api_key,
        x_doc_token=x_doc_token,
        dt=dt,
        user_store=user_store,
        mensaje_401="Se requiere autenticación de cadete para operar en reparto.",
    )
    rol = str(user.get("role", "")).strip().lower()
    if rol != "cadete":
        _registrar_denegacion(
            order_store,
            str(user.get("username", "")),
            rol,
            f"Acceso denegado a {request.method} {request.url.path} (solo cadete).",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo el rol 'cadete' puede operar en el módulo de reparto externo.",
        )
    return user


_require_logistica = _require_reparto_roles("logistica")
_require_supervision_reparto = _require_reparto_roles("logistica", "administrador")


def _traducir_error_dominio(exc: Exception) -> HTTPException:
    if isinstance(exc, PermissionError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, OrderNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=exc.mensaje)
    if isinstance(exc, OrderValidationError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=exc.mensaje)
    if isinstance(exc, OrderStoreError):
        code = status.HTTP_409_CONFLICT if exc.codigo == "REPARTO_CONFLICTO" else status.HTTP_400_BAD_REQUEST
        return HTTPException(status_code=code, detail=exc.mensaje)
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/cadetes", response_model=ListarCadetesResponse)
def listar_cadetes_reparto(
    _user: Dict[str, Any] = Depends(_require_supervision_reparto),
    user_store: UserStore = Depends(get_user_store),
    order_store: OrderStore = Depends(get_order_store),
) -> ListarCadetesResponse:
    """Lista cuentas activas con rol `cadete` y su carga actual de reparto."""
    usuarios = user_store.list_users(include_master=False)
    carga_map = order_store.obtener_resumen_carga_cadetes()
    items: list[CadeteResumenResponse] = []
    for u in usuarios:
        if str(u.role).lower() != "cadete" or not u.active:
            continue
        carga = carga_map.get(u.username.lower(), {})
        items.append(
            CadeteResumenResponse(
                username=u.username,
                active=True,
                pendientes_aceptacion=int(carga.get("pendientes_aceptacion", 0)),
                en_reparto=int(carga.get("en_reparto", 0)),
                entregados_hoy=int(carga.get("entregados_hoy", 0)),
                gps_activo=bool(carga.get("gps_activo", False)),
                ultima_ubicacion_at=str(carga.get("ultima_ubicacion_at", "")),
            )
        )
    return ListarCadetesResponse(cadetes=items)


@router.post("/asignaciones", response_model=AsignarPedidosRepartoResponse)
def asignar_pedidos_reparto(
    body: AsignarPedidosRepartoRequest,
    user: Dict[str, Any] = Depends(_require_logistica),
    user_store: UserStore = Depends(get_user_store),
    order_store: OrderStore = Depends(get_order_store),
) -> AsignarPedidosRepartoResponse:
    """Asigna o reasigna 1..N pedidos (`Domicilio`/`Transporte`) a un `cadete` activo (exclusivo `logistica`)."""
    target = user_store.get_user_by_username(body.cadete_username.strip())
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El usuario '{body.cadete_username}' no existe.",
        )
    if not target.active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"El cadete '{target.username}' está deshabilitado.",
        )
    if str(target.role).lower() != "cadete":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"El usuario '{target.username}' debe tener rol 'cadete' (actual: '{target.role}').",
        )
    try:
        res = order_store.asignar_pedidos_a_cadete(
            pedido_ids=body.pedido_ids,
            cadete_username=target.username,
            asignado_por=str(user.get("username", "logistica")),
            nota=body.nota,
            rol_asignador=str(user.get("role", "logistica")),
        )
    except (OrderStoreError, PermissionError) as exc:
        raise _traducir_error_dominio(exc) from exc
    return AsignarPedidosRepartoResponse(**res)


@router.delete("/asignaciones/{pedido_id}", response_model=DesasignarPedidoResponse)
def desasignar_pedido(
    pedido_id: int,
    user: Dict[str, Any] = Depends(_require_logistica),
    order_store: OrderStore = Depends(get_order_store),
) -> DesasignarPedidoResponse:
    """Desasigna un pedido aún no entregado (exclusivo `logistica`)."""
    try:
        res = order_store.desasignar_pedido_reparto(
            pedido_id,
            usuario=str(user.get("username", "logistica")),
            rol=str(user.get("role", "logistica")),
        )
    except (OrderStoreError, PermissionError) as exc:
        raise _traducir_error_dominio(exc) from exc
    return DesasignarPedidoResponse(**res)


@router.get("/asignaciones", response_model=ListarAsignacionesRepartoResponse)
def listar_asignaciones(
    cadete_username: Optional[str] = Query(None, max_length=120),
    estado: Optional[str] = Query(None, max_length=40),
    limit: int = Query(200, ge=1, le=1000),
    _user: Dict[str, Any] = Depends(_require_supervision_reparto),
    order_store: OrderStore = Depends(get_order_store),
    config_store: MapsConfigStore = Depends(get_reparto_maps_config_store),
) -> ListarAsignacionesRepartoResponse:
    """Consulta asignaciones de reparto con coordenadas y distancia desde el depósito."""
    cfg = config_store.cargar()
    filas = order_store.listar_asignaciones_reparto(
        cadete_username=cadete_username,
        estado=estado,
        deposito_coords=(cfg.deposito_lat, cfg.deposito_lng),
        limit=limit,
    )
    return ListarAsignacionesRepartoResponse(
        asignaciones=[AsignacionRepartoItemResponse(**f) for f in filas]
    )


@router.get("/ubicaciones", response_model=ListarUbicacionesCadetesResponse)
def listar_ubicaciones_cadetes(
    _user: Dict[str, Any] = Depends(_require_admin_ubicaciones),
    order_store: OrderStore = Depends(get_order_store),
) -> ListarUbicacionesCadetesResponse:
    """Retorna la última posición GPS de cada cadete con reparto activo (solo `administrador`)."""
    filas = order_store.listar_ubicaciones_cadetes_activos(
        umbral_desactualizado_seg=UMBRAL_GPS_DESACTUALIZADO_SEG
    )
    return ListarUbicacionesCadetesResponse(
        umbral_desactualizado_seg=UMBRAL_GPS_DESACTUALIZADO_SEG,
        cadetes=[UbicacionCadeteResponse(**f) for f in filas],
    )


@router.get("/mis-asignaciones", response_model=MisAsignacionesResponse)
def obtener_mis_asignaciones(
    user: Dict[str, Any] = Depends(_require_cadete),
    order_store: OrderStore = Depends(get_order_store),
    config_store: MapsConfigStore = Depends(get_reparto_maps_config_store),
) -> MisAsignacionesResponse:
    """Lista únicamente los pedidos pendientes y en reparto del `cadete` autenticado."""
    cadete = str(user.get("username", ""))
    cfg = config_store.cargar()
    filas = order_store.listar_asignaciones_reparto(
        cadete_username=cadete,
        estados=("pendiente_aceptacion", "aceptado"),
        deposito_coords=(cfg.deposito_lat, cfg.deposito_lng),
        limit=200,
    )
    gps_estado = order_store.obtener_estado_gps_cadete(cadete)
    pendientes = [AsignacionRepartoItemResponse(**f) for f in filas if f["estado_asignacion"] == "pendiente_aceptacion"]
    en_reparto = [AsignacionRepartoItemResponse(**f) for f in filas if f["estado_asignacion"] == "aceptado"]
    return MisAsignacionesResponse(
        deposito=DepositoRepartoResponse(
            nombre=cfg.deposito_nombre,
            direccion=cfg.deposito_direccion,
            lat=cfg.deposito_lat,
            lng=cfg.deposito_lng,
        ),
        radio_entrega_metros=cfg.radio_entrega_metros,
        gps_activo=bool(gps_estado.get("activo", False)) and len(en_reparto) > 0,
        pendientes=pendientes,
        en_reparto=en_reparto,
    )


@router.post("/aceptar-lote", response_model=AceptarLoteRepartoResponse)
def aceptar_lote(
    request: Request,
    body: AceptarLoteRepartoRequest,
    user: Dict[str, Any] = Depends(_require_cadete),
    order_store: OrderStore = Depends(get_order_store),
) -> AceptarLoteRepartoResponse:
    """Acepta en lote pedidos asignados mediante códigos QR o selección múltiple."""
    _aceptar_lote_limiter.verificar_request(request)
    try:
        res = order_store.aceptar_lote_reparto(
            cadete_username=str(user.get("username", "")),
            codigos_o_remitos=body.codigos_o_remitos,
            pedido_ids=body.pedido_ids,
            client_tx_id=body.client_tx_id,
            accepted_at=body.accepted_at,
            rol=str(user.get("role", "cadete")),
        )
    except (OrderStoreError, PermissionError) as exc:
        raise _traducir_error_dominio(exc) from exc
    return AceptarLoteRepartoResponse(**res)


@router.post("/pedidos/{pedido_id}/entregar", response_model=EntregarPedidoRepartoResponse)
def entregar_pedido(
    pedido_id: int,
    body: EntregarPedidoRepartoRequest,
    user: Dict[str, Any] = Depends(_require_cadete),
    order_store: OrderStore = Depends(get_order_store),
    product_store: ProductStore = Depends(get_product_store),
    user_store: UserStore = Depends(get_user_store),
    config_store: MapsConfigStore = Depends(get_reparto_maps_config_store),
) -> EntregarPedidoRepartoResponse:
    """Confirma la entrega validando geofencing GPS o excepción auditada y notifica al administrador."""
    cadete = str(user.get("username", ""))
    cfg = config_store.cargar()
    try:
        res = order_store.cerrar_entrega_reparto(
            pedido_id=pedido_id,
            cadete_username=cadete,
            client_tx_id=body.client_tx_id,
            delivered_at=body.delivered_at,
            rol=str(user.get("role", "cadete")),
            lat=body.lat,
            lng=body.lng,
            accuracy_m=body.accuracy_m,
            forzar_excepcion=body.forzar_excepcion,
            motivo_excepcion=body.motivo_excepcion,
            radio_entrega_metros=cfg.radio_entrega_metros,
        )
    except (OrderStoreError, PermissionError) as exc:
        raise _traducir_error_dominio(exc) from exc

    notif_status = {"campanita": False, "chat_equipo": False}
    if not res.get("duplicado_idempotente"):
        notif_status = notificar_entrega_reparto_admin(
            order_store=order_store,
            product_store=product_store,
            user_store=user_store,
            nota_pedido=str(res["nota_pedido"]),
            cliente=str(res.get("cliente", "")),
            cadete_username=cadete,
            entregado_at=str(res["entregado_at"]),
            sincronizacion_tardia=bool(res.get("sincronizacion_tardia", False)),
            geofence_estado=str(res.get("geofence_estado", "")),
            distancia_m=res.get("distancia_m"),
            es_excepcion=bool(res.get("es_excepcion", False)),
            motivo_excepcion=str(res.get("motivo_excepcion", "")),
        )

    return EntregarPedidoRepartoResponse(
        ok=True,
        duplicado_idempotente=bool(res.get("duplicado_idempotente", False)),
        pedido_id=int(res["pedido_id"]),
        nota_pedido=str(res["nota_pedido"]),
        entregado_at=str(res["entregado_at"]),
        sincronizacion_tardia=bool(res.get("sincronizacion_tardia", False)),
        gps_detenido_auto=bool(res.get("gps_detenido_auto", False)),
        geofence_estado=str(res.get("geofence_estado", "")),
        es_excepcion=bool(res.get("es_excepcion", False)),
        distancia_m=res.get("distancia_m"),
        motivo_excepcion=str(res.get("motivo_excepcion", "")),
        notificaciones_admin=NotificacionesEntregaAdminStatus(**notif_status),
    )


@router.post("/ubicacion", response_model=ReportarUbicacionResponse)
def reportar_ubicacion(
    request: Request,
    body: ReportarUbicacionRequest,
    user: Dict[str, Any] = Depends(_require_cadete),
    order_store: OrderStore = Depends(get_order_store),
) -> ReportarUbicacionResponse:
    """Actualiza la posición GPS del cadete únicamente mientras tenga entregas activas."""
    _ubicacion_limiter.verificar_request(request)
    try:
        res = order_store.actualizar_ubicacion_cadete(
            cadete_username=str(user.get("username", "")),
            lat=body.lat,
            lng=body.lng,
            accuracy_m=body.accuracy_m,
            reported_at=body.reported_at,
        )
    except (OrderStoreError, PermissionError) as exc:
        raise _traducir_error_dominio(exc) from exc
    return ReportarUbicacionResponse(**res)


@router.post("/ubicacion/detener", response_model=DetenerUbicacionResponse)
def detener_ubicacion(
    user: Dict[str, Any] = Depends(_require_cadete),
    order_store: OrderStore = Depends(get_order_store),
) -> DetenerUbicacionResponse:
    """Detiene el seguimiento GPS del cadete (pausa manual o cierre de sesión)."""
    res = order_store.detener_ubicacion_cadete(str(user.get("username", "")))
    return DetenerUbicacionResponse(**res)

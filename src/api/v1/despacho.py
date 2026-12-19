"""Endpoints para despacho, rotulación QR y logística de pedidos."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from ..deps import get_order_store, get_product_store, require_exact_roles
from ..rate_limit import SlidingWindowRateLimiter
from ..schemas import (
    AsignarFifoBackordersRequest,
    AvanzarEstadoEnvioRequest,
    BackorderResponse,
    BackordersResponse,
    CancelarLineaPedidoRequest,
    CancelarLineaPedidoResponse,
    CompensacionPendienteResponse,
    CompensacionesPendientesResponse,
    CrearEnvioParcialRequest,
    DemoraLogisticaResponse,
    DevolucionPedidoRequest,
    EnvioParcialResponse,
    EnvioSinEntregaResponse,
    EnviosPedidoResponse,
    EnviosSinEntregaResponse,
    EscanearDespachoRequest,
    EscanearDespachoResponse,
    EscanearLoteRequest,
    EscanearLoteResponse,
    EventoPedidoResponse,
    EventosPedidoResponse,
    ItemPedidoResponse,
    ListarInspeccionesRmaResponse,
    ListarPedidosResponse,
    PedidoDetalleResponse,
    PedidoEstancadoResponse,
    PedidosEstancadosResponse,
    RegistrarDemoraRequest,
    RegistrarInspeccionRmaRequest,
    RegistrarInspeccionRmaResponse,
    RmaInspeccionRegistroResponse,
)
from ...core.backorder_allocator import asignar_backorders_fifo_por_ingreso
from ...core.exceptions import OrderStoreError
from ...core.stock_order_tx import consolidar_reserva_pedido_si_existe
from ...integrations.email_sender import obtener_config_email
from ...orders import (
    DEFAULT_SLA_ESTANCADOS_HORAS,
    OrderStore,
    Pedido,
    es_logistica_cadete,
    es_logistica_local_despachador,
    leer_umbrales_sin_entrega,
)

logger = logging.getLogger("stockagent.api.despacho")
router = APIRouter(prefix="/despacho", tags=["Despacho y Logística"])

_escanear_lote_limiter = SlidingWindowRateLimiter(
    max_requests=30,
    window_seconds=60.0,
    max_keys=512,
    detail="Demasiados lotes de escaneo enviados desde esta dirección IP. Espere 1 minuto.",
)


def _pedido_a_detalle(
    pedido: Pedido,
    order_store: OrderStore,
    items_precalculados: Optional[list[tuple[str, str, int]]] = None,
) -> PedidoDetalleResponse:
    if items_precalculados is not None:
        items_raw = items_precalculados
    else:
        items_raw = order_store.obtener_items_pedido(pedido.id)
    items = [
        ItemPedidoResponse(codigo=it[0], descripcion=it[1], cantidad=it[2])
        for it in items_raw
    ]
    return PedidoDetalleResponse(
        id=pedido.id,
        nota_pedido=pedido.nota_pedido,
        numero_pedido=pedido.numero_pedido or "",
        cliente=pedido.cliente,
        bultos=pedido.bultos,
        logistica=pedido.logistica or "",
        armador=pedido.armador or "",
        estado_despacho=pedido.estado_despacho,
        created_at=pedido.created_at,
        despachado_at=pedido.despachado_at or "",
        despachado_por=pedido.despachado_por or "",
        entregado_at=pedido.entregado_at or "",
        entregado_por=pedido.entregado_por or "",
        numero_guia=getattr(pedido, "numero_guia", "") or "",
        canal=getattr(pedido, "canal", "") or "",
        cierre_id=getattr(pedido, "cierre_id", None),
        cierre_mercado_id=getattr(pedido, "cierre_mercado_id", None),
        estado_ciclo=getattr(pedido, "estado_ciclo", "") or pedido.estado_despacho,
        items=items,
    )


def _procesar_escaneo_por_rol(
    order_store: OrderStore,
    codigo: str,
    nuevo_estado: Optional[str],
    user: Dict[str, Any],
    *,
    lanzar_403_sod: bool = False,
) -> tuple[bool, str, Optional[Pedido]]:
    """Aplica la lógica de escaneo según el rol: `despachador` verifica bultos en local (`armado` -> `despachado`)."""
    rol = str(user.get("role", "")).strip().lower()
    usuario_operario = user.get("nombre") or user.get("username") or (rol or "operador")
    if rol == "despachador":
        if nuevo_estado and nuevo_estado.strip().lower() != "despachado":
            return (
                False,
                "El rol despachador solo tiene permiso para pasar pedidos al estado 'despachado'.",
                None,
            )
        res = order_store.registrar_escaneo_bulto_despacho(
            codigo_qr_o_remito=codigo,
            usuario=usuario_operario,
            rol="despachador",
        )
        if res.get("denegado_sod") and lanzar_403_sod:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(res["mensaje"]),
            )
        return bool(res["ok"]), str(res["mensaje"]), res["pedido"]

    puede_retroceder = rol in ("administrador", "master")
    return order_store.avanzar_estado_por_codigo(
        codigo_qr_o_remito=codigo,
        usuario=usuario_operario,
        nuevo_estado=nuevo_estado,
        permitir_retroceso=puede_retroceder,
    )


def _resolver_product_store_opcional(request: Request):
    """Resuelve `ProductStore` si está disponible en overrides o contexto sin fallar en tests aislados."""
    override = request.app.dependency_overrides.get(get_product_store)
    if callable(override):
        try:
            return override()
        except Exception:
            return None
    try:
        return get_product_store()
    except Exception:
        return None


def _consolidar_reserva_al_despachar(
    request: Request,
    ok: bool,
    pedido: Optional[Pedido],
    user: Dict[str, Any],
) -> None:
    """Consolida automáticamente reservas activas del pedido cuando alcanza estado `despachado`."""
    if not ok or pedido is None:
        return
    if str(getattr(pedido, "estado_despacho", "")).strip().lower() != "despachado":
        return
    p_store = _resolver_product_store_opcional(request)
    if p_store is None:
        return
    usuario = str(user.get("username") or user.get("nombre") or "despacho")
    try:
        consolidar_reserva_pedido_si_existe(
            p_store,
            pedido.nota_pedido,
            usuario=usuario,
            detalle=f"Despacho móvil/API pedido #{pedido.nota_pedido}",
        )
    except Exception as exc:
        logger.warning(
            "No se pudo consolidar reserva del pedido #%s tras despacho: %s",
            pedido.nota_pedido,
            exc,
        )


@router.post(
    "/escanear",
    response_model=EscanearDespachoResponse,
    summary="Escanear rótulo QR o remito y actualizar estado de despacho",
)
def escanear_despacho(
    req: EscanearDespachoRequest,
    request: Request,
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles("operador", "administrador", "despachador")),
):
    """Procesa el escaneo de un código QR de bulto o número de remito.

    Para el rol `despachador`, verifica bulto por bulto y únicamente cambia de `armado` → `despachado`.
    """
    ok, mensaje, pedido = _procesar_escaneo_por_rol(
        order_store=order_store,
        codigo=req.codigo,
        nuevo_estado=req.nuevo_estado,
        user=user,
        lanzar_403_sod=True,
    )
    _consolidar_reserva_al_despachar(request, ok, pedido, user)

    pedido_detalle: Optional[PedidoDetalleResponse] = None
    if pedido is not None:
        pedido_detalle = _pedido_a_detalle(pedido, order_store)

    return EscanearDespachoResponse(
        ok=ok,
        mensaje=mensaje,
        pedido=pedido_detalle,
    )


@router.post(
    "/escanear-lote",
    response_model=EscanearLoteResponse,
    summary="Procesar lote sincronizado de escaneos acumulados offline",
)
def escanear_despacho_lote(
    req: EscanearLoteRequest,
    request: Request,
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles("operador", "administrador", "despachador")),
):
    """Procesa un lote de escaneos acumulados en cola offline durante microcortes Wi-Fi."""
    _escanear_lote_limiter.verificar_request(request)
    procesados: list[tuple[bool, str, Optional[Pedido]]] = []
    exitosos = 0
    fallidos = 0

    for item in req.items:
        ok, mensaje, pedido = _procesar_escaneo_por_rol(
            order_store=order_store,
            codigo=item.codigo,
            nuevo_estado=item.nuevo_estado,
            user=user,
        )
        _consolidar_reserva_al_despachar(request, ok, pedido, user)
        if ok:
            exitosos += 1
        else:
            fallidos += 1
        procesados.append((ok, mensaje, pedido))

    ids_pedidos = list({p.id for _, _, p in procesados if p is not None})
    mapa_items: dict[int, list[tuple[str, str, int]]] = {}
    if ids_pedidos and hasattr(order_store, "obtener_items_pedidos_lote"):
        mapa_items = order_store.obtener_items_pedidos_lote(ids_pedidos)

    resultados: List[EscanearDespachoResponse] = []
    for ok, mensaje, pedido in procesados:
        det: Optional[PedidoDetalleResponse] = None
        if pedido is not None:
            det = _pedido_a_detalle(pedido, order_store, items_precalculados=mapa_items.get(pedido.id))
        resultados.append(EscanearDespachoResponse(ok=ok, mensaje=mensaje, pedido=det))

    return EscanearLoteResponse(
        ok=True,
        total_procesados=len(req.items),
        exitosos=exitosos,
        fallidos=fallidos,
        resultados=resultados,
    )


@router.get("/pedidos", response_model=ListarPedidosResponse, summary="Listar pedidos para despacho")
def listar_pedidos(
    estado_despacho: Optional[str] = Query(None, description="Filtrar por estado: 'armado', 'despachado', 'entregado'"),
    limit: int = Query(50, ge=1, le=200, description="Cantidad máxima de pedidos a retornar"),
    offset: int = Query(0, ge=0, le=5000, description="Desplazamiento inicial para paginación"),
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles("operador", "administrador", "logistica", "despachador", "consulta")),
):
    """Devuelve la lista de pedidos recientes o pendientes de despacho."""
    rol = str(user.get("role", "")).strip().lower()
    fetch_limit = min(1000, (limit + offset) * (3 if rol == "despachador" else 1))
    if estado_despacho:
        filtro = estado_despacho.strip().lower()
        if hasattr(order_store, "listar_pedidos_por_estado_despacho"):
            todos = order_store.listar_pedidos_por_estado_despacho(estados=(filtro,), limit=fetch_limit)
        else:
            todos = [p for p in order_store.listar_pedidos(limit=fetch_limit) if p.estado_despacho.lower() == filtro]
    else:
        if hasattr(order_store, "listar_pedidos_por_estado_despacho"):
            todos = order_store.listar_pedidos_por_estado_despacho(limit=fetch_limit)
        else:
            todos = order_store.listar_pedidos(limit=fetch_limit)

    if rol == "despachador":
        todos = [p for p in todos if es_logistica_local_despachador(p.logistica)]

    if offset > 0:
        todos = todos[offset : offset + limit]
    else:
        todos = todos[:limit]

    p_ids = [p.id for p in todos]
    mapa_items: dict[int, list[tuple[str, str, int]]] = {}
    if hasattr(order_store, "obtener_items_pedidos_lote") and p_ids:
        mapa_items = order_store.obtener_items_pedidos_lote(p_ids)

    pedidos_det = [
        _pedido_a_detalle(p, order_store, items_precalculados=mapa_items.get(p.id))
        for p in todos
    ]
    return ListarPedidosResponse(total=len(pedidos_det), pedidos=pedidos_det)


@router.get(
    "/estancados",
    response_model=PedidosEstancadosResponse,
    summary="Listar pedidos estancados por encima del umbral SLA",
)
def listar_pedidos_estancados_api(
    horas: int = Query(DEFAULT_SLA_ESTANCADOS_HORAS, ge=1, le=720, description="Umbral SLA en horas"),
    limit: int = Query(100, ge=1, le=200),
    order_store: OrderStore = Depends(get_order_store),
    _user: Dict[str, Any] = Depends(require_exact_roles("administrador", "logistica", "operador", "despachador", "consulta")),
):
    """Retorna pedidos en `reservado` o `armado` que exceden el umbral SLA configurado."""
    estancados = order_store.listar_pedidos_estancados(horas_sla=horas, limit=limit)
    return PedidosEstancadosResponse(
        horas_sla=horas,
        total=len(estancados),
        pedidos=[PedidoEstancadoResponse(**e) for e in estancados],
    )


@router.get(
    "/compensaciones",
    response_model=CompensacionesPendientesResponse,
    summary="Listar cola de compensaciones cross-DB pendientes o resueltas",
)
def listar_compensaciones_api(
    estado: Optional[str] = Query("pendiente", description="Filtrar por 'pendiente' o 'resuelta'"),
    limit: int = Query(100, ge=1, le=200),
    order_store: OrderStore = Depends(get_order_store),
    _user: Dict[str, Any] = Depends(require_exact_roles("administrador", "master")),
):
    """Expone la cola de reconciliación cross-DB exclusivamente a `administrador` y `master`."""
    try:
        comps = order_store.listar_compensaciones_pendientes(estado=estado, limit=limit)
    except OrderStoreError as err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(err)) from err
    return CompensacionesPendientesResponse(
        total=len(comps),
        compensaciones=[CompensacionPendienteResponse(**c) for c in comps],
    )


@router.get(
    "/pedidos/{pedido_id}/eventos",
    response_model=EventosPedidoResponse,
    summary="Obtener línea de tiempo atómica de eventos de un pedido",
)
def obtener_eventos_pedido_api(
    pedido_id: int,
    order_store: OrderStore = Depends(get_order_store),
    _user: Dict[str, Any] = Depends(require_exact_roles("administrador", "logistica", "operador", "despachador", "consulta")),
):
    """Retorna la secuencia cronológica de eventos OMS registrados para `pedido_id`."""
    pedido = order_store.obtener_pedido_por_id(pedido_id)
    if pedido is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No se encontró el pedido #{pedido_id}.")
    eventos = order_store.listar_eventos_pedido(pedido_id)
    return EventosPedidoResponse(
        pedido_id=pedido_id,
        total=len(eventos),
        eventos=[EventoPedidoResponse(**ev) for ev in eventos],
    )


@router.post(
    "/pedidos/{pedido_id}/devolucion",
    response_model=PedidoDetalleResponse,
    summary="Registrar devolución formal (RMA) de un pedido despachado o entregado",
)
def registrar_devolucion_pedido_api(
    pedido_id: int,
    req: DevolucionPedidoRequest,
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles("administrador")),
):
    """Transiciona un pedido `despachado` o `entregado` a `devuelto` con motivo obligatorio."""
    usuario = str(user.get("username") or user.get("nombre") or "administrador")
    rol = str(user.get("role") or "administrador")
    try:
        actualizado = order_store.registrar_devolucion_pedido(
            pedido_id=pedido_id,
            motivo=req.motivo,
            usuario=usuario,
            rol=rol,
        )
    except OrderStoreError as err:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(err)) from err
    return _pedido_a_detalle(actualizado, order_store)


@router.get(
    "/backorders",
    response_model=BackordersResponse,
    summary="Listar cola de backorders pendientes en orden FIFO",
)
def listar_backorders_api(
    estado: Optional[str] = Query(None, description="Filtrar por estado de backorder"),
    product_code: Optional[str] = Query(None, description="Filtrar por SKU"),
    solo_activos: bool = Query(True),
    limit: int = Query(100, ge=1, le=200),
    order_store: OrderStore = Depends(get_order_store),
    _user: Dict[str, Any] = Depends(require_exact_roles("administrador", "operador", "picker", "consulta")),
):
    """Lista los backorders en orden FIFO estricto (prioridad y antigüedad)."""
    try:
        items = order_store.listar_backorders(
            estado=estado,
            product_code=product_code,
            solo_activos=solo_activos,
            limit=limit,
        )
    except OrderStoreError as err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(err)) from err
    return BackordersResponse(total=len(items), backorders=[BackorderResponse(**b) for b in items])


@router.post(
    "/backorders/asignar-fifo",
    summary="Disparar asignación FIFO manual de backorders para un SKU",
)
def asignar_backorders_fifo_api(
    req: AsignarFifoBackordersRequest,
    request: Request,
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles("administrador")),
):
    """Ejecuta asignación FIFO manual reservando stock disponible (exclusivo de administrador)."""
    usuario = str(user.get("username") or user.get("nombre") or "administrador")
    p_store = _resolver_product_store_opcional(request)
    return asignar_backorders_fifo_por_ingreso(
        order_store=order_store,
        items_ingresados={req.product_code: req.cantidad},
        product_store=p_store,
        usuario=usuario,
        rol=str(user.get("role") or "administrador"),
    )


@router.get(
    "/pedidos/{pedido_id}/envios",
    response_model=EnviosPedidoResponse,
    summary="Listar envíos parciales (Split Shipments) de un pedido",
)
def listar_envios_pedido_api(
    pedido_id: int,
    order_store: OrderStore = Depends(get_order_store),
    _user: Dict[str, Any] = Depends(require_exact_roles("administrador", "logistica", "operador", "despachador", "consulta")),
):
    if order_store.obtener_pedido_por_id(pedido_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No se encontró el pedido #{pedido_id}.")
    envios = order_store.listar_envios_pedido(pedido_id)
    return EnviosPedidoResponse(
        pedido_id=pedido_id,
        total=len(envios),
        envios=[EnvioParcialResponse(**e) for e in envios],
    )


@router.post(
    "/pedidos/{pedido_id}/envios",
    response_model=EnvioParcialResponse,
    summary="Crear envío parcial sobre líneas disponibles de un pedido",
)
def crear_envio_parcial_api(
    pedido_id: int,
    req: CrearEnvioParcialRequest,
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles("operador", "administrador")),
):
    usuario = str(user.get("username") or user.get("nombre") or "operador")
    rol = str(user.get("role") or "operador")
    try:
        creado = order_store.crear_envio_parcial(
            pedido_id,
            [(it.pedido_item_id, it.cantidad) for it in req.items],
            bultos=req.bultos,
            logistica=req.logistica,
            numero_guia=req.numero_guia,
            usuario=usuario,
            rol=rol,
        )
    except OrderStoreError as err:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(err)) from err
    return EnvioParcialResponse(**creado)


@router.post(
    "/envios/{envio_id}/estado",
    response_model=EnvioParcialResponse,
    summary="Avanzar el estado de un envío parcial",
)
def avanzar_estado_envio_api(
    envio_id: int,
    req: AvanzarEstadoEnvioRequest,
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles("despachador", "operador", "administrador")),
):
    usuario = str(user.get("username") or user.get("nombre") or "despachador")
    rol = str(user.get("role") or "despachador")
    try:
        actualizado = order_store.avanzar_estado_envio(
            envio_id,
            req.nuevo_estado,
            usuario=usuario,
            rol=rol,
        )
    except PermissionError as err:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(err)) from err
    except OrderStoreError as err:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(err)) from err
    return EnvioParcialResponse(**actualizado)


@router.get(
    "/envios/sin-entrega",
    response_model=EnviosSinEntregaResponse,
    summary="Listar envíos despachados sin confirmación de entrega",
)
def listar_envios_sin_entrega_api(
    nivel: Optional[str] = Query(None, description="Filtrar por nivel: 'alerta' o 'critico'"),
    limit: int = Query(100, ge=1, le=500, description="Máximo de envíos a devolver"),
    order_store: OrderStore = Depends(get_order_store),
    _user: Dict[str, Any] = Depends(
        require_exact_roles("administrador", "logistica", "operador", "despachador", "consulta")
    ),
):
    """Bandeja de solo lectura: envíos `despachado` sin `entregado_at` que superan el umbral temprano."""
    cfg_alertas = obtener_config_email().get("alertas", {})
    umbrales = leer_umbrales_sin_entrega(cfg_alertas)
    try:
        filas = order_store.listar_envios_despachados_sin_entrega(
            horas_sla=umbrales.alerta,
            horas_critico=umbrales.critico,
            limit=limit,
            nivel=nivel,
        )
    except OrderStoreError as err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(err)) from err
    por_nivel: Dict[str, int] = {"alerta": 0, "critico": 0}
    for fila in filas:
        clave = str(fila.get("nivel") or "alerta")
        por_nivel[clave] = por_nivel.get(clave, 0) + 1
    return EnviosSinEntregaResponse(
        total=len(filas),
        por_nivel=por_nivel,
        envios=[EnvioSinEntregaResponse(**fila) for fila in filas],
    )


@router.post(
    "/envios/{envio_id}/demora",
    response_model=DemoraLogisticaResponse,
    summary="Declarar demora logística informada sobre un envío despachado",
)
def registrar_demora_envio_api(
    envio_id: int,
    req: RegistrarDemoraRequest,
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles("administrador", "logistica", "despachador")),
):
    """Registra motivo y fecha estimada sin cambiar el estado del envío (solo pospone la alerta)."""
    usuario = str(user.get("username") or user.get("nombre") or "despachador")
    rol = str(user.get("role") or "despachador")
    try:
        actualizado = order_store.registrar_demora_logistica(
            envio_id,
            motivo=req.motivo,
            fecha_estimada=req.fecha_estimada.isoformat(),
            usuario=usuario,
            rol=rol,
        )
    except OrderStoreError as err:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(err)) from err
    return DemoraLogisticaResponse(
        envio_id=int(actualizado.get("id", envio_id)),
        pedido_id=int(actualizado.get("pedido_id", 0)),
        numero_envio=int(actualizado.get("numero_envio", 1)),
        estado_envio=str(actualizado.get("estado_envio", "despachado")),
        demora_motivo=str(actualizado.get("demora_motivo", "")),
        demora_estimada_at=str(actualizado.get("demora_estimada_at", "")),
        demora_por=str(actualizado.get("demora_por", "")),
    )


@router.post(
    "/pedidos/{pedido_id}/lineas/{item_id}/cancelar",
    response_model=CancelarLineaPedidoResponse,
    summary="Cancelar parcial o totalmente una línea no despachada de un pedido",
)
def cancelar_linea_pedido_api(
    pedido_id: int,
    item_id: int,
    req: CancelarLineaPedidoRequest,
    request: Request,
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles("operador", "administrador")),
):
    usuario = str(user.get("username") or user.get("nombre") or "operador")
    rol = str(user.get("role") or "operador")
    p_store = _resolver_product_store_opcional(request)
    try:
        res = order_store.cancelar_linea_pedido(
            pedido_id,
            item_id,
            req.cantidad,
            motivo=req.motivo,
            usuario=usuario,
            rol=rol,
            product_store=p_store,
        )
    except OrderStoreError as err:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(err)) from err
    return CancelarLineaPedidoResponse(**res)


@router.post(
    "/pedidos/{pedido_id}/rma-inspeccion",
    response_model=RegistrarInspeccionRmaResponse,
    summary="Registrar inspección RMA por línea (vendible vs. cuarentena/merma)",
)
def registrar_inspeccion_rma_api(
    pedido_id: int,
    req: RegistrarInspeccionRmaRequest,
    request: Request,
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles("administrador")),
):
    """Clasifica unidades devueltas en vendible, cuarentena y merma (exclusivo de administrador)."""
    usuario = str(user.get("username") or user.get("nombre") or "administrador")
    rol = str(user.get("role") or "administrador")
    p_store = _resolver_product_store_opcional(request)
    try:
        res = order_store.registrar_inspeccion_rma(
            pedido_id,
            [it.model_dump() for it in req.items],
            motivo=req.motivo,
            usuario=usuario,
            rol=rol,
            ubicacion_cuarentena=req.ubicacion_cuarentena,
            product_store=p_store,
        )
    except OrderStoreError as err:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(err)) from err
    return RegistrarInspeccionRmaResponse(
        pedido_id=res["pedido_id"],
        nota_pedido=res["nota_pedido"],
        estado_ciclo=res["estado_ciclo"],
        total_vendible=res["total_vendible"],
        total_cuarentena=res["total_cuarentena"],
        total_merma=res["total_merma"],
        cuarentena_ubicacion_actualizada=res["cuarentena_ubicacion_actualizada"],
        registros=[RmaInspeccionRegistroResponse(**r) for r in res["registros"]],
    )


@router.get(
    "/pedidos/{pedido_id}/rma-inspeccion",
    response_model=ListarInspeccionesRmaResponse,
    summary="Consultar inspecciones RMA registradas para un pedido",
)
def listar_inspecciones_rma_api(
    pedido_id: int,
    order_store: OrderStore = Depends(get_order_store),
    _user: Dict[str, Any] = Depends(require_exact_roles("administrador", "master", "consulta")),
):
    if order_store.obtener_pedido_por_id(pedido_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No se encontró el pedido #{pedido_id}.")
    registros = order_store.listar_inspecciones_rma(pedido_id=pedido_id)
    return ListarInspeccionesRmaResponse(
        pedido_id=pedido_id,
        total=len(registros),
        registros=[RmaInspeccionRegistroResponse(**r) for r in registros],
    )


@router.get("/pedidos/{nota_pedido}", response_model=PedidoDetalleResponse, summary="Obtener detalle de un pedido por remito")
def obtener_pedido_por_remito(
    nota_pedido: str,
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles("operador", "administrador", "logistica", "despachador", "consulta")),
):
    """Retorna los datos completos y la lista de artículos de un pedido por su número de remito."""
    pedido = order_store.buscar_pedido_por_nota(nota_pedido)
    if pedido is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró ningún pedido con el remito '{nota_pedido}'.",
        )
    rol = str(user.get("role", "")).strip().lower()
    if rol == "despachador" and es_logistica_cadete(pedido.logistica):
        order_store.registrar_auditoria(
            str(user.get("username") or "despachador"),
            "ACCESO_DESPACHO_DENEGADO",
            f"Despachador intentó consultar detalle del remito {pedido.nota_pedido} (logística '{pedido.logistica}').",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"El remito #{pedido.nota_pedido} tiene logística '{pedido.logistica}' (exclusiva del rol Cadete). "
                "El Despachador solo puede operar entregas en local."
            ),
        )
    return _pedido_a_detalle(pedido, order_store)

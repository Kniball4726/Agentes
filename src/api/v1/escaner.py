"""Endpoints REST `/api/v1/escaner` para los 5 modos de stock del Terminal Lector Móvil (Feature 024)."""

from __future__ import annotations

import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, status

from ...core.exceptions import OrderValidationError, ProductNotFoundError
from ...inventory.mobile_scanner_ops import (
    LOTES_RAPIDOS_CARGA,
    MotivoIngresoRapido,
    MotivoSalidaRapida,
    ejecutar_carga_productos_movil,
    ejecutar_descuento_canal_movil,
    ejecutar_movimiento_rapido_movil,
)
from ...orders import OrderStore
from ...products import ProductStore
from ..deps import (
    get_order_store,
    get_product_store,
    get_stock_manager,
    require_exact_roles,
)
from ..schemas import (
    EscanerLoteRequest,
    EscanerLoteResponse,
    EscanerMotivosResponse,
    EscanerMovimientoRapidoRequest,
    EscanerMovimientoRapidoResponse,
)

logger = logging.getLogger("stockagent.api.escaner")
router = APIRouter(prefix="/escaner", tags=["Terminal Lector Móvil"])

_ROLES_STOCK_MOVIL = ("administrador", "operador", "picker")


def _resolver_stock_manager_opcional(request: Request) -> Any | None:
    """Resuelve StockManager respetando `dependency_overrides` para aislar tests sin tocar `data/`."""
    overrides = getattr(getattr(request, "app", None), "dependency_overrides", {}) or {}
    if get_stock_manager in overrides and callable(overrides[get_stock_manager]):
        return overrides[get_stock_manager]()
    if get_product_store in overrides:
        return None
    try:
        return get_stock_manager()
    except Exception as exc:
        logger.warning("StockManager no disponible para sincronización Excel en /escaner: %s", exc)
        return None


def _usuario_auditoria(user: Dict[str, Any]) -> str:
    return str(user.get("nombre") or user.get("username") or "Movil").strip()


def _traducir_error_dominio(exc: Exception) -> HTTPException:
    if isinstance(exc, ProductNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=exc.mensaje)
    if isinstance(exc, OrderValidationError):
        campo = str(exc.detalles.get("campo", "") if isinstance(exc.detalles, dict) else "")
        code = status.HTTP_403_FORBIDDEN if campo == "rol" else status.HTTP_422_UNPROCESSABLE_CONTENT
        return HTTPException(status_code=code, detail=exc.mensaje)
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get(
    "/motivos",
    response_model=EscanerMotivosResponse,
    summary="Listar motivos canónicos de Entrada/Salida Rápida y lotes de carga",
)
async def obtener_motivos_escaner(
    _user: Dict[str, Any] = Depends(require_exact_roles(*_ROLES_STOCK_MOVIL)),
) -> EscanerMotivosResponse:
    return EscanerMotivosResponse(
        motivos_entrada=[m.value for m in MotivoIngresoRapido],
        motivos_salida=[m.value for m in MotivoSalidaRapida],
        lotes_rapidos=list(LOTES_RAPIDOS_CARGA),
    )


@router.post(
    "/carga-productos",
    response_model=EscanerLoteResponse,
    summary="Registrar carga de productos / ingreso de fábrica por escáner móvil",
)
async def registrar_carga_productos_movil(
    req: EscanerLoteRequest,
    request: Request,
    product_store: ProductStore = Depends(get_product_store),
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles(*_ROLES_STOCK_MOVIL)),
) -> EscanerLoteResponse:
    sm = _resolver_stock_manager_opcional(request)
    try:
        res = ejecutar_carga_productos_movil(
            product_store=product_store,
            order_store=order_store,
            stock_manager=sm,
            client_tx_id=req.client_tx_id,
            items=[(it.codigo, it.cantidad) for it in req.items],
            usuario=_usuario_auditoria(user),
            rol=str(user.get("role", "")),
            observacion=req.observacion,
        )
    except (ProductNotFoundError, OrderValidationError) as exc:
        raise _traducir_error_dominio(exc) from exc
    return EscanerLoteResponse(**res)


@router.post(
    "/mercado-libre",
    response_model=EscanerLoteResponse,
    summary="Descontar lote de Mercado Libre escaneado desde terminal móvil",
)
async def registrar_mercado_libre_movil(
    req: EscanerLoteRequest,
    request: Request,
    product_store: ProductStore = Depends(get_product_store),
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles(*_ROLES_STOCK_MOVIL)),
) -> EscanerLoteResponse:
    sm = _resolver_stock_manager_opcional(request)
    try:
        res = ejecutar_descuento_canal_movil(
            canal="mercado_libre",
            product_store=product_store,
            order_store=order_store,
            stock_manager=sm,
            client_tx_id=req.client_tx_id,
            items=[(it.codigo, it.cantidad) for it in req.items],
            usuario=_usuario_auditoria(user),
            rol=str(user.get("role", "")),
            observacion=req.observacion,
        )
    except (ProductNotFoundError, OrderValidationError) as exc:
        raise _traducir_error_dominio(exc) from exc
    return EscanerLoteResponse(**res)


@router.post(
    "/mercado-full",
    response_model=EscanerLoteResponse,
    summary="Descontar lote de Mercado Full escaneado desde terminal móvil",
)
async def registrar_mercado_full_movil(
    req: EscanerLoteRequest,
    request: Request,
    product_store: ProductStore = Depends(get_product_store),
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles(*_ROLES_STOCK_MOVIL)),
) -> EscanerLoteResponse:
    sm = _resolver_stock_manager_opcional(request)
    try:
        res = ejecutar_descuento_canal_movil(
            canal="mercado_full",
            product_store=product_store,
            order_store=order_store,
            stock_manager=sm,
            client_tx_id=req.client_tx_id,
            items=[(it.codigo, it.cantidad) for it in req.items],
            usuario=_usuario_auditoria(user),
            rol=str(user.get("role", "")),
            observacion=req.observacion,
        )
    except (ProductNotFoundError, OrderValidationError) as exc:
        raise _traducir_error_dominio(exc) from exc
    return EscanerLoteResponse(**res)


@router.post(
    "/entrada",
    response_model=EscanerMovimientoRapidoResponse,
    summary="Registrar Entrada Rápida (+ Stock) con motivo obligatorio desde móvil",
)
async def registrar_entrada_rapida_movil(
    req: EscanerMovimientoRapidoRequest,
    request: Request,
    product_store: ProductStore = Depends(get_product_store),
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles(*_ROLES_STOCK_MOVIL)),
) -> EscanerMovimientoRapidoResponse:
    sm = _resolver_stock_manager_opcional(request)
    try:
        res = ejecutar_movimiento_rapido_movil(
            es_ingreso=True,
            product_store=product_store,
            order_store=order_store,
            stock_manager=sm,
            client_tx_id=req.client_tx_id,
            codigo=req.codigo,
            cantidad=req.cantidad,
            motivo=req.motivo,
            usuario=_usuario_auditoria(user),
            rol=str(user.get("role", "")),
            observacion=req.observacion,
        )
    except (ProductNotFoundError, OrderValidationError) as exc:
        raise _traducir_error_dominio(exc) from exc
    return EscanerMovimientoRapidoResponse(**res)


@router.post(
    "/salida",
    response_model=EscanerMovimientoRapidoResponse,
    summary="Registrar Salida Rápida (- Stock) con motivo obligatorio desde móvil",
)
async def registrar_salida_rapida_movil(
    req: EscanerMovimientoRapidoRequest,
    request: Request,
    product_store: ProductStore = Depends(get_product_store),
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles(*_ROLES_STOCK_MOVIL)),
) -> EscanerMovimientoRapidoResponse:
    sm = _resolver_stock_manager_opcional(request)
    try:
        res = ejecutar_movimiento_rapido_movil(
            es_ingreso=False,
            product_store=product_store,
            order_store=order_store,
            stock_manager=sm,
            client_tx_id=req.client_tx_id,
            codigo=req.codigo,
            cantidad=req.cantidad,
            motivo=req.motivo,
            usuario=_usuario_auditoria(user),
            rol=str(user.get("role", "")),
            observacion=req.observacion,
        )
    except (ProductNotFoundError, OrderValidationError) as exc:
        raise _traducir_error_dominio(exc) from exc
    return EscanerMovimientoRapidoResponse(**res)

"""Endpoints REST `/api/v1/escaner/planes/*` para Control Guiado Full y Fábrica del Picker (RF-13)."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, status

from ...core.exceptions import OrderValidationError
from ...inventory.mobile_plan_ops import (
    ajustar_item_plan_guiado_movil,
    cerrar_plan_guiado_movil,
    escanear_item_plan_guiado_movil,
    listar_planes_guiados_movil,
    obtener_detalle_plan_guiado_movil,
)
from ...orders import OrderStore
from ...products import ProductStore
from ..deps import get_order_store, get_product_store, require_exact_roles
from ..schemas import (
    EscanerPlanAjusteRequest,
    EscanerPlanCierreRequest,
    EscanerPlanCierreResponse,
    EscanerPlanDetalleResponse,
    EscanerPlanEscaneoRequest,
    EscanerPlanEscaneoResponse,
    EscanerPlanesListaResponse,
)
from .escaner import _resolver_stock_manager_opcional, _traducir_error_dominio, _usuario_auditoria

router = APIRouter(prefix="/escaner/planes", tags=["Terminal Lector · Control Guiado"])
_ROLES_CONTROL_GUIADO = ("administrador", "operador", "picker")


@router.get(
    "/{tipo}",
    response_model=EscanerPlanesListaResponse,
    summary="Listar planes activos/pendientes de Control Mercado Full o Ingreso de Fábrica",
)
async def listar_planes_escaner(
    tipo: str,
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles(*_ROLES_CONTROL_GUIADO)),
) -> EscanerPlanesListaResponse:
    try:
        planes = listar_planes_guiados_movil(order_store, tipo, str(user.get("role", "")))
    except OrderValidationError as exc:
        raise _traducir_error_dominio(exc) from exc
    return EscanerPlanesListaResponse(tipo=tipo.strip().lower(), total=len(planes), planes=planes)


@router.get(
    "/{tipo}/{plan_id}",
    response_model=EscanerPlanDetalleResponse,
    summary="Obtener detalle e ítems de un plan de Control Full o Fábrica",
)
async def detalle_plan_escaner(
    tipo: str,
    plan_id: int,
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles(*_ROLES_CONTROL_GUIADO)),
) -> EscanerPlanDetalleResponse:
    try:
        detalle = obtener_detalle_plan_guiado_movil(order_store, tipo, plan_id, str(user.get("role", "")))
    except OrderValidationError as exc:
        raise _traducir_error_dominio(exc) from exc
    if detalle is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Plan #{plan_id} no encontrado.")
    return EscanerPlanDetalleResponse(**detalle)


@router.post(
    "/{tipo}/{plan_id}/escanear",
    response_model=EscanerPlanEscaneoResponse,
    summary="Registrar escaneo de un producto contra un plan Full o Fábrica",
)
async def escanear_item_plan_escaner(
    tipo: str,
    plan_id: int,
    req: EscanerPlanEscaneoRequest,
    order_store: OrderStore = Depends(get_order_store),
    product_store: ProductStore = Depends(get_product_store),
    user: Dict[str, Any] = Depends(require_exact_roles(*_ROLES_CONTROL_GUIADO)),
) -> EscanerPlanEscaneoResponse:
    try:
        res = escanear_item_plan_guiado_movil(
            order_store=order_store,
            product_store=product_store,
            tipo=tipo,
            plan_id=plan_id,
            codigo_escaneado=req.codigo,
            cantidad=req.cantidad,
            usuario=_usuario_auditoria(user),
            rol=str(user.get("role", "")),
        )
    except OrderValidationError as exc:
        raise _traducir_error_dominio(exc) from exc
    return EscanerPlanEscaneoResponse(**res)


@router.put(
    "/{tipo}/{plan_id}/items/{codigo}",
    response_model=EscanerPlanEscaneoResponse,
    summary="Ajustar manualmente la cantidad controlada/pickeada de un SKU en el plan",
)
async def ajustar_item_plan_escaner(
    tipo: str,
    plan_id: int,
    codigo: str,
    req: EscanerPlanAjusteRequest,
    order_store: OrderStore = Depends(get_order_store),
    user: Dict[str, Any] = Depends(require_exact_roles(*_ROLES_CONTROL_GUIADO)),
) -> EscanerPlanEscaneoResponse:
    try:
        res = ajustar_item_plan_guiado_movil(
            order_store=order_store,
            tipo=tipo,
            plan_id=plan_id,
            codigo=codigo,
            nueva_cantidad=req.nueva_cantidad,
            usuario=_usuario_auditoria(user),
            rol=str(user.get("role", "")),
        )
    except OrderValidationError as exc:
        raise _traducir_error_dominio(exc) from exc
    return EscanerPlanEscaneoResponse(**res)


@router.post(
    "/{tipo}/{plan_id}/cerrar",
    response_model=EscanerPlanCierreResponse,
    summary="Ejecutar cierre parcial o final de un plan Full o Fábrica aplicando el delta de stock",
)
async def cerrar_plan_escaner(
    tipo: str,
    plan_id: int,
    req: EscanerPlanCierreRequest,
    request: Request,
    order_store: OrderStore = Depends(get_order_store),
    product_store: ProductStore = Depends(get_product_store),
    user: Dict[str, Any] = Depends(require_exact_roles(*_ROLES_CONTROL_GUIADO)),
) -> EscanerPlanCierreResponse:
    sm = _resolver_stock_manager_opcional(request)
    try:
        res = cerrar_plan_guiado_movil(
            order_store=order_store,
            product_store=product_store,
            stock_manager=sm,
            tipo=tipo,
            plan_id=plan_id,
            tipo_cierre=req.tipo_cierre,
            usuario=_usuario_auditoria(user),
            rol=str(user.get("role", "")),
        )
    except OrderValidationError as exc:
        raise _traducir_error_dominio(exc) from exc
    return EscanerPlanCierreResponse(**res)

"""Endpoints para conteo físico e inventario móvil en vivo."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Request, status

from ..deps import get_stock_manager, require_exact_roles
from ..rate_limit import SlidingWindowRateLimiter
from ..schemas import (
    ConteoInventarioRequest,
    InventarioItemComparativa,
    InventarioResultadoResponse,
)
from ...inventory import StockManager

logger = logging.getLogger("stockagent.api.inventario")
router = APIRouter(prefix="/inventario", tags=["Inventario en Vivo"])

_ROLES_INVENTARIO = ("operador", "administrador")
_finalizar_inventario_limiter = SlidingWindowRateLimiter(
    max_requests=10,
    window_seconds=60.0,
    max_keys=512,
    detail="Demasiadas solicitudes de cierre de inventario desde esta dirección IP. Espere 1 minuto.",
)


def _construir_comparativa_items(
    comparativa_raw: List[Dict[str, Any]],
) -> tuple[List[InventarioItemComparativa], int, int, int]:
    """Clasifica ítems de comparativa física en COINCIDE, FALTANTE, SOBRANTE o NO_CATALOGADO."""
    items: List[InventarioItemComparativa] = []
    coinciden = 0
    faltantes = 0
    sobrantes = 0

    for item in comparativa_raw:
        dif = int(item.get("diferencia", 0))
        en_cat = bool(item.get("en_catalogo", True))
        if not en_cat:
            estado = "NO_CATALOGADO"
        elif dif == 0:
            estado = "COINCIDE"
            coinciden += 1
        elif dif < 0:
            estado = "FALTANTE"
            faltantes += 1
        else:
            estado = "SOBRANTE"
            sobrantes += 1

        items.append(
            InventarioItemComparativa(
                codigo=str(item.get("codigo", "")),
                nombre=str(item.get("nombre", "")),
                stock_sistema=int(item.get("stock_sistema", 0)),
                stock_fisico=int(item.get("stock_fisico", 0)),
                diferencia=dif,
                estado=estado,
            )
        )

    return items, coinciden, faltantes, sobrantes


@router.post("/comparar-preliminar", summary="Previsualizar comparativa de conteo físico sin guardar")
def comparar_preliminar(
    req: ConteoInventarioRequest,
    stock_manager: StockManager = Depends(get_stock_manager),
    _user: Dict[str, Any] = Depends(require_exact_roles(*_ROLES_INVENTARIO)),
):
    """Permite al teléfono ver el balance preliminar (faltantes / sobrantes) antes de cerrar."""
    if not req.conteo:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Debe incluir al menos un producto contado en el diccionario.",
        )

    comparativa_raw = stock_manager.comparar_stock_fisico(req.conteo)
    items, coinciden, faltantes, sobrantes = _construir_comparativa_items(comparativa_raw)

    return {
        "ok": True,
        "mensaje": "Comparativa preliminar calculada con éxito.",
        "total_items": len(items),
        "coinciden": coinciden,
        "faltantes": faltantes,
        "sobrantes": sobrantes,
        "items": items,
        "comparativa": items,
    }


@router.post(
    "/finalizar",
    response_model=InventarioResultadoResponse,
    summary="Finalizar relevamiento de inventario físico y generar reporte",
)
def finalizar_inventario(
    req: ConteoInventarioRequest,
    request: Request,
    stock_manager: StockManager = Depends(get_stock_manager),
    user: Dict[str, Any] = Depends(require_exact_roles(*_ROLES_INVENTARIO)),
):
    """Cierra el relevamiento físico escaneado desde el teléfono.

    Actualiza el stock físico en la base de datos, genera el archivo Excel de
    comparativa para la administración y registra la notificación en el sistema.
    """
    _finalizar_inventario_limiter.verificar_request(request)
    if not req.conteo:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El conteo está vacío. Escanee al menos un producto antes de finalizar.",
        )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    nombre_archivo = req.nombre_archivo or f"Inventario_Movil_{timestamp}.xlsx"
    usuario_operario = user.get("nombre") or user.get("username") or "operador"

    try:
        ruta_doc, comparativa_raw = stock_manager.procesar_stock_fisico(
            conteo_fisico=req.conteo,
            usuario=usuario_operario,
            nombre_archivo=nombre_archivo,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Error interno al procesar inventario físico para '%s'", usuario_operario)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno al procesar el inventario físico. Consulte los registros del servidor.",
        ) from exc

    items, coinciden, faltantes, sobrantes = _construir_comparativa_items(comparativa_raw)

    return InventarioResultadoResponse(
        ok=True,
        mensaje="Relevamiento de inventario registrado y procesado exitosamente.",
        total_items=len(items),
        coinciden=coinciden,
        faltantes=faltantes,
        sobrantes=sobrantes,
        archivo_generado=ruta_doc.name if ruta_doc else None,
        comparativa=items,
    )

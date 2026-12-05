"""Endpoints de exportación de auditoría forense (exclusivos del rol Master)."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from ..deps import get_order_store, require_roles
from ...core.exceptions import OrderValidationError
from ...orders import (
    LIMITE_DEFECTO_EXPORTACION,
    LIMITE_MAXIMO_EXPORTACION,
    OrderStore,
    exportar_auditoria_forense,
)

router = APIRouter(prefix="/auditoria", tags=["Auditoría"])


@router.get(
    "/exportar",
    summary="Exportar auditoría forense filtrada en CSV o JSON (solo Master)",
)
async def exportar_auditoria(
    formato: str = Query("csv", description="Formato de exportación: 'csv' o 'json'"),
    fecha_desde: Optional[str] = Query(None, description="Fecha inicial (AAAA-MM-DD, hora local)"),
    fecha_hasta: Optional[str] = Query(None, description="Fecha final (AAAA-MM-DD, hora local)"),
    usuario: str = Query("", description="Filtro parcial por usuario"),
    accion: str = Query("", description="Filtro exacto por acción"),
    texto: str = Query("", description="Búsqueda libre en usuario, acción o detalle"),
    limite: int = Query(
        LIMITE_DEFECTO_EXPORTACION,
        ge=1,
        le=LIMITE_MAXIMO_EXPORTACION,
        description="Cantidad máxima de registros a exportar (1..10000)",
    ),
    user: Dict[str, Any] = Depends(require_roles("master")),
    order_store: OrderStore = Depends(get_order_store),
) -> Response:
    """Devuelve la bitácora forense filtrada en memoria sin exponer archivos en carpetas compartidas."""
    try:
        resultado = exportar_auditoria_forense(
            order_store,
            exportado_por=str(user.get("username") or "Auditoria"),
            formato=formato,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            usuario=usuario,
            accion=accion,
            texto=texto,
            limite=limite,
        )
    except OrderValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=exc.mensaje,
        ) from exc

    headers = {
        "Content-Disposition": f'attachment; filename="{resultado.nombre_archivo}"',
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "X-Audit-Total": str(resultado.total_registros),
        "X-Audit-Truncated": "true" if resultado.truncado else "false",
        "X-Audit-SHA256": resultado.sha256_eventos,
    }
    return Response(
        content=resultado.contenido,
        media_type=resultado.media_type,
        headers=headers,
    )

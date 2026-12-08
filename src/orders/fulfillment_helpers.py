"""Helpers puros de recálculo de estados de líneas/pedidos y restitución cross-DB."""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

from ..core.exceptions import OrderStoreError
from .order_events_repo import registrar_evento_pedido_en_tx
from .protocols import OrderConnectFn
from .state_machine import derivar_estado_ciclo

logger = logging.getLogger("stockagent.orders.fulfillment")

ESTADOS_ENVIO: tuple[str, ...] = ("pendiente", "armado", "despachado", "entregado", "cancelado")
TRANSICIONES_ENVIO: dict[str, frozenset[str]] = {
    "pendiente": frozenset({"armado", "despachado", "cancelado"}),
    "armado": frozenset({"despachado", "cancelado"}),
    "despachado": frozenset({"entregado"}),
    "entregado": frozenset(),
    "cancelado": frozenset(),
}


def calcular_estado_linea(
    solicitada: int,
    asignada: int,
    despachada: int,
    cancelada: int,
    backorder_pend: int = 0,
) -> str:
    """Deriva de forma determinista el estado vigente de una línea de pedido."""
    activa = max(0, solicitada - cancelada)
    if activa == 0:
        return "cancelado"
    if despachada >= activa:
        return "despachado"
    if despachada > 0:
        return "parcial"
    if backorder_pend > 0 and asignada == 0:
        return "backorder"
    if asignada >= activa:
        return "asignado"
    if asignada > 0:
        return "parcial"
    return "pendiente"


def recalcular_estado_pedido_en_tx(
    connection: sqlite3.Connection,
    pedido_id: int,
    *,
    usuario: str,
    rol: str = "",
    motivo: str = "",
) -> str:
    """Recalcula `estado_ciclo`, `estado_despacho` y `articulos_descontados` según líneas y envíos."""
    ped_row = connection.execute(
        "SELECT nota_pedido, estado, estado_despacho, estado_ciclo FROM pedidos WHERE id = ?",
        (int(pedido_id),),
    ).fetchone()
    if ped_row is None:
        raise OrderStoreError(f"No se encontró el pedido #{pedido_id}.")
    ciclo_prev = derivar_estado_ciclo(ped_row["estado"], ped_row["estado_despacho"], ped_row["estado_ciclo"])

    lineas = connection.execute(
        """
        SELECT id, codigo, descripcion, cantidad,
               CASE WHEN cantidad_solicitada > 0 THEN cantidad_solicitada ELSE cantidad END AS sol,
               cantidad_asignada, cantidad_despachada, cantidad_cancelada
        FROM pedido_items
        WHERE pedido_id = ?
        """,
        (int(pedido_id),),
    ).fetchall()
    if not lineas:
        return ciclo_prev

    total_activas = 0
    total_desp = 0
    lineas_activas_cnt = 0
    for ln in lineas:
        sol = int(ln["sol"] or 0)
        canc = int(ln["cantidad_cancelada"] or 0)
        desp = int(ln["cantidad_despachada"] or 0)
        act = max(0, sol - canc)
        total_activas += act
        total_desp += min(act, desp)
        if act > 0:
            lineas_activas_cnt += 1

    bo_row = connection.execute(
        """
        SELECT COALESCE(SUM(cantidad_pendiente), 0) AS bo_pend
        FROM pedido_backorders
        WHERE pedido_id = ? AND estado IN ('pendiente', 'parcialmente_asignado')
        """,
        (int(pedido_id),),
    ).fetchone()
    bo_pend = int(bo_row["bo_pend"] or 0) if bo_row else 0

    envios_rows = connection.execute(
        "SELECT estado_envio FROM pedido_envios WHERE pedido_id = ? AND estado_envio != 'cancelado'",
        (int(pedido_id),),
    ).fetchall()
    todos_entregados = bool(envios_rows) and all(str(r["estado_envio"]) == "entregado" for r in envios_rows)

    nuevo_estado_col = ped_row["estado"]
    nuevo_despacho = ped_row["estado_despacho"] or "armado"
    if total_activas == 0:
        nuevo_ciclo = "anulado"
        nuevo_estado_col = "anulado"
    elif total_desp >= total_activas and bo_pend == 0:
        nuevo_ciclo = "entregado" if todos_entregados else "despachado"
        nuevo_despacho = nuevo_ciclo
    elif total_desp > 0:
        nuevo_ciclo = "parcialmente_despachado"
        nuevo_despacho = "armado"
    elif bo_pend > 0:
        nuevo_ciclo = "en_backorder"
        nuevo_despacho = "armado"
    else:
        nuevo_ciclo = "reservado" if ciclo_prev == "reservado" else "armado"
        nuevo_despacho = "armado"

    resumen_nuevo = f"{lineas_activas_cnt} productos ({total_activas} un.)"
    connection.execute(
        """
        UPDATE pedidos
        SET estado = ?, estado_despacho = ?, estado_ciclo = ?,
            articulos_descontados = ?, resumen_items = ?
        WHERE id = ?
        """,
        (nuevo_estado_col, nuevo_despacho, nuevo_ciclo, total_activas, resumen_nuevo, int(pedido_id)),
    )
    if nuevo_ciclo != ciclo_prev:
        registrar_evento_pedido_en_tx(
            connection,
            pedido_id=int(pedido_id),
            nota_pedido=str(ped_row["nota_pedido"] or ""),
            tipo_evento="CAMBIO_ESTADO_OMS",
            estado_anterior=ciclo_prev,
            estado_nuevo=nuevo_ciclo,
            usuario=usuario,
            rol=rol,
            motivo=motivo or f"Recálculo automático ({total_desp}/{total_activas} un. despachadas)",
        )
    return nuevo_ciclo


def _encolar_compensacion_reingreso(
    connect_fn: OrderConnectFn,
    *,
    nota_pedido: str,
    sku: str,
    unidades: int,
    error_detalle: str,
    usuario: str,
) -> None:
    from .compensation_repo import CompensationRepository

    CompensationRepository(connect_fn).registrar_compensacion_pendiente(
        tipo_operacion="REINGRESO_STOCK",
        nota_pedido=nota_pedido,
        items={sku: unidades},
        error_detalle=error_detalle,
        usuario=usuario,
    )


def _activar_fifo_post_restitucion(
    connect_fn: OrderConnectFn,
    *,
    sku: str,
    unidades: int,
    stock_mgr: Any | None,
    product_store: Any | None,
    usuario: str,
    nota_pedido: str,
) -> None:
    """Intenta liberar backorders FIFO pendientes tras restituir stock por cancelación parcial."""
    if unidades <= 0 or not sku:
        return
    try:
        from ..core.backorder_allocator import disparar_fifo_por_connect_fn

        p_store_ef = product_store or (getattr(stock_mgr, "product_store", None) if stock_mgr is not None else None)
        disparar_fifo_por_connect_fn(
            connect_fn,
            items_ingresados={sku: int(unidades)},
            product_store=p_store_ef,
            usuario=usuario,
        )
    except Exception as exc_fifo:
        logger.warning("No se pudo ejecutar asignación FIFO tras cancelación parcial #%s: %s", nota_pedido, exc_fifo)


def restituir_stock_cancelacion_parcial(
    connect_fn: OrderConnectFn,
    *,
    nota_pedido: str,
    sku: str,
    unidades_fisicas: int,
    restante_no_bo: int,
    es_reservado: bool,
    cantidad_total_cancelada: int,
    motivo: str,
    usuario: str,
    stock_mgr: Any | None,
    product_store: Any | None,
) -> int:
    """Restituye stock físico o libera reserva fuera del lock SQLite, encolando compensación si falla."""
    if unidades_fisicas > 0 and stock_mgr is not None:
        try:
            stock_mgr.registrar_ingreso_fabrica({sku: unidades_fisicas}, sobrescribir=False)
            _activar_fifo_post_restitucion(
                connect_fn,
                sku=sku,
                unidades=unidades_fisicas,
                stock_mgr=stock_mgr,
                product_store=product_store,
                usuario=usuario,
                nota_pedido=nota_pedido,
            )
            return unidades_fisicas
        except Exception as exc:
            logger.error("Error restituyendo stock en cancelación parcial #%s: %s", nota_pedido, exc)
            _encolar_compensacion_reingreso(
                connect_fn,
                nota_pedido=nota_pedido,
                sku=sku,
                unidades=unidades_fisicas,
                error_detalle=str(exc),
                usuario=usuario,
            )
            return 0

    if unidades_fisicas > 0 and product_store is not None:
        try:
            prod = product_store.get_product(sku)
            if prod is None:
                return 0
            nuevo_stock = int(prod["stock"]) + unidades_fisicas
            product_store.update_stocks({sku: nuevo_stock})
            if hasattr(product_store, "register_movements"):
                product_store.register_movements(
                    [(sku, str(prod["name"] or sku), unidades_fisicas, "DEVOLUCION_PARCIAL")],
                    usuario=usuario,
                    detalle=f"Cancelación parcial pedido #{nota_pedido}: {motivo}",
                )
            _activar_fifo_post_restitucion(
                connect_fn,
                sku=sku,
                unidades=unidades_fisicas,
                stock_mgr=stock_mgr,
                product_store=product_store,
                usuario=usuario,
                nota_pedido=nota_pedido,
            )
            return unidades_fisicas
        except Exception as exc:
            logger.error("Error restituyendo stock vía ProductStore en cancelación parcial #%s: %s", nota_pedido, exc)
            _encolar_compensacion_reingreso(
                connect_fn,
                nota_pedido=nota_pedido,
                sku=sku,
                unidades=unidades_fisicas,
                error_detalle=str(exc),
                usuario=usuario,
            )
            return 0

    if es_reservado and restante_no_bo > 0 and product_store is not None and hasattr(product_store, "liberar_reserva"):
        try:
            product_store.liberar_reserva(
                referencia_id=nota_pedido,
                referencia_tipo="pedido",
                motivo=f"Cancelación parcial SKU {sku} (-{cantidad_total_cancelada} un.): {motivo}",
            )
            _activar_fifo_post_restitucion(
                connect_fn,
                sku=sku,
                unidades=restante_no_bo,
                stock_mgr=stock_mgr,
                product_store=product_store,
                usuario=usuario,
                nota_pedido=nota_pedido,
            )
        except Exception as exc:
            logger.warning("No se pudo liberar reserva en cancelación parcial #%s: %s", nota_pedido, exc)
    return 0


__all__ = [
    "ESTADOS_ENVIO",
    "TRANSICIONES_ENVIO",
    "calcular_estado_linea",
    "recalcular_estado_pedido_en_tx",
    "restituir_stock_cancelacion_parcial",
]

"""Repositorio de inspección de devoluciones RMA por línea (vendible vs. cuarentena/merma)."""

from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import OrderStoreError, OrderValidationError
from .order_events_repo import registrar_auditoria_en_tx, registrar_evento_pedido_en_tx
from .protocols import OrderConnectFn
from .state_machine import derivar_estado_ciclo, validar_transicion_oms

logger = logging.getLogger("stockagent.orders.rma")
DEFAULT_UBICACION_CUARENTENA = "CUARENTENA"


def _encolar_compensacion_rma(
    connect_fn: OrderConnectFn,
    *,
    nota_pedido: str,
    items: dict[str, int],
    error_detalle: str,
    usuario: str,
) -> None:
    from .compensation_repo import CompensationRepository

    CompensationRepository(connect_fn).registrar_compensacion_pendiente(
        tipo_operacion="REINGRESO_STOCK",
        nota_pedido=nota_pedido,
        items=items,
        error_detalle=error_detalle,
        usuario=usuario,
    )


def _aplicar_efectos_stock_rma(
    connect_fn: OrderConnectFn,
    *,
    nota_pedido: str,
    motivo: str,
    usuario: str,
    ubicacion_cuarentena: str,
    detalles: list[dict[str, Any]],
    stock_mgr: Any | None,
    product_store: Any | None,
) -> dict[str, int]:
    """Aplica reingreso de vendible y registro de cuarentena/merma fuera del lock de pedidos."""
    vendibles_map: dict[str, int] = {}
    cuarentena_map: dict[str, int] = {}
    merma_list: list[tuple[str, str, int]] = []
    nombres_sku: dict[str, str] = {}

    for det in detalles:
        sku = str(det["product_code"])
        nombres_sku[sku] = str(det["descripcion"] or sku)
        if det["cantidad_vendible"] > 0:
            vendibles_map[sku] = vendibles_map.get(sku, 0) + int(det["cantidad_vendible"])
        if det["cantidad_cuarentena"] > 0:
            cuarentena_map[sku] = cuarentena_map.get(sku, 0) + int(det["cantidad_cuarentena"])
        if det["cantidad_merma"] > 0:
            merma_list.append((sku, nombres_sku[sku], int(det["cantidad_merma"])))

    vendible_aplicado = 0
    if vendibles_map:
        if stock_mgr is not None and hasattr(stock_mgr, "registrar_ingreso_fabrica"):
            try:
                stock_mgr.registrar_ingreso_fabrica(vendibles_map, sobrescribir=False)
                vendible_aplicado = sum(vendibles_map.values())
            except Exception as exc:
                logger.error("Error reingresando stock vendible RMA #%s: %s", nota_pedido, exc)
                _encolar_compensacion_rma(
                    connect_fn, nota_pedido=nota_pedido, items=vendibles_map, error_detalle=str(exc), usuario=usuario
                )
        elif product_store is not None:
            try:
                nuevos: dict[str, int] = {}
                movs_v: list[tuple[str, str, int, str]] = []
                for sku, cant in vendibles_map.items():
                    prod = product_store.get_product(sku)
                    if prod is None:
                        continue
                    nuevos[sku] = int(prod["stock"] or 0) + cant
                    movs_v.append((sku, str(prod["name"] or nombres_sku[sku]), cant, "RMA_VENDIBLE"))
                if nuevos:
                    product_store.update_stocks(nuevos)
                    if hasattr(product_store, "register_movements") and movs_v:
                        product_store.register_movements(
                            movs_v,
                            usuario=usuario,
                            detalle=f"RMA vendible pedido #{nota_pedido}: {motivo}",
                        )
                    vendible_aplicado = sum(vendibles_map.values())
            except Exception as exc:
                logger.error("Error reingresando stock vendible vía ProductStore RMA #%s: %s", nota_pedido, exc)
                _encolar_compensacion_rma(
                    connect_fn, nota_pedido=nota_pedido, items=vendibles_map, error_detalle=str(exc), usuario=usuario
                )

    cuarentena_aplicada = 0
    p_store_efectivo = product_store or (getattr(stock_mgr, "product_store", None) if stock_mgr is not None else None)
    if cuarentena_map and p_store_efectivo is not None:
        ubic = (ubicacion_cuarentena or DEFAULT_UBICACION_CUARENTENA).strip().upper()
        for sku, cant in cuarentena_map.items():
            try:
                prev_cuar = 0
                if hasattr(p_store_efectivo, "listar_ubicaciones_producto"):
                    for loc in p_store_efectivo.listar_ubicaciones_producto(sku):
                        if str(loc.get("ubicacion", "")).strip().upper() == ubic:
                            prev_cuar = int(loc.get("stock", 0) or 0)
                            break
                if hasattr(p_store_efectivo, "asignar_ubicacion_producto"):
                    p_store_efectivo.asignar_ubicacion_producto(
                        sku,
                        ubic,
                        tipo_zona="cuarentena",
                        stock=prev_cuar + cant,
                        es_principal=False,
                    )
                    cuarentena_aplicada += cant
                if hasattr(p_store_efectivo, "register_movements"):
                    p_store_efectivo.register_movements(
                        [(sku, nombres_sku[sku], 0, "RMA_CUARENTENA")],
                        usuario=usuario,
                        detalle=f"RMA cuarentena ({cant} un. en {ubic}) pedido #{nota_pedido}: {motivo}",
                    )
            except Exception as exc:
                logger.warning("No se pudo asignar cuarentena RMA para SKU '%s' (#%s): %s", sku, nota_pedido, exc)

    if merma_list and p_store_efectivo is not None and hasattr(p_store_efectivo, "register_movements"):
        try:
            p_store_efectivo.register_movements(
                [(sku, nom, 0, "RMA_MERMA") for sku, nom, _c in merma_list],
                usuario=usuario,
                detalle=f"RMA merma/descarte pedido #{nota_pedido}: {motivo}",
            )
        except Exception as exc:
            logger.warning("No se pudo registrar movimiento informativo RMA_MERMA #%s: %s", nota_pedido, exc)

    backorders_asignados = 0
    if vendible_aplicado > 0 and vendibles_map:
        try:
            from ..core.backorder_allocator import disparar_fifo_por_connect_fn

            res_fifo = disparar_fifo_por_connect_fn(
                connect_fn,
                items_ingresados=vendibles_map,
                product_store=p_store_efectivo,
                usuario=usuario,
                rol="administrador",
            )
            backorders_asignados = int(res_fifo.get("total_unidades_asignadas", 0) or 0)
        except Exception as exc_fifo:
            logger.warning("No se pudo ejecutar asignación FIFO tras RMA vendible #%s: %s", nota_pedido, exc_fifo)

    return {
        "vendible_reingresado": vendible_aplicado,
        "cuarentena_registrada": cuarentena_aplicada,
        "merma_registrada": sum(c for _, _, c in merma_list),
        "backorders_asignados": backorders_asignados,
    }


class RmaRepository:
    """Gestiona devoluciones RMA con inspección por línea (`vendible`, `cuarentena`, `merma`)."""

    def __init__(self, connect_fn: OrderConnectFn) -> None:
        self._connect = connect_fn

    @staticmethod
    def _map_row(row: Any) -> dict[str, Any]:
        return {
            "id": int(row["id"]),
            "pedido_id": int(row["pedido_id"]),
            "pedido_item_id": int(row["pedido_item_id"]),
            "nota_pedido": str(row["nota_pedido"] or ""),
            "product_code": str(row["product_code"] or ""),
            "descripcion": str(row["descripcion"] or ""),
            "cantidad_vendible": int(row["cantidad_vendible"] or 0),
            "cantidad_cuarentena": int(row["cantidad_cuarentena"] or 0),
            "cantidad_merma": int(row["cantidad_merma"] or 0),
            "motivo": str(row["motivo"] or ""),
            "ubicacion_cuarentena": str(row["ubicacion_cuarentena"] or DEFAULT_UBICACION_CUARENTENA),
            "usuario": str(row["usuario"] or ""),
            "created_at": str(row["created_at"] or ""),
        }

    def listar_inspecciones_rma(
        self,
        pedido_id: int | None = None,
        *,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Lista los registros de inspección RMA de un pedido o los más recientes del sistema."""
        lim = max(1, min(int(limit), 300))
        with self._connect() as connection:
            if pedido_id is not None:
                rows = connection.execute(
                    "SELECT * FROM pedido_devoluciones_rma WHERE pedido_id = ? ORDER BY id ASC LIMIT ?",
                    (int(pedido_id), lim),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM pedido_devoluciones_rma ORDER BY id DESC LIMIT ?",
                    (lim,),
                ).fetchall()
        return [self._map_row(r) for r in rows]

    def registrar_inspeccion_rma(
        self,
        pedido_id: int,
        items_inspeccion: list[dict[str, Any]],
        *,
        motivo: str,
        usuario: str = "administrador",
        rol: str = "administrador",
        ubicacion_cuarentena: str = DEFAULT_UBICACION_CUARENTENA,
        stock_mgr: Any | None = None,
        product_store: Any | None = None,
    ) -> dict[str, Any]:
        """Registra devolución RMA inspeccionada por línea (exclusivo de `administrador`)."""
        rol_norm = (rol or "").strip().lower()
        if rol_norm != "administrador":
            raise OrderValidationError("Solo el rol 'administrador' puede registrar inspecciones RMA.")
        motivo_limpio = (motivo or "").strip()
        if not motivo_limpio:
            raise OrderValidationError("Debes indicar un motivo obligatorio para la inspección RMA.")
        if not items_inspeccion:
            raise OrderValidationError("Debes especificar al menos una línea inspeccionada para el RMA.")

        ubic_cuar = (ubicacion_cuarentena or DEFAULT_UBICACION_CUARENTENA).strip().upper() or DEFAULT_UBICACION_CUARENTENA

        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            ped = connection.execute(
                "SELECT id, nota_pedido, estado, estado_despacho, estado_ciclo FROM pedidos WHERE id = ?",
                (int(pedido_id),),
            ).fetchone()
            if ped is None:
                raise OrderStoreError(f"No se encontró el pedido #{pedido_id}.")
            ciclo_prev = derivar_estado_ciclo(ped["estado"], ped["estado_despacho"], ped["estado_ciclo"])
            validar_transicion_oms(ciclo_prev, "devuelto", rol=rol_norm, motivo=motivo_limpio)

            nota_pedido = str(ped["nota_pedido"] or "")
            validados: list[dict[str, Any]] = []
            seen_items: set[int] = set()

            for entry in items_inspeccion:
                item_id = int(entry.get("pedido_item_id", 0))
                if item_id in seen_items:
                    raise OrderValidationError(f"La línea #{item_id} está duplicada en la inspección RMA.")
                seen_items.add(item_id)
                c_vend = int(entry.get("cantidad_vendible", 0) or 0)
                c_cuar = int(entry.get("cantidad_cuarentena", 0) or 0)
                c_merma = int(entry.get("cantidad_merma", 0) or 0)
                if c_vend < 0 or c_cuar < 0 or c_merma < 0:
                    raise OrderValidationError("Las cantidades de inspección RMA no pueden ser negativas.")
                total_linea = c_vend + c_cuar + c_merma
                if total_linea <= 0:
                    continue

                ln = connection.execute(
                    """
                    SELECT id, codigo, descripcion, cantidad,
                           CASE WHEN cantidad_solicitada > 0 THEN cantidad_solicitada ELSE cantidad END AS sol,
                           cantidad_despachada, cantidad_cancelada
                    FROM pedido_items
                    WHERE id = ? AND pedido_id = ?
                    """,
                    (item_id, int(pedido_id)),
                ).fetchone()
                if ln is None:
                    raise OrderStoreError(f"La línea #{item_id} no pertenece al pedido #{pedido_id}.")
                desp = int(ln["cantidad_despachada"] or 0)
                max_retornable = desp if desp > 0 else max(0, int(ln["sol"]) - int(ln["cantidad_cancelada"] or 0))
                if total_linea > max_retornable:
                    raise OrderValidationError(
                        f"Inspección RMA inválida para SKU '{ln['codigo']}': total {total_linea} excede el máximo retornable ({max_retornable})."
                    )
                validados.append(
                    {
                        "pedido_item_id": item_id,
                        "product_code": str(ln["codigo"]),
                        "descripcion": str(ln["descripcion"] or ln["codigo"]),
                        "cantidad_vendible": c_vend,
                        "cantidad_cuarentena": c_cuar,
                        "cantidad_merma": c_merma,
                    }
                )

            if not validados:
                raise OrderValidationError("Debes ingresar al menos una unidad devuelta (vendible, cuarentena o merma).")

            registros_creados: list[dict[str, Any]] = []
            for v in validados:
                cur = connection.execute(
                    """
                    INSERT INTO pedido_devoluciones_rma (
                        pedido_id, pedido_item_id, nota_pedido, product_code, descripcion,
                        cantidad_vendible, cantidad_cuarentena, cantidad_merma,
                        motivo, ubicacion_cuarentena, usuario
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        int(pedido_id),
                        v["pedido_item_id"],
                        nota_pedido,
                        v["product_code"],
                        v["descripcion"],
                        v["cantidad_vendible"],
                        v["cantidad_cuarentena"],
                        v["cantidad_merma"],
                        motivo_limpio,
                        ubic_cuar,
                        usuario,
                    ),
                )
                row_new = connection.execute(
                    "SELECT * FROM pedido_devoluciones_rma WHERE id = ?",
                    (int(cur.lastrowid),),
                ).fetchone()
                registros_creados.append(self._map_row(row_new))

            connection.execute("DELETE FROM pedidos_bloqueos WHERE pedido_id = ?", (int(pedido_id),))
            connection.execute("UPDATE pedidos SET estado_ciclo = 'devuelto' WHERE id = ?", (int(pedido_id),))

            tot_v = sum(v["cantidad_vendible"] for v in validados)
            tot_c = sum(v["cantidad_cuarentena"] for v in validados)
            tot_m = sum(v["cantidad_merma"] for v in validados)
            resumen_rma = f"Vendible: +{tot_v}, Cuarentena ({ubic_cuar}): {tot_c}, Merma: {tot_m} · {motivo_limpio}"
            registrar_evento_pedido_en_tx(
                connection,
                pedido_id=int(pedido_id),
                nota_pedido=nota_pedido,
                tipo_evento="DEVOLUCION_RMA_INSPECCION",
                estado_anterior=ciclo_prev,
                estado_nuevo="devuelto",
                usuario=usuario,
                rol=rol_norm,
                motivo=resumen_rma,
            )
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion="INSPECCION_RMA",
                detalle=f"Remito #{nota_pedido}: {ciclo_prev} → devuelto ({resumen_rma})",
            )

        efectos = _aplicar_efectos_stock_rma(
            self._connect,
            nota_pedido=nota_pedido,
            motivo=motivo_limpio,
            usuario=usuario,
            ubicacion_cuarentena=ubic_cuar,
            detalles=validados,
            stock_mgr=stock_mgr,
            product_store=product_store,
        )
        resultado_rma = {
            "pedido_id": int(pedido_id),
            "nota_pedido": nota_pedido,
            "estado_ciclo": "devuelto",
            "total_vendible": efectos["vendible_reingresado"],
            "total_cuarentena": sum(v["cantidad_cuarentena"] for v in validados),
            "total_merma": efectos["merma_registrada"],
            "cuarentena_ubicacion_actualizada": efectos["cuarentena_registrada"],
            "backorders_asignados": efectos.get("backorders_asignados", 0),
            "registros": registros_creados,
        }
        try:
            from ..webhook_manager import despachar_evento_webhook

            despachar_evento_webhook(
                "RMA_REGISTRADO",
                {
                    "pedido_id": int(pedido_id),
                    "nota_pedido": nota_pedido,
                    "total_vendible": resultado_rma["total_vendible"],
                    "total_cuarentena": resultado_rma["total_cuarentena"],
                    "total_merma": resultado_rma["total_merma"],
                    "motivo": motivo_limpio,
                    "usuario": usuario,
                },
            )
        except Exception as exc_wh:
            logger.warning("No se pudo despachar webhook RMA_REGISTRADO #%s: %s", nota_pedido, exc_wh)
        return resultado_rma


__all__ = ["DEFAULT_UBICACION_CUARENTENA", "RmaRepository"]

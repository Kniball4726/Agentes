"""Repositorio de cola persistente de reconciliación para compensaciones cross-DB fallidas."""

from __future__ import annotations

import json
from typing import Any

from ..core.exceptions import OrderStoreError, OrderValidationError
from .order_events_repo import registrar_auditoria_en_tx
from .protocols import OrderConnectFn

_AHORA_SQL = "strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime')"
_ESTADOS_COMP = frozenset({"pendiente", "resuelta"})


class CompensationRepository:
    """Registra, lista y resuelve de forma idempotente compensaciones fallidas Stock <-> Pedidos."""

    def __init__(self, connect_fn: OrderConnectFn) -> None:
        self._connect = connect_fn

    @staticmethod
    def _map_row(row: Any) -> dict[str, Any]:
        raw_items = str(row["items_json"] or "{}")
        try:
            items = json.loads(raw_items)
            if not isinstance(items, dict):
                items = {}
        except ValueError:
            items = {}
        return {
            "id": int(row["id"]),
            "tx_id": str(row["tx_id"] or ""),
            "tipo_operacion": str(row["tipo_operacion"] or ""),
            "nota_pedido": str(row["nota_pedido"] or ""),
            "items": {str(k): int(v) for k, v in items.items()},
            "error_detalle": str(row["error_detalle"] or ""),
            "usuario": str(row["usuario"] or ""),
            "estado": str(row["estado"] or "pendiente"),
            "resuelto_por": str(row["resuelto_por"] or ""),
            "nota_resolucion": str(row["nota_resolucion"] or ""),
            "created_at": str(row["created_at"] or ""),
            "resolved_at": str(row["resolved_at"] or ""),
        }

    def registrar_compensacion_pendiente(
        self,
        *,
        tx_id: str = "",
        tipo_operacion: str,
        nota_pedido: str,
        items: dict[str, int],
        error_detalle: str,
        usuario: str = "Sistema",
    ) -> int:
        """Persiste un fallo de compensación cross-DB junto con su evento de auditoría."""
        items_limpios = {str(k).strip(): int(v) for k, v in (items or {}).items() if str(k).strip() and int(v) > 0}
        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                INSERT INTO tx_compensaciones_pendientes (
                    tx_id, tipo_operacion, nota_pedido, items_json,
                    error_detalle, usuario, estado
                )
                VALUES (?, ?, ?, ?, ?, ?, 'pendiente')
                """,
                (
                    (tx_id or "").strip(),
                    (tipo_operacion or "REINGRESO_STOCK").strip().upper(),
                    (nota_pedido or "").strip(),
                    json.dumps(items_limpios, ensure_ascii=False),
                    (error_detalle or "")[:500],
                    (usuario or "Sistema").strip(),
                ),
            )
            comp_id = int(cursor.lastrowid)
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion="COMPENSACION_PENDIENTE",
                detalle=(
                    f"Compensación #{comp_id} ({tipo_operacion}) pendiente para remito '{nota_pedido}': "
                    f"{len(items_limpios)} SKU(s). Error: {(error_detalle or '')[:160]}"
                ),
            )
            return comp_id

    def listar_compensaciones_pendientes(
        self,
        estado: str | None = "pendiente",
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Lista compensaciones filtradas opcionalmente por estado (`pendiente` | `resuelta`)."""
        limite_seguro = max(1, min(int(limit or 100), 500))
        with self._connect() as connection:
            if estado:
                est_norm = estado.strip().lower()
                if est_norm not in _ESTADOS_COMP:
                    raise OrderValidationError(f"Estado de compensación inválido: '{estado}'.")
                rows = connection.execute(
                    """
                    SELECT * FROM tx_compensaciones_pendientes
                    WHERE estado = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (est_norm, limite_seguro),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM tx_compensaciones_pendientes ORDER BY id DESC LIMIT ?",
                    (limite_seguro,),
                ).fetchall()
        return [self._map_row(r) for r in rows]

    def marcar_compensacion_resuelta(
        self,
        comp_id: int,
        usuario: str,
        nota_resolucion: str = "",
    ) -> dict[str, Any]:
        """Marca de forma idempotente una compensación como resuelta (rechaza si ya lo está)."""
        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM tx_compensaciones_pendientes WHERE id = ?",
                (int(comp_id),),
            ).fetchone()
            if row is None:
                raise OrderStoreError(f"No se encontró la compensación #{comp_id}.")
            if str(row["estado"]) != "pendiente":
                raise OrderValidationError(f"La compensación #{comp_id} ya fue marcada como resuelta.")

            nota = (nota_resolucion or "Resuelta manualmente").strip()
            connection.execute(
                f"""
                UPDATE tx_compensaciones_pendientes
                SET estado = 'resuelta',
                    resuelto_por = ?,
                    nota_resolucion = ?,
                    resolved_at = {_AHORA_SQL}
                WHERE id = ?
                """,
                ((usuario or "Sistema").strip(), nota, int(comp_id)),
            )
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion="COMPENSACION_RESUELTA",
                detalle=f"Compensación #{comp_id} (remito '{row['nota_pedido']}') resuelta: {nota}",
            )
            actualizado = connection.execute(
                "SELECT * FROM tx_compensaciones_pendientes WHERE id = ?",
                (int(comp_id),),
            ).fetchone()
            return self._map_row(actualizado)

    def reintentar_compensacion_pendiente(
        self,
        comp_id: int,
        stock_mgr: Any,
        usuario: str,
    ) -> dict[str, Any]:
        """Re-aplica el ajuste compensatorio en `stock_mgr` y marca la compensación resuelta."""
        pendientes = [c for c in self.listar_compensaciones_pendientes(estado=None, limit=500) if c["id"] == int(comp_id)]
        if not pendientes:
            raise OrderStoreError(f"No se encontró la compensación #{comp_id}.")
        comp = pendientes[0]
        if comp["estado"] != "pendiente":
            raise OrderValidationError(f"La compensación #{comp_id} ya fue resuelta previamente.")

        items = comp["items"]
        tipo = comp["tipo_operacion"]
        if items:
            if tipo == "RESERVA_FIFO_BACKORDER":
                p_store = getattr(stock_mgr, "product_store", None) or stock_mgr
                if p_store is None or not hasattr(p_store, "reservar_stock"):
                    raise OrderStoreError(
                        "No se encontró un ProductStore con soporte de reservas para reintentar RESERVA_FIFO_BACKORDER."
                    )
                p_store.reservar_stock(
                    [(sku, int(cant)) for sku, cant in items.items()],
                    referencia_id=comp["nota_pedido"] or f"COMP-{comp_id}",
                    referencia_tipo="pedido",
                    usuario=usuario,
                    nota=f"Reintento reserva FIFO #{comp['nota_pedido']}",
                    asignar_fefo=False,
                    permitir_parcial=True,
                )
            elif tipo == "REVERTIR_RESTITUCION":
                if hasattr(stock_mgr, "descontar_mercado_full"):
                    stock_mgr.descontar_mercado_full(
                        descuentos=items,
                        nombre_archivo=f"ReintentoComp_{comp['nota_pedido']}",
                        sincronizar_excel=True,
                    )
                else:
                    stock_mgr.registrar_ingreso_fabrica({k: -v for k, v in items.items()}, sobrescribir=False)
            else:
                stock_mgr.registrar_ingreso_fabrica(items, sobrescribir=False)

        return self.marcar_compensacion_resuelta(
            comp_id,
            usuario=usuario,
            nota_resolucion=f"Reintento automático exitoso ({tipo})",
        )


__all__ = ["CompensationRepository"]

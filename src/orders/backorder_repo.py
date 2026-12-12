"""Repositorio de cola de Backorders y asignación automática FIFO por antigüedad y prioridad."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from ..core.exceptions import OrderStoreError, OrderValidationError
from .fulfillment_repo import calcular_estado_linea, recalcular_estado_pedido_en_tx
from .order_events_repo import _parsear_timestamp_pedido, registrar_auditoria_en_tx, registrar_evento_pedido_en_tx
from .protocols import OrderConnectFn
from .state_machine import derivar_estado_ciclo

DEFAULT_SLA_BACKORDERS_HORAS = 72
PRIORIDADES_BACKORDER: tuple[str, ...] = ("normal", "alta", "urgente")
ESTADOS_BACKORDER: tuple[str, ...] = ("pendiente", "parcialmente_asignado", "asignado", "cumplido", "cancelado")
_AHORA_SQL = "strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime')"

_ORDEN_FIFO_SQL = """
CASE prioridad
    WHEN 'urgente' THEN 1
    WHEN 'alta' THEN 2
    ELSE 3
END ASC, created_at ASC, id ASC
"""


class BackorderRepository:
    """Administra faltantes pendientes (`pedido_backorders`) y su liberación FIFO determinista."""

    def __init__(self, connect_fn: OrderConnectFn) -> None:
        self._connect = connect_fn

    @staticmethod
    def _map_row(row: Any) -> dict[str, Any]:
        return {
            "id": int(row["id"]),
            "pedido_id": int(row["pedido_id"]),
            "pedido_item_id": int(row["pedido_item_id"]),
            "nota_pedido": str(row["nota_pedido"] or ""),
            "cliente": str(row["cliente"] or ""),
            "product_code": str(row["product_code"] or ""),
            "descripcion": str(row["descripcion"] or ""),
            "cantidad_pendiente": int(row["cantidad_pendiente"] or 0),
            "cantidad_asignada": int(row["cantidad_asignada"] or 0),
            "prioridad": str(row["prioridad"] or "normal"),
            "estado": str(row["estado"] or "pendiente"),
            "eta_estimada": str(row["eta_estimada"] or ""),
            "eta_origen": str(row["eta_origen"] or ""),
            "eta_actualizada_at": str(row["eta_actualizada_at"] or ""),
            "eta_cobertura": str(row["eta_cobertura"] or ""),
            "created_at": str(row["created_at"] or ""),
            "updated_at": str(row["updated_at"] or ""),
        }

    def registrar_backorder(
        self,
        pedido_id: int,
        pedido_item_id: int,
        cantidad: int,
        *,
        prioridad: str = "normal",
        eta_estimada: str = "",
        usuario: str = "Sistema",
        rol: str = "",
    ) -> dict[str, Any]:
        """Registra unidades faltantes de una línea de pedido en la cola de backorders."""
        cant = int(cantidad)
        if cant < 1:
            raise OrderValidationError("La cantidad en backorder debe ser al menos 1.")
        prio = (prioridad or "normal").strip().lower()
        if prio not in PRIORIDADES_BACKORDER:
            raise OrderValidationError(f"Prioridad de backorder inválida: '{prioridad}'.")

        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            ped = connection.execute(
                "SELECT nota_pedido, cliente, estado, estado_despacho, estado_ciclo FROM pedidos WHERE id = ?",
                (int(pedido_id),),
            ).fetchone()
            if ped is None:
                raise OrderStoreError(f"No se encontró el pedido #{pedido_id}.")
            ciclo = derivar_estado_ciclo(ped["estado"], ped["estado_despacho"], ped["estado_ciclo"])
            if ciclo in ("anulado", "devuelto", "entregado"):
                raise OrderValidationError(f"No se puede registrar backorder sobre un pedido en estado '{ciclo}'.")

            ln = connection.execute(
                """
                SELECT id, codigo, descripcion,
                       CASE WHEN cantidad_solicitada > 0 THEN cantidad_solicitada ELSE cantidad END AS sol,
                       cantidad_asignada, cantidad_despachada, cantidad_cancelada
                FROM pedido_items
                WHERE id = ? AND pedido_id = ?
                """,
                (int(pedido_item_id), int(pedido_id)),
            ).fetchone()
            if ln is None:
                raise OrderStoreError(f"La línea #{pedido_item_id} no pertenece al pedido #{pedido_id}.")

            max_bo = int(ln["sol"]) - int(ln["cantidad_cancelada"] or 0) - int(ln["cantidad_despachada"] or 0)
            if cant > max_bo:
                raise OrderValidationError(
                    f"Cantidad en backorder ({cant}) supera el saldo activo de la línea ({max_bo})."
                )

            cur = connection.execute(
                f"""
                INSERT INTO pedido_backorders (
                    pedido_id, pedido_item_id, nota_pedido, cliente, product_code, descripcion,
                    cantidad_pendiente, cantidad_asignada, prioridad, estado, eta_estimada, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, 'pendiente', ?, {_AHORA_SQL}, {_AHORA_SQL})
                """,
                (
                    int(pedido_id),
                    int(pedido_item_id),
                    str(ped["nota_pedido"]),
                    str(ped["cliente"]),
                    str(ln["codigo"]),
                    str(ln["descripcion"]),
                    cant,
                    prio,
                    (eta_estimada or "").strip(),
                ),
            )
            bo_id = int(cur.lastrowid)
            est_ln = calcular_estado_linea(
                int(ln["sol"]), int(ln["cantidad_asignada"] or 0), int(ln["cantidad_despachada"] or 0), int(ln["cantidad_cancelada"] or 0), backorder_pend=cant
            )
            connection.execute("UPDATE pedido_items SET estado_linea = ? WHERE id = ?", (est_ln, int(pedido_item_id)))
            registrar_evento_pedido_en_tx(
                connection,
                pedido_id=int(pedido_id),
                nota_pedido=str(ped["nota_pedido"]),
                tipo_evento="BACKORDER_REGISTRADO",
                estado_anterior=ciclo,
                estado_nuevo=ciclo,
                usuario=usuario,
                rol=rol,
                motivo=f"SKU {ln['codigo']} x{cant} un. en backorder (prioridad: {prio})",
            )
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion="REGISTRAR_BACKORDER",
                detalle=f"Pedido #{ped['nota_pedido']} · SKU {ln['codigo']} x{cant} un. en backorder ({prio})",
            )
            recalcular_estado_pedido_en_tx(
                connection,
                int(pedido_id),
                usuario=usuario,
                rol=rol,
                motivo=f"Backorder registrado SKU {ln['codigo']} x{cant}",
            )
            row = connection.execute("SELECT * FROM pedido_backorders WHERE id = ?", (bo_id,)).fetchone()
            return self._map_row(row)

    def listar_backorders(
        self,
        *,
        estado: str | None = None,
        product_code: str | None = None,
        solo_activos: bool = True,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Lista backorders ordenados en estricto orden FIFO (prioridad + antigüedad)."""
        limite = max(1, min(int(limit or 100), 500))
        filtros: list[str] = []
        params: list[Any] = []
        if estado:
            est = estado.strip().lower()
            if est not in ESTADOS_BACKORDER:
                raise OrderValidationError(f"Estado de backorder inválido: '{estado}'.")
            filtros.append("estado = ?")
            params.append(est)
        elif solo_activos:
            filtros.append("estado IN ('pendiente', 'parcialmente_asignado')")
        if product_code:
            filtros.append("UPPER(product_code) = UPPER(?)")
            params.append(product_code.strip())

        where_sql = f"WHERE {' AND '.join(filtros)}" if filtros else ""
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM pedido_backorders {where_sql} ORDER BY {_ORDEN_FIFO_SQL} LIMIT ?",
                (*params, limite),
            ).fetchall()
        return [self._map_row(r) for r in rows]

    def obtener_demanda_backorders_por_sku(self) -> dict[str, int]:
        """Devuelve un mapa `{product_code: total_unidades_pendientes}` de backorders activos."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT UPPER(TRIM(product_code)) AS sku,
                       SUM(cantidad_pendiente) AS total_pend
                FROM pedido_backorders
                WHERE estado IN ('pendiente', 'parcialmente_asignado')
                  AND cantidad_pendiente > 0
                GROUP BY UPPER(TRIM(product_code))
                """
            ).fetchall()
        return {str(r["sku"]): int(r["total_pend"] or 0) for r in rows if str(r["sku"]).strip()}

    def listar_backorders_demorados(
        self,
        horas_sla: int = DEFAULT_SLA_BACKORDERS_HORAS,
        limit: int = 100,
        *,
        ahora: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """Lista backorders activos cuya antigüedad supera `horas_sla` (por defecto 72h)."""
        umbral_h = max(1, int(horas_sla or DEFAULT_SLA_BACKORDERS_HORAS))
        ref_ahora = ahora or datetime.now()
        corte = ref_ahora - timedelta(hours=umbral_h)
        activos = self.listar_backorders(solo_activos=True, limit=max(limit * 2, 200))
        demorados: list[dict[str, Any]] = []
        for bo in activos:
            creado = _parsear_timestamp_pedido(bo["created_at"])
            if creado is None or creado > corte:
                continue
            item = dict(bo)
            item["horas_espera"] = round((ref_ahora - creado).total_seconds() / 3600.0, 1)
            demorados.append(item)
            if len(demorados) >= limit:
                break
        return demorados

    def actualizar_backorder(
        self,
        backorder_id: int,
        *,
        prioridad: str | None = None,
        eta_estimada: str | None = None,
        usuario: str = "Sistema",
        rol: str = "administrador",
    ) -> dict[str, Any]:
        """Actualiza prioridad y/o ETA de un backorder activo (exclusivo de administrador)."""
        if (rol or "").strip().lower() != "administrador":
            raise OrderValidationError("Solo un administrador puede modificar la prioridad o ETA de un backorder.")
        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT * FROM pedido_backorders WHERE id = ?", (int(backorder_id),)).fetchone()
            if row is None:
                raise OrderStoreError(f"No se encontró el backorder #{backorder_id}.")
            nueva_prio = str(row["prioridad"]) if prioridad is None else prioridad.strip().lower()
            if nueva_prio not in PRIORIDADES_BACKORDER:
                raise OrderValidationError(f"Prioridad inválida: '{prioridad}'.")
            nueva_eta = str(row["eta_estimada"] or "") if eta_estimada is None else eta_estimada.strip()
            connection.execute(
                f"UPDATE pedido_backorders SET prioridad = ?, eta_estimada = ?, updated_at = {_AHORA_SQL} WHERE id = ?",
                (nueva_prio, nueva_eta, int(backorder_id)),
            )
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion="ACTUALIZAR_BACKORDER",
                detalle=f"Backorder #{backorder_id} (#{row['nota_pedido']} · {row['product_code']}): prioridad={nueva_prio}, ETA={nueva_eta or '-'}",
            )
            act = connection.execute("SELECT * FROM pedido_backorders WHERE id = ?", (int(backorder_id),)).fetchone()
            return self._map_row(act)

    def aplicar_asignacion_fifo_backorders(
        self,
        product_code: str,
        cantidad_entrante: int,
        *,
        usuario: str = "Sistema",
        rol: str = "",
    ) -> dict[str, Any]:
        """Asigna stock entrante a backorders del SKU en orden FIFO estricto, creando envíos pendientes."""
        sku = (product_code or "").strip()
        disponible = int(cantidad_entrante)
        if not sku or disponible <= 0:
            return {"product_code": sku, "cantidad_entrante": max(0, disponible), "cantidad_asignada": 0, "sobrante": max(0, disponible), "asignaciones": []}

        asignaciones: list[dict[str, Any]] = []
        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            candidatos = connection.execute(
                f"""
                SELECT * FROM pedido_backorders
                WHERE UPPER(product_code) = UPPER(?)
                  AND estado IN ('pendiente', 'parcialmente_asignado')
                  AND cantidad_pendiente > 0
                ORDER BY {_ORDEN_FIFO_SQL}
                """,
                (sku,),
            ).fetchall()

            restante = disponible
            for bo in candidatos:
                if restante <= 0:
                    break
                pend = int(bo["cantidad_pendiente"])
                tomar = min(pend, restante)
                nuevo_pend = pend - tomar
                nueva_asig_bo = int(bo["cantidad_asignada"] or 0) + tomar
                nuevo_est_bo = "asignado" if nuevo_pend == 0 else "parcialmente_asignado"
                pedido_id = int(bo["pedido_id"])
                item_id = int(bo["pedido_item_id"])

                connection.execute(
                    f"""
                    UPDATE pedido_backorders
                    SET cantidad_pendiente = ?, cantidad_asignada = ?, estado = ?, updated_at = {_AHORA_SQL}
                    WHERE id = ?
                    """,
                    (nuevo_pend, nueva_asig_bo, nuevo_est_bo, int(bo["id"])),
                )

                # Crear envío parcial pendiente listo para picking
                ped = connection.execute(
                    "SELECT nota_pedido, logistica, estado, estado_despacho, estado_ciclo FROM pedidos WHERE id = ?",
                    (pedido_id,),
                ).fetchone()
                num_row = connection.execute(
                    "SELECT COALESCE(MAX(numero_envio), 0) AS max_num FROM pedido_envios WHERE pedido_id = ?",
                    (pedido_id,),
                ).fetchone()
                numero_envio = int(num_row["max_num"] or 0) + 1
                cur_env = connection.execute(
                    """
                    INSERT INTO pedido_envios (pedido_id, numero_envio, logistica, numero_guia, bultos, estado_envio)
                    VALUES (?, ?, ?, '', 1, 'pendiente')
                    """,
                    (pedido_id, numero_envio, str(ped["logistica"] if ped else "")),
                )
                envio_id = int(cur_env.lastrowid)
                connection.execute(
                    "INSERT INTO pedido_envio_items (envio_id, pedido_item_id, codigo, cantidad) VALUES (?, ?, ?, ?)",
                    (envio_id, item_id, str(bo["product_code"]), tomar),
                )

                ln = connection.execute(
                    """
                    SELECT CASE WHEN cantidad_solicitada > 0 THEN cantidad_solicitada ELSE cantidad END AS sol,
                           cantidad_asignada, cantidad_despachada, cantidad_cancelada
                    FROM pedido_items WHERE id = ?
                    """,
                    (item_id,),
                ).fetchone()
                if ln:
                    n_asig_ln = int(ln["cantidad_asignada"] or 0) + tomar
                    est_ln = calcular_estado_linea(
                        int(ln["sol"]), n_asig_ln, int(ln["cantidad_despachada"] or 0), int(ln["cantidad_cancelada"] or 0), backorder_pend=nuevo_pend
                    )
                    connection.execute(
                        "UPDATE pedido_items SET cantidad_asignada = ?, estado_linea = ? WHERE id = ?",
                        (n_asig_ln, est_ln, item_id),
                    )

                ciclo_prev = derivar_estado_ciclo(ped["estado"], ped["estado_despacho"], ped["estado_ciclo"]) if ped else "en_backorder"
                nota = str(bo["nota_pedido"])
                registrar_evento_pedido_en_tx(
                    connection,
                    pedido_id=pedido_id,
                    nota_pedido=nota,
                    tipo_evento="BACKORDER_ASIGNADO_FIFO",
                    estado_anterior=ciclo_prev,
                    estado_nuevo=ciclo_prev,
                    usuario=usuario,
                    rol=rol,
                    motivo=f"FIFO SKU {bo['product_code']}: +{tomar} un. asignadas → Envío #{numero_envio} (pendiente: {nuevo_pend})",
                )
                registrar_auditoria_en_tx(
                    connection,
                    usuario=usuario,
                    accion="ASIGNAR_BACKORDER_FIFO",
                    detalle=f"Pedido #{nota} · SKU {bo['product_code']}: +{tomar} un. asignadas por FIFO (Envío #{numero_envio})",
                )
                recalcular_estado_pedido_en_tx(
                    connection,
                    pedido_id,
                    usuario=usuario,
                    rol=rol,
                    motivo=f"Asignación FIFO SKU {bo['product_code']} (+{tomar} un.)",
                )
                asignaciones.append(
                    {
                        "backorder_id": int(bo["id"]),
                        "pedido_id": pedido_id,
                        "nota_pedido": nota,
                        "cliente": str(bo["cliente"]),
                        "product_code": str(bo["product_code"]),
                        "cantidad_asignada": tomar,
                        "cantidad_pendiente_restante": nuevo_pend,
                        "estado_backorder": nuevo_est_bo,
                        "envio_id": envio_id,
                        "numero_envio": numero_envio,
                    }
                )
                restante -= tomar

        return {
            "product_code": sku,
            "cantidad_entrante": disponible,
            "cantidad_asignada": disponible - restante,
            "sobrante": restante,
            "asignaciones": asignaciones,
        }


__all__ = [
    "BackorderRepository",
    "DEFAULT_SLA_BACKORDERS_HORAS",
    "ESTADOS_BACKORDER",
    "PRIORIDADES_BACKORDER",
]

    def listar_backorders_abiertos_por_skus(self, skus: Any) -> list[dict[str, Any]]:
        """Lista backorders pendientes o parcialmente asignados para los SKUs indicados."""
        codigos = {str(sku or "").strip().upper() for sku in skus if str(sku or "").strip()}
        if not codigos:
            return []
        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT * FROM pedido_backorders
                WHERE estado IN ('pendiente', 'parcialmente_asignado')
                  AND cantidad_pendiente > 0
                ORDER BY {_ORDEN_FIFO_SQL}
                """
            ).fetchall()
        filtrados = [
            self._map_row(r) for r in rows
            if str(r["product_code"] or "").strip().upper() in codigos
        ]
        return filtrados

    def actualizar_eta_masiva(
        self,
        cambios: Any,
        *,
        origen: str = "pedido_fabrica",
        referencia: str = "",
        usuario: str,
        rol: str,
    ) -> dict[str, Any]:
        """Actualiza masivamente la ETA de backorders abiertos en una sola transacción `BEGIN IMMEDIATE`.ச்சர்"""
        if (rol or "").strip().lower() != "administrador":
            raise OrderValidationError("Solo un administrador puede actualizar masivamente las ETA de backorders.")
        
        lista_cambios = [dict(c) for c in cambios if c.get("backorder_id")]
        if not lista_cambios:
            return {"actualizados": 0, "conservados": 0, "revisar": 0, "omitidos": 0, "por_pedido": {}}

        actualizados = 0
        conservados = 0
        revisar = 0
        omitidos = 0
        por_pedido: dict[int, list[dict[str, Any]]] = {}

        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            for item in lista_cambios:
                bo_id = int(item["backorder_id"])
                eta_nueva = str(item["eta_nueva"] or "").strip()
                accion = str(item.get("accion") or "actualizada").strip().lower()
                cobertura = str(item.get("cobertura") or "completa").strip().lower()

                row = connection.execute(
                    "SELECT * FROM pedido_backorders WHERE id = ? AND estado IN ('pendiente', 'parcialmente_asignado') AND cantidad_pendiente > 0",
                    (bo_id,),
                ).fetchone()
                if row is None:
                    omitidos += 1
                    continue

                eta_anterior = str(row["eta_estimada"] or "")
                if eta_anterior == eta_nueva and str(row["eta_origen"] or "") == origen:
                    conservados += 1
                    continue

                if accion == "conservada" or accion == "marcada_revisar":
                    revisar += 1
                    eta_a_guardar = eta_anterior if eta_anterior else eta_nueva
                else:
                    eta_a_guardar = eta_nueva
                    actualizados += 1

                connection.execute(
                    f"""
                    UPDATE pedido_backorders
                    SET eta_estimada = ?, eta_origen = ?, eta_actualizada_at = {_AHORA_SQL}, eta_cobertura = ?, updated_at = {_AHORA_SQL}
                    WHERE id = ?
                    """,
                    (eta_a_guardar, origen, cobertura, bo_id),
                )

                ped_id = int(row["pedido_id"])
                nota = str(row["nota_pedido"] or "")
                sku = str(row["product_code"] or "")

                detalle_evento = (
                    f"ETA backorder #{bo_id} (SKU {sku}): {eta_anterior or 'sin ETA'} -> {eta_a_guardar} "
                    f"({origen} · {cobertura} · {accion})"
                )
                registrar_evento_pedido_en_tx(
                    connection,
                    pedido_id=ped_id,
                    nota_pedido=nota,
                    tipo_evento="ETA_BACKORDER_ACTUALIZADA",
                    estado_anterior=str(row["estado"]),
                    estado_nuevo=str(row["estado"]),
                    usuario=usuario,
                    rol=rol,
                    motivo=detalle_evento,
                )

                por_pedido.setdefault(ped_id, []).append({
                    "backorder_id": bo_id,
                    "nota_pedido": nota,
                    "cliente": str(row["cliente"] or ""),
                    "product_code": sku,
                    "eta_anterior": eta_anterior,
                    "eta_nueva": eta_a_guardar,
                    "accion": accion,
                    "cobertura": cobertura,
                })

            total_tocados = actualizados + revisar
            if total_tocados > 0:
                ref_txt = f" (ref: {referencia})" if referencia else ""
                registrar_auditoria_en_tx(
                    connection,
                    usuario=usuario,
                    accion="ETA_BACKORDERS_ACTUALIZADA",
                    detalle=(
                        f"Actualización masiva de ETA por pedido a fábrica{ref_txt}: "
                        f"{actualizados} actualizadas, {revisar} revisadas/conservadas, {omitidos} omitidas"
                    ),
                )

        return {
            "actualizados": actualizados,
            "conservados": conservados,
            "revisar": revisar,
            "omitidos": omitidos,
            "por_pedido": por_pedido,
        }


"""Repositorio de envíos parciales (Split Shipments) y cancelación parcial por línea."""

from __future__ import annotations

from datetime import date
import logging
from typing import Any

from ..core.exceptions import OrderStoreError, OrderValidationError
from .fulfillment_helpers import (
    ESTADOS_ENVIO,
    TRANSICIONES_ENVIO as _TRANSICIONES_ENVIO,
    calcular_estado_linea,
    recalcular_estado_pedido_en_tx,
    restituir_stock_cancelacion_parcial,
)
from .models import es_logistica_cadete
from .order_events_repo import registrar_auditoria_en_tx, registrar_evento_pedido_en_tx
from .protocols import OrderConnectFn
from .state_machine import derivar_estado_ciclo

logger = logging.getLogger("stockagent.orders.fulfillment")
_AHORA_SQL = "strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime')"


class FulfillmentRepository:
    """Gestiona envíos parciales (`pedido_envios`) y cancelación parcial por línea (`pedido_items`)."""

    def __init__(self, connect_fn: OrderConnectFn) -> None:
        self._connect = connect_fn

    def obtener_lineas_pedido(self, pedido_id: int) -> list[dict[str, Any]]:
        """Retorna el desglose completo de líneas de un pedido con cantidades y estado."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, pedido_id, codigo, descripcion, cantidad,
                       CASE WHEN cantidad_solicitada > 0 THEN cantidad_solicitada ELSE cantidad END AS sol,
                       cantidad_asignada, cantidad_despachada, cantidad_cancelada, estado_linea
                FROM pedido_items
                WHERE pedido_id = ?
                ORDER BY id ASC
                """,
                (int(pedido_id),),
            ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "pedido_id": int(r["pedido_id"]),
                "codigo": str(r["codigo"]),
                "descripcion": str(r["descripcion"]),
                "cantidad_solicitada": int(r["sol"]),
                "cantidad_asignada": int(r["cantidad_asignada"] or 0),
                "cantidad_despachada": int(r["cantidad_despachada"] or 0),
                "cantidad_cancelada": int(r["cantidad_cancelada"] or 0),
                "cantidad_disponible_envio": max(
                    0,
                    int(r["sol"]) - int(r["cantidad_cancelada"] or 0) - int(r["cantidad_asignada"] or 0),
                ),
                "estado_linea": str(r["estado_linea"] or "pendiente"),
            }
            for r in rows
        ]

    def listar_envios_pedido(self, pedido_id: int) -> list[dict[str, Any]]:
        """Lista todos los envíos físicos (`pedido_envios`) de un pedido junto con sus ítems."""
        with self._connect() as connection:
            envios = connection.execute(
                "SELECT * FROM pedido_envios WHERE pedido_id = ? ORDER BY numero_envio ASC, id ASC",
                (int(pedido_id),),
            ).fetchall()
            if not envios:
                return []
            ids = [int(e["id"]) for e in envios]
            placeholders = ", ".join("?" for _ in ids)
            items = connection.execute(
                f"SELECT * FROM pedido_envio_items WHERE envio_id IN ({placeholders}) ORDER BY id ASC",
                tuple(ids),
            ).fetchall()

        por_envio: dict[int, list[dict[str, Any]]] = {eid: [] for eid in ids}
        for it in items:
            por_envio[int(it["envio_id"])].append(
                {
                    "id": int(it["id"]),
                    "pedido_item_id": int(it["pedido_item_id"]),
                    "codigo": str(it["codigo"]),
                    "cantidad": int(it["cantidad"]),
                }
            )
        return [
            {
                "id": int(e["id"]),
                "pedido_id": int(e["pedido_id"]),
                "numero_envio": int(e["numero_envio"]),
                "logistica": str(e["logistica"] or ""),
                "numero_guia": str(e["numero_guia"] or ""),
                "bultos": int(e["bultos"] or 1),
                "estado_envio": str(e["estado_envio"]),
                "despachado_at": str(e["despachado_at"] or ""),
                "despachado_por": str(e["despachado_por"] or ""),
                "entregado_at": str(e["entregado_at"] or ""),
                "entregado_por": str(e["entregado_por"] or ""),
                "demora_motivo": str(e["demora_motivo"] or ""),
                "demora_estimada_at": str(e["demora_estimada_at"] or ""),
                "demora_registrada_at": str(e["demora_registrada_at"] or ""),
                "demora_por": str(e["demora_por"] or ""),
                "created_at": str(e["created_at"] or ""),
                "items": por_envio.get(int(e["id"]), []),
            }
            for e in envios
        ]

    def crear_envio_parcial(
        self,
        pedido_id: int,
        items_cantidades: list[tuple[int, int]],
        *,
        bultos: int = 1,
        logistica: str = "",
        numero_guia: str = "",
        estado_inicial: str = "armado",
        usuario: str = "Sistema",
        rol: str = "",
    ) -> dict[str, Any]:
        """Crea un envío físico parcial (`pedido_envios`) validando saldo de cada línea en `BEGIN IMMEDIATE`."""
        if not items_cantidades:
            raise OrderValidationError("Debes incluir al menos una línea en el envío parcial.")
        if int(bultos) < 1:
            raise OrderValidationError("La cantidad de bultos debe ser al menos 1.")
        if estado_inicial not in ("pendiente", "armado"):
            raise OrderValidationError(f"Estado inicial de envío inválido: '{estado_inicial}'.")

        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            ped = connection.execute(
                "SELECT id, nota_pedido, logistica, estado, estado_despacho, estado_ciclo FROM pedidos WHERE id = ?",
                (int(pedido_id),),
            ).fetchone()
            if ped is None:
                raise OrderStoreError(f"No se encontró el pedido #{pedido_id}.")
            ciclo = derivar_estado_ciclo(ped["estado"], ped["estado_despacho"], ped["estado_ciclo"])
            if ciclo in ("anulado", "devuelto", "entregado"):
                raise OrderValidationError(f"No se pueden crear envíos sobre un pedido en estado '{ciclo}'.")

            num_row = connection.execute(
                "SELECT COALESCE(MAX(numero_envio), 0) AS max_num FROM pedido_envios WHERE pedido_id = ?",
                (int(pedido_id),),
            ).fetchone()
            numero_envio = int(num_row["max_num"] or 0) + 1
            log_final = (logistica or ped["logistica"] or "").strip()

            items_consolidados: dict[int, int] = {}
            for item_id_raw, cant_raw in items_cantidades:
                item_id = int(item_id_raw)
                cant = int(cant_raw)
                if cant < 1:
                    raise OrderValidationError("La cantidad por línea en un envío debe ser mayor a 0.")
                items_consolidados[item_id] = items_consolidados.get(item_id, 0) + cant

            validados: list[tuple[int, str, int, int, int, int, int]] = []
            for item_id, cant in items_consolidados.items():
                ln = connection.execute(
                    """
                    SELECT id, codigo,
                           CASE WHEN cantidad_solicitada > 0 THEN cantidad_solicitada ELSE cantidad END AS sol,
                           cantidad_asignada, cantidad_despachada, cantidad_cancelada
                    FROM pedido_items
                    WHERE id = ? AND pedido_id = ?
                    """,
                    (item_id, int(pedido_id)),
                ).fetchone()
                if ln is None:
                    raise OrderStoreError(f"La línea #{item_id} no pertenece al pedido #{pedido_id}.")
                sol = int(ln["sol"])
                asig = int(ln["cantidad_asignada"] or 0)
                desp = int(ln["cantidad_despachada"] or 0)
                canc = int(ln["cantidad_cancelada"] or 0)
                saldo = sol - canc - asig
                if cant > saldo:
                    raise OrderValidationError(
                        f"Saldo insuficiente para SKU '{ln['codigo']}': solicitado {cant}, disponible para asignar {saldo}."
                    )
                validados.append((item_id, str(ln["codigo"]), cant, sol, asig + cant, desp, canc))

            cur = connection.execute(
                """
                INSERT INTO pedido_envios (pedido_id, numero_envio, logistica, numero_guia, bultos, estado_envio)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (int(pedido_id), numero_envio, log_final, (numero_guia or "").strip(), int(bultos), estado_inicial),
            )
            envio_id = int(cur.lastrowid)

            for item_id, codigo, cant, sol, nueva_asig, desp, canc in validados:
                connection.execute(
                    "INSERT INTO pedido_envio_items (envio_id, pedido_item_id, codigo, cantidad) VALUES (?, ?, ?, ?)",
                    (envio_id, item_id, codigo, cant),
                )
                est_ln = calcular_estado_linea(sol, nueva_asig, desp, canc)
                connection.execute(
                    "UPDATE pedido_items SET cantidad_asignada = ?, estado_linea = ? WHERE id = ?",
                    (nueva_asig, est_ln, item_id),
                )

            nota = str(ped["nota_pedido"])
            registrar_evento_pedido_en_tx(
                connection,
                pedido_id=int(pedido_id),
                nota_pedido=nota,
                tipo_evento="ENVIO_PARCIAL_CREADO",
                estado_anterior=ciclo,
                estado_nuevo=ciclo,
                usuario=usuario,
                rol=rol,
                motivo=f"Envío #{numero_envio} ({bultos} bulto(s), guía '{numero_guia or '-'}')",
            )
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion="CREAR_ENVIO_PARCIAL",
                detalle=f"Pedido #{nota}: Envío #{numero_envio} creado con {sum(v[2] for v in validados)} un.",
            )

        envios = [e for e in self.listar_envios_pedido(pedido_id) if e["id"] == envio_id]
        return envios[0]

    def avanzar_estado_envio(
        self,
        envio_id: int,
        nuevo_estado: str,
        *,
        usuario: str = "Sistema",
        rol: str = "",
    ) -> dict[str, Any]:
        """Avanza el estado de un envío físico y recalcula automáticamente el estado OMS del pedido padre."""
        destino = (nuevo_estado or "").strip().lower()
        if destino not in ESTADOS_ENVIO:
            raise OrderValidationError(f"Estado de envío inválido: '{nuevo_estado}'.")

        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            env = connection.execute("SELECT * FROM pedido_envios WHERE id = ?", (int(envio_id),)).fetchone()
            if env is None:
                raise OrderStoreError(f"No se encontró el envío #{envio_id}.")
            if (rol or "").strip().lower() == "despachador":
                row_ped = connection.execute(
                    "SELECT nota_pedido, logistica FROM pedidos WHERE id = ?",
                    (int(env["pedido_id"]),),
                ).fetchone()
                log_eval = str(env["logistica"] or (row_ped["logistica"] if row_ped else "") or "")
                if es_logistica_cadete(log_eval):
                    nota_ped = str(row_ped["nota_pedido"] if row_ped else env["pedido_id"])
                    registrar_auditoria_en_tx(
                        connection,
                        usuario=usuario,
                        accion="ACCESO_DESPACHO_DENEGADO",
                        detalle=(
                            f"Despachador intentó avanzar envío #{env['numero_envio']} del remito {nota_ped} "
                            f"(logística '{log_eval}', exclusiva de Cadete)."
                        ),
                    )
                    raise PermissionError(
                        f"El envío #{env['numero_envio']} corresponde a logística '{log_eval}' "
                        "(exclusiva del rol Cadete). El Despachador solo opera entregas en local."
                    )
            actual = str(env["estado_envio"])
            if destino not in _TRANSICIONES_ENVIO.get(actual, frozenset()):
                raise OrderValidationError(f"Transición de envío inválida: '{actual}' -> '{destino}'.")

            pedido_id = int(env["pedido_id"])
            items_env = connection.execute(
                "SELECT pedido_item_id, codigo, cantidad FROM pedido_envio_items WHERE envio_id = ?",
                (int(envio_id),),
            ).fetchall()

            if destino == "despachado":
                connection.execute(
                    f"UPDATE pedido_envios SET estado_envio = 'despachado', despachado_at = {_AHORA_SQL}, despachado_por = ? WHERE id = ?",
                    (usuario, int(envio_id)),
                )
                for it in items_env:
                    ln = connection.execute(
                        """
                        SELECT CASE WHEN cantidad_solicitada > 0 THEN cantidad_solicitada ELSE cantidad END AS sol,
                               cantidad_asignada, cantidad_despachada, cantidad_cancelada
                        FROM pedido_items WHERE id = ?
                        """,
                        (int(it["pedido_item_id"]),),
                    ).fetchone()
                    if ln:
                        n_desp = int(ln["cantidad_despachada"] or 0) + int(it["cantidad"])
                        est_ln = calcular_estado_linea(
                            int(ln["sol"]), int(ln["cantidad_asignada"] or 0), n_desp, int(ln["cantidad_cancelada"] or 0)
                        )
                        connection.execute(
                            "UPDATE pedido_items SET cantidad_despachada = ?, estado_linea = ? WHERE id = ?",
                            (n_desp, est_ln, int(it["pedido_item_id"])),
                        )
            elif destino == "entregado":
                connection.execute(
                    f"UPDATE pedido_envios "
                    f"SET estado_envio = 'entregado', entregado_at = {_AHORA_SQL}, entregado_por = ?, "
                    f"demora_motivo = '', demora_estimada_at = '', demora_registrada_at = '', demora_por = '' "
                    f"WHERE id = ?",
                    (usuario, int(envio_id)),
                )
            elif destino == "cancelado":
                connection.execute(
                    "UPDATE pedido_envios SET estado_envio = 'cancelado' WHERE id = ?",
                    (int(envio_id),),
                )
                for it in items_env:
                    ln = connection.execute(
                        """
                        SELECT CASE WHEN cantidad_solicitada > 0 THEN cantidad_solicitada ELSE cantidad END AS sol,
                               cantidad_asignada, cantidad_despachada, cantidad_cancelada
                        FROM pedido_items WHERE id = ?
                        """,
                        (int(it["pedido_item_id"]),),
                    ).fetchone()
                    if ln:
                        n_asig = max(0, int(ln["cantidad_asignada"] or 0) - int(it["cantidad"]))
                        est_ln = calcular_estado_linea(
                            int(ln["sol"]), n_asig, int(ln["cantidad_despachada"] or 0), int(ln["cantidad_cancelada"] or 0)
                        )
                        connection.execute(
                            "UPDATE pedido_items SET cantidad_asignada = ?, estado_linea = ? WHERE id = ?",
                            (n_asig, est_ln, int(it["pedido_item_id"])),
                        )
            else:
                connection.execute(
                    "UPDATE pedido_envios SET estado_envio = ? WHERE id = ?",
                    (destino, int(envio_id)),
                )

            nuevo_ciclo = recalcular_estado_pedido_en_tx(
                connection,
                pedido_id,
                usuario=usuario,
                rol=rol,
                motivo=f"Envío #{env['numero_envio']}: {actual} → {destino}",
            )
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion="ESTADO_ENVIO_PARCIAL",
                detalle=f"Pedido ID {pedido_id} · Envío #{env['numero_envio']}: {actual} → {destino} (pedido: {nuevo_ciclo})",
            )

        envios = [e for e in self.listar_envios_pedido(pedido_id) if e["id"] == int(envio_id)]
        res = envios[0]
        res["pedido_estado_ciclo"] = nuevo_ciclo
        try:
            from ..webhook_manager import despachar_evento_webhook

            if destino == "despachado":
                despachar_evento_webhook(
                    "ENVIO_PARCIAL_DESPACHADO",
                    {
                        "pedido_id": pedido_id,
                        "envio_id": int(envio_id),
                        "numero_envio": int(res["numero_envio"]),
                        "bultos": int(res["bultos"]),
                        "numero_guia": str(res.get("numero_guia", "")),
                        "estado_pedido": nuevo_ciclo,
                        "usuario": usuario,
                    },
                )
            if nuevo_ciclo == "entregado":
                despachar_evento_webhook(
                    "PEDIDO_ENTREGADO",
                    {
                        "pedido_id": pedido_id,
                        "envio_id": int(envio_id),
                        "usuario": usuario,
                    },
                )
        except Exception as exc_wh:
            logger.warning("No se pudo despachar webhook OMS en envío #%s: %s", envio_id, exc_wh)
        return res

    def registrar_demora_logistica(
        self,
        envio_id: int,
        *,
        motivo: str,
        fecha_estimada: str,
        usuario: str,
        rol: str,
    ) -> dict[str, Any]:
        """Declara una demora logística informada sobre un envío `despachado`.

        No cambia el estado del envío: solo pospone la alerta hasta ``fecha_estimada``.
        Exige motivo (3-300 caracteres) y una fecha futura; registra evento y auditoría
        dentro de la misma transacción ``BEGIN IMMEDIATE``.
        """
        rol_norm = (rol or "").strip().lower()
        if rol_norm not in ("administrador", "logistica", "despachador"):
            raise OrderValidationError(
                "Solo Administrador, Logística o Despachador pueden declarar una demora logística."
            )
        motivo_limpio = (motivo or "").strip()
        if len(motivo_limpio) < 3:
            raise OrderValidationError("El motivo de la demora debe tener al menos 3 caracteres.")
        if len(motivo_limpio) > 300:
            raise OrderValidationError("El motivo de la demora no puede superar los 300 caracteres.")
        fecha_limpia = (fecha_estimada or "").strip()
        try:
            fecha_obj = date.fromisoformat(fecha_limpia[:10])
        except ValueError as exc:
            raise OrderValidationError(
                "La fecha estimada de entrega es inválida (formato esperado AAAA-MM-DD)."
            ) from exc
        if fecha_obj <= date.today():
            raise OrderValidationError("La fecha estimada de entrega debe ser posterior a hoy.")

        pedido_id = 0
        numero_envio = 1
        nota_pedido = ""
        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            env = connection.execute(
                "SELECT id, pedido_id, numero_envio, estado_envio FROM pedido_envios WHERE id = ?",
                (int(envio_id),),
            ).fetchone()
            if env is None:
                raise OrderStoreError(f"No se encontró el envío #{envio_id}.")
            estado = str(env["estado_envio"] or "").strip().lower()
            if estado != "despachado":
                raise OrderValidationError(
                    f"Solo se puede declarar demora sobre un envío despachado (estado actual: '{estado}')."
                )
            pedido_id = int(env["pedido_id"])
            numero_envio = int(env["numero_envio"] or 1)
            ped = connection.execute(
                "SELECT nota_pedido FROM pedidos WHERE id = ?",
                (pedido_id,),
            ).fetchone()
            nota_pedido = str(ped["nota_pedido"] or "") if ped else ""

            connection.execute(
                f"""
                UPDATE pedido_envios
                SET demora_motivo = ?, demora_estimada_at = ?,
                    demora_registrada_at = {_AHORA_SQL}, demora_por = ?
                WHERE id = ?
                """,
                (motivo_limpio, fecha_obj.isoformat(), usuario, int(envio_id)),
            )
            registrar_evento_pedido_en_tx(
                connection,
                pedido_id=pedido_id,
                nota_pedido=nota_pedido,
                tipo_evento="DEMORA_LOGISTICA_INFORMADA",
                estado_anterior="despachado",
                estado_nuevo="despachado",
                usuario=usuario,
                rol=rol_norm,
                motivo=f"Envío #{numero_envio}: {motivo_limpio} (nueva fecha {fecha_obj.isoformat()})",
            )
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion="REGISTRAR_DEMORA_LOGISTICA",
                detalle=(
                    f"Pedido #{nota_pedido} · Envío #{numero_envio}: demora informada "
                    f"'{motivo_limpio}' hasta {fecha_obj.isoformat()}"
                ),
            )

        envios = [e for e in self.listar_envios_pedido(pedido_id) if e["id"] == int(envio_id)]
        return envios[0] if envios else {"id": int(envio_id), "pedido_id": pedido_id}

    def cancelar_linea_pedido(
        self,
        pedido_id: int,
        pedido_item_id: int,
        cantidad_cancelar: int,
        *,
        motivo: str,
        usuario: str = "Sistema",
        rol: str = "operador",
        stock_mgr: Any = None,
        product_store: Any = None,
    ) -> dict[str, Any]:
        """Cancela parcial o totalmente unidades no despachadas de una línea con restitución exacta."""
        rol_norm = (rol or "").strip().lower()
        if rol_norm not in ("operador", "administrador"):
            raise OrderValidationError("Solo Operador o Administrador pueden cancelar líneas de pedido.")
        motivo_limpio = (motivo or "").strip()
        if not motivo_limpio:
            raise OrderValidationError("Debes indicar un motivo obligatorio para la cancelación parcial.")
        cant = int(cantidad_cancelar)
        if cant < 1:
            raise OrderValidationError("La cantidad a cancelar debe ser al menos 1.")

        sku = ""
        nota_pedido = ""
        unidades_a_restituir_fisico = 0
        es_reservado = False

        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            ped = connection.execute(
                "SELECT nota_pedido, estado, estado_despacho, estado_ciclo FROM pedidos WHERE id = ?",
                (int(pedido_id),),
            ).fetchone()
            if ped is None:
                raise OrderStoreError(f"No se encontró el pedido #{pedido_id}.")
            ciclo = derivar_estado_ciclo(ped["estado"], ped["estado_despacho"], ped["estado_ciclo"])
            if ciclo in ("anulado", "devuelto", "entregado"):
                raise OrderValidationError(f"No se pueden cancelar líneas de un pedido en estado '{ciclo}'.")

            ln = connection.execute(
                """
                SELECT id, codigo,
                       CASE WHEN cantidad_solicitada > 0 THEN cantidad_solicitada ELSE cantidad END AS sol,
                       cantidad_asignada, cantidad_despachada, cantidad_cancelada
                FROM pedido_items
                WHERE id = ? AND pedido_id = ?
                """,
                (int(pedido_item_id), int(pedido_id)),
            ).fetchone()
            if ln is None:
                raise OrderStoreError(f"No se encontró la línea #{pedido_item_id} en el pedido #{pedido_id}.")

            sol = int(ln["sol"])
            asig = int(ln["cantidad_asignada"] or 0)
            desp = int(ln["cantidad_despachada"] or 0)
            canc = int(ln["cantidad_cancelada"] or 0)
            comprometido_envios_abiertos = max(0, asig - desp)
            cancelable = max(0, sol - canc - max(desp, asig))
            if cant > cancelable:
                detalle_envios = (
                    f" y {comprometido_envios_abiertos} asignada(s) en envíos parciales abiertos"
                    if comprometido_envios_abiertos > 0
                    else ""
                )
                raise OrderValidationError(
                    f"No se pueden cancelar {cant} un. de '{ln['codigo']}': solo hay {cancelable} unidad(es) libres sin despachar "
                    f"({desp} ya despachada(s){detalle_envios}; para mercadería despachada usa devolución RMA 'devuelto')."
                )

            sku = str(ln["codigo"])
            nota_pedido = str(ped["nota_pedido"])
            es_reservado = ciclo == "reservado"

            # 1. Descontar primero de backorders pendientes de esta línea (no descontaron stock físico)
            bo_reducido = 0
            bo_rows = connection.execute(
                """
                SELECT id, cantidad_pendiente, cantidad_asignada
                FROM pedido_backorders
                WHERE pedido_item_id = ? AND estado IN ('pendiente', 'parcialmente_asignado')
                ORDER BY id ASC
                """,
                (int(pedido_item_id),),
            ).fetchall()
            restante = cant
            for bo in bo_rows:
                if restante <= 0:
                    break
                pend_bo = int(bo["cantidad_pendiente"] or 0)
                tomar = min(pend_bo, restante)
                nuevo_pend = pend_bo - tomar
                nuevo_est_bo = "cancelado" if nuevo_pend == 0 and int(bo["cantidad_asignada"] or 0) == 0 else (
                    "asignado" if nuevo_pend == 0 else "parcialmente_asignado"
                )
                connection.execute(
                    f"UPDATE pedido_backorders SET cantidad_pendiente = ?, estado = ?, updated_at = {_AHORA_SQL} WHERE id = ?",
                    (nuevo_pend, nuevo_est_bo, int(bo["id"])),
                )
                bo_reducido += tomar
                restante -= tomar

            unidades_a_restituir_fisico = restante if not es_reservado else 0

            nueva_canc = canc + cant
            nueva_asig = min(asig, max(0, sol - nueva_canc))
            nueva_cant_activa = max(0, sol - nueva_canc)
            est_ln = calcular_estado_linea(sol, nueva_asig, desp, nueva_canc)
            connection.execute(
                """
                UPDATE pedido_items
                SET cantidad = ?, cantidad_asignada = ?, cantidad_cancelada = ?, estado_linea = ?
                WHERE id = ?
                """,
                (nueva_cant_activa, nueva_asig, nueva_canc, est_ln, int(pedido_item_id)),
            )

            registrar_evento_pedido_en_tx(
                connection,
                pedido_id=int(pedido_id),
                nota_pedido=nota_pedido,
                tipo_evento="CANCELACION_PARCIAL",
                estado_anterior=ciclo,
                estado_nuevo=ciclo,
                usuario=usuario,
                rol=rol_norm,
                motivo=f"SKU {sku} (-{cant} un.): {motivo_limpio}",
            )
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion="CANCELAR_LINEA_PEDIDO",
                detalle=f"Pedido #{nota_pedido} · SKU {sku} cancelado -{cant} un. (bo: {bo_reducido}). Motivo: {motivo_limpio}",
            )
            nuevo_ciclo = recalcular_estado_pedido_en_tx(
                connection,
                pedido_id,
                usuario=usuario,
                rol=rol_norm,
                motivo=f"Cancelación parcial SKU {sku} (-{cant} un.)",
            )

        # Restitución exacta fuera del lock de pedidos (con cola de compensación si falla)
        stock_restituido = restituir_stock_cancelacion_parcial(
            self._connect,
            nota_pedido=nota_pedido,
            sku=sku,
            unidades_fisicas=unidades_a_restituir_fisico,
            restante_no_bo=restante,
            es_reservado=es_reservado,
            cantidad_total_cancelada=cant,
            motivo=motivo_limpio,
            usuario=usuario,
            stock_mgr=stock_mgr,
            product_store=product_store,
        )

        return {
            "pedido_id": int(pedido_id),
            "pedido_item_id": int(pedido_item_id),
            "codigo": sku,
            "cantidad_cancelada": cant,
            "backorder_reducido": bo_reducido,
            "stock_restituido": stock_restituido,
            "pedido_estado_ciclo": nuevo_ciclo,
        }


__all__ = [
    "ESTADOS_ENVIO",
    "FulfillmentRepository",
    "calcular_estado_linea",
    "recalcular_estado_pedido_en_tx",
]

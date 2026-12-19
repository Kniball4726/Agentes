"""Repositorio desacoplado para máquina de estados de despacho y seguimiento por código/remito."""

from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import OrderStoreError
from .dispatch_envio_qr import registrar_escaneo_bulto_envio_en_tx
from .dispatch_qr import (
    construir_respuesta_escaneo,
    extraer_datos_qr_despacho as _extraer_datos_qr_despacho,
    extraer_remito_de_codigo as _extraer_remito_de_codigo,
)
from .models import (
    ESTADOS_DESPACHO,
    LOGISTICAS_CADETE,
    _COLUMNAS_DESPACHO,
    Pedido,
    es_logistica_cadete,
)
from .order_events_repo import registrar_auditoria_en_tx, registrar_evento_pedido_en_tx
from .protocols import AuditLogFn, MapPedidoFn, OrderConnectFn
from .state_machine import derivar_estado_ciclo, validar_transicion_oms

_COLUMNAS_SELECT_PEDIDO = (
    "id, nota_pedido, numero_pedido, cliente, bultos, logistica, armador, "
    "tipo_archivo, nombre_archivo, agregado, articulos_descontados, "
    "resumen_items, created_at, estado, fecha_retiro, archivo_descuento, "
    f"cierre_id, cierre_mercado_id, archivo_hash, canal, estado_ciclo, {_COLUMNAS_DESPACHO}"
)

_AHORA_SQL = "strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime')"
logger = logging.getLogger("stockagent.orders.dispatch")


class DispatchRepository:
    """Repositorio que gestiona transiciones de estado de despacho (`armado` -> `despachado` -> `entregado`)."""

    def __init__(
        self,
        connect_fn: OrderConnectFn,
        map_pedido_fn: MapPedidoFn,
        audit_fn: AuditLogFn,
    ) -> None:
        self._connect = connect_fn
        self._map_pedido = map_pedido_fn
        self._audit = audit_fn

    @staticmethod
    def extraer_remito_de_codigo(texto: str) -> str:
        """Extrae el número de remito de un payload QR o texto escaneado."""
        return _extraer_remito_de_codigo(texto)

    @staticmethod
    def extraer_datos_qr_despacho(texto: str) -> dict[str, Any]:
        """Extrae remito, índice de bulto y total de bultos de un código QR de rótulo o texto plano."""
        return _extraer_datos_qr_despacho(texto)

    @staticmethod
    def _respuesta_escaneo(**kwargs: Any) -> dict[str, Any]:
        return construir_respuesta_escaneo(**kwargs)

    def _obtener_pedido_por_id_en_conn(self, connection: Any, pedido_id: int) -> Pedido:
        fila = connection.execute(
            f"SELECT {_COLUMNAS_SELECT_PEDIDO} FROM pedidos WHERE id = ?",
            (pedido_id,),
        ).fetchone()
        return self._map_pedido(fila)

    def _marcar_despachado_en_tx(self, connection: Any, pedido_id: int, usuario: str) -> Pedido:
        connection.execute(
            f"UPDATE pedidos SET estado_despacho = 'despachado', estado_ciclo = 'despachado', despachado_at = {_AHORA_SQL}, "
            "despachado_por = ?, entregado_at = '', entregado_por = '' WHERE id = ?",
            (usuario, pedido_id),
        )
        return self._obtener_pedido_por_id_en_conn(connection, pedido_id)

    def listar_pedidos_por_estado_despacho(
        self,
        estados: tuple[str, ...] | None = None,
        limit: int = 200,
    ) -> list[Pedido]:
        """Lista pedidos no anulados filtrados por estado de despacho."""
        limite_seguro = max(1, min(int(limit or 200), 1000))
        with self._connect() as connection:
            if estados:
                est_validos = [e.strip().lower() for e in estados if e and e.strip().lower() in ESTADOS_DESPACHO]
                if not est_validos:
                    return []
                placeholders = ", ".join("?" for _ in est_validos)
                orden = (
                    "ORDER BY CASE WHEN despachado_at != '' THEN despachado_at ELSE created_at END DESC, id DESC"
                    if "armado" not in est_validos
                    else "ORDER BY id DESC"
                )
                rows = connection.execute(
                    f"SELECT {_COLUMNAS_SELECT_PEDIDO} FROM pedidos "
                    f"WHERE estado != 'anulado' AND LOWER(COALESCE(estado_despacho, 'armado')) IN ({placeholders}) "
                    f"{orden} LIMIT ?",
                    (*est_validos, limite_seguro),
                ).fetchall()
            else:
                rows = connection.execute(
                    f"SELECT {_COLUMNAS_SELECT_PEDIDO} FROM pedidos "
                    "WHERE estado != 'anulado' ORDER BY id DESC LIMIT ?",
                    (limite_seguro,),
                ).fetchall()
        return [self._map_pedido(r) for r in rows]

    def obtener_bultos_escaneados(self, pedido_id: int) -> list[int]:
        """Devuelve la lista ordenada de números de bulto ya escaneados para un pedido."""
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT bulto_num FROM despacho_bultos_escaneados WHERE pedido_id = ? ORDER BY bulto_num ASC",
                (pedido_id,),
            ).fetchall()
        return [int(r["bulto_num"]) for r in rows]

    def obtener_mapa_bultos_escaneados(self, pedido_ids: list[int]) -> dict[int, list[int]]:
        """Devuelve `{pedido_id: [bultos_escaneados]}` en una sola consulta SQL."""
        ids_limpios = [int(pid) for pid in pedido_ids if pid is not None]
        if not ids_limpios:
            return {}
        placeholders = ", ".join("?" for _ in ids_limpios)
        resultado: dict[int, list[int]] = {pid: [] for pid in ids_limpios}
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT pedido_id, bulto_num FROM despacho_bultos_escaneados "
                f"WHERE pedido_id IN ({placeholders}) ORDER BY pedido_id ASC, bulto_num ASC",
                tuple(ids_limpios),
            ).fetchall()
        for r in rows:
            resultado.setdefault(int(r["pedido_id"]), []).append(int(r["bulto_num"]))
        return resultado

    def buscar_pedido_por_nota(self, nota_pedido: str) -> Pedido | None:
        """Busca un pedido por su nota/remito sin distinguir mayúsculas."""
        nota = (nota_pedido or "").strip()
        if not nota:
            return None
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT {_COLUMNAS_SELECT_PEDIDO} FROM pedidos WHERE nota_pedido = ? COLLATE NOCASE LIMIT 1",
                (nota,),
            ).fetchone()
        return self._map_pedido(row) if row is not None else None

    def actualizar_estado_despacho(
        self,
        pedido_id: int,
        nuevo_estado: str,
        usuario: str = "Sistema",
        permitir_retroceso: bool = False,
        rol: str = "",
        motivo: str = "",
    ) -> Pedido:
        """Valida con la máquina OMS y actualiza estado + evento + auditoría en la misma transacción."""
        if nuevo_estado not in ESTADOS_DESPACHO:
            raise ValueError(f"Estado de despacho inválido: {nuevo_estado}")

        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT nota_pedido, logistica, estado, estado_despacho, estado_ciclo FROM pedidos WHERE id = ?",
                (pedido_id,),
            ).fetchone()
            if row is None:
                raise OrderStoreError("No se encontró el pedido.")
            if (rol or "").strip().lower() == "despachador" and es_logistica_cadete(row["logistica"]):
                registrar_auditoria_en_tx(
                    connection,
                    usuario=usuario,
                    accion="ACCESO_DESPACHO_DENEGADO",
                    detalle=(
                        f"Despachador intentó cambiar estado del remito {row['nota_pedido']} "
                        f"(logística '{row['logistica']}', exclusiva de Cadete)."
                    ),
                )
                permitidas = " / ".join(LOGISTICAS_CADETE)
                raise PermissionError(
                    f"Los pedidos con logística {permitidas} son exclusivos del rol Cadete; "
                    "el Despachador solo puede operar entregas en local."
                )
            if row["estado"] == "anulado":
                raise OrderStoreError("El pedido está anulado y no admite cambios de estado.")

            actual = row["estado_despacho"] or "armado"
            ciclo_actual = derivar_estado_ciclo(row["estado"], actual, row["estado_ciclo"] or "")
            if ciclo_actual == "devuelto":
                raise OrderStoreError("El pedido figura como 'devuelto' y no admite cambios de despacho.")
            if ciclo_actual == "reservado" and nuevo_estado == "despachado":
                # Permitir despacho directo consolidando la transición en auditoría
                pass
            else:
                validar_transicion_oms(
                    ciclo_actual,
                    nuevo_estado,
                    rol=rol,
                    permitir_retroceso=permitir_retroceso,
                    motivo=motivo,
                )

            if nuevo_estado == "despachado":
                self._marcar_despachado_en_tx(connection, pedido_id, usuario)
            elif nuevo_estado == "entregado":
                connection.execute(
                    f"UPDATE pedidos SET estado_despacho = ?, estado_ciclo = ?, entregado_at = {_AHORA_SQL}, entregado_por = ? WHERE id = ?",
                    (nuevo_estado, nuevo_estado, usuario, pedido_id),
                )
            else:
                connection.execute(
                    "UPDATE pedidos SET estado_despacho = ?, estado_ciclo = ?, despachado_at = '', despachado_por = '', "
                    "entregado_at = '', entregado_por = '' WHERE id = ?",
                    (nuevo_estado, nuevo_estado, pedido_id),
                )
                connection.execute(
                    "DELETE FROM despacho_bultos_escaneados WHERE pedido_id = ?",
                    (pedido_id,),
                )
            remito = str(row["nota_pedido"])
            detalle_audit = f"Remito {remito}: {ciclo_actual} → {nuevo_estado}" + (
                f" ({motivo.strip()})" if motivo.strip() else ""
            )
            registrar_evento_pedido_en_tx(
                connection,
                pedido_id=int(pedido_id),
                nota_pedido=remito,
                tipo_evento="ESTADO_DESPACHO",
                estado_anterior=ciclo_actual,
                estado_nuevo=nuevo_estado,
                usuario=usuario,
                rol=rol,
                motivo=motivo.strip(),
            )
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion="ESTADO_DESPACHO",
                detalle=detalle_audit,
            )
            pedido_actualizado = self._obtener_pedido_por_id_en_conn(connection, pedido_id)

        if nuevo_estado == "entregado":
            try:
                from ..webhook_manager import despachar_evento_webhook

                despachar_evento_webhook(
                    "PEDIDO_ENTREGADO",
                    {
                        "pedido_id": pedido_actualizado.id,
                        "nota_pedido": pedido_actualizado.nota_pedido,
                        "cliente": pedido_actualizado.cliente,
                        "usuario": usuario,
                    },
                )
            except Exception as exc_wh:
                logger.warning("No se pudo despachar webhook PEDIDO_ENTREGADO para #%s: %s", pedido_id, exc_wh)
        return pedido_actualizado

    def avanzar_estado_lote(
        self,
        pedido_ids: list[int],
        nuevo_estado: str,
        usuario: str = "Operador",
        permitir_retroceso: bool = False,
    ) -> int:
        """Actualiza por lote el estado de despacho de múltiples pedidos válidos."""
        if not pedido_ids:
            return 0
        nuevo = nuevo_estado.strip().lower()
        if nuevo not in ESTADOS_DESPACHO:
            raise OrderStoreError(f"Estado de despacho inválido: '{nuevo_estado}'")
        actualizados = 0
        for pid in pedido_ids:
            try:
                self.actualizar_estado_despacho(
                    pid, nuevo, usuario=usuario, permitir_retroceso=permitir_retroceso
                )
                actualizados += 1
            except Exception as exc:
                logger.warning("No se pudo actualizar estado de despacho del pedido %s a '%s': %s", pid, nuevo, exc)
                continue
        return actualizados

    def avanzar_estado_por_codigo(
        self,
        codigo: str = "",
        usuario: str = "Sistema",
        *,
        codigo_qr_o_remito: str = "",
        nuevo_estado: str | None = None,
        permitir_retroceso: bool = False,
    ) -> tuple[bool, str, Pedido | None]:
        """Avanza el estado de un pedido buscado por texto QR o número de remito."""
        raw = codigo or codigo_qr_o_remito
        remito = self.extraer_remito_de_codigo(raw)
        pedido = self.buscar_pedido_por_nota(remito)
        if pedido is None:
            return False, f"No se encontró ningún pedido con el remito '{remito}'.", None
        if pedido.estado == "anulado":
            return False, f"El pedido {pedido.nota_pedido} se encuentra ANULADO.", pedido
        if nuevo_estado:
            destino = nuevo_estado.strip().lower()
        else:
            idx = ESTADOS_DESPACHO.index(pedido.estado_despacho)
            if idx >= len(ESTADOS_DESPACHO) - 1:
                return False, f"El pedido {pedido.nota_pedido} ya figura como ENTREGADO.", pedido
            destino = ESTADOS_DESPACHO[idx + 1]
        try:
            actualizado = self.actualizar_estado_despacho(
                pedido.id, destino, usuario=usuario, permitir_retroceso=permitir_retroceso
            )
            return (
                True,
                f"Remito #{actualizado.nota_pedido} ({actualizado.cliente}) → {actualizado.estado_despacho.upper()}",
                actualizado,
            )
        except Exception as e:
            return False, str(e), pedido

    def _validar_escaneo_en_tx(
        self,
        connection: Any,
        remito: str,
        bulto_num: int | None,
        total_qr: int | None,
    ) -> tuple[Pedido | None, int | None, int, list[int], dict[str, Any] | None]:
        """Valida existencia, estado y consistencia de bulto dentro de la transacción de escaneo."""
        row = connection.execute(
            f"SELECT {_COLUMNAS_SELECT_PEDIDO} FROM pedidos WHERE nota_pedido = ? COLLATE NOCASE LIMIT 1",
            (remito,),
        ).fetchone()
        if row is None:
            return None, None, 0, [], construir_respuesta_escaneo(
                ok=False,
                mensaje=f"No se encontró ningún pedido con el remito '{remito}'.",
            )

        pedido = self._map_pedido(row)
        if pedido.estado == "anulado":
            return None, None, 0, [], construir_respuesta_escaneo(
                ok=False,
                pedido=pedido,
                bultos_esperados=pedido.bultos,
                mensaje=f"El pedido #{pedido.nota_pedido} está ANULADO y no puede despacharse.",
            )

        if pedido.estado_despacho != "armado":
            return None, None, 0, [], construir_respuesta_escaneo(
                ok=False,
                duplicado=True,
                pedido=pedido,
                bultos_escaneados=list(range(1, pedido.bultos + 1)),
                bultos_esperados=pedido.bultos,
                mensaje=f"El pedido #{pedido.nota_pedido} ({pedido.cliente}) ya figura como '{pedido.estado_despacho.upper()}'.",
            )

        esperados = max(1, int(pedido.bultos or 1))
        escaneados = [
            int(r["bulto_num"])
            for r in connection.execute(
                "SELECT bulto_num FROM despacho_bultos_escaneados WHERE pedido_id = ? ORDER BY bulto_num ASC",
                (pedido.id,),
            ).fetchall()
        ]

        if bulto_num is None:
            if esperados > 1:
                return None, None, 0, [], construir_respuesta_escaneo(
                    ok=True,
                    requiere_confirmacion_bultos=True,
                    pedido=pedido,
                    bultos_escaneados=escaneados,
                    bultos_esperados=esperados,
                    mensaje=(
                        f"Remito #{pedido.nota_pedido} ({pedido.cliente}) tiene {esperados} bultos "
                        f"({len(escaneados)}/{esperados} verificados). Escanee el QR de cada bulto o despache manualmente."
                    ),
                )
            bulto_num = 1

        if total_qr is not None and total_qr != esperados:
            return None, None, 0, [], construir_respuesta_escaneo(
                ok=False,
                pedido=pedido,
                bultos_escaneados=escaneados,
                bultos_esperados=esperados,
                mensaje=(
                    f"El rótulo indica {total_qr} bulto(s), pero el pedido #{pedido.nota_pedido} "
                    f"registra {esperados} bulto(s). Verifique los rótulos o despache manualmente."
                ),
            )

        if bulto_num < 1 or bulto_num > esperados:
            return None, None, 0, [], construir_respuesta_escaneo(
                ok=False,
                pedido=pedido,
                bultos_escaneados=escaneados,
                bultos_esperados=esperados,
                mensaje=(
                    f"Número de bulto inválido ({bulto_num}) para el remito #{pedido.nota_pedido} "
                    f"(esperados: 1..{esperados})."
                ),
            )

        if bulto_num in escaneados:
            return None, None, 0, [], construir_respuesta_escaneo(
                ok=False,
                duplicado=True,
                pedido=pedido,
                bultos_escaneados=escaneados,
                bultos_esperados=esperados,
                mensaje=(
                    f"El bulto {bulto_num}/{esperados} del remito #{pedido.nota_pedido} ya fue escaneado "
                    f"({len(escaneados)}/{esperados} verificados)."
                ),
            )

        return pedido, bulto_num, esperados, escaneados, None

    def registrar_escaneo_bulto_despacho(
        self,
        codigo_qr_o_remito: str,
        usuario: str = "Despachador",
        rol: str = "",
    ) -> dict[str, Any]:
        """Procesa el escaneo QR/pistola de un bulto y pasa el pedido de `armado` → `despachado` al completar los bultos."""
        datos = self.extraer_datos_qr_despacho(codigo_qr_o_remito)
        remito = str(datos["remito"] or "").strip()
        if not remito:
            return construir_respuesta_escaneo(
                ok=False,
                mensaje="Código vacío. Escanee el QR del rótulo o ingrese un número de remito.",
            )

        rol_norm = (rol or "").strip().lower()
        if rol_norm == "despachador":
            pedido_pre = self.buscar_pedido_por_nota(remito)
            if pedido_pre is not None and es_logistica_cadete(pedido_pre.logistica):
                with self._connect() as conn_aud, conn_aud:
                    registrar_auditoria_en_tx(
                        conn_aud,
                        usuario=usuario,
                        accion="ACCESO_DESPACHO_DENEGADO",
                        detalle=(
                            f"Despachador intentó escanear remito {pedido_pre.nota_pedido} "
                            f"(logística '{pedido_pre.logistica}', exclusiva de Cadete)."
                        ),
                    )
                resp_den = construir_respuesta_escaneo(
                    ok=False,
                    pedido=pedido_pre,
                    bultos_esperados=pedido_pre.bultos,
                    mensaje=(
                        f"Acceso denegado (SoD): el remito #{pedido_pre.nota_pedido} tiene logística "
                        f"'{pedido_pre.logistica}' (exclusiva del rol Cadete). El Despachador solo entrega en local."
                    ),
                )
                resp_den["denegado_sod"] = True
                return resp_den

        envio_num = datos.get("envio_num")
        if envio_num is not None:
            with self._connect() as connection, connection:
                connection.execute("BEGIN IMMEDIATE")
                resp_env, payload_wh = registrar_escaneo_bulto_envio_en_tx(
                    connection,
                    columnas_select_pedido=_COLUMNAS_SELECT_PEDIDO,
                    map_pedido_fn=self._map_pedido,
                    remito=remito,
                    envio_num=int(envio_num),
                    bulto_num=datos["bulto_num"],
                    total_qr=datos["total_bultos"],
                    usuario=usuario,
                )
            if payload_wh is not None:
                try:
                    from ..webhook_manager import despachar_evento_webhook

                    despachar_evento_webhook("ENVIO_PARCIAL_DESPACHADO", payload_wh)
                except Exception as exc_wh:
                    logger.warning("No se pudo despachar webhook ENVIO_PARCIAL_DESPACHADO: %s", exc_wh)
            return resp_env

        auditoria_detalle = ""
        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            pedido, bulto_num, esperados, escaneados, error_resp = self._validar_escaneo_en_tx(
                connection, remito, datos["bulto_num"], datos["total_bultos"]
            )
            if error_resp is not None:
                return error_resp
            if pedido is None or bulto_num is None:
                raise OrderStoreError("Datos de escaneo incompletos tras validación.")

            connection.execute(
                f"""
                INSERT INTO despacho_bultos_escaneados (pedido_id, bulto_num, total_bultos, escaneado_por, escaneado_at)
                VALUES (?, ?, ?, ?, {_AHORA_SQL})
                """,
                (pedido.id, bulto_num, esperados, usuario),
            )
            escaneados.append(bulto_num)
            escaneados.sort()

            if len(escaneados) >= esperados:
                ciclo_prev = pedido.estado_ciclo or pedido.estado_despacho
                pedido_upd = self._marcar_despachado_en_tx(connection, pedido.id, usuario)
                auditoria_detalle = (
                    f"Remito {pedido.nota_pedido}: {ciclo_prev} → despachado "
                    f"(QR verificado: {len(escaneados)}/{esperados} bulto(s))"
                )
                registrar_evento_pedido_en_tx(
                    connection,
                    pedido_id=pedido.id,
                    nota_pedido=pedido.nota_pedido,
                    tipo_evento="DESPACHO_QR",
                    estado_anterior=ciclo_prev,
                    estado_nuevo="despachado",
                    usuario=usuario,
                    motivo=f"QR verificado ({len(escaneados)}/{esperados} bulto(s))",
                )
                registrar_auditoria_en_tx(
                    connection,
                    usuario=usuario,
                    accion="ESTADO_DESPACHO",
                    detalle=auditoria_detalle,
                )
            else:
                pedido_upd = pedido

        if auditoria_detalle:
            return construir_respuesta_escaneo(
                ok=True,
                completado=True,
                pedido=pedido_upd,
                bultos_escaneados=escaneados,
                bultos_esperados=esperados,
                mensaje=(
                    f"Remito #{pedido_upd.nota_pedido} ({pedido_upd.cliente}) → DESPACHADO "
                    f"({len(escaneados)}/{esperados} bulto(s) verificados)."
                ),
            )

        faltantes = esperados - len(escaneados)
        return construir_respuesta_escaneo(
            ok=True,
            pedido=pedido_upd,
            bultos_escaneados=escaneados,
            bultos_esperados=esperados,
            mensaje=(
                f"Bulto {bulto_num}/{esperados} verificado para remito #{pedido_upd.nota_pedido} "
                f"({pedido_upd.cliente}). Faltan {faltantes} bulto(s)."
            ),
        )

    def despachar_pedido_manual(
        self,
        pedido_id: int,
        cantidad_bultos: int,
        usuario: str = "Despachador",
        rol: str = "",
    ) -> tuple[bool, str, Pedido | None]:
        """Marca manualmente un pedido `armado` como `despachado` validando la cantidad exacta de bultos."""
        try:
            cant = int(cantidad_bultos)
        except (TypeError, ValueError):
            return False, "Ingrese una cantidad válida de bultos.", None
        if cant < 1:
            return False, "La cantidad de bultos debe ser al menos 1.", None

        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                f"SELECT {_COLUMNAS_SELECT_PEDIDO} FROM pedidos WHERE id = ?",
                (pedido_id,),
            ).fetchone()
            if row is None:
                return False, "No se encontró el pedido seleccionado.", None

            pedido = self._map_pedido(row)
            if (rol or "").strip().lower() == "despachador" and es_logistica_cadete(pedido.logistica):
                registrar_auditoria_en_tx(
                    connection,
                    usuario=usuario,
                    accion="ACCESO_DESPACHO_DENEGADO",
                    detalle=(
                        f"Despachador intentó despachar manualmente remito {pedido.nota_pedido} "
                        f"(logística '{pedido.logistica}', exclusiva de Cadete)."
                    ),
                )
                return (
                    False,
                    (
                        f"Acceso denegado (SoD): el remito #{pedido.nota_pedido} tiene logística "
                        f"'{pedido.logistica}' (exclusiva del rol Cadete). El Despachador solo entrega en local."
                    ),
                    pedido,
                )
            if pedido.estado == "anulado":
                return False, f"El pedido #{pedido.nota_pedido} está ANULADO y no puede despacharse.", pedido
            if pedido.estado_despacho != "armado":
                return (
                    False,
                    f"El pedido #{pedido.nota_pedido} ya figura como '{pedido.estado_despacho.upper()}'.",
                    pedido,
                )

            esperados = max(1, int(pedido.bultos or 1))
            if cant != esperados:
                return (
                    False,
                    f"Cantidad de bultos incorrecta: el remito #{pedido.nota_pedido} registra "
                    f"{esperados} bulto(s), pero se ingresaron {cant}.",
                    pedido,
                )

            for b_idx in range(1, esperados + 1):
                connection.execute(
                    f"""
                    INSERT OR IGNORE INTO despacho_bultos_escaneados
                        (pedido_id, bulto_num, total_bultos, escaneado_por, escaneado_at)
                    VALUES (?, ?, ?, ?, {_AHORA_SQL})
                    """,
                    (pedido.id, b_idx, esperados, usuario),
                )
            ciclo_prev = pedido.estado_ciclo or pedido.estado_despacho
            pedido_upd = self._marcar_despachado_en_tx(connection, pedido.id, usuario)
            registrar_evento_pedido_en_tx(
                connection,
                pedido_id=pedido.id,
                nota_pedido=pedido.nota_pedido,
                tipo_evento="DESPACHO_MANUAL",
                estado_anterior=ciclo_prev,
                estado_nuevo="despachado",
                usuario=usuario,
                motivo=f"Manual ({esperados}/{esperados} bulto(s) confirmados)",
            )
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion="ESTADO_DESPACHO",
                detalle=(
                    f"Remito {pedido_upd.nota_pedido}: {ciclo_prev} → despachado "
                    f"(manual, {esperados}/{esperados} bulto(s) confirmados)"
                ),
            )

        return (
            True,
            f"Remito #{pedido_upd.nota_pedido} ({pedido_upd.cliente}) → DESPACHADO "
            f"({esperados} bulto(s) confirmados).",
            pedido_upd,
        )

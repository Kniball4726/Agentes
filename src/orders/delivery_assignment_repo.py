"""Repositorio desacoplado de asignación de reparto a cadete, aceptación QR y entrega (Feature 028)."""

from __future__ import annotations

from typing import Any

from ..core.exceptions import OrderNotFoundError, OrderStoreError, OrderValidationError
from ..core.sanitize_utils import limpiar_texto_seguro
from ..integrations.maps_config_store import DEFAULT_RADIO_ENTREGA_METROS
from .delivery_geofence import evaluar_geofence_entrega
from .delivery_helpers import (
    ESTADOS_ASIGNACION_REPARTO,
    FMT_TS,
    UMBRAL_GPS_DESACTUALIZADO_SEG,
    ahora_dt,
    contar_en_reparto_en_tx,
    existe_tx_procesada,
    normalizar_timestamp_cliente,
    registrar_tx_procesada,
    row_a_item_asignacion,
    sincronizar_conteo_gps_en_tx,
)
from .delivery_tracking_repo import DeliveryTrackingRepository
from .dispatch_qr import extraer_remito_de_codigo
from .models import LOGISTICAS_CADETE, es_logistica_cadete
from .order_events_repo import registrar_auditoria_en_tx, registrar_evento_pedido_en_tx
from .protocols import OrderConnectFn


class DeliveryAssignmentRepository:
    """Gestiona asignación de pedidos a cadetes, aceptación en lote y entrega simple."""

    def __init__(self, connect_fn: OrderConnectFn) -> None:
        self._connect = connect_fn
        self._tracking = DeliveryTrackingRepository(connect_fn)

    def asignar_pedidos_a_cadete(
        self,
        *,
        pedido_ids: list[int],
        cadete_username: str,
        asignado_por: str,
        nota: str = "",
        rol_asignador: str = "logistica",
    ) -> dict[str, Any]:
        """Asigna o reasigna 1..N pedidos precargados (`Domicilio`/`Transporte`) a un `cadete` activo (exclusivo `logistica`)."""
        rol_norm = (rol_asignador or "").strip().lower()
        if rol_norm != "logistica":
            with self._connect() as conn_aud, conn_aud:
                registrar_auditoria_en_tx(
                    conn_aud,
                    usuario=asignado_por or "Desconocido",
                    accion="REPARTO_ACCESO_DENEGADO",
                    detalle=f"[{rol_norm or 'sin_rol'}] Intento de asignar pedidos a cadete '{cadete_username}' (exclusivo rol logistica).",
                )
            raise PermissionError(
                "Solo el rol 'logistica' puede asignar o reasignar pedidos a un cadete (SoD estricto)."
            )
        cadete = (cadete_username or "").strip()
        if not cadete:
            raise OrderValidationError("Debes indicar un cadete con rol cadete.")
        nota_limpia = limpiar_texto_seguro(nota, max_len=300)
        ids_unicos = list(dict.fromkeys(int(pid) for pid in pedido_ids if int(pid) > 0))
        if not ids_unicos:
            raise OrderValidationError("Debes seleccionar al menos un pedido válido.")

        ahora_str = ahora_dt().strftime(FMT_TS)
        asignados: list[int] = []
        reasignados: list[int] = []
        rechazados: list[dict[str, Any]] = []

        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            for pid in ids_unicos:
                row_ped = connection.execute(
                    "SELECT id, nota_pedido, logistica, estado, estado_despacho, estado_ciclo FROM pedidos WHERE id = ?",
                    (pid,),
                ).fetchone()
                if row_ped is None:
                    rechazados.append({"pedido_id": pid, "motivo": "Pedido inexistente."})
                    continue
                if str(row_ped["estado"] or "").lower() == "anulado":
                    rechazados.append({"pedido_id": pid, "motivo": "Pedido anulado."})
                    continue
                if str(row_ped["estado_despacho"] or "").lower() == "entregado":
                    rechazados.append({"pedido_id": pid, "motivo": "El pedido ya fue entregado."})
                    continue
                log_ped = str(row_ped["logistica"] or "")
                if not es_logistica_cadete(log_ped):
                    permitidas = " o ".join(LOGISTICAS_CADETE)
                    rechazados.append(
                        {
                            "pedido_id": pid,
                            "motivo": (
                                f"Logística '{log_ped or 'sin definir'}' no habilitada para cadete "
                                f"(solo {permitidas}; el resto se entrega en local por Despachador)."
                            ),
                        }
                    )
                    continue

                row_asig = connection.execute(
                    "SELECT id, cadete_username, estado_asignacion FROM pedido_asignaciones_reparto WHERE pedido_id = ?",
                    (pid,),
                ).fetchone()
                nota_ped = str(row_ped["nota_pedido"] or f"ID {pid}")
                estado_ciclo = str(row_ped["estado_ciclo"] or row_ped["estado_despacho"] or "armado")

                if row_asig is None:
                    connection.execute(
                        """
                        INSERT INTO pedido_asignaciones_reparto
                            (pedido_id, cadete_username, asignado_por, nota, estado_asignacion,
                             asignado_at, aceptado_at, entregado_at, updated_at)
                        VALUES (?, ?, ?, ?, 'pendiente_aceptacion', ?, '', '', ?)
                        """,
                        (pid, cadete, asignado_por, nota_limpia, ahora_str, ahora_str),
                    )
                    asignados.append(pid)
                    accion = "REPARTO_ASIGNADO"
                    detalle = f"Remito {nota_ped} asignado a {cadete}."
                else:
                    est_actual = str(row_asig["estado_asignacion"] or "")
                    cad_anterior = str(row_asig["cadete_username"] or "")
                    if est_actual == "entregado":
                        rechazados.append({"pedido_id": pid, "motivo": "Asignación ya entregada."})
                        continue
                    if cad_anterior.lower() == cadete.lower() and est_actual == "pendiente_aceptacion":
                        asignados.append(pid)
                        continue
                    connection.execute(
                        """
                        UPDATE pedido_asignaciones_reparto
                        SET cadete_username = ?, asignado_por = ?, nota = ?,
                            estado_asignacion = 'pendiente_aceptacion',
                            asignado_at = ?, aceptado_at = '', entregado_at = '', updated_at = ?
                        WHERE pedido_id = ?
                        """,
                        (cadete, asignado_por, nota_limpia, ahora_str, ahora_str, pid),
                    )
                    if cad_anterior.lower() != cadete.lower():
                        sincronizar_conteo_gps_en_tx(connection, cad_anterior, ahora_str)
                    reasignados.append(pid)
                    accion = "REPARTO_REASIGNADO"
                    detalle = f"Remito {nota_ped} reasignado de {cad_anterior} a {cadete}."

                if nota_limpia:
                    detalle = f"{detalle} Nota: {nota_limpia}"
                registrar_evento_pedido_en_tx(
                    connection,
                    pedido_id=pid,
                    nota_pedido=nota_ped,
                    tipo_evento=accion,
                    estado_anterior=estado_ciclo,
                    estado_nuevo=estado_ciclo,
                    usuario=asignado_por,
                    rol=rol_asignador,
                    motivo=detalle,
                )
                registrar_auditoria_en_tx(connection, usuario=asignado_por, accion=accion, detalle=detalle)

        return {
            "asignados": asignados,
            "reasignados": reasignados,
            "rechazados": rechazados,
            "cadete_username": cadete,
        }

    def desasignar_pedido_reparto(
        self,
        pedido_id: int,
        *,
        usuario: str,
        rol: str = "logistica",
    ) -> dict[str, Any]:
        """Elimina la asignación activa de un pedido aún no entregado (exclusivo `logistica`)."""
        rol_norm = (rol or "").strip().lower()
        if rol_norm != "logistica":
            with self._connect() as conn_aud, conn_aud:
                registrar_auditoria_en_tx(
                    conn_aud,
                    usuario=usuario or "Desconocido",
                    accion="REPARTO_ACCESO_DENEGADO",
                    detalle=f"[{rol_norm or 'sin_rol'}] Intento de desasignar pedido #{pedido_id} (exclusivo rol logistica).",
                )
            raise PermissionError(
                "Solo el rol 'logistica' puede desasignar pedidos de reparto (SoD estricto)."
            )
        ahora_str = ahora_dt().strftime(FMT_TS)
        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """
                SELECT a.pedido_id, a.cadete_username, a.estado_asignacion,
                       p.nota_pedido, p.estado_ciclo, p.estado_despacho
                FROM pedido_asignaciones_reparto a
                JOIN pedidos p ON p.id = a.pedido_id
                WHERE a.pedido_id = ?
                """,
                (int(pedido_id),),
            ).fetchone()
            if row is None:
                raise OrderNotFoundError(f"El pedido {pedido_id} no tiene asignación de reparto activa.")
            if str(row["estado_asignacion"] or "") == "entregado":
                raise OrderStoreError("No se puede desasignar un pedido ya entregado.", codigo="REPARTO_CONFLICTO")
            cadete = str(row["cadete_username"] or "")
            nota_ped = str(row["nota_pedido"] or f"ID {pedido_id}")
            ciclo = str(row["estado_ciclo"] or row["estado_despacho"] or "armado")
            connection.execute("DELETE FROM pedido_asignaciones_reparto WHERE pedido_id = ?", (int(pedido_id),))
            sincronizar_conteo_gps_en_tx(connection, cadete, ahora_str)
            detalle = f"Remito {nota_ped} desasignado de {cadete}."
            registrar_evento_pedido_en_tx(
                connection,
                pedido_id=int(pedido_id),
                nota_pedido=nota_ped,
                tipo_evento="REPARTO_DESASIGNADO",
                estado_anterior=ciclo,
                estado_nuevo=ciclo,
                usuario=usuario,
                rol=rol,
                motivo=detalle,
            )
            registrar_auditoria_en_tx(connection, usuario=usuario, accion="REPARTO_DESASIGNADO", detalle=detalle)
        return {"ok": True, "pedido_id": int(pedido_id), "mensaje": detalle}

    def listar_asignaciones_reparto(
        self,
        *,
        cadete_username: str | None = None,
        estado: str | None = None,
        estados: tuple[str, ...] | None = None,
        deposito_coords: tuple[float, float] | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        """Lista asignaciones enriquecidas con dirección y coordenadas del cliente."""
        limite = max(1, min(int(limit or 200), 1000))
        conds: list[str] = []
        params: list[Any] = []
        if cadete_username:
            conds.append("LOWER(a.cadete_username) = LOWER(?)")
            params.append(cadete_username.strip())
        if estado and estado.strip().lower() in ESTADOS_ASIGNACION_REPARTO:
            conds.append("a.estado_asignacion = ?")
            params.append(estado.strip().lower())
        elif estados:
            validos = [e.strip().lower() for e in estados if e.strip().lower() in ESTADOS_ASIGNACION_REPARTO]
            if not validos:
                return []
            conds.append(f"a.estado_asignacion IN ({', '.join('?' for _ in validos)})")
            params.extend(validos)
        where_sql = f"WHERE {' AND '.join(conds)}" if conds else ""
        params.append(limite)

        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT a.pedido_id, a.cadete_username, a.asignado_por, a.nota,
                       a.estado_asignacion, a.asignado_at, a.aceptado_at, a.entregado_at,
                       a.entrega_distancia_m, a.entrega_geofence_estado, a.entrega_excepcion_motivo,
                       p.nota_pedido, p.cliente, p.logistica, p.bultos, p.estado_despacho,
                       COALESCE(c.direccion, '') AS direccion,
                       c.lat, c.lng
                FROM pedido_asignaciones_reparto a
                JOIN pedidos p ON p.id = a.pedido_id
                LEFT JOIN clientes c ON LOWER(c.nombre) = LOWER(p.cliente)
                {where_sql}
                ORDER BY a.id DESC
                LIMIT ?
                """,
                tuple(params),
            ).fetchall()
        return [row_a_item_asignacion(r, deposito_coords) for r in rows]

    def aceptar_lote_reparto(
        self,
        *,
        cadete_username: str,
        codigos_o_remitos: list[str] | None = None,
        pedido_ids: list[int] | None = None,
        client_tx_id: str,
        accepted_at: str | None = None,
        rol: str = "cadete",
    ) -> dict[str, Any]:
        """Acepta atómicamente uno o varios pedidos asignados al cadete autenticado."""
        cadete = (cadete_username or "").strip()
        tx_key = f"reparto_aceptar:{cadete.lower()}:{client_tx_id.strip()}"
        ahora = ahora_dt()
        ts_aceptacion, _ = normalizar_timestamp_cliente(accepted_at, ahora)
        aceptados: list[int] = []
        ya_aceptados: list[int] = []
        rechazados: list[dict[str, str]] = []
        vistos_ids: set[int] = set()

        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            if existe_tx_procesada(connection, tx_key):
                return {
                    "ok": True,
                    "duplicado_idempotente": True,
                    "aceptados": [],
                    "ya_aceptados": [],
                    "rechazados": [],
                    "total_en_reparto": contar_en_reparto_en_tx(connection, cadete),
                }

            candidatos: list[tuple[str, Any]] = [(str(pid), int(pid)) for pid in (pedido_ids or [])]
            for cod in codigos_o_remitos or []:
                limpio = (cod or "").strip()
                if limpio:
                    candidatos.append((limpio, extraer_remito_de_codigo(limpio)))

            for etiqueta, ref in candidatos:
                filtro_sql = "p.id = ?" if isinstance(ref, int) else "p.nota_pedido = ? COLLATE NOCASE"
                row = connection.execute(
                    f"""
                    SELECT p.id, p.nota_pedido, p.estado, p.estado_despacho, p.estado_ciclo,
                           a.cadete_username, a.estado_asignacion
                    FROM pedidos p
                    LEFT JOIN pedido_asignaciones_reparto a ON a.pedido_id = p.id
                    WHERE {filtro_sql}
                    LIMIT 1
                    """,
                    (ref,),
                ).fetchone()
                if row is None:
                    rechazados.append({"entrada": etiqueta, "motivo": "Pedido o código QR inexistente."})
                    continue
                pid = int(row["id"])
                if pid in vistos_ids:
                    rechazados.append({"entrada": etiqueta, "motivo": "Ya fue incluido en este lote."})
                    continue
                vistos_ids.add(pid)
                if str(row["estado"] or "").lower() == "anulado":
                    rechazados.append({"entrada": etiqueta, "motivo": "El pedido está anulado."})
                    continue
                asignado_a = str(row["cadete_username"] or "")
                if not asignado_a or asignado_a.lower() != cadete.lower():
                    rechazados.append({"entrada": etiqueta, "motivo": "El pedido no está asignado a tu cuenta."})
                    continue
                est_asig = str(row["estado_asignacion"] or "")
                if est_asig == "entregado" or str(row["estado_despacho"] or "").lower() == "entregado":
                    rechazados.append({"entrada": etiqueta, "motivo": "El pedido ya fue entregado."})
                    continue
                if est_asig == "aceptado":
                    ya_aceptados.append(pid)
                    continue

                nota_ped = str(row["nota_pedido"] or f"ID {pid}")
                est_desp = str(row["estado_despacho"] or "armado").lower()
                est_ciclo = str(row["estado_ciclo"] or est_desp)
                connection.execute(
                    """
                    UPDATE pedido_asignaciones_reparto
                    SET estado_asignacion = 'aceptado', aceptado_at = ?, updated_at = ?
                    WHERE pedido_id = ?
                    """,
                    (ts_aceptacion, ahora.strftime(FMT_TS), pid),
                )
                nuevo_ciclo = est_ciclo
                if est_desp == "armado":
                    connection.execute(
                        """
                        UPDATE pedidos
                        SET estado_despacho = 'despachado', estado_ciclo = 'despachado',
                            despachado_at = CASE WHEN despachado_at = '' THEN ? ELSE despachado_at END,
                            despachado_por = CASE WHEN despachado_por = '' THEN ? ELSE despachado_por END
                        WHERE id = ?
                        """,
                        (ts_aceptacion, cadete, pid),
                    )
                    nuevo_ciclo = "despachado"
                aceptados.append(pid)
                detalle = f"Remito {nota_ped} aceptado para reparto por {cadete}."
                registrar_evento_pedido_en_tx(
                    connection,
                    pedido_id=pid,
                    nota_pedido=nota_ped,
                    tipo_evento="REPARTO_ACEPTADO",
                    estado_anterior=est_ciclo,
                    estado_nuevo=nuevo_ciclo,
                    usuario=cadete,
                    rol=rol,
                    motivo=detalle,
                )
                registrar_auditoria_en_tx(connection, usuario=cadete, accion="REPARTO_ACEPTADO", detalle=detalle)

            registrar_tx_procesada(
                connection, tx_key, "REPARTO_ACEPTAR_LOTE",
                f"cadete={cadete} aceptados={len(aceptados)} rechazados={len(rechazados)}",
            )
            total = contar_en_reparto_en_tx(connection, cadete)
            if total > 0:
                connection.execute(
                    "UPDATE cadete_ubicaciones SET pedidos_en_reparto = ?, updated_at = ? "
                    "WHERE LOWER(username) = LOWER(?)",
                    (total, ahora.strftime(FMT_TS), cadete),
                )

        return {
            "ok": True,
            "duplicado_idempotente": False,
            "aceptados": aceptados,
            "ya_aceptados": ya_aceptados,
            "rechazados": rechazados,
            "total_en_reparto": total,
        }

    def cerrar_entrega_reparto(
        self,
        *,
        pedido_id: int,
        cadete_username: str,
        client_tx_id: str,
        delivered_at: str | None = None,
        rol: str = "cadete",
        lat: float | None = None,
        lng: float | None = None,
        accuracy_m: float | None = None,
        forzar_excepcion: bool = False,
        motivo_excepcion: str = "",
        radio_entrega_metros: int = DEFAULT_RADIO_ENTREGA_METROS,
    ) -> dict[str, Any]:
        """Confirma de forma idempotente la entrega validando geofencing GPS o excepción auditada."""
        cadete = (cadete_username or "").strip()
        pid = int(pedido_id)
        tx_key = f"reparto_entregar:{cadete.lower()}:{client_tx_id.strip()}"
        ahora = ahora_dt()
        ahora_str = ahora.strftime(FMT_TS)
        ts_entrega, es_tardia = normalizar_timestamp_cliente(delivered_at, ahora)

        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row_ped = connection.execute(
                """
                SELECT p.id, p.nota_pedido, p.cliente, p.estado, p.estado_despacho, p.estado_ciclo,
                       p.entregado_at, a.cadete_username, a.estado_asignacion,
                       a.entrega_distancia_m, a.entrega_geofence_estado, a.entrega_excepcion_motivo,
                       c.lat AS cliente_lat, c.lng AS cliente_lng
                FROM pedidos p
                LEFT JOIN pedido_asignaciones_reparto a ON a.pedido_id = p.id
                LEFT JOIN clientes c ON LOWER(c.nombre) = LOWER(p.cliente)
                WHERE p.id = ?
                """,
                (pid,),
            ).fetchone()
            if row_ped is None:
                raise OrderNotFoundError(f"Pedido {pid} no encontrado.")
            nota_ped = str(row_ped["nota_pedido"] or f"ID {pid}")
            cliente = str(row_ped["cliente"] or "")
            asignado_a = str(row_ped["cadete_username"] or "")

            if existe_tx_procesada(connection, tx_key):
                est_geo_prev = str(row_ped["entrega_geofence_estado"] or "")
                mot_prev = str(row_ped["entrega_excepcion_motivo"] or "")
                dist_prev = row_ped["entrega_distancia_m"]
                return {
                    "ok": True,
                    "duplicado_idempotente": True,
                    "pedido_id": pid,
                    "nota_pedido": nota_ped,
                    "cliente": cliente,
                    "entregado_at": str(row_ped["entregado_at"] or ts_entrega),
                    "sincronizacion_tardia": es_tardia,
                    "gps_detenido_auto": False,
                    "geofence_estado": est_geo_prev,
                    "es_excepcion": bool(mot_prev),
                    "distancia_m": float(dist_prev) if dist_prev is not None else None,
                    "motivo_excepcion": mot_prev,
                }
            if not asignado_a or asignado_a.lower() != cadete.lower():
                registrar_auditoria_en_tx(
                    connection, usuario=cadete, accion="REPARTO_ACCESO_DENEGADO",
                    detalle=f"Intento de cierre sobre pedido {nota_ped} asignado a '{asignado_a or 'ninguno'}'.",
                )
                raise PermissionError("Este pedido no está asignado a tu cuenta.")
            if str(row_ped["estado"] or "").lower() == "anulado":
                raise OrderStoreError("No se puede entregar un pedido anulado.", codigo="REPARTO_CONFLICTO")
            est_asig = str(row_ped["estado_asignacion"] or "")
            if est_asig == "entregado" or str(row_ped["estado_despacho"] or "").lower() == "entregado":
                raise OrderStoreError("El pedido ya figura como entregado.", codigo="REPARTO_CONFLICTO")
            if est_asig != "aceptado":
                raise OrderStoreError(
                    "Debes aceptar el pedido mediante escaneo QR antes de confirmar su entrega.",
                    codigo="REPARTO_CONFLICTO",
                )

            geo = evaluar_geofence_entrega(
                cliente_lat=row_ped["cliente_lat"],
                cliente_lng=row_ped["cliente_lng"],
                entrega_lat=lat,
                entrega_lng=lng,
                accuracy_m=accuracy_m,
                radio_metros=radio_entrega_metros,
                forzar_excepcion=forzar_excepcion,
                motivo_excepcion=motivo_excepcion,
            )

            est_ciclo_ant = str(row_ped["estado_ciclo"] or row_ped["estado_despacho"] or "despachado")
            connection.execute(
                """
                UPDATE pedido_asignaciones_reparto
                SET estado_asignacion = 'entregado',
                    entregado_at = ?,
                    entrega_lat = ?,
                    entrega_lng = ?,
                    entrega_accuracy_m = ?,
                    entrega_distancia_m = ?,
                    entrega_geofence_estado = ?,
                    entrega_excepcion_motivo = ?,
                    updated_at = ?
                WHERE pedido_id = ?
                """,
                (
                    ts_entrega,
                    geo.entrega_lat,
                    geo.entrega_lng,
                    geo.accuracy_m,
                    geo.distancia_m,
                    geo.estado,
                    geo.motivo_excepcion,
                    ahora_str,
                    pid,
                ),
            )
            connection.execute(
                "UPDATE pedidos SET estado_despacho = 'entregado', estado_ciclo = 'entregado', entregado_at = ?, entregado_por = ? WHERE id = ?",
                (ts_entrega, cadete, pid),
            )
            registrar_tx_procesada(
                connection,
                tx_key,
                "REPARTO_ENTREGAR",
                f"pedido={pid} remito={nota_ped} cadete={cadete} entregado_at={ts_entrega} geo={geo.estado}",
            )
            dist_txt = f" a {int(round(geo.distancia_m))} m" if geo.distancia_m is not None else ""
            if geo.es_excepcion:
                accion_ev = "ENTREGA_FUERA_DE_RADIO"
                detalle = (
                    f"Remito {nota_ped} ({cliente}) entregado por {cadete} a las {ts_entrega} "
                    f"CON EXCEPCIÓN ({geo.estado}{dist_txt}). Motivo: {geo.motivo_excepcion}"
                    + (" [sincronización tardía]." if es_tardia else ".")
                )
            else:
                accion_ev = "REPARTO_ENTREGADO"
                detalle = (
                    f"Remito {nota_ped} ({cliente}) entregado por {cadete} a las {ts_entrega} "
                    f"(verificado GPS{dist_txt})"
                    + (" [sincronización tardía]." if es_tardia else ".")
                )
            registrar_evento_pedido_en_tx(
                connection, pedido_id=pid, nota_pedido=nota_ped, tipo_evento=accion_ev,
                estado_anterior=est_ciclo_ant, estado_nuevo="entregado", usuario=cadete, rol=rol, motivo=detalle,
            )
            registrar_auditoria_en_tx(connection, usuario=cadete, accion=accion_ev, detalle=detalle)
            restantes = contar_en_reparto_en_tx(connection, cadete)
            sincronizar_conteo_gps_en_tx(connection, cadete, ahora_str)

        return {
            "ok": True,
            "duplicado_idempotente": False,
            "pedido_id": pid,
            "nota_pedido": nota_ped,
            "cliente": cliente,
            "entregado_at": ts_entrega,
            "sincronizacion_tardia": es_tardia,
            "gps_detenido_auto": restantes == 0,
            "geofence_estado": geo.estado,
            "es_excepcion": geo.es_excepcion,
            "distancia_m": geo.distancia_m,
            "motivo_excepcion": geo.motivo_excepcion,
        }

    # --- Seguimiento GPS y carga (delegación cohesiva a DeliveryTrackingRepository) ---

    def actualizar_ubicacion_cadete(self, **kwargs: Any) -> dict[str, Any]:
        return self._tracking.actualizar_ubicacion_cadete(**kwargs)

    def detener_ubicacion_cadete(self, cadete_username: str) -> dict[str, Any]:
        return self._tracking.detener_ubicacion_cadete(cadete_username)

    def obtener_estado_gps_cadete(self, cadete_username: str) -> dict[str, Any]:
        return self._tracking.obtener_estado_gps_cadete(cadete_username)

    def listar_ubicaciones_cadetes_activos(
        self,
        umbral_desactualizado_seg: int = UMBRAL_GPS_DESACTUALIZADO_SEG,
    ) -> list[dict[str, Any]]:
        return self._tracking.listar_ubicaciones_cadetes_activos(umbral_desactualizado_seg)

    def obtener_resumen_carga_cadetes(self) -> dict[str, dict[str, Any]]:
        return self._tracking.obtener_resumen_carga_cadetes()


__all__ = [
    "ESTADOS_ASIGNACION_REPARTO",
    "UMBRAL_GPS_DESACTUALIZADO_SEG",
    "DeliveryAssignmentRepository",
    "DeliveryTrackingRepository",
]

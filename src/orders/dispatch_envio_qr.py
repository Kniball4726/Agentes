"""Escaneo QR de bultos por envío parcial (`ENVIO:<N>`) en `pedido_envios`."""

from __future__ import annotations

import sqlite3
from typing import Any

from .dispatch_qr import construir_respuesta_escaneo
from .fulfillment_helpers import calcular_estado_linea, recalcular_estado_pedido_en_tx
from .order_events_repo import registrar_auditoria_en_tx, registrar_evento_pedido_en_tx
from .protocols import MapPedidoFn

_AHORA_SQL = "strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime')"


def registrar_escaneo_bulto_envio_en_tx(
    connection: sqlite3.Connection,
    *,
    columnas_select_pedido: str,
    map_pedido_fn: MapPedidoFn,
    remito: str,
    envio_num: int,
    bulto_num: int | None,
    total_qr: int | None,
    usuario: str,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Valida y registra el escaneo QR de un bulto perteneciente a un envío parcial (`pedido_envios`).

    Retorna `(respuesta_escaneo, evento_webhook_opcional)`.
    """
    row_ped = connection.execute(
        f"SELECT {columnas_select_pedido} FROM pedidos WHERE nota_pedido = ? COLLATE NOCASE LIMIT 1",
        (remito,),
    ).fetchone()
    if row_ped is None:
        return (
            construir_respuesta_escaneo(
                ok=False,
                envio_num=envio_num,
                mensaje=f"No se encontró ningún pedido con el remito '{remito}'.",
            ),
            None,
        )

    pedido = map_pedido_fn(row_ped)
    if pedido.estado == "anulado":
        return (
            construir_respuesta_escaneo(
                ok=False,
                pedido=pedido,
                envio_num=envio_num,
                mensaje=f"El pedido #{pedido.nota_pedido} está ANULADO y no puede despacharse.",
            ),
            None,
        )

    env = connection.execute(
        "SELECT * FROM pedido_envios WHERE pedido_id = ? AND numero_envio = ? LIMIT 1",
        (pedido.id, int(envio_num)),
    ).fetchone()
    if env is None:
        return (
            construir_respuesta_escaneo(
                ok=False,
                pedido=pedido,
                envio_num=envio_num,
                mensaje=f"No se encontró el Envío #{envio_num} para el remito #{pedido.nota_pedido}.",
            ),
            None,
        )

    envio_id = int(env["id"])
    estado_env = str(env["estado_envio"] or "pendiente")
    esperados = max(1, int(env["bultos"] or 1))
    if estado_env in ("despachado", "entregado"):
        return (
            construir_respuesta_escaneo(
                ok=False,
                duplicado=True,
                pedido=pedido,
                envio_num=envio_num,
                bultos_escaneados=list(range(1, esperados + 1)),
                bultos_esperados=esperados,
                mensaje=f"El Envío #{envio_num} del remito #{pedido.nota_pedido} ya figura como '{estado_env.upper()}'.",
            ),
            None,
        )
    if estado_env == "cancelado":
        return (
            construir_respuesta_escaneo(
                ok=False,
                pedido=pedido,
                envio_num=envio_num,
                bultos_esperados=esperados,
                mensaje=f"El Envío #{envio_num} del remito #{pedido.nota_pedido} está CANCELADO.",
            ),
            None,
        )

    escaneados = [
        int(r["bulto_num"])
        for r in connection.execute(
            "SELECT bulto_num FROM despacho_envio_bultos_escaneados WHERE envio_id = ? ORDER BY bulto_num ASC",
            (envio_id,),
        ).fetchall()
    ]

    if bulto_num is None:
        if esperados > 1:
            return (
                construir_respuesta_escaneo(
                    ok=True,
                    requiere_confirmacion_bultos=True,
                    pedido=pedido,
                    envio_num=envio_num,
                    bultos_escaneados=escaneados,
                    bultos_esperados=esperados,
                    mensaje=(
                        f"Remito #{pedido.nota_pedido} · Envío #{envio_num} tiene {esperados} bultos "
                        f"({len(escaneados)}/{esperados} verificados). Escanee cada bulto."
                    ),
                ),
                None,
            )
        bulto_num = 1

    if total_qr is not None and total_qr != esperados:
        return (
            construir_respuesta_escaneo(
                ok=False,
                pedido=pedido,
                envio_num=envio_num,
                bultos_escaneados=escaneados,
                bultos_esperados=esperados,
                mensaje=(
                    f"El rótulo del Envío #{envio_num} indica {total_qr} bulto(s), pero el envío "
                    f"registra {esperados} bulto(s)."
                ),
            ),
            None,
        )

    if bulto_num < 1 or bulto_num > esperados:
        return (
            construir_respuesta_escaneo(
                ok=False,
                pedido=pedido,
                envio_num=envio_num,
                bultos_escaneados=escaneados,
                bultos_esperados=esperados,
                mensaje=f"Número de bulto inválido ({bulto_num}) para Envío #{envio_num} (1..{esperados}).",
            ),
            None,
        )

    if bulto_num in escaneados:
        return (
            construir_respuesta_escaneo(
                ok=False,
                duplicado=True,
                pedido=pedido,
                envio_num=envio_num,
                bultos_escaneados=escaneados,
                bultos_esperados=esperados,
                mensaje=(
                    f"El bulto {bulto_num}/{esperados} del Envío #{envio_num} (#{pedido.nota_pedido}) "
                    f"ya fue escaneado."
                ),
            ),
            None,
        )

    connection.execute(
        f"""
        INSERT INTO despacho_envio_bultos_escaneados (envio_id, bulto_num, total_bultos, escaneado_por, escaneado_at)
        VALUES (?, ?, ?, ?, {_AHORA_SQL})
        """,
        (envio_id, bulto_num, esperados, usuario),
    )
    escaneados.append(bulto_num)
    escaneados.sort()

    if len(escaneados) < esperados:
        faltantes = esperados - len(escaneados)
        return (
            construir_respuesta_escaneo(
                ok=True,
                pedido=pedido,
                envio_num=envio_num,
                bultos_escaneados=escaneados,
                bultos_esperados=esperados,
                mensaje=(
                    f"Bulto {bulto_num}/{esperados} del Envío #{envio_num} (#{pedido.nota_pedido}) verificado. "
                    f"Restan {faltantes} bulto(s)."
                ),
            ),
            None,
        )

    # Todos los bultos del envío parcial están verificados: despachar envío y recalcular pedido padre
    connection.execute(
        f"UPDATE pedido_envios SET estado_envio = 'despachado', despachado_at = {_AHORA_SQL}, despachado_por = ? WHERE id = ?",
        (usuario, envio_id),
    )
    items_env = connection.execute(
        "SELECT pedido_item_id, codigo, cantidad FROM pedido_envio_items WHERE envio_id = ?",
        (envio_id,),
    ).fetchall()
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
                int(ln["sol"]),
                int(ln["cantidad_asignada"] or 0),
                n_desp,
                int(ln["cantidad_cancelada"] or 0),
            )
            connection.execute(
                "UPDATE pedido_items SET cantidad_despachada = ?, estado_linea = ? WHERE id = ?",
                (n_desp, est_ln, int(it["pedido_item_id"])),
            )

    nuevo_ciclo = recalcular_estado_pedido_en_tx(
        connection,
        pedido.id,
        usuario=usuario,
        motivo=f"QR verificado Envío #{envio_num} ({len(escaneados)}/{esperados} bulto(s))",
    )
    registrar_evento_pedido_en_tx(
        connection,
        pedido_id=pedido.id,
        nota_pedido=pedido.nota_pedido,
        tipo_evento="DESPACHO_ENVIO_QR",
        estado_anterior=estado_env,
        estado_nuevo="despachado",
        usuario=usuario,
        motivo=f"Envío #{envio_num} verificado por QR ({len(escaneados)}/{esperados} bulto(s))",
    )
    registrar_auditoria_en_tx(
        connection,
        usuario=usuario,
        accion="DESPACHO_ENVIO_QR",
        detalle=(
            f"Remito {pedido.nota_pedido} · Envío #{envio_num}: {estado_env} → despachado "
            f"(QR {len(escaneados)}/{esperados}, pedido: {nuevo_ciclo})"
        ),
    )

    row_upd = connection.execute(
        f"SELECT {columnas_select_pedido} FROM pedidos WHERE id = ?",
        (pedido.id,),
    ).fetchone()
    pedido_upd = map_pedido_fn(row_upd)
    payload_wh = {
        "pedido_id": pedido_upd.id,
        "nota_pedido": pedido_upd.nota_pedido,
        "cliente": pedido_upd.cliente,
        "envio_id": envio_id,
        "numero_envio": int(envio_num),
        "bultos": esperados,
        "estado_pedido": nuevo_ciclo,
        "usuario": usuario,
    }
    return (
        construir_respuesta_escaneo(
            ok=True,
            completado=True,
            pedido=pedido_upd,
            envio_num=envio_num,
            bultos_escaneados=escaneados,
            bultos_esperados=esperados,
            mensaje=(
                f"Remito #{pedido_upd.nota_pedido} · Envío #{envio_num} ({pedido_upd.cliente}) → DESPACHADO "
                f"({len(escaneados)}/{esperados} bulto(s)). Pedido: {nuevo_ciclo.upper()}."
            ),
        ),
        payload_wh,
    )


__all__ = ["registrar_escaneo_bulto_envio_en_tx"]

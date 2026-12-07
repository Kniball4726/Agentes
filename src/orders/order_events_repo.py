"""Repositorio de eventos atómicos por pedido, línea de tiempo y monitor SLA de estancados."""

from __future__ import annotations

from datetime import datetime, timedelta
import sqlite3
from typing import Any

from .protocols import OrderConnectFn
from .state_machine import ESTADOS_ESTANCABLES_SLA

DEFAULT_SLA_ESTANCADOS_HORAS = 48


def registrar_evento_pedido_en_tx(
    connection: sqlite3.Connection,
    *,
    pedido_id: int,
    nota_pedido: str,
    tipo_evento: str,
    estado_anterior: str,
    estado_nuevo: str,
    usuario: str = "Sistema",
    rol: str = "",
    motivo: str = "",
) -> int:
    """Inserta un evento estructurado del pedido dentro de la transacción SQLite activa."""
    cursor = connection.execute(
        """
        INSERT INTO pedido_eventos (
            pedido_id, nota_pedido, tipo_evento, estado_anterior,
            estado_nuevo, usuario, rol, motivo
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            int(pedido_id),
            (nota_pedido or "").strip(),
            (tipo_evento or "TRANSICION").strip().upper(),
            (estado_anterior or "").strip().lower(),
            (estado_nuevo or "").strip().lower(),
            (usuario or "Sistema").strip(),
            (rol or "").strip().lower(),
            (motivo or "").strip(),
        ),
    )
    return int(cursor.lastrowid)


def registrar_auditoria_en_tx(
    connection: sqlite3.Connection,
    *,
    usuario: str,
    accion: str,
    detalle: str,
) -> None:
    """Inserta el asiento de auditoría general dentro de la misma transacción SQLite."""
    connection.execute(
        "INSERT INTO logs_auditoria (usuario, accion, detalle) VALUES (?, ?, ?)",
        (
            (usuario or "Sistema").strip(),
            (accion or "EVENTO").strip().upper(),
            (detalle or "").strip(),
        ),
    )


def _parsear_timestamp_pedido(raw: str) -> datetime | None:
    limpio = (raw or "").strip()
    if not limpio:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(limpio[:19], fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(limpio)
    except ValueError:
        return None


class OrderEventsRepository:
    """Consulta línea de tiempo estructurada por pedido y detecta pedidos estancados (SLA)."""

    def __init__(self, connect_fn: OrderConnectFn) -> None:
        self._connect = connect_fn

    def listar_eventos_pedido(
        self,
        pedido_id: int,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Devuelve la línea de tiempo cronológica (más antiguo a más reciente) de un pedido."""
        limite_seguro = max(1, min(int(limit or 100), 500))
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, pedido_id, nota_pedido, tipo_evento, estado_anterior,
                       estado_nuevo, usuario, rol, motivo, created_at
                FROM pedido_eventos
                WHERE pedido_id = ?
                ORDER BY id ASC
                LIMIT ?
                """,
                (int(pedido_id), limite_seguro),
            ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "pedido_id": int(r["pedido_id"]),
                "nota_pedido": str(r["nota_pedido"] or ""),
                "tipo_evento": str(r["tipo_evento"] or ""),
                "estado_anterior": str(r["estado_anterior"] or ""),
                "estado_nuevo": str(r["estado_nuevo"] or ""),
                "usuario": str(r["usuario"] or ""),
                "rol": str(r["rol"] or ""),
                "motivo": str(r["motivo"] or ""),
                "created_at": str(r["created_at"] or ""),
            }
            for r in rows
        ]

    def listar_pedidos_estancados(
        self,
        horas_sla: int = DEFAULT_SLA_ESTANCADOS_HORAS,
        limit: int = 100,
        *,
        ahora: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """Lista pedidos en `reservado` o `armado` cuya antigüedad supera `horas_sla`."""
        umbral_h = max(1, int(horas_sla or DEFAULT_SLA_ESTANCADOS_HORAS))
        limite_seguro = max(1, min(int(limit or 100), 500))
        ref_ahora = ahora or datetime.now()
        corte = ref_ahora - timedelta(hours=umbral_h)

        placeholders = ", ".join("?" for _ in ESTADOS_ESTANCABLES_SLA)
        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT id, nota_pedido, numero_pedido, cliente, bultos, logistica,
                       armador, created_at, estado, estado_despacho,
                       COALESCE(NULLIF(estado_ciclo, ''), LOWER(COALESCE(estado_despacho, 'armado'))) AS ciclo
                FROM pedidos
                WHERE estado != 'anulado'
                  AND COALESCE(NULLIF(estado_ciclo, ''), LOWER(COALESCE(estado_despacho, 'armado'))) IN ({placeholders})
                ORDER BY created_at ASC, id ASC
                LIMIT ?
                """,
                (*ESTADOS_ESTANCABLES_SLA, limite_seguro * 2),
            ).fetchall()

        estancados: list[dict[str, Any]] = []
        for r in rows:
            creado = _parsear_timestamp_pedido(str(r["created_at"] or ""))
            if creado is None or creado > corte:
                continue
            horas_espera = round((ref_ahora - creado).total_seconds() / 3600.0, 1)
            estancados.append(
                {
                    "id": int(r["id"]),
                    "nota_pedido": str(r["nota_pedido"] or ""),
                    "numero_pedido": str(r["numero_pedido"] or ""),
                    "cliente": str(r["cliente"] or ""),
                    "bultos": int(r["bultos"] or 1),
                    "logistica": str(r["logistica"] or ""),
                    "armador": str(r["armador"] or ""),
                    "estado_ciclo": str(r["ciclo"] or "armado"),
                    "created_at": str(r["created_at"] or ""),
                    "horas_espera": horas_espera,
                }
            )
            if len(estancados) >= limite_seguro:
                break
        return estancados


__all__ = [
    "DEFAULT_SLA_ESTANCADOS_HORAS",
    "OrderEventsRepository",
    "registrar_auditoria_en_tx",
    "registrar_evento_pedido_en_tx",
]

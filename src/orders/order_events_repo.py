"""Repositorio de eventos atómicos por pedido, línea de tiempo y monitor SLA de estancados."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import sqlite3
from typing import Any

from .envio_alertas import (
    UMBRAL_SIN_ENTREGA_CRITICO_HORAS,
    UMBRAL_SIN_ENTREGA_HORAS,
    UmbralesSinEntrega,
    clasificar_nivel,
)
from .protocols import OrderConnectFn
from .state_machine import ESTADOS_ESTANCABLES_SLA

DEFAULT_SLA_ALERTA_TEMPRANA_HORAS = 24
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


def _parsear_fecha_demora(raw: str) -> date | None:
    limpio = (raw or "").strip()
    if not limpio:
        return None
    try:
        return date.fromisoformat(limpio[:10])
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

    def registrar_evento_personalizado(
        self,
        *,
        pedido_id: int,
        tipo_evento: str,
        usuario: str = "Sistema",
        rol: str = "",
        motivo: str = "",
        accion_auditoria: str = "",
    ) -> int:
        """Registra un evento personalizado del pedido y su asiento de auditoría en `BEGIN IMMEDIATE`."""
        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT nota_pedido, estado, estado_despacho, estado_ciclo FROM pedidos WHERE id = ?",
                (int(pedido_id),),
            ).fetchone()
            if row is None:
                from ..core.exceptions import OrderStoreError

                raise OrderStoreError(f"No se encontró el pedido #{pedido_id}.")
            ciclo = str(row["estado_ciclo"] or row["estado_despacho"] or row["estado"] or "armado").strip().lower()
            nota = str(row["nota_pedido"] or "")
            ev_id = registrar_evento_pedido_en_tx(
                connection,
                pedido_id=int(pedido_id),
                nota_pedido=nota,
                tipo_evento=tipo_evento,
                estado_anterior=ciclo,
                estado_nuevo=ciclo,
                usuario=usuario,
                rol=rol,
                motivo=motivo,
            )
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion=(accion_auditoria or tipo_evento).strip().upper(),
                detalle=f"Pedido #{nota}: {motivo}" if motivo else f"Pedido #{nota}: {tipo_evento}",
            )
            return ev_id

    def listar_pedidos_estancados(
        self,
        horas_sla: int = DEFAULT_SLA_ESTANCADOS_HORAS,
        limit: int = 100,
        *,
        ahora: datetime | None = None,
        horas_critico: int | None = None,
    ) -> list[dict[str, Any]]:
        """Lista pedidos en `reservado`, `armado` o `parcialmente_despachado` cuya antigüedad supera `horas_sla`."""
        umbral_h = max(1, int(horas_sla or DEFAULT_SLA_ESTANCADOS_HORAS))
        if horas_critico is not None:
            umbral_crit = max(umbral_h, int(horas_critico))
        elif umbral_h < DEFAULT_SLA_ESTANCADOS_HORAS:
            umbral_crit = DEFAULT_SLA_ESTANCADOS_HORAS
        else:
            umbral_crit = umbral_h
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
            nivel_sla = "critico" if horas_espera >= umbral_crit else "alerta"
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
                    "nivel_sla": nivel_sla,
                }
            )
            if len(estancados) >= limite_seguro:
                break
        return estancados

    def listar_envios_pendientes_estancados(
        self,
        horas_sla: int = DEFAULT_SLA_ALERTA_TEMPRANA_HORAS,
        limit: int = 100,
        *,
        ahora: datetime | None = None,
        horas_critico: int | None = None,
    ) -> list[dict[str, Any]]:
        """Lista envíos parciales (`pedido_envios`) en `pendiente` o `armado` que exceden `horas_sla`."""
        umbral_h = max(1, int(horas_sla or DEFAULT_SLA_ALERTA_TEMPRANA_HORAS))
        umbral_crit = (
            max(umbral_h, int(horas_critico))
            if horas_critico is not None
            else max(umbral_h, DEFAULT_SLA_ESTANCADOS_HORAS)
        )
        limite_seguro = max(1, min(int(limit or 100), 500))
        ref_ahora = ahora or datetime.now()
        corte = ref_ahora - timedelta(hours=umbral_h)

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT e.id AS envio_id, e.pedido_id, e.numero_envio, e.estado_envio,
                       e.bultos, e.logistica, e.created_at,
                       p.nota_pedido, p.cliente
                FROM pedido_envios e
                JOIN pedidos p ON p.id = e.pedido_id
                WHERE p.estado != 'anulado'
                  AND e.estado_envio IN ('pendiente', 'armado')
                ORDER BY e.created_at ASC, e.id ASC
                LIMIT ?
                """,
                (limite_seguro * 2,),
            ).fetchall()

        demorados: list[dict[str, Any]] = []
        for r in rows:
            creado = _parsear_timestamp_pedido(str(r["created_at"] or ""))
            if creado is None or creado > corte:
                continue
            horas_espera = round((ref_ahora - creado).total_seconds() / 3600.0, 1)
            demorados.append(
                {
                    "envio_id": int(r["envio_id"]),
                    "pedido_id": int(r["pedido_id"]),
                    "nota_pedido": str(r["nota_pedido"] or ""),
                    "cliente": str(r["cliente"] or ""),
                    "numero_envio": int(r["numero_envio"] or 1),
                    "estado_envio": str(r["estado_envio"] or "pendiente"),
                    "bultos": int(r["bultos"] or 1),
                    "logistica": str(r["logistica"] or ""),
                    "created_at": str(r["created_at"] or ""),
                    "horas_espera": horas_espera,
                    "nivel_sla": "critico" if horas_espera >= umbral_crit else "alerta",
                }
            )
            if len(demorados) >= limite_seguro:
                break
        return demorados

    def listar_envios_despachados_sin_entrega(
        self,
        horas_sla: int = UMBRAL_SIN_ENTREGA_HORAS,
        limit: int = 100,
        *,
        nivel: str | None = None,
        ahora: datetime | None = None,
        horas_critico: int | None = None,
    ) -> list[dict[str, Any]]:
        """Lista envíos `despachado` sin `entregado_at` que superan el umbral temprano.

        Aplica un único nivel por envío (``alerta``/``critico``), excluye pedidos
        anulados/devueltos y demoras informadas todavía vigentes, e indica si el
        pedido conserva otros envíos pendientes/armados.
        """
        umbral_h = max(1, int(horas_sla or UMBRAL_SIN_ENTREGA_HORAS))
        umbral_crit = (
            max(umbral_h, int(horas_critico))
            if horas_critico is not None
            else max(umbral_h, UMBRAL_SIN_ENTREGA_CRITICO_HORAS)
        )
        umbrales = UmbralesSinEntrega(alerta=umbral_h, critico=umbral_crit)
        filtro_nivel = str(nivel or "").strip().lower() or None
        if filtro_nivel not in (None, "alerta", "critico"):
            filtro_nivel = None

        limite_seguro = max(1, min(int(limit or 100), 500))
        ref_ahora = ahora or datetime.now()
        hoy = ref_ahora.date()
        corte = ref_ahora - timedelta(hours=umbral_h)

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT e.id AS envio_id, e.pedido_id, e.numero_envio, e.bultos,
                       e.logistica, e.numero_guia, e.despachado_at, e.entregado_at,
                       e.demora_motivo, e.demora_estimada_at,
                       p.nota_pedido, p.cliente,
                       CASE WHEN EXISTS (
                           SELECT 1 FROM pedido_envios e2
                           WHERE e2.pedido_id = e.pedido_id
                             AND e2.estado_envio IN ('pendiente', 'armado')
                       ) THEN 1 ELSE 0 END AS pedido_con_envios_activos
                FROM pedido_envios e
                JOIN pedidos p ON p.id = e.pedido_id
                WHERE e.estado_envio = 'despachado'
                  AND COALESCE(e.entregado_at, '') = ''
                  AND p.estado != 'anulado'
                  AND LOWER(
                        COALESCE(
                            NULLIF(p.estado_ciclo, ''),
                            NULLIF(p.estado_despacho, ''),
                            p.estado,
                            ''
                        )
                      ) NOT IN ('anulado', 'devuelto')
                ORDER BY e.despachado_at ASC, e.id ASC
                LIMIT ?
                """,
                (limite_seguro * 3,),
            ).fetchall()

        pendientes: list[dict[str, Any]] = []
        for r in rows:
            despachado = _parsear_timestamp_pedido(str(r["despachado_at"] or ""))
            if despachado is None or despachado > corte:
                continue

            estimada = _parsear_fecha_demora(str(r["demora_estimada_at"] or ""))
            if estimada is not None and estimada >= hoy:
                continue

            horas_espera = round((ref_ahora - despachado).total_seconds() / 3600.0, 1)
            nivel_envio = clasificar_nivel(horas_espera, umbrales)
            if filtro_nivel is not None and nivel_envio != filtro_nivel:
                continue

            pendientes.append(
                {
                    "envio_id": int(r["envio_id"]),
                    "pedido_id": int(r["pedido_id"]),
                    "nota_pedido": str(r["nota_pedido"] or ""),
                    "cliente": str(r["cliente"] or ""),
                    "numero_envio": int(r["numero_envio"] or 1),
                    "bultos": int(r["bultos"] or 1),
                    "logistica": str(r["logistica"] or ""),
                    "numero_guia": str(r["numero_guia"] or ""),
                    "despachado_at": str(r["despachado_at"] or ""),
                    "horas_espera": horas_espera,
                    "nivel": nivel_envio,
                    "demora_motivo": str(r["demora_motivo"] or ""),
                    "demora_estimada_at": str(r["demora_estimada_at"] or ""),
                    "pedido_con_envios_activos": bool(r["pedido_con_envios_activos"]),
                }
            )
            if len(pendientes) >= limite_seguro:
                break
        return pendientes


__all__ = [
    "DEFAULT_SLA_ALERTA_TEMPRANA_HORAS",
    "DEFAULT_SLA_ESTANCADOS_HORAS",
    "OrderEventsRepository",
    "registrar_auditoria_en_tx",
    "registrar_evento_pedido_en_tx",
]

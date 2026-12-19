"""Repositorio núcleo CRUD para pedidos, sus ítems y consulta de historial."""

from __future__ import annotations

import json
import logging
import sqlite3
from typing import Any, Callable

from ..core.exceptions import OrderStoreError, OrderValidationError
from .dispatch_repo import _COLUMNAS_SELECT_PEDIDO
from .models import LOGISTICA_OPCIONES, Pedido, clasificar_canal_pedido
from .order_events_repo import registrar_auditoria_en_tx, registrar_evento_pedido_en_tx
from .order_search import (
    DEFAULT_LIMIT_BUSQUEDA_PEDIDOS,
    ResultadoBusquedaPedidos,
    acotar_limite_busqueda,
    escapar_like_sqlite,
    extraer_fecha_iso_desde_termino,
    normalizar_termino_busqueda,
    validar_rol_consulta_pedidos,
)
from .protocols import AuditLogFn, OrderConnectFn
from .state_machine import derivar_estado_ciclo, validar_transicion_oms

logger = logging.getLogger("stockagent.orders.core")


class OrderCoreRepository:
    """Repositorio encargado de las operaciones CRUD núcleo sobre pedidos e ítems."""

    def __init__(
        self,
        connect_fn: OrderConnectFn,
        audit_fn: AuditLogFn,
        register_client_fn: Callable[[str], object] | None = None,
    ) -> None:
        self._connect = connect_fn
        self._audit = audit_fn
        self._register_client = register_client_fn

    @staticmethod
    def map_pedido(row: sqlite3.Row) -> Pedido:
        """Convierte una fila SQLite en una instancia inmutable/tipada de Pedido."""
        claves = row.keys()
        c_id = row["cierre_id"] if "cierre_id" in claves else None
        c_m_id = row["cierre_mercado_id"] if "cierre_mercado_id" in claves else None
        hash_val = row["archivo_hash"] if "archivo_hash" in claves and row["archivo_hash"] else ""
        guia_val = (row["numero_guia"] if "numero_guia" in claves else "") or ""
        return Pedido(
            id=row["id"],
            nota_pedido=row["nota_pedido"],
            numero_pedido=row["numero_pedido"],
            cliente=row["cliente"],
            bultos=row["bultos"],
            logistica=row["logistica"],
            armador=row["armador"],
            tipo_archivo=row["tipo_archivo"],
            nombre_archivo=row["nombre_archivo"],
            agregado=bool(row["agregado"]),
            articulos_descontados=row["articulos_descontados"],
            resumen_items=row["resumen_items"],
            created_at=row["created_at"],
            estado=row["estado"],
            fecha_retiro=row["fecha_retiro"] or "",
            archivo_descuento=row["archivo_descuento"] or "",
            cierre_id=c_id,
            cierre_mercado_id=c_m_id,
            archivo_hash=hash_val,
            numero_guia=guia_val,
            estado_despacho=(row["estado_despacho"] if "estado_despacho" in claves else "armado") or "armado",
            despachado_at=(row["despachado_at"] if "despachado_at" in claves else "") or "",
            despachado_por=(row["despachado_por"] if "despachado_por" in claves else "") or "",
            entregado_at=(row["entregado_at"] if "entregado_at" in claves else "") or "",
            entregado_por=(row["entregado_por"] if "entregado_por" in claves else "") or "",
            canal=(row["canal"] if "canal" in claves else "") or "",
            estado_ciclo=derivar_estado_ciclo(
                row["estado"],
                (row["estado_despacho"] if "estado_despacho" in claves else "armado") or "armado",
                (row["estado_ciclo"] if "estado_ciclo" in claves else "") or "",
            ),
        )

    def obtener_fila_pedido(
        self, connection: sqlite3.Connection, pedido_id: int
    ) -> sqlite3.Row | None:
        return connection.execute(
            f"SELECT {_COLUMNAS_SELECT_PEDIDO} FROM pedidos WHERE id = ?",
            (pedido_id,),
        ).fetchone()

    def existe_nota_pedido(self, nota_pedido: str) -> bool:
        """Indica si ya existe un pedido registrado con la nota especificada."""
        nota = nota_pedido.strip()
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM pedidos WHERE nota_pedido = ? COLLATE NOCASE LIMIT 1",
                (nota,),
            ).fetchone()
            return row is not None

    def registrar_pedido(
        self,
        nota_pedido: str,
        numero_pedido: str,
        cliente: str,
        bultos: int,
        logistica: str,
        armador: str,
        tipo_archivo: str,
        nombre_archivo: str,
        agregado: bool = False,
        articulos_descontados: int = 0,
        resumen_items: str = "",
        fecha_retiro: str = "",
        archivo_descuento: str = "",
        items: list[tuple[str, str, int]] | None = None,
        archivo_hash: str = "",
        numero_guia: str = "",
        items_sin_coincidencia: list[tuple[str, str]] | None = None,
        canal: str = "",
        estado_ciclo: str = "armado",
        rol: str = "",
        detalle_seleccion_parcial: str = "",
    ) -> Pedido:
        """Valida e inserta un nuevo pedido junto a sus ítems, evento OMS y auditoría atómica."""
        nota_pedido = nota_pedido.strip()
        numero_pedido = numero_pedido.strip()
        cliente = cliente.strip()
        armador = armador.strip() or "Operario"
        nombre_archivo = nombre_archivo.strip()
        tipo_archivo = tipo_archivo.lower().strip()
        fecha_retiro = fecha_retiro.strip()
        archivo_descuento = archivo_descuento.strip()
        archivo_hash = archivo_hash.strip()
        ciclo_inicial = (estado_ciclo or "armado").strip().lower()
        if ciclo_inicial not in ("reservado", "armado", "en_backorder"):
            raise ValueError(f"Estado de ciclo inicial inválido: '{estado_ciclo}'.")
        canal_normalizado = clasificar_canal_pedido(
            tipo_archivo=tipo_archivo,
            cliente=cliente,
            nombre_archivo=nombre_archivo,
            nota_pedido=nota_pedido,
            logistica=logistica,
            canal_explicito=canal,
        )

        if not nota_pedido:
            raise ValueError("La nota de pedido no puede estar vacía.")
        if not cliente:
            raise ValueError("Debes especificar un cliente.")
        if bultos < 1:
            raise ValueError("La cantidad de bultos debe ser de al menos 1.")
        if logistica not in LOGISTICA_OPCIONES:
            raise ValueError(f"Logística inválida. Opciones permitidas: {', '.join(LOGISTICA_OPCIONES)}")
        if tipo_archivo not in ("pdf", "excel", "docx"):
            raise ValueError("Tipo de archivo inválido (debe ser pdf, excel o docx).")

        try:
            with self._connect() as connection, connection:
                cursor = connection.execute(
                    """
                    INSERT INTO pedidos (
                        nota_pedido, numero_pedido, cliente, bultos, logistica, armador,
                        tipo_archivo, nombre_archivo, agregado, articulos_descontados, resumen_items,
                        fecha_retiro, archivo_descuento, archivo_hash, numero_guia, items_sin_coincidencia,
                        canal, estado_ciclo
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        nota_pedido,
                        numero_pedido,
                        cliente,
                        bultos,
                        logistica,
                        armador,
                        tipo_archivo,
                        nombre_archivo,
                        int(agregado),
                        articulos_descontados,
                        resumen_items,
                        fecha_retiro,
                        archivo_descuento,
                        archivo_hash,
                        (numero_guia or "").strip(),
                        json.dumps(items_sin_coincidencia or [], ensure_ascii=False),
                        canal_normalizado,
                        ciclo_inicial,
                    ),
                )
                nuevo_id = cursor.lastrowid
                if items:
                    connection.executemany(
                        """
                        INSERT INTO pedido_items (pedido_id, codigo, descripcion, cantidad, cantidad_solicitada, estado_linea)
                        VALUES (?, ?, ?, ?, ?, 'pendiente')
                        """,
                        [(nuevo_id, str(cod).strip(), str(desc).strip(), int(cant), int(cant)) for cod, desc, cant in items],
                    )
                accion_audit = "RESERVAR_PEDIDO" if ciclo_inicial == "reservado" else "CARGAR_PEDIDO"
                registrar_evento_pedido_en_tx(
                    connection,
                    pedido_id=int(nuevo_id),
                    nota_pedido=nota_pedido,
                    tipo_evento="CREACION",
                    estado_anterior="",
                    estado_nuevo=ciclo_inicial,
                    usuario=armador,
                    rol=rol,
                    motivo=f"Canal {canal_normalizado} ({bultos} bulto(s))",
                )
                registrar_auditoria_en_tx(
                    connection,
                    usuario=armador,
                    accion=accion_audit,
                    detalle=f"Remito {nota_pedido} cargado para '{cliente}' ({bultos} bulto(s), {logistica}) [{ciclo_inicial}]",
                )
                detalle_parcial = (detalle_seleccion_parcial or "").strip()
                if detalle_parcial:
                    registrar_evento_pedido_en_tx(
                        connection,
                        pedido_id=int(nuevo_id),
                        nota_pedido=nota_pedido,
                        tipo_evento="SELECCION_PARCIAL_REMITO",
                        estado_anterior=ciclo_inicial,
                        estado_nuevo=ciclo_inicial,
                        usuario=armador,
                        rol=rol,
                        motivo=detalle_parcial,
                    )
                    registrar_auditoria_en_tx(
                        connection,
                        usuario=armador,
                        accion="SELECCION_PARCIAL_REMITO",
                        detalle=detalle_parcial,
                    )
                row = self.obtener_fila_pedido(connection, nuevo_id)
        except sqlite3.IntegrityError as error:
            raise ValueError(f"La nota de pedido '{nota_pedido}' ya fue registrada previamente.") from error

        return self.map_pedido(row)

    def buscar_pedido_por_hash(self, archivo_hash: str) -> Pedido | None:
        """Busca un pedido activo por el hash SHA-256 del archivo origen."""
        if not archivo_hash:
            return None
        with self._connect() as connection:
            row = connection.execute(
                f"""
                SELECT {_COLUMNAS_SELECT_PEDIDO}
                FROM pedidos
                WHERE archivo_hash = ? AND estado != 'anulado'
                LIMIT 1
                """,
                (archivo_hash.strip(),),
            ).fetchone()
            return self.map_pedido(row) if row is not None else None

    def listar_pedidos(self, limit: int = 50) -> list[Pedido]:
        """Lista los pedidos más recientes en orden descendente por ID."""
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT {_COLUMNAS_SELECT_PEDIDO} FROM pedidos ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self.map_pedido(r) for r in rows]

    @staticmethod
    def _construir_filtro_busqueda_pedidos(
        termino_limpio: str,
        *,
        solo_turno_actual: bool,
        incluir_anulados: bool,
    ) -> tuple[str, list[object]]:
        """Construye cláusula WHERE parametrizada y segura con escape de comodines."""
        patron = f"%{escapar_like_sqlite(termino_limpio)}%"
        condiciones_texto = [
            "nota_pedido LIKE ? ESCAPE '\\' COLLATE NOCASE",
            "numero_pedido LIKE ? ESCAPE '\\' COLLATE NOCASE",
            "cliente LIKE ? ESCAPE '\\' COLLATE NOCASE",
            "logistica LIKE ? ESCAPE '\\' COLLATE NOCASE",
            "armador LIKE ? ESCAPE '\\' COLLATE NOCASE",
            "numero_guia LIKE ? ESCAPE '\\' COLLATE NOCASE",
            "nombre_archivo LIKE ? ESCAPE '\\' COLLATE NOCASE",
            "fecha_retiro LIKE ? ESCAPE '\\' COLLATE NOCASE",
            "created_at LIKE ? ESCAPE '\\'",
        ]
        params: list[object] = [patron] * len(condiciones_texto)

        fecha_iso = extraer_fecha_iso_desde_termino(termino_limpio)
        if fecha_iso:
            patron_fecha = f"%{escapar_like_sqlite(fecha_iso)}%"
            condiciones_texto.append("created_at LIKE ? ESCAPE '\\'")
            condiciones_texto.append("fecha_retiro LIKE ? ESCAPE '\\' COLLATE NOCASE")
            params.extend((patron_fecha, patron_fecha))

        clausulas_where = [f"({' OR '.join(condiciones_texto)})"]
        if solo_turno_actual:
            clausulas_where.extend(("cierre_id IS NULL", "estado != 'anulado'"))
        elif not incluir_anulados:
            clausulas_where.append("estado != 'anulado'")
        return " AND ".join(clausulas_where), params

    def buscar_pedidos(
        self,
        termino: str,
        *,
        solo_turno_actual: bool = False,
        incluir_anulados: bool = True,
        limit: int = DEFAULT_LIMIT_BUSQUEDA_PEDIDOS,
        rol: str | None = None,
    ) -> ResultadoBusquedaPedidos:
        """Busca pedidos en SQLite con escape de comodines, soporte de fecha local y tope seguro."""
        validar_rol_consulta_pedidos(rol)
        termino_limpio = normalizar_termino_busqueda(termino)
        if not termino_limpio:
            return ResultadoBusquedaPedidos(
                pedidos=(),
                total=0,
                termino_normalizado="",
                solo_turno_actual=bool(solo_turno_actual),
                truncado=False,
            )

        limite_seguro = acotar_limite_busqueda(limit)
        where_sql, params = self._construir_filtro_busqueda_pedidos(
            termino_limpio,
            solo_turno_actual=solo_turno_actual,
            incluir_anulados=incluir_anulados,
        )
        with self._connect() as connection:
            fila_total = connection.execute(
                f"SELECT COUNT(*) AS total FROM pedidos WHERE {where_sql}",
                params,
            ).fetchone()
            total = int(fila_total["total"]) if fila_total is not None else 0
            if total == 0:
                return ResultadoBusquedaPedidos(
                    pedidos=(),
                    total=0,
                    termino_normalizado=termino_limpio,
                    solo_turno_actual=bool(solo_turno_actual),
                    truncado=False,
                )
            rows = connection.execute(
                f"""
                SELECT {_COLUMNAS_SELECT_PEDIDO}
                FROM pedidos
                WHERE {where_sql}
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                [*params, limite_seguro],
            ).fetchall()

        pedidos = tuple(self.map_pedido(r) for r in rows)
        return ResultadoBusquedaPedidos(
            pedidos=pedidos,
            total=total,
            termino_normalizado=termino_limpio,
            solo_turno_actual=bool(solo_turno_actual),
            truncado=total > len(pedidos),
        )

    def obtener_resumen_pedidos_por_fecha(self, limit: int = 30) -> list[dict[str, int | str]]:
        """Agrupa los pedidos armados (no anulados) por fecha en orden descendente."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT SUBSTR(created_at, 1, 10) AS fecha,
                       COUNT(*) AS cantidad_pedidos,
                       COALESCE(SUM(bultos), 0) AS total_bultos,
                       COALESCE(SUM(articulos_descontados), 0) AS total_articulos
                FROM pedidos
                WHERE estado != 'anulado'
                GROUP BY SUBSTR(created_at, 1, 10)
                ORDER BY fecha DESC, cantidad_pedidos DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            {
                "fecha": str(r["fecha"] or ""),
                "cantidad_pedidos": int(r["cantidad_pedidos"] or 0),
                "total_bultos": int(r["total_bultos"] or 0),
                "total_articulos": int(r["total_articulos"] or 0),
            }
            for r in rows
            if r["fecha"]
        ]

    def obtener_pedido_por_id(self, pedido_id: int) -> Pedido | None:
        """Retorna un pedido por su ID primario o None si no existe."""
        with self._connect() as connection:
            row = self.obtener_fila_pedido(connection, pedido_id)
        return self.map_pedido(row) if row is not None else None

    def anular_pedido(
        self,
        pedido_id: int,
        motivo: str = "",
        usuario: str = "Sistema",
        rol: str = "",
    ) -> None:
        """Valida transición OMS, marca el pedido como anulado y registra evento + auditoría atómicamente."""
        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT nota_pedido, estado, estado_despacho, estado_ciclo FROM pedidos WHERE id = ?",
                (pedido_id,),
            ).fetchone()
            if row is None:
                raise OrderStoreError(f"No se encontró el pedido con ID {pedido_id}.")
            remito = str(row["nota_pedido"] or f"ID {pedido_id}")
            ciclo_actual = derivar_estado_ciclo(
                row["estado"],
                row["estado_despacho"] or "armado",
                row["estado_ciclo"] or "",
            )
            validar_transicion_oms(ciclo_actual, "anulado", rol=rol, motivo=motivo)

            connection.execute("DELETE FROM pedidos_bloqueos WHERE pedido_id = ?", (pedido_id,))
            connection.execute(
                "UPDATE pedido_envios SET estado_envio = 'cancelado' WHERE pedido_id = ? AND estado_envio IN ('pendiente', 'armado')",
                (pedido_id,),
            )
            connection.execute(
                "UPDATE pedido_backorders SET estado = 'cancelado', cantidad_pendiente = 0 WHERE pedido_id = ? AND estado IN ('pendiente', 'parcialmente_asignado')",
                (pedido_id,),
            )
            connection.execute(
                "UPDATE pedidos SET estado = 'anulado', estado_ciclo = 'anulado' WHERE id = ?",
                (pedido_id,),
            )
            motivo_txt = motivo.strip() or "Sin especificar"
            registrar_evento_pedido_en_tx(
                connection,
                pedido_id=int(pedido_id),
                nota_pedido=remito,
                tipo_evento="ANULACION",
                estado_anterior=ciclo_actual,
                estado_nuevo="anulado",
                usuario=usuario,
                rol=rol,
                motivo=motivo_txt,
            )
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion="ANULAR_PEDIDO",
                detalle=f"Remito {remito} anulado ({ciclo_actual} → anulado). Motivo: {motivo_txt}",
            )

    def consolidar_estado_pedido_reservado(
        self,
        pedido_id: int,
        usuario: str = "Sistema",
        rol: str = "",
        motivo: str = "",
    ) -> Pedido:
        """Transiciona atómicamente un pedido de `reservado` a `armado` tras consolidar su reserva."""
        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = self.obtener_fila_pedido(connection, pedido_id)
            if row is None:
                raise OrderStoreError(f"No se encontró el pedido con ID {pedido_id}.")
            ped = self.map_pedido(row)
            validar_transicion_oms(ped.estado_ciclo, "armado", rol=rol, motivo=motivo)
            connection.execute(
                "UPDATE pedidos SET estado_ciclo = 'armado', estado_despacho = 'armado' WHERE id = ?",
                (pedido_id,),
            )
            motivo_txt = (motivo or "Reserva consolidada en descuento físico").strip()
            registrar_evento_pedido_en_tx(
                connection,
                pedido_id=int(pedido_id),
                nota_pedido=ped.nota_pedido,
                tipo_evento="CONSOLIDACION_RESERVA",
                estado_anterior=ped.estado_ciclo,
                estado_nuevo="armado",
                usuario=usuario,
                rol=rol,
                motivo=motivo_txt,
            )
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion="CONSOLIDAR_PEDIDO",
                detalle=f"Remito {ped.nota_pedido}: {ped.estado_ciclo} → armado ({motivo_txt})",
            )
            row_act = self.obtener_fila_pedido(connection, pedido_id)
            return self.map_pedido(row_act)

    def registrar_devolucion_pedido(
        self,
        pedido_id: int,
        motivo: str,
        usuario: str,
        rol: str = "administrador",
    ) -> Pedido:
        """Registra devolución formal RMA (`despachado`/`entregado` → `devuelto`) exclusiva de administrador."""
        motivo_limpio = (motivo or "").strip()
        if not motivo_limpio:
            raise OrderValidationError("Debes indicar un motivo obligatorio para registrar la devolución.")
        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = self.obtener_fila_pedido(connection, pedido_id)
            if row is None:
                raise OrderStoreError(f"No se encontró el pedido con ID {pedido_id}.")
            ped = self.map_pedido(row)
            validar_transicion_oms(ped.estado_ciclo, "devuelto", rol=rol, motivo=motivo_limpio)
            connection.execute("DELETE FROM pedidos_bloqueos WHERE pedido_id = ?", (pedido_id,))
            connection.execute(
                "UPDATE pedidos SET estado_ciclo = 'devuelto' WHERE id = ?",
                (pedido_id,),
            )
            registrar_evento_pedido_en_tx(
                connection,
                pedido_id=int(pedido_id),
                nota_pedido=ped.nota_pedido,
                tipo_evento="DEVOLUCION_RMA",
                estado_anterior=ped.estado_ciclo,
                estado_nuevo="devuelto",
                usuario=usuario,
                rol=rol,
                motivo=motivo_limpio,
            )
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion="DEVOLVER_PEDIDO",
                detalle=f"Remito {ped.nota_pedido}: {ped.estado_ciclo} → devuelto (RMA). Motivo: {motivo_limpio}",
            )
            row_act = self.obtener_fila_pedido(connection, pedido_id)
            return self.map_pedido(row_act)

    def eliminar_pedido(
        self,
        pedido_id: int,
        motivo: str = "",
        usuario: str = "Sistema",
        registrar_auditoria: bool = True,
    ) -> Pedido:
        """Elimina físicamente un pedido no despachado y sus registros asociados, permitiendo recargar su remito."""
        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = self.obtener_fila_pedido(connection, pedido_id)
            if row is None:
                raise OrderStoreError(f"No se encontró el pedido con ID {pedido_id}.")
            pedido_eliminado = self.map_pedido(row)
            ciclo_actual = derivar_estado_ciclo(
                pedido_eliminado.estado,
                pedido_eliminado.estado_despacho,
                pedido_eliminado.estado_ciclo,
            )
            if ciclo_actual in ("despachado", "parcialmente_despachado", "entregado"):
                raise OrderValidationError(
                    f"No se puede eliminar físicamente el pedido #{pedido_eliminado.nota_pedido} en estado '{ciclo_actual}'. "
                    "Usa el flujo de devolución RMA ('devuelto')."
                )
            connection.execute("DELETE FROM pedidos_bloqueos WHERE pedido_id = ?", (pedido_id,))
            connection.execute(
                "DELETE FROM despacho_bultos_escaneados WHERE pedido_id = ?",
                (pedido_id,),
            )
            connection.execute("DELETE FROM pedido_items WHERE pedido_id = ?", (pedido_id,))
            tx_prefijo = f"PED_{pedido_eliminado.nota_pedido}_%"
            connection.execute(
                "DELETE FROM transacciones_procesadas WHERE accion = 'CREAR_PEDIDO' AND (detalle = ? OR tx_id LIKE ?)",
                (pedido_eliminado.nota_pedido, tx_prefijo),
            )
            connection.execute("DELETE FROM pedidos WHERE id = ?", (pedido_id,))
            if registrar_auditoria:
                registrar_auditoria_en_tx(
                    connection,
                    usuario=usuario,
                    accion="ELIMINAR_PEDIDO",
                    detalle=(
                        f"Pedido #{pedido_eliminado.nota_pedido} ({pedido_eliminado.cliente}) eliminado definitivamente. "
                        f"Motivo: {motivo.strip() or 'Sin especificar'}"
                    ),
                )
        return pedido_eliminado

    def obtener_items_sin_coincidencia(self, pedido_id: int) -> list[tuple[str, str]]:
        """Devuelve la lista JSON de ítems sin coincidencia guardada para un pedido."""
        with self._connect() as connection:
            row = connection.execute(
                "SELECT items_sin_coincidencia FROM pedidos WHERE id = ?",
                (pedido_id,),
            ).fetchone()
        if not row or not row["items_sin_coincidencia"]:
            return []
        try:
            items = json.loads(row["items_sin_coincidencia"])
            return [(str(desc), str(mot)) for desc, mot in items]
        except Exception:
            return []

    def guardar_items_sin_coincidencia(self, pedido_id: int, items: list[tuple[str, str]]) -> None:
        """Guarda el detalle JSON de ítems sin coincidencia para un pedido."""
        with self._connect() as connection, connection:
            connection.execute(
                "UPDATE pedidos SET items_sin_coincidencia = ? WHERE id = ?",
                (json.dumps(items or [], ensure_ascii=False), pedido_id),
            )

    def obtener_items_pedido(self, pedido_id: int) -> list[tuple[str, str, int]]:
        """Retorna los ítems descontados asociados a un pedido."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT codigo, descripcion, cantidad
                FROM pedido_items
                WHERE pedido_id = ?
                ORDER BY id ASC
                """,
                (pedido_id,),
            ).fetchall()
        return [(r["codigo"], r["descripcion"], int(r["cantidad"])) for r in rows]

    def obtener_items_pendientes_picking(self, pedido_id: int) -> list[tuple[str, str, int]]:
        """Retorna únicamente los ítems con saldo pendiente de armado/picking.

        - Si el pedido posee envíos parciales (`pedido_envios`) activos, suma solo los ítems
          de los envíos en estado `'pendiente'` o `'armado'` (excluye envíos ya despachados/entregados).
        - En pedidos estándar sin envíos parciales, descuenta `cantidad_despachada` y `cantidad_cancelada`
          y excluye líneas con saldo neto `<= 0`.
        """
        with self._connect() as connection:
            tiene_envios = connection.execute(
                """
                SELECT 1
                FROM pedido_envios
                WHERE pedido_id = ? AND estado_envio != 'cancelado'
                LIMIT 1
                """,
                (int(pedido_id),),
            ).fetchone()
            if tiene_envios is not None:
                rows = connection.execute(
                    """
                    SELECT ei.codigo AS codigo,
                           COALESCE(pi.descripcion, ei.codigo) AS descripcion,
                           SUM(ei.cantidad) AS pendiente
                    FROM pedido_envio_items ei
                    JOIN pedido_envios e ON e.id = ei.envio_id
                    LEFT JOIN pedido_items pi ON pi.id = ei.pedido_item_id
                    WHERE e.pedido_id = ?
                      AND e.estado_envio IN ('pendiente', 'armado')
                    GROUP BY ei.codigo, COALESCE(pi.descripcion, ei.codigo)
                    HAVING SUM(ei.cantidad) > 0
                    ORDER BY MIN(ei.id) ASC
                    """,
                    (int(pedido_id),),
                ).fetchall()
                return [(str(r["codigo"]), str(r["descripcion"]), int(r["pendiente"])) for r in rows]

            rows = connection.execute(
                """
                SELECT codigo,
                       descripcion,
                       MAX(
                           0,
                           (CASE WHEN cantidad_solicitada > 0 THEN cantidad_solicitada ELSE cantidad END)
                           - COALESCE(cantidad_despachada, 0)
                           - COALESCE(cantidad_cancelada, 0)
                       ) AS pendiente
                FROM pedido_items
                WHERE pedido_id = ?
                ORDER BY id ASC
                """,
                (int(pedido_id),),
            ).fetchall()
        return [
            (str(r["codigo"]), str(r["descripcion"]), int(r["pendiente"]))
            for r in rows
            if int(r["pendiente"]) > 0
        ]

    def obtener_items_pedidos_lote(
        self, pedido_ids: list[int] | tuple[int, ...]
    ) -> dict[int, list[tuple[str, str, int]]]:
        """Retorna un mapeo {pedido_id: [(codigo, descripcion, cantidad), ...]} para múltiples pedidos en una consulta."""
        ids_validos = [int(pid) for pid in pedido_ids if pid is not None and int(pid) > 0]
        if not ids_validos:
            return {}
        placeholders = ", ".join("?" for _ in ids_validos)
        resultado: dict[int, list[tuple[str, str, int]]] = {pid: [] for pid in ids_validos}
        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT pedido_id, codigo, descripcion, cantidad
                FROM pedido_items
                WHERE pedido_id IN ({placeholders})
                ORDER BY pedido_id ASC, id ASC
                """,
                ids_validos,
            ).fetchall()
        for r in rows:
            resultado[r["pedido_id"]].append((r["codigo"], r["descripcion"], int(r["cantidad"])))
        return resultado

    @staticmethod
    def _calcular_cambios_metadatos_pedido(
        pedido_actual: Pedido,
        *,
        cliente: str | None = None,
        numero_pedido: str | None = None,
        bultos: int | None = None,
        logistica: str | None = None,
        fecha_retiro: str | None = None,
        numero_guia: str | None = None,
    ) -> tuple[list[str], list[str], list[Any], str]:
        """Valida y calcula únicamente las columnas efectivamente modificadas de un pedido."""
        cambios: list[str] = []
        set_clauses: list[str] = []
        set_params: list[Any] = []
        cliente_registrable = ""

        if cliente is not None:
            nuevo_cliente = cliente.strip()
            if nuevo_cliente != pedido_actual.cliente:
                if not nuevo_cliente:
                    raise OrderStoreError("El nombre del cliente no puede estar vacío.")
                cambios.append(f"Cliente: '{pedido_actual.cliente}' → '{nuevo_cliente}'")
                set_clauses.append("cliente = ?")
                set_params.append(nuevo_cliente)
                cliente_registrable = nuevo_cliente

        if numero_pedido is not None:
            nuevo_num_pedido = numero_pedido.strip()
            if nuevo_num_pedido != pedido_actual.numero_pedido:
                cambios.append(f"N° Pedido: '{pedido_actual.numero_pedido}' → '{nuevo_num_pedido}'")
                set_clauses.append("numero_pedido = ?")
                set_params.append(nuevo_num_pedido)

        if bultos is not None:
            nuevo_bultos = int(bultos)
            if nuevo_bultos < 1:
                raise OrderStoreError("La cantidad de bultos debe ser al menos 1.")
            if nuevo_bultos != pedido_actual.bultos:
                cambios.append(f"Bultos: {pedido_actual.bultos} → {nuevo_bultos}")
                set_clauses.append("bultos = ?")
                set_params.append(nuevo_bultos)

        if logistica is not None:
            nueva_logistica = logistica.strip()
            if nueva_logistica not in LOGISTICA_OPCIONES:
                raise OrderStoreError(
                    f"Logística inválida: '{nueva_logistica}'. Debe ser una de: {', '.join(LOGISTICA_OPCIONES)}"
                )
            if nueva_logistica != pedido_actual.logistica:
                cambios.append(f"Logística: '{pedido_actual.logistica}' → '{nueva_logistica}'")
                set_clauses.append("logistica = ?")
                set_params.append(nueva_logistica)

        if fecha_retiro is not None:
            nueva_fecha_retiro = fecha_retiro.strip()
            if nueva_fecha_retiro != pedido_actual.fecha_retiro:
                cambios.append(f"Fecha Retiro: '{pedido_actual.fecha_retiro}' → '{nueva_fecha_retiro}'")
                set_clauses.append("fecha_retiro = ?")
                set_params.append(nueva_fecha_retiro)

        if numero_guia is not None:
            nuevo_numero_guia = numero_guia.strip()
            if nuevo_numero_guia != pedido_actual.numero_guia:
                cambios.append(f"N° Guía: '{pedido_actual.numero_guia}' → '{nuevo_numero_guia}'")
                set_clauses.append("numero_guia = ?")
                set_params.append(nuevo_numero_guia)

        return cambios, set_clauses, set_params, cliente_registrable

    def actualizar_datos_pedido(
        self,
        pedido_id: int,
        cliente: str | None = None,
        numero_pedido: str | None = None,
        bultos: int | None = None,
        logistica: str | None = None,
        fecha_retiro: str | None = None,
        usuario: str = "Sistema",
        numero_guia: str | None = None,
    ) -> Pedido:
        """Actualiza metadatos editables de un pedido en una única transacción `BEGIN IMMEDIATE`."""
        cliente_registrable = ""
        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = self.obtener_fila_pedido(connection, pedido_id)
            if row is None:
                raise OrderStoreError(f"No se encontró el pedido con ID {pedido_id}.")
            pedido_actual = self.map_pedido(row)

            cambios, set_clauses, set_params, cliente_registrable = self._calcular_cambios_metadatos_pedido(
                pedido_actual,
                cliente=cliente,
                numero_pedido=numero_pedido,
                bultos=bultos,
                logistica=logistica,
                fecha_retiro=fecha_retiro,
                numero_guia=numero_guia,
            )
            if not cambios:
                return pedido_actual

            set_params.append(pedido_id)
            connection.execute(
                f"UPDATE pedidos SET {', '.join(set_clauses)} WHERE id = ?",
                tuple(set_params),
            )
            detalle_cambios = "; ".join(cambios)
            registrar_evento_pedido_en_tx(
                connection,
                pedido_id=int(pedido_id),
                nota_pedido=pedido_actual.nota_pedido,
                tipo_evento="MODIFICACION",
                estado_anterior=pedido_actual.estado_ciclo,
                estado_nuevo=pedido_actual.estado_ciclo,
                usuario=usuario,
                motivo=detalle_cambios,
            )
            registrar_auditoria_en_tx(
                connection,
                usuario=usuario,
                accion="MODIFICAR_PEDIDO",
                detalle=f"Pedido #{pedido_actual.nota_pedido} modificado: {detalle_cambios}",
            )
            row_act = self.obtener_fila_pedido(connection, pedido_id)
            pedido_actualizado = self.map_pedido(row_act)

        if cliente_registrable and self._register_client is not None:
            try:
                self._register_client(cliente_registrable)
            except Exception as exc:
                logger.warning("No se pudo registrar automáticamente cliente '%s': %s", cliente_registrable, exc)

        return pedido_actualizado

"""Pruebas unitarias para validación de índices optimizados y migración v4 de SQLite."""

from __future__ import annotations

import sqlite3
import unittest

from src.orders.schema import ORDERS_SCHEMA_VERSION, inicializar_esquema_pedidos


class TestOrdersDbIndexesMigration(unittest.TestCase):
    def setUp(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.row_factory = sqlite3.Row

    def tearDown(self):
        self.connection.close()

    def test_inicializar_esquema_version_y_nuevos_indices(self):
        # Ejecutar inicialización y migraciones
        inicializar_esquema_pedidos(self.connection)

        # Verificar versión de esquema
        cursor = self.connection.execute("PRAGMA user_version")
        version = cursor.fetchone()[0]
        self.assertEqual(version, ORDERS_SCHEMA_VERSION)
        self.assertEqual(version, 10)

        # Consultar índices creados en sqlite_master
        indices_rows = self.connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index'"
        ).fetchall()
        nombres_indices = {r["name"] for r in indices_rows}

        indices_esperados = {
            "idx_pedidos_despacho_compuesto",
            "idx_pedidos_despacho_fecha",
            "idx_pedidos_despacho_expr",
            "idx_pedidos_armador",
            "idx_pedidos_pendientes_cierre",
            "idx_logs_auditoria_accion",
            "idx_logs_auditoria_usuario",
            "idx_logs_auditoria_created",
            "idx_cierres_jornada_created",
            "idx_cierres_jornada_usuario",
            "idx_cierres_mercado_created",
            "idx_chat_bot_eventos_created",
            "idx_chat_bot_eventos_rol_resultado",
            "idx_chat_bot_eventos_intencion",
            "idx_pedido_eventos_pedido",
            "idx_pedidos_sla_estancados",
            "idx_tx_compensaciones_estado",
            "idx_pedido_envios_pedido",
            "idx_pedido_envio_items_envio",
            "idx_pedido_backorders_fifo",
            "idx_pedido_backorders_pedido",
            "idx_pedido_devoluciones_rma_pedido",
        }
        for idx in indices_esperados:
            self.assertIn(idx, nombres_indices, f"El índice {idx} debe existir en el esquema SQLite.")

    def test_explain_query_plan_utiliza_indices_optimizados(self):
        inicializar_esquema_pedidos(self.connection)

        # Insertar datos mínimos de prueba
        self.connection.execute(
            """
            INSERT INTO pedidos (nota_pedido, cliente, logistica, armador, tipo_archivo, nombre_archivo, estado, estado_despacho)
            VALUES ('REMITO-TEST-1', 'CLIENTE PRUEBA', 'Transporte', 'operador1', 'pdf', 'remito.pdf', 'descontado', 'armado')
            """
        )
        self.connection.execute(
            """
            INSERT INTO logs_auditoria (usuario, accion, detalle)
            VALUES ('admin', 'LOGIN', 'Sesion iniciada')
            """
        )
        self.connection.commit()

        # 1. Plan de consulta para pedidos pendientes de cierre (índice parcial)
        plan_cierre = self.connection.execute(
            "EXPLAIN QUERY PLAN SELECT id FROM pedidos INDEXED BY idx_pedidos_pendientes_cierre WHERE cierre_id IS NULL AND estado = 'descontado' ORDER BY id ASC"
        ).fetchall()
        detalles_cierre = " ".join(r["detail"] for r in plan_cierre)
        self.assertIn("idx_pedidos_pendientes_cierre", detalles_cierre)

        # 2. Plan de consulta para logs de auditoría por acción
        plan_audit = self.connection.execute(
            "EXPLAIN QUERY PLAN SELECT id FROM logs_auditoria WHERE accion = 'LOGIN' ORDER BY id DESC"
        ).fetchall()
        detalles_audit = " ".join(r["detail"] for r in plan_audit)
        self.assertIn("idx_logs_auditoria_accion", detalles_audit)

        # 3. Plan de consulta para despacho por estado compuesto
        plan_despacho = self.connection.execute(
            "EXPLAIN QUERY PLAN SELECT id FROM pedidos WHERE estado = 'descontado' AND estado_despacho = 'armado' ORDER BY id DESC"
        ).fetchall()
        detalles_despacho = " ".join(r["detail"] for r in plan_despacho)
        self.assertIn("idx_pedidos_despacho_compuesto", detalles_despacho)

    def test_idempotencia_inicializacion(self):
        # Ejecutar dos veces seguidas no debe generar excepciones ni duplicaciones
        inicializar_esquema_pedidos(self.connection)
        inicializar_esquema_pedidos(self.connection)

        cursor = self.connection.execute("PRAGMA user_version")
        self.assertEqual(cursor.fetchone()[0], ORDERS_SCHEMA_VERSION)


if __name__ == "__main__":
    unittest.main()

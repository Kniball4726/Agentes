"""Tests unitarios para la modularización de los diálogos de Clientes y Módulo Despacho."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

import flet as ft

from src.auth import User
from src.orders import OrderStore
from src.ui.dialogs.clientes_modales import (
    abrir_dialogo_editar_cliente,
    abrir_dialogo_eliminar_cliente,
    construir_fila_cliente,
    construir_placeholder_clientes,
    formatear_subtitulo_cliente,
)
from src.ui.dialogs.despacho_feedback import (
    COLORES_FEEDBACK,
    actualizar_estilos_tabs,
    construir_banner_feedback,
    construir_banner_solo_lectura,
)
from src.ui.dialogs.dlg_clientes import mostrar_dialogo_gestion_clientes
from src.ui.dialogs.dlg_modulo_despacho import (
    construir_vista_modulo_despacho,
    mostrar_modulo_despacho,
)


class TestClientesYDespachoDialogs(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "pedidos_test.sqlite3"
        self.store = OrderStore(self.db_path)

        self.mock_page = MagicMock()
        self.dialogos = []
        self.mock_page.show_dialog = lambda d: self.dialogos.append(d)
        self.mock_page.pop_dialog = lambda: self.dialogos.pop() if self.dialogos else None

        self.interfaz = MagicMock()
        self.interfaz.page = self.mock_page
        self.interfaz.order_store = self.store
        self.interfaz.modo_oscuro = True
        self.interfaz.borde = "#333333"
        self.interfaz.fondo = "#111111"
        self.interfaz.texto = "#FFFFFF"
        self.interfaz.secundario = "#888888"
        self.interfaz.superficie = "#222222"
        self.interfaz.es_pantalla_movil = False
        self.interfaz.ancho_adaptable = lambda w: w
        self.interfaz.alto_adaptable = lambda h: h
        self.interfaz.boton_dialogo = lambda txt, on_clk: ft.TextButton(txt, on_click=on_clk)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_formatear_subtitulo_cliente(self):
        cli = MagicMock()
        cli.codigo = "C-100"
        cli.direccion = "Av. Corrientes 1234"
        cli.created_at = "2026-11-29 10:00:00"
        res = formatear_subtitulo_cliente(cli)
        self.assertIn("Cód: C-100", res)
        self.assertIn("📍 Av. Corrientes 1234", res)
        self.assertIn("Alta: 2026-11-29", res)

    def test_construir_placeholder_clientes(self):
        vacio = construir_placeholder_clientes(self.interfaz, "")
        self.assertIn("No hay clientes", vacio.content.value)
        filtrado = construir_placeholder_clientes(self.interfaz, "Dietetica")
        self.assertIn("No se encontraron", filtrado.content.value)

    def test_construir_fila_cliente(self):
        cli = MagicMock()
        cli.nombre = "DIETETICA INTEGRAL"
        cli.codigo = "0100"
        cli.direccion = "Calle 50"
        cli.created_at = "2026-11-29 12:00:00"
        fila = construir_fila_cliente(self.interfaz, cli, MagicMock(), MagicMock())
        self.assertIsInstance(fila, ft.Container)
        self.assertEqual(fila.content.controls[1].controls[0].value, "DIETETICA INTEGRAL")

    def test_dialogo_gestion_clientes_operador(self):
        self.interfaz.usuario_actual = User(1, "op1", "operador", True)
        self.interfaz.exigir_roles = lambda *r: "operador" in r

        mostrar_dialogo_gestion_clientes(self.interfaz)
        self.assertEqual(len(self.dialogos), 1)
        dlg = self.dialogos[0]
        self.assertIsInstance(dlg, ft.AlertDialog)
        self.assertIn("Gestión de Clientes", dlg.title.controls[1].value)

    def test_dialogo_gestion_clientes_denegado_picker(self):
        self.interfaz.usuario_actual = User(2, "pick1", "picker", True)
        self.interfaz.exigir_roles = lambda *r: "picker" in r and "operador" in r

        mostrar_dialogo_gestion_clientes(self.interfaz)
        self.assertEqual(len(self.dialogos), 0)

    def test_abrir_dialogo_editar_y_eliminar_cliente(self):
        cli = self.store.crear_cliente("CLIENTE TEST", codigo="001", direccion="Calle 1")
        on_guardado = MagicMock()
        on_eliminado = MagicMock()

        abrir_dialogo_editar_cliente(self.interfaz, cli, "admin", on_guardado)
        self.assertEqual(len(self.dialogos), 1)
        self.interfaz.page.pop_dialog()

        abrir_dialogo_eliminar_cliente(self.interfaz, cli, "admin", on_eliminado)
        self.assertEqual(len(self.dialogos), 1)
        self.interfaz.page.pop_dialog()

    def test_despacho_feedback_y_tabs(self):
        estado_ui = {"vista": "pendientes", "pedido_requiere_manual": None}
        banner, fijar_fb, btn_manual = construir_banner_feedback(self.interfaz, True, estado_ui)
        self.assertIsInstance(banner, ft.Container)
        self.assertIn("ok", COLORES_FEEDBACK)

        fijar_fb("Lectura correcta", tipo="ok")
        self.assertEqual(banner.content.controls[1].content.value, "Lectura correcta")

        btn_p = ft.Button("Pendientes")
        btn_d = ft.Button("Despachados")
        actualizar_estilos_tabs(btn_p, btn_d, "pendientes", self.interfaz)
        self.assertIsNotNone(btn_p.bgcolor)

        banner_read = construir_banner_solo_lectura(self.interfaz)
        self.assertIn("solo lectura", banner_read.content.controls[1].value.lower())

    def test_mostrar_modulo_despacho_dialogo(self):
        self.interfaz.usuario_actual = User(1, "desp1", "despachador", True)
        self.interfaz.exigir_roles = lambda *r: "despachador" in r

        mostrar_modulo_despacho(self.interfaz)
        self.assertEqual(len(self.dialogos), 1)
        dlg = self.dialogos[0]
        self.assertIn("Módulo Despacho", dlg.title.controls[1].value)

    def test_construir_vista_despacho_administrador(self):
        self.interfaz.usuario_actual = User(2, "admin1", "administrador", True)
        self.interfaz.exigir_roles = lambda *r: "administrador" in r

        vista, refrescar_fn = construir_vista_modulo_despacho(self.interfaz, modo_dialogo=True)
        self.assertIsInstance(vista, ft.Container)
        refrescar_fn()


if __name__ == "__main__":
    unittest.main()

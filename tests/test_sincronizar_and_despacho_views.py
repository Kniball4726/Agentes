"""Pruebas unitarias para las vistas de sincronización de Excel y módulo despacho."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

import flet as ft

from src.orders import Pedido
from src.ui.dialogs.despacho_vista_builder import (
    construir_dialogo_modulo_despacho,
    construir_lista_pedidos_render,
)
from src.ui.dialogs.sincronizar_excel_views import (
    construir_banner_advertencia_excel,
    construir_dialogo_sincronizar_excel,
    construir_header_entorno,
    construir_tarjeta_accion_sincronizacion,
)


class TestSincronizarExcelViews(unittest.TestCase):
    def test_construir_header_entorno(self):
        f_ruta_qa, f_env_qa = construir_header_entorno("Productos_QA.xlsx", True, ft.Colors.GREY_400)
        self.assertIsInstance(f_ruta_qa, ft.Row)
        self.assertIsInstance(f_env_qa, ft.Row)

        f_ruta_prod, f_env_prod = construir_header_entorno("Productos.xlsx", False, ft.Colors.GREY_400)
        self.assertIsInstance(f_ruta_prod, ft.Row)
        self.assertIsInstance(f_env_prod, ft.Row)

    def test_construir_banner_y_tarjeta(self):
        banner = construir_banner_advertencia_excel(modo_oscuro=True)
        self.assertIsInstance(banner, ft.Container)

        card = construir_tarjeta_accion_sincronizacion(
            titulo="Acción",
            descripcion="Detalle",
            icono=ft.Icons.SYNC,
            icono_color=ft.Colors.BLUE,
            boton=ft.Button("Ejecutar"),
            color_secundario=ft.Colors.GREY_400,
        )
        self.assertIsInstance(card, ft.Card)

    def test_construir_dialogo(self):
        interfaz = MagicMock()
        dlg = construir_dialogo_sincronizar_excel(interfaz, 600, ft.Container())
        self.assertIsInstance(dlg, ft.AlertDialog)


class TestDespachoVistaBuilder(unittest.TestCase):
    def setUp(self):
        self.interfaz = MagicMock()
        self.interfaz.texto = ft.Colors.WHITE
        self.interfaz.secundario = ft.Colors.GREY_400
        self.interfaz.borde = ft.Colors.GREY_700
        self.interfaz.modo_oscuro = True

    def test_construir_lista_pedidos_render_vacio(self):
        cb = MagicMock()
        controles = construir_lista_pedidos_render(
            self.interfaz,
            filtrados=[],
            mapa_bultos={},
            solo_lectura=False,
            vista="pendientes",
            destacado_id=None,
            on_despachar_manual=cb,
        )
        self.assertEqual(len(controles), 1)

    def test_construir_lista_pedidos_render_pendientes(self):
        cb = MagicMock()
        p1 = Pedido(
            id=1,
            nota_pedido="NP-001",
            numero_pedido="001",
            cliente="Cliente 1",
            bultos=2,
            logistica="Transporte",
            armador="Picker 1",
            tipo_archivo="pdf",
            nombre_archivo="pedido1.pdf",
            agregado=False,
            articulos_descontados=5,
            resumen_items="5 items",
            created_at="2026-11-29 10:00:00",
            estado="armado",
        )
        p2 = Pedido(
            id=2,
            nota_pedido="NP-002",
            numero_pedido="002",
            cliente="Cliente 2",
            bultos=1,
            logistica="Transporte",
            armador="Picker 2",
            tipo_archivo="pdf",
            nombre_archivo="pedido2.pdf",
            agregado=False,
            articulos_descontados=3,
            resumen_items="3 items",
            created_at="2026-11-29 11:00:00",
            estado="armado",
        )

        controles = construir_lista_pedidos_render(
            self.interfaz,
            filtrados=[p1, p2],
            mapa_bultos={1: [1]},
            solo_lectura=False,
            vista="pendientes",
            destacado_id=1,
            on_despachar_manual=cb,
        )
        self.assertEqual(len(controles), 2)
        # El pedido destacado (id=1) debe quedar primero
        self.assertIsInstance(controles[0], ft.Container)

    def test_construir_dialogo_despacho(self):
        dlg_admin = construir_dialogo_modulo_despacho(
            self.interfaz,
            vista_contenido=ft.Container(),
            es_solo_lectura=True,
            ancho_dlg=800,
            alto_dlg=500,
        )
        self.assertIsInstance(dlg_admin, ft.AlertDialog)

        dlg_op = construir_dialogo_modulo_despacho(
            self.interfaz,
            vista_contenido=ft.Container(),
            es_solo_lectura=False,
            ancho_dlg=800,
            alto_dlg=500,
        )
        self.assertIsInstance(dlg_op, ft.AlertDialog)


if __name__ == "__main__":
    unittest.main()

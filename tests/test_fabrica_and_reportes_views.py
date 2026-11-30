"""Pruebas unitarias para las vistas modulares de ingreso de fábrica y reportes."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

import flet as ft

from src.ui.dialogs.ingreso_fabrica_views import (
    construir_dialogo_admin,
    construir_dialogo_operador,
    construir_vista_escaner,
)
from src.ui.dialogs.reportes_views import (
    cargar_opciones_transporte,
    construir_botones_formato,
    construir_dialogo_reportes,
    construir_encabezado_reportes,
    crear_controles_parametros,
)


class TestIngresoFabricaViews(unittest.TestCase):
    def setUp(self):
        self.interfaz = MagicMock()
        self.interfaz.texto = ft.Colors.WHITE
        self.interfaz.secundario = ft.Colors.GREY_400
        self.interfaz.borde = ft.Colors.GREY_700

    def test_construir_vista_escaner(self):
        cb = MagicMock()
        vista = construir_vista_escaner(
            self.interfaz,
            input_cant=ft.TextField(value="12"),
            input_codigo=ft.TextField(),
            texto_feedback=ft.Text(""),
            lista_escaneo_view=ft.ListView(),
            resumen_escaneo_texto=ft.Text(""),
            on_fijar_cant=cb,
            on_ajustar_cant=cb,
            on_procesar_codigo=cb,
        )
        self.assertIsInstance(vista, ft.Container)
        self.assertIsInstance(vista.content, ft.Column)

    def test_construir_dialogos_operador_y_admin(self):
        cb = MagicMock()
        dlg_op = construir_dialogo_operador(
            self.interfaz,
            vista_escaner=ft.Container(),
            btn_confirmar_escaner=ft.Button("Confirmar"),
            on_limpiar=cb,
        )
        self.assertIsInstance(dlg_op, ft.AlertDialog)

        dlg_adm = construir_dialogo_admin(
            self.interfaz,
            modo_sobrescribir=ft.Checkbox(),
            vista_escaner=ft.Container(),
            vista_archivo=ft.Container(),
            btn_tab_escaner=ft.Button("Tab Escaner"),
            btn_tab_archivo=ft.Button("Tab Archivo"),
            on_limpiar=cb,
            on_aplicar=cb,
        )
        self.assertIsInstance(dlg_adm, ft.AlertDialog)


class TestReportesViews(unittest.TestCase):
    def setUp(self):
        self.interfaz = MagicMock()
        self.interfaz.texto = ft.Colors.WHITE
        self.interfaz.secundario = ft.Colors.GREY_400
        self.interfaz.borde = ft.Colors.GREY_700

    def test_cargar_opciones_transporte(self):
        opciones = cargar_opciones_transporte()
        self.assertTrue(any(o.key == "TODOS" for o in opciones))

    def test_crear_controles_parametros(self):
        ctrls = crear_controles_parametros(self.interfaz, hoy_str="2026-11-29")
        self.assertIn("tipo_reporte", ctrls)
        self.assertIn("preset_periodo", ctrls)
        self.assertIn("sku_kardex_input", ctrls)
        self.assertIn("chk_conteo_ciego", ctrls)

    def test_construir_encabezado_botones_y_dialogo(self):
        encabezado = construir_encabezado_reportes(self.interfaz)
        self.assertIsInstance(encabezado, ft.Row)

        cb = MagicMock()
        btn_pdf, btn_excel = construir_botones_formato(
            on_generar_pdf=cb,
            on_generar_excel=cb,
        )
        self.assertIsInstance(btn_pdf, ft.Button)
        self.assertIsInstance(btn_excel, ft.Button)

        dlg = construir_dialogo_reportes(
            self.interfaz,
            contenido=ft.Container(),
            on_cerrar=cb,
        )
        self.assertIsInstance(dlg, ft.AlertDialog)


if __name__ == "__main__":
    unittest.main()

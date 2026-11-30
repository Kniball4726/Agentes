"""Pruebas unitarias para las vistas modulares de control de fábrica y composición de correos."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock

import flet as ft

from src.ui.dialogs.control_ingreso_fabrica_views import (
    construir_dialogo_control_fabrica,
    construir_fila_lector,
    formatear_etiqueta_cierre_parcial,
    formatear_progreso_remito,
)
from src.ui.dialogs.email_composer_views import (
    asunto_por_defecto,
    construir_acciones_correo,
    construir_dialogo_correo,
    construir_placeholder_sin_adjuntos,
    construir_selector_informes,
    construir_tarjeta_adjunto,
    cuerpo_por_defecto,
    recopilar_adjuntos_iniciales,
)


class TestControlIngresoFabricaViews(unittest.TestCase):
    def test_formatear_progreso_remito(self):
        txt, barra = formatear_progreso_remito(
            porcentaje=50.0,
            articulos_controlados=10,
            articulos_esperados=20,
            articulos_ingresados=0,
        )
        self.assertIn("50.0% (10 / 20 un. verificadas)", txt)
        self.assertEqual(barra, 0.5)

        # Con articulos ingresados previamente
        txt_ing, _ = formatear_progreso_remito(
            porcentaje=100.0,
            articulos_controlados=20,
            articulos_esperados=20,
            articulos_ingresados=5,
        )
        self.assertIn("5 un. ya en stock", txt_ing)

    def test_formatear_etiqueta_cierre_parcial(self):
        lbl_con_pend = formatear_etiqueta_cierre_parcial(15)
        self.assertEqual(lbl_con_pend, "📅 Cierre Parcial (15 un.)")

        lbl_sin_pend = formatear_etiqueta_cierre_parcial(0)
        self.assertEqual(lbl_sin_pend, "📅 Cierre Parcial del Día")

    def test_construir_fila_lector(self):
        txt_lector = ft.TextField()
        txt_cantidad = ft.TextField(value="1")
        cb = MagicMock()
        fila = construir_fila_lector(txt_lector, txt_cantidad, cb)
        self.assertIsInstance(fila, ft.Row)
        self.assertEqual(len(fila.controls), 3)

    def test_construir_dialogo_control_fabrica(self):
        interfaz = MagicMock()
        cb = MagicMock()
        dlg = construir_dialogo_control_fabrica(
            interfaz,
            ancho=600,
            selector_planes=ft.Dropdown(),
            lbl_plan_titulo=ft.Text("Plan"),
            lbl_progreso_txt=ft.Text("100%"),
            barra_progreso=ft.ProgressBar(),
            banner_feedback=ft.Container(),
            fila_lector=ft.Row(),
            lista_items=ft.ListView(),
            btn_cierre_parcial=ft.Button("Parcial"),
            btn_confirmar_stock=ft.Button("Confirmar"),
            on_pausar=cb,
        )
        self.assertIsInstance(dlg, ft.AlertDialog)
        self.assertTrue(dlg.modal)


class TestEmailComposerViews(unittest.TestCase):
    def setUp(self):
        self.interfaz = MagicMock()
        self.interfaz.usuario_actual.username = "operador_test"
        self.interfaz.usuario_actual.role = "master"
        self.interfaz.texto = ft.Colors.WHITE
        self.interfaz.secundario = ft.Colors.GREY_400
        self.interfaz.modo_oscuro = True

    def test_recopilar_adjuntos_iniciales(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            temp_path = Path(f.name)

        try:
            # Lista explícita
            res = recopilar_adjuntos_iniciales(self.interfaz, [temp_path])
            self.assertEqual(res, [temp_path])

            # Fallback informe_seleccionado
            self.interfaz.informe_seleccionado = temp_path
            res_sel = recopilar_adjuntos_iniciales(self.interfaz, None)
            self.assertEqual(res_sel, [temp_path])
        finally:
            temp_path.unlink(missing_ok=True)

    def test_asunto_y_cuerpo_por_defecto(self):
        p_fab = Path("Pedido_Fabrica_123.xlsx")
        self.assertIn("Pedido a Fábrica:", asunto_por_defecto([p_fab]))

        p_rep = Path("Stock_Critico.pdf")
        self.assertIn("Informe de Depósito:", asunto_por_defecto([p_rep]))

        self.assertIn("Informe de Depósito -", asunto_por_defecto([]))

        cuerpo = cuerpo_por_defecto(self.interfaz)
        self.assertIn("Estimados,", cuerpo)
        self.assertIn("operador_test", cuerpo)

    def test_construir_tarjeta_adjunto_y_placeholder(self):
        cb = MagicMock()
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            temp_path = Path(f.name)

        try:
            tarjeta = construir_tarjeta_adjunto(self.interfaz, temp_path, cb)
            self.assertIsInstance(tarjeta, ft.Container)
            self.assertIsInstance(tarjeta.content, ft.Row)

            placeholder = construir_placeholder_sin_adjuntos(self.interfaz)
            self.assertIsInstance(placeholder, ft.Container)
        finally:
            temp_path.unlink(missing_ok=True)

    def test_construir_acciones_y_dialogo_correo(self):
        cb = MagicMock()
        acciones = construir_acciones_correo(self.interfaz, on_enviar=cb, on_cancelar=cb)
        self.assertGreaterEqual(len(acciones), 2)

        dropdown = construir_selector_informes([])
        self.assertIsInstance(dropdown, ft.Dropdown)

        dlg = construir_dialogo_correo(
            self.interfaz,
            titulo="Enviar Correo",
            ancho=500,
            contenedor_adjuntos=ft.Column(),
            dropdown_informes=dropdown,
            on_agregar_dropdown=cb,
            on_examinar_pc=cb,
            destinatarios_input=ft.TextField(),
            asunto_input=ft.TextField(),
            cuerpo_input=ft.TextField(),
            msg_error=ft.Text(),
            acciones=acciones,
        )
        self.assertIsInstance(dlg, ft.AlertDialog)


if __name__ == "__main__":
    unittest.main()

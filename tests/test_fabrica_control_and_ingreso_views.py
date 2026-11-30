"""Pruebas unitarias para helpers de control de fábrica y vistas de ingreso."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

import flet as ft

from src.ui.dialogs.control_ingreso_fabrica_views import (
    construir_controles_estado_control_fabrica,
    construir_selector_planes_fabrica,
)
from src.ui.dialogs.ingreso_fabrica_views import (
    construir_inputs_escaner_fabrica,
    construir_pestanas_admin_fabrica,
)


class TestFabricaControlViews(unittest.TestCase):
    def test_construir_selector_planes_fabrica(self):
        candidatos = [
            {"id": 10, "nombre_remito": "Remito A", "porcentaje": 45.5},
            {"id": 11, "nombre_remito": "Remito B", "porcentaje": 100.0},
        ]
        on_select = MagicMock()
        dd = construir_selector_planes_fabrica(candidatos, plan_actual_id=10, on_select=on_select)
        self.assertIsInstance(dd, ft.Dropdown)
        self.assertEqual(dd.value, "10")
        self.assertEqual(len(dd.options), 2)
        self.assertIn("#10 - Remito A", dd.options[0].text)

    def test_construir_controles_estado_control_fabrica(self):
        interfaz = MagicMock()
        interfaz.texto = ft.Colors.WHITE
        cb_parcial = MagicMock()
        cb_confirmar = MagicMock()

        (
            lbl_titulo,
            lbl_progreso,
            barra_progreso,
            btn_parcial,
            btn_confirmar,
        ) = construir_controles_estado_control_fabrica(
            interfaz,
            on_cierre_parcial=cb_parcial,
            on_confirmar=cb_confirmar,
        )
        self.assertIsInstance(lbl_titulo, ft.Text)
        self.assertIsInstance(lbl_progreso, ft.Text)
        self.assertIsInstance(barra_progreso, ft.ProgressBar)
        self.assertEqual(barra_progreso.value, 0.0)
        self.assertIsInstance(btn_parcial, ft.Button)
        self.assertTrue(btn_parcial.disabled)
        self.assertIsInstance(btn_confirmar, ft.Button)
        self.assertTrue(btn_confirmar.disabled)


class TestFabricaIngresoViews(unittest.TestCase):
    def test_construir_inputs_escaner_fabrica(self):
        interfaz = MagicMock()
        interfaz.secundario = ft.Colors.GREY_400
        cb_submit = MagicMock()
        cb_confirmar = MagicMock()

        (
            txt_cod,
            txt_cant,
            txt_fb,
            lista_view,
            resumen_txt,
            btn_confirm,
        ) = construir_inputs_escaner_fabrica(
            interfaz,
            on_submit=cb_submit,
            on_confirmar=cb_confirmar,
        )
        self.assertIsInstance(txt_cod, ft.TextField)
        self.assertTrue(txt_cod.autofocus)
        self.assertIsInstance(txt_cant, ft.TextField)
        self.assertEqual(txt_cant.value, "12")
        self.assertIsInstance(txt_fb, ft.Text)
        self.assertIsInstance(lista_view, ft.ListView)
        self.assertIsInstance(resumen_txt, ft.Text)
        self.assertIsInstance(btn_confirm, ft.Button)
        self.assertTrue(btn_confirm.disabled)

    def test_construir_pestanas_admin_fabrica(self):
        interfaz = MagicMock()
        interfaz.secundario = ft.Colors.GREY_400
        modo_seleccionado = []

        def on_cambiar(m: str):
            modo_seleccionado.append(m)

        btn_escaner, btn_archivo = construir_pestanas_admin_fabrica(interfaz, on_cambiar)
        self.assertIsInstance(btn_escaner, ft.Button)
        self.assertIsInstance(btn_archivo, ft.Button)

        # Disparar clicks
        btn_escaner.on_click(MagicMock())
        self.assertEqual(modo_seleccionado, ["escaner"])

        btn_archivo.on_click(MagicMock())
        self.assertEqual(modo_seleccionado, ["escaner", "archivo"])


if __name__ == "__main__":
    unittest.main()

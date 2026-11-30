"""Pruebas unitarias para vistas de cierre full y componentes de movimientos rápidos."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

import flet as ft

from src.ui.dialogs.cierre.cierre_full_views import (
    calcular_estado_aviso_cierre_full,
    construir_selector_planes_full,
)
from src.ui.dialogs.dlg_movimientos_rapidos import MotivoIngresoRapido, MotivoSalidaRapida
from src.ui.dialogs.movimientos_rapidos_cards import (
    construir_campos_formulario_movimiento,
    construir_dialogo_movimiento_rapido,
)


class TestCierreFullViews(unittest.TestCase):
    def test_calcular_estado_aviso_cierre_full_final_incompleto(self):
        plan = {
            "id": 10,
            "articulos_totales": 100,
            "articulos_pickeados": 60,
            "articulos_descontados": 20,
            "porcentaje": 60.0,
        }
        resumen, aviso, color, btn_disabled, btn_content = calcular_estado_aviso_cierre_full(
            plan,
            es_final=True,
            es_oscuro=True,
            cierres_prev_count=1,
        )
        self.assertIn("Envío #10: 60 / 100 un. pickeadas (60.0%)", resumen)
        self.assertIn("Pendientes de descontar: 40 un.", resumen)
        self.assertIn("⚠ Cierre con avance del 60.0% (incompleto)", aviso)
        self.assertIn("40 un.", aviso)
        self.assertFalse(btn_disabled)
        self.assertIn("40 un. nuevas", btn_content)

    def test_calcular_estado_aviso_cierre_full_final_completo(self):
        plan = {
            "id": 11,
            "articulos_totales": 50,
            "articulos_pickeados": 50,
            "articulos_descontados": 50,
            "porcentaje": 100.0,
        }
        resumen, aviso, color, btn_disabled, btn_content = calcular_estado_aviso_cierre_full(
            plan,
            es_final=True,
            es_oscuro=False,
            cierres_prev_count=2,
        )
        self.assertIn("Pendientes de descontar: 0 un.", resumen)
        self.assertIn("listo para Cierre de Mercado", aviso)
        self.assertFalse(btn_disabled)
        self.assertEqual("✔ Confirmar Cierre Final", btn_content)

    def test_calcular_estado_aviso_cierre_full_parcial(self):
        plan = {
            "id": 12,
            "articulos_totales": 80,
            "articulos_pickeados": 35,
            "articulos_descontados": 10,
            "porcentaje": 43.75,
        }
        resumen, aviso, color, btn_disabled, btn_content = calcular_estado_aviso_cierre_full(
            plan,
            es_final=False,
            es_oscuro=True,
            cierres_prev_count=1,
        )
        self.assertIn("Se descontarán solo las 25 un. nuevas", aviso)
        self.assertIn("cierres parciales previos: 1", aviso)
        self.assertFalse(btn_disabled)
        self.assertIn("25 un.", btn_content)

    def test_construir_selector_planes_full(self):
        planes = [
            {"id": 1, "nombre_envio": "Envío A", "porcentaje": 25.0},
            {"id": 2, "nombre_envio": "Envío B", "porcentaje": 100.0},
        ]
        dd = construir_selector_planes_full(planes, preseleccionado=2)
        self.assertIsInstance(dd, ft.Dropdown)
        self.assertEqual(dd.value, "2")
        self.assertEqual(len(dd.options), 2)


class TestMovimientosRapidosViews(unittest.TestCase):
    def test_construir_campos_formulario_movimiento(self):
        (
            sw,
            txt_cod,
            txt_qty,
            dd_motivo,
            txt_obs,
            txt_estado,
        ) = construir_campos_formulario_movimiento(
            color_tema=ft.Colors.GREEN_700,
            enum_motivos=MotivoIngresoRapido,
        )
        self.assertIsInstance(sw, ft.Switch)
        self.assertFalse(sw.value)
        self.assertIsInstance(txt_cod, ft.TextField)
        self.assertTrue(txt_cod.autofocus)
        self.assertIsInstance(txt_qty, ft.TextField)
        self.assertEqual(txt_qty.value, "1")
        self.assertIsInstance(dd_motivo, ft.Dropdown)
        self.assertEqual(len(dd_motivo.options), len(MotivoIngresoRapido))
        self.assertIsInstance(txt_obs, ft.TextField)
        self.assertIsInstance(txt_estado, ft.Text)

        # Probar con motivo de salida rápida
        _, _, _, dd_salida, _, _ = construir_campos_formulario_movimiento(
            color_tema=ft.Colors.AMBER_800,
            enum_motivos=MotivoSalidaRapida,
        )
        self.assertEqual(len(dd_salida.options), len(MotivoSalidaRapida))

    def test_construir_dialogo_movimiento_rapido(self):
        interfaz = MagicMock()
        interfaz.texto = ft.Colors.WHITE
        contenido = ft.Column([ft.Text("Contenido")])
        cb_cerrar = MagicMock()
        btn_confirm = ft.Button("Confirmar")

        dlg = construir_dialogo_movimiento_rapido(
            interfaz,
            titulo_texto="Entrada Rápida",
            color_tema=ft.Colors.GREEN_700,
            icono_accion=ft.Icons.INPUT,
            contenido=contenido,
            on_cerrar=cb_cerrar,
            btn_confirmar=btn_confirm,
        )
        self.assertIsInstance(dlg, ft.AlertDialog)
        self.assertTrue(dlg.modal)
        self.assertEqual(len(dlg.actions), 2)


if __name__ == "__main__":
    unittest.main()

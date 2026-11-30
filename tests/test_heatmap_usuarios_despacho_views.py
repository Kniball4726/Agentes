"""Pruebas unitarias para helpers de vistas de heatmap, usuarios y despacho."""

from __future__ import annotations

from dataclasses import dataclass
import unittest
from unittest.mock import MagicMock

import flet as ft

from src.ui.dialogs.despacho_vista_builder import (
    construir_botones_tabs_despacho,
    construir_controles_despacho_inputs,
)
from src.ui.dialogs.heatmap_tabs_views import (
    actualizar_etiquetas_metricas_heatmap,
    construir_controles_heatmap,
)
from src.ui.dialogs.usuarios_form_builder import (
    construir_inputs_nuevo_usuario,
    obtener_usuarios_visibles,
)


@dataclass
class DummyWarehouseMetrics:
    eficiencia_slotting_pct: float
    total_picks: int
    skus_clase_a: int
    skus_clase_b: int
    skus_clase_c: int
    reubicaciones_sugeridas: int


class TestHeatmapViews(unittest.TestCase):
    def test_construir_controles_heatmap(self):
        interfaz = MagicMock()
        interfaz.secundario = ft.Colors.GREY_400
        kpis, contenedores, filtros = construir_controles_heatmap(interfaz)

        self.assertEqual(len(kpis), 4)
        self.assertEqual(len(contenedores), 4)
        self.assertEqual(len(filtros), 4)

        kpi_ef, kpi_pi, kpi_cl, kpi_sug = kpis
        self.assertIsInstance(kpi_ef, ft.Text)
        self.assertIsInstance(kpi_pi, ft.Text)
        self.assertIsInstance(kpi_cl, ft.Text)
        self.assertIsInstance(kpi_sug, ft.Text)

        f_fefo, f_abc, bus_abc, info_slot = filtros
        self.assertIsInstance(f_fefo, ft.Dropdown)
        self.assertEqual(len(f_fefo.options), 4)
        self.assertIsInstance(f_abc, ft.Dropdown)
        self.assertEqual(len(f_abc.options), 4)
        self.assertIsInstance(bus_abc, ft.TextField)
        self.assertIsInstance(info_slot, ft.Text)

    def test_actualizar_etiquetas_metricas_heatmap(self):
        kpi_ef = ft.Text("0%")
        kpi_pi = ft.Text("0")
        kpi_cl = ft.Text("0 / 0 / 0")
        kpi_sug = ft.Text("0")

        metrics_alta = DummyWarehouseMetrics(
            eficiencia_slotting_pct=88.5,
            total_picks=1250,
            skus_clase_a=15,
            skus_clase_b=30,
            skus_clase_c=55,
            reubicaciones_sugeridas=4,
        )
        actualizar_etiquetas_metricas_heatmap(metrics_alta, kpi_ef, kpi_pi, kpi_cl, kpi_sug)
        self.assertEqual(kpi_ef.value, "88.5%")
        self.assertEqual(kpi_ef.color, ft.Colors.GREEN_400)
        self.assertEqual(kpi_pi.value, "1250")
        self.assertEqual(kpi_cl.value, "15A · 30B · 55C")
        self.assertEqual(kpi_sug.value, "4")


class TestUsuariosViews(unittest.TestCase):
    def test_construir_inputs_nuevo_usuario_master(self):
        colores = MagicMock()
        colores.error = ft.Colors.RED_400
        cb_crear = MagicMock()

        (
            u_nom,
            u_apel,
            u_email,
            u_clave,
            u_rol,
            msg,
            btn_crear,
        ) = construir_inputs_nuevo_usuario(
            colores=colores,
            actual_es_master=True,
            on_crear=cb_crear,
        )
        self.assertIsInstance(u_nom, ft.TextField)
        self.assertIsInstance(u_apel, ft.TextField)
        self.assertIsInstance(u_email, ft.TextField)
        self.assertIsInstance(u_clave, ft.TextField)
        self.assertTrue(u_clave.password)
        self.assertIsInstance(u_rol, ft.Dropdown)
        self.assertIn("administrador", [opt.key for opt in u_rol.options])
        self.assertIsInstance(msg, ft.Text)
        self.assertIsInstance(btn_crear, ft.Button)

        # Invocar click
        btn_crear.on_click(MagicMock())
        cb_crear.assert_called_once()

    def test_construir_inputs_nuevo_usuario_admin(self):
        colores = MagicMock()
        cb_crear = MagicMock()
        _, _, _, _, u_rol, _, _ = construir_inputs_nuevo_usuario(
            colores=colores,
            actual_es_master=False,
            on_crear=cb_crear,
        )
        roles = [opt.key for opt in u_rol.options]
        self.assertNotIn("administrador", roles)
        self.assertIn("operador", roles)

    def test_obtener_usuarios_visibles(self):
        interfaz = MagicMock()
        interfaz.user_store.list_users.return_value = ["user1", "user2"]
        res = obtener_usuarios_visibles(interfaz, True, False, None)
        self.assertEqual(res, ["user1", "user2"])
        interfaz.user_store.list_users.assert_called_once()


class TestDespachoViews(unittest.TestCase):
    def test_construir_controles_despacho_inputs(self):
        f_filtro, chk_hoy, f_qr = construir_controles_despacho_inputs(
            puede_despachar=True,
            solo_lectura=False,
        )
        self.assertIsInstance(f_filtro, ft.TextField)
        self.assertIsInstance(chk_hoy, ft.Checkbox)
        self.assertFalse(chk_hoy.visible)
        self.assertIsInstance(f_qr, ft.TextField)
        self.assertTrue(f_qr.autofocus)

        # Modo solo lectura (admin)
        _, chk_admin, f_qr_admin = construir_controles_despacho_inputs(
            puede_despachar=False,
            solo_lectura=True,
        )
        self.assertTrue(chk_admin.visible)
        self.assertFalse(f_qr_admin.autofocus)

    def test_construir_botones_tabs_despacho(self):
        tab_clickeado = []
        btn_pend, btn_desp = construir_botones_tabs_despacho(
            solo_lectura=False,
            on_pendientes=lambda: tab_clickeado.append("pend"),
            on_despachados=lambda: tab_clickeado.append("desp"),
        )
        self.assertIsInstance(btn_pend, ft.Button)
        self.assertIsInstance(btn_desp, ft.Button)

        btn_pend.on_click(MagicMock())
        self.assertEqual(tab_clickeado, ["pend"])

        btn_desp.on_click(MagicMock())
        self.assertEqual(tab_clickeado, ["pend", "desp"])


if __name__ == "__main__":
    unittest.main()

"""Pruebas unitarias para las vistas del catálogo de productos y el mapa de calor (heatmap)."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

import flet as ft

from src.ui.dialogs.heatmap_tabs_views import (
    construir_dialogo_heatmap,
    construir_kpis_heatmap,
    construir_tabs_heatmap,
)
from src.ui.dialogs.productos_catalogo_cards import (
    construir_cabecera_catalogo,
    construir_dialogo_catalogo_productos,
    construir_fila_acciones_catalogo,
    construir_tarjeta_producto_catalogo,
    determinar_estado_stock,
)


class TestProductosCatalogoCards(unittest.TestCase):
    def setUp(self):
        self.interfaz = MagicMock()
        self.interfaz.texto = ft.Colors.WHITE
        self.interfaz.secundario = ft.Colors.GREY_400
        self.interfaz.borde = ft.Colors.GREY_700

    def test_determinar_estado_stock(self):
        txt_agotado, col_agotado = determinar_estado_stock(0, 5, 100)
        self.assertEqual(txt_agotado, "Agotado")
        self.assertEqual(col_agotado, ft.Colors.RED_400)

        txt_bajo, col_bajo = determinar_estado_stock(3, 5, 100)
        self.assertIn("Bajo", txt_bajo)
        self.assertEqual(col_bajo, ft.Colors.AMBER_400)

        txt_sobre, col_sobre = determinar_estado_stock(150, 5, 100)
        self.assertIn("Sobrestock", txt_sobre)
        self.assertEqual(col_sobre, ft.Colors.PURPLE_300)

        txt_opt, col_opt = determinar_estado_stock(50, 5, 100)
        self.assertEqual(txt_opt, "Óptimo")
        self.assertEqual(col_opt, ft.Colors.GREEN_400)

    def test_construir_tarjeta_producto_catalogo(self):
        sm = MagicMock()
        producto = {
            "code": "PROD-10",
            "name": "Sierra Circular",
            "active": True,
            "stock": 12,
            "stock_minimo": 5,
            "stock_maximo": 50,
            "cod_barras": "77912345",
        }
        cb = MagicMock()

        # Vista escritorio
        card_wide = construir_tarjeta_producto_catalogo(
            self.interfaz, producto, sm, cb, es_estrecho=False
        )
        self.assertIsInstance(card_wide, ft.Container)
        self.assertIsInstance(card_wide.content, ft.Row)

        # Vista móvil/estrecha
        card_narrow = construir_tarjeta_producto_catalogo(
            self.interfaz, producto, sm, cb, es_estrecho=True
        )
        self.assertIsInstance(card_narrow, ft.Container)
        self.assertIsInstance(card_narrow.content, ft.Column)

    def test_construir_fila_acciones_cabecera_y_dialogo(self):
        cb = MagicMock()
        busqueda = ft.TextField()

        fila_wide = construir_fila_acciones_catalogo(
            self.interfaz, busqueda, cb, cb, es_estrecho=False
        )
        self.assertIsInstance(fila_wide, ft.Row)

        fila_narrow = construir_fila_acciones_catalogo(
            self.interfaz, busqueda, cb, cb, es_estrecho=True
        )
        self.assertIsInstance(fila_narrow, ft.Column)

        cabecera_wide = construir_cabecera_catalogo(es_estrecho=False)
        self.assertIsInstance(cabecera_wide, ft.Row)

        cabecera_narrow = construir_cabecera_catalogo(es_estrecho=True)
        self.assertIsInstance(cabecera_narrow, ft.Container)

        dlg = construir_dialogo_catalogo_productos(
            self.interfaz,
            ancho=800,
            fila_acciones=fila_wide,
            cabecera=cabecera_wide,
            contenedor_productos=ft.Container(),
        )
        self.assertIsInstance(dlg, ft.AlertDialog)


class TestHeatmapTabsViews(unittest.TestCase):
    def setUp(self):
        self.interfaz = MagicMock()
        self.interfaz.texto = ft.Colors.WHITE
        self.interfaz.secundario = ft.Colors.GREY_400
        self.interfaz.borde = ft.Colors.GREY_700

    def test_construir_kpis_heatmap(self):
        kpis = construir_kpis_heatmap(
            self.interfaz,
            kpi_eficiencia=ft.Text("90%"),
            kpi_picks=ft.Text("150"),
            kpi_clases=ft.Text("10A · 20B · 30C"),
            kpi_sugerencias=ft.Text("3"),
        )
        self.assertIsNotNone(kpis)

    def test_construir_tabs_y_dialogo_heatmap(self):
        cb = MagicMock()
        tabs = construir_tabs_heatmap(
            self.interfaz,
            layout_heatmap_container=ft.Column(),
            info_slot_seleccionado=ft.Text(""),
            filtro_abc_row=ft.Row(),
            lista_abc_container=ft.ListView(),
            lista_sugerencias_container=ft.ListView(),
            reposicion_fefo_container=ft.ListView(),
            filtro_fefo_nivel=ft.Dropdown(),
        )
        self.assertIsInstance(tabs, ft.Tabs)
        self.assertEqual(tabs.length, 4)

        dlg = construir_dialogo_heatmap(
            self.interfaz,
            ancho_dlg=700,
            alto_dlg=500,
            fila_kpis=ft.Container(),
            tabs=tabs,
            on_actualizar=cb,
            on_cerrar=cb,
        )
        self.assertIsInstance(dlg, ft.AlertDialog)


if __name__ == "__main__":
    unittest.main()

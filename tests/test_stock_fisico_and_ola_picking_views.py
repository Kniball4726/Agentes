"""Pruebas unitarias para las vistas desacopladas de stock físico y ola de picking."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

import flet as ft

from src.ui.dialogs.ola_picking_views import (
    construir_dialogo_ola_picking,
    construir_tarjeta_item_ola,
)
from src.ui.dialogs.stock_fisico_views import (
    construir_dialogo_stock_fisico_operario,
    construir_fila_seleccion_archivo_sf,
)


class TestStockFisicoViews(unittest.TestCase):
    """Verifica los constructores de barra de archivos y modal operario de stock físico."""

    def test_construir_fila_seleccion_archivo_sf(self) -> None:
        selector = ft.Dropdown(options=[ft.dropdown.Option("stock.xlsx")])
        clicks = []

        fila = construir_fila_seleccion_archivo_sf(
            selector,
            on_subir_pc=lambda e: clicks.append("subir"),
            on_abrir_carpeta=lambda e: clicks.append("carpeta"),
        )
        self.assertIsInstance(fila, ft.Row)
        self.assertEqual(len(fila.controls), 3)

        # Disparar handlers
        fila.controls[1].on_click("click")
        fila.controls[2].on_click("click")
        self.assertEqual(clicks, ["subir", "carpeta"])

    def test_construir_dialogo_stock_fisico_operario(self) -> None:
        interfaz_mock = MagicMock()
        interfaz_mock.boton_dialogo = MagicMock(
            side_effect=lambda texto, handler: ft.Button(texto, on_click=handler)
        )
        fila = ft.Row()
        resumen = ft.Text("Resumen")
        lista = ft.ListView()

        dialogo = construir_dialogo_stock_fisico_operario(
            interfaz_mock,
            ancho_dlg=680,
            fila_seleccion=fila,
            resumen_texto=resumen,
            lista_comparativa=lista,
            on_relevar_vivo=MagicMock(),
            on_cancelar=MagicMock(),
            on_confirmar=MagicMock(),
        )
        self.assertIsInstance(dialogo, ft.AlertDialog)
        self.assertTrue(dialogo.modal)
        self.assertEqual(len(dialogo.actions), 3)


class TestOlaPickingViews(unittest.TestCase):
    """Verifica los constructores de tarjetas y modal de ola de picking."""

    def test_construir_tarjeta_item_ola_con_ubicacion_y_fefo(self) -> None:
        interfaz_mock = MagicMock()
        interfaz_mock.texto = "#FFFFFF"
        interfaz_mock.secundario = "#888888"
        interfaz_mock.superficie = "#1E1E1E"
        interfaz_mock.borde = "#333333"
        interfaz_mock.page = MagicMock()
        interfaz_mock.page.width = 800

        item = {
            "codigo": "SKU-999",
            "descripcion": "Amoladora Angular",
            "ubicacion": "PAS-02-EST-04",
            "total_unidades": 12,
            "stock_fisico": 20,
            "stock_reservado": 4,
            "stock_disponible": 16,
            "lote_sugerido": "LOTE-2026-A",
            "vencimiento_sugerido": "2027-12-31",
            "pedidos": [
                {"nota_pedido": "1001", "cantidad": 5},
                {"nota_pedido": "1002", "cantidad": 7},
            ],
        }

        card = construir_tarjeta_item_ola(interfaz_mock, item)
        self.assertIsInstance(card, ft.Container)

    def test_construir_tarjeta_item_ola_sin_ubicacion(self) -> None:
        interfaz_mock = MagicMock()
        interfaz_mock.texto = "#FFFFFF"
        interfaz_mock.secundario = "#888888"
        interfaz_mock.superficie = "#1E1E1E"
        interfaz_mock.borde = "#333333"
        interfaz_mock.page = MagicMock()
        interfaz_mock.page.width = 800

        item = {
            "codigo": "SKU-001",
            "descripcion": "Producto General",
            "ubicacion": None,
            "total_unidades": 3,
            "pedidos": [{"nota_pedido": "1003", "cantidad": 3}],
        }

        card = construir_tarjeta_item_ola(interfaz_mock, item)
        self.assertIsInstance(card, ft.Container)

    def test_construir_dialogo_ola_picking(self) -> None:
        interfaz_mock = MagicMock()
        dialogo = construir_dialogo_ola_picking(
            interfaz_mock,
            ancho_dlg=540,
            alto_dlg=380,
            total_pedidos=4,
            total_skus=10,
            total_unidades=50,
            lista_controles=[ft.Text("Item 1")],
            acciones=[ft.Button("Acción")],
        )
        self.assertIsInstance(dialogo, ft.AlertDialog)
        self.assertTrue(dialogo.modal)
        self.assertEqual(len(dialogo.actions), 1)


if __name__ == "__main__":
    unittest.main()

"""Pruebas unitarias para las vistas y controles de Mercado Full e inventario en vivo."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock

import flet as ft

from src.ui.dialogs.inventario_vivo_controls import (
    buscar_producto_en_cache_o_db,
    construir_dialogo_inventario_vivo,
    construir_fila_acciones_inventario,
    construir_fila_chips_cantidad,
)
from src.ui.dialogs.mercado_full_helpers import (
    construir_dialogo_mercado_full,
    construir_fila_preview_full,
    listar_planillas_full,
)


class TestMercadoFullHelpers(unittest.TestCase):
    def setUp(self):
        self.interfaz = MagicMock()
        self.interfaz.texto = ft.Colors.WHITE
        self.interfaz.secundario = ft.Colors.GREY_400
        self.interfaz.modo_oscuro = True

    def test_construir_fila_preview_full(self):
        catalogo = {
            "SKU-OK": (1, "Taladro Percutor", 50),
            "SKU-QUIEBRE": (2, "Lijadora Orbital", 5),
            "SKU-NEGATIVO": (3, "Amoladora", 2),
        }

        # Producto normal
        fila_ok = construir_fila_preview_full(self.interfaz, "SKU-OK", 10, catalogo)
        self.assertIsInstance(fila_ok, ft.Container)

        # Quiebre de stock (resultante <= 5)
        fila_quiebre = construir_fila_preview_full(self.interfaz, "SKU-QUIEBRE", 1, catalogo)
        self.assertIsInstance(fila_quiebre, ft.Container)

        # Stock resultante negativo (2 - 5 = -3)
        fila_negativo = construir_fila_preview_full(self.interfaz, "SKU-NEGATIVO", 5, catalogo)
        self.assertIsInstance(fila_negativo, ft.Container)

        # No existe
        fila_no_existe = construir_fila_preview_full(self.interfaz, "SKU-INEXISTENTE", 1, catalogo)
        self.assertIsInstance(fila_no_existe, ft.Container)

    def test_listar_planillas_full(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            dir_path = Path(tmp_dir)
            (dir_path / "Full_1.xlsx").touch()
            (dir_path / "Full_2.xls").touch()
            (dir_path / "Ignorado.txt").touch()

            interfaz = MagicMock()
            interfaz.menu = MagicMock(spec=[])  # sin _obtener_pendientes_mercado_full

            archivos = listar_planillas_full(interfaz, dir_path)
            self.assertEqual(len(archivos), 2)
            nombres = [a.name for a in archivos]
            self.assertIn("Full_1.xlsx", nombres)
            self.assertIn("Full_2.xls", nombres)

    def test_construir_dialogo_mercado_full(self):
        cb = MagicMock()
        dlg = construir_dialogo_mercado_full(
            self.interfaz,
            ancho=600,
            selector_archivo=ft.Dropdown(),
            resumen_texto=ft.Text(""),
            lista_previsualizacion=ft.ListView(),
            carpeta_full=Path("."),
            on_subir_pc=cb,
            on_confirmar=cb,
        )
        self.assertIsInstance(dlg, ft.AlertDialog)


class TestInventarioVivoControls(unittest.TestCase):
    def setUp(self):
        self.interfaz = MagicMock()
        self.interfaz.texto = ft.Colors.WHITE
        self.interfaz.secundario = ft.Colors.GREY_400

    def test_buscar_producto_en_cache_o_db(self):
        cache = {
            "SKU-01": {"code": "SKU-01", "name": "Taladro", "stock": 10, "cod_barras": "77912345"},
        }
        sm = MagicMock()
        mock_row = {"code": "SKU-02", "name": "Amoladora", "stock": 5, "cod_barras": "77999999"}
        sm.product_store.find_product_by_code_or_barcode.return_value = mock_row

        # Encontrado en caché por SKU
        p1 = buscar_producto_en_cache_o_db(sm, cache, "SKU-01")
        self.assertIsNotNone(p1)
        self.assertEqual(p1["name"], "Taladro")

        # Encontrado en caché por código de barras
        p1_bar = buscar_producto_en_cache_o_db(sm, cache, "77912345")
        self.assertIsNotNone(p1_bar)
        self.assertEqual(p1_bar["code"], "SKU-01")

        # Encontrado en BD e incorporado a la caché
        p2 = buscar_producto_en_cache_o_db(sm, cache, "SKU-02")
        self.assertIsNotNone(p2)
        self.assertEqual(p2["name"], "Amoladora")
        self.assertIn("SKU-02", cache)

        # No encontrado
        sm.product_store.find_product_by_code_or_barcode.return_value = None
        p_none = buscar_producto_en_cache_o_db(sm, cache, "NO-EXISTE")
        self.assertIsNone(p_none)

    def test_construir_filas_y_dialogo_inventario(self):
        cb = MagicMock()
        fila_acc = construir_fila_acciones_inventario(
            input_cantidad=ft.TextField(value="1"),
            btn_sumar=ft.Button("Sumar"),
            btn_camara=ft.IconButton(ft.Icons.CAMERA),
            on_ajustar_cant=cb,
        )
        self.assertIsInstance(fila_acc, ft.Row)

        fila_chips = construir_fila_chips_cantidad(
            self.interfaz,
            on_fijar_cant=cb,
            valores=(1, 5, 10),
        )
        self.assertIsInstance(fila_chips, ft.Row)

        dlg = construir_dialogo_inventario_vivo(
            self.interfaz,
            ancho_modal=500,
            input_escaneo=ft.TextField(),
            fila_acciones=fila_acc,
            fila_chips_cantidad=fila_chips,
            texto_feedback=ft.Text(""),
            badge_resumen=ft.Text(""),
            lista_contados=ft.ListView(),
            on_limpiar=cb,
            on_finalizar=cb,
        )
        self.assertIsInstance(dlg, ft.AlertDialog)


if __name__ == "__main__":
    unittest.main()

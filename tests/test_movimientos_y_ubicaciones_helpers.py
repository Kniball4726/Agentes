"""Pruebas unitarias para los módulos auxiliares de movimientos rápidos y ubicaciones/lotes."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

import flet as ft

from src.ui.dialogs.movimientos_rapidos_cards import (
    TarjetaProductoMovimiento,
    construir_boton_confirmar,
    construir_fila_stepper,
    construir_tarjeta_producto_movimiento,
)
from src.ui.dialogs.ubicaciones_lotes_views import (
    construir_formulario_lote,
    construir_formulario_transferencia,
    construir_formulario_ubicacion,
    construir_item_lote,
    construir_item_ubicacion,
    construir_tabs_sku,
    formatear_resumen_stock_sku,
)


class TestMovimientosRapidosCards(unittest.TestCase):
    def setUp(self):
        self.interfaz = MagicMock()
        self.interfaz.texto = ft.Colors.WHITE
        self.interfaz.secundario = ft.Colors.GREY_400
        self.interfaz.borde = ft.Colors.GREY_700

    def test_tarjeta_producto_movimiento_ciclo_completo(self):
        tarjeta = construir_tarjeta_producto_movimiento(self.interfaz, color_tema=ft.Colors.GREEN_700)
        self.assertIsInstance(tarjeta, TarjetaProductoMovimiento)
        self.assertEqual(tarjeta.lbl_nombre.value, "Ningún producto seleccionado")
        self.assertEqual(tarjeta.lbl_codigo.value, "SKU: -")

        datos = {
            "codigo": "SKU-999",
            "nombre": "Amoladora Angular",
            "barcode": "779000111222",
            "stock_actual": 15,
        }
        tarjeta.cargar_datos(datos)
        self.assertEqual(tarjeta.lbl_nombre.value, "Amoladora Angular")
        self.assertEqual(tarjeta.lbl_codigo.value, "SKU: SKU-999")
        self.assertIn("779000111222", tarjeta.lbl_barras.value)
        self.assertIn("15", tarjeta.lbl_stock_actual.value)

        # Proyección positiva ingreso
        tarjeta.actualizar_proyeccion(5, es_ingreso=True, color_tema=ft.Colors.GREEN_700)
        self.assertEqual(tarjeta.lbl_stock_proyectado.value, "Stock resultante: 20 u.")
        self.assertEqual(tarjeta.lbl_stock_proyectado.color, ft.Colors.GREEN_700)

        # Proyección salida normal
        tarjeta.actualizar_proyeccion(10, es_ingreso=False, color_tema=ft.Colors.AMBER_800)
        self.assertEqual(tarjeta.lbl_stock_proyectado.value, "Stock resultante: 5 u.")
        self.assertEqual(tarjeta.lbl_stock_proyectado.color, ft.Colors.AMBER_800)

        # Proyección salida con saldo negativo
        tarjeta.actualizar_proyeccion(20, es_ingreso=False, color_tema=ft.Colors.AMBER_800)
        self.assertEqual(tarjeta.lbl_stock_proyectado.value, "Stock resultante: -5 u.")
        self.assertEqual(tarjeta.lbl_stock_proyectado.color, ft.Colors.RED_600)

        # Limpiar
        tarjeta.limpiar()
        self.assertEqual(tarjeta.lbl_nombre.value, "Ningún producto seleccionado")
        tarjeta.actualizar_proyeccion(5, es_ingreso=True, color_tema=ft.Colors.GREEN_700)
        self.assertEqual(tarjeta.lbl_stock_proyectado.value, "Stock resultante: -")

    def test_construir_fila_stepper(self):
        txt_cant = ft.TextField(value="2")
        valores_capturados: list[int] = []

        fila = construir_fila_stepper(txt_cant, on_fijar=lambda v: valores_capturados.append(v))
        self.assertIsInstance(fila, ft.Row)
        self.assertGreaterEqual(len(fila.controls), 4)

    def test_construir_boton_confirmar(self):
        cb = MagicMock()
        btn_in = construir_boton_confirmar(
            es_ingreso=True,
            color_tema=ft.Colors.GREEN_700,
            icono_accion=ft.Icons.INPUT,
            on_click=cb,
        )
        self.assertIsInstance(btn_in, ft.Button)
        self.assertEqual(btn_in.bgcolor, ft.Colors.GREEN_700)

        btn_out = construir_boton_confirmar(
            es_ingreso=False,
            color_tema=ft.Colors.AMBER_800,
            icono_accion=ft.Icons.OUTBOX,
            on_click=cb,
        )
        self.assertIsInstance(btn_out, ft.Button)
        self.assertEqual(btn_out.bgcolor, ft.Colors.AMBER_800)


class TestUbicacionesLotesViews(unittest.TestCase):
    def test_formatear_resumen_stock_sku(self):
        snap = {
            "stock_fisico": 100,
            "stock_reservado": 25,
            "stock_disponible": 75,
        }
        resumen = formatear_resumen_stock_sku(snap)
        self.assertIn("Físico: 100 u.", resumen)
        self.assertIn("Reservado: 25 u.", resumen)
        self.assertIn("Disponible neto: 75 u.", resumen)

    def test_construir_item_ubicacion(self):
        u = {
            "ubicacion": "PAS-A-01",
            "tipo_zona": "picking",
            "stock": 42,
            "capacidad_max": 50,
            "es_principal": True,
        }
        item = construir_item_ubicacion(
            u,
            card_bg=ft.Colors.WHITE_10,
            card_border=ft.Border.all(1, ft.Colors.WHITE_24),
            texto_color=ft.Colors.WHITE,
        )
        self.assertIsInstance(item, ft.Container)
        self.assertIsInstance(item.content, ft.Row)

    def test_construir_item_lote(self):
        lt_vigente = {
            "lote": "LOTE-2026-X",
            "fecha_vencimiento": "2027-01-01",
            "vencido": False,
            "stock": 10,
            "ubicacion": "P-01",
            "estado": "Apto",
        }
        item_v = construir_item_lote(
            lt_vigente,
            card_bg=ft.Colors.WHITE_10,
            card_border=ft.Border.all(1, ft.Colors.WHITE_24),
            secundario_color=ft.Colors.GREY_400,
        )
        self.assertIsInstance(item_v, ft.Container)

        lt_vencido = {
            "lote": "LOTE-OLD",
            "fecha_vencimiento": "2024-01-01",
            "vencido": True,
            "stock": 3,
            "ubicacion": "CUARENTENA",
            "estado": "Vencido",
        }
        item_old = construir_item_lote(
            lt_vencido,
            card_bg=ft.Colors.WHITE_10,
            card_border=ft.Border.all(1, ft.Colors.WHITE_24),
            secundario_color=ft.Colors.GREY_400,
        )
        self.assertIsInstance(item_old, ft.Container)

    def test_construir_formularios_y_tabs(self):
        cb = MagicMock()
        f_ubic = construir_formulario_ubicacion(
            ft.TextField(), ft.Dropdown(), ft.TextField(), ft.TextField(), ft.Checkbox(), cb
        )
        self.assertIsInstance(f_ubic, ft.Row)

        f_transf = construir_formulario_transferencia(
            ft.Dropdown(), ft.TextField(), ft.Dropdown(), ft.TextField(), cb
        )
        self.assertIsInstance(f_transf, ft.Row)

        f_lote = construir_formulario_lote(
            ft.TextField(), ft.TextField(), ft.TextField(), ft.TextField(), cb
        )
        self.assertIsInstance(f_lote, ft.Row)

        tabs = construir_tabs_sku(
            lista_ubicaciones=ft.ListView(),
            lista_lotes=ft.ListView(),
            form_ubicacion=f_ubic,
            form_transferencia=f_transf,
            form_lote=f_lote,
            borde_color=ft.Colors.GREY_700,
        )
        self.assertIsInstance(tabs, ft.Tabs)
        self.assertEqual(tabs.length, 2)


if __name__ == "__main__":
    unittest.main()

"""Pruebas unitarias para las vistas desacopladas de cierre de Mercado Full y preferencias."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

import flet as ft

from src.ui.dialogs.cierre.cierre_full_views import (
    construir_dialogo_cierre_full,
    construir_fila_item_cierre_full,
    construir_tarjeta_resumen_cierre_full,
)
from src.ui.dialogs.preferencias_views import (
    construir_dialogo_preferencias,
    construir_etiqueta_seccion,
    construir_opciones_impresoras,
)


class TestCierreFullViews(unittest.TestCase):
    """Verifica los componentes visuales de Cierre Parcial y Final de Mercado Full."""

    def test_construir_fila_item_con_delta(self) -> None:
        fila = construir_fila_item_cierre_full(
            cod="PROD-01",
            descr="Taladro Percutor 750W",
            sol=10,
            pck=8,
            des_it=5,
            es_oscuro=True,
            color_sec="#888888",
        )
        self.assertIsInstance(fila, ft.Container)
        self.assertIsInstance(fila.content, ft.Row)
        self.assertEqual(len(fila.content.controls), 3)
        # Detalle de texto debe incluir delta de hoy (+3 hoy)
        detalle_text = fila.content.controls[2]
        self.assertIn("+3 hoy", detalle_text.value)

    def test_construir_fila_item_sin_delta(self) -> None:
        fila = construir_fila_item_cierre_full(
            cod="PROD-02",
            descr="Lijadora Orbital",
            sol=5,
            pck=5,
            des_it=5,
            es_oscuro=False,
            color_sec="#666666",
        )
        self.assertIsInstance(fila, ft.Container)
        detalle_text = fila.content.controls[2]
        self.assertNotIn("hoy", detalle_text.value)

    def test_construir_tarjeta_resumen_cierre_full(self) -> None:
        lbl_res = ft.Text("Resumen")
        lbl_av = ft.Text("Aviso")
        card = construir_tarjeta_resumen_cierre_full(lbl_res, lbl_av, es_oscuro=True)
        self.assertIsInstance(card, ft.Container)
        self.assertEqual(card.content.controls, [lbl_res, lbl_av])

    def test_construir_dialogo_cierre_full_parcial_y_final(self) -> None:
        interfaz_mock = MagicMock()
        selector = ft.Dropdown()
        tarjeta = ft.Container()
        lista = ft.ListView()
        btn = ft.Button("Confirmar")
        cancelado = []

        # Diálogo Final
        dlg_final = construir_dialogo_cierre_full(
            interfaz_mock,
            ancho_dlg=620,
            es_final=True,
            selector_plan=selector,
            tarjeta_resumen=tarjeta,
            lista_items=lista,
            btn_confirmar=btn,
            on_cancelar=lambda _: cancelado.append(True),
        )
        self.assertIsInstance(dlg_final, ft.AlertDialog)
        self.assertTrue(dlg_final.modal)
        self.assertEqual(len(dlg_final.actions), 2)

        # Diálogo Parcial
        dlg_parcial = construir_dialogo_cierre_full(
            interfaz_mock,
            ancho_dlg=620,
            es_final=False,
            selector_plan=selector,
            tarjeta_resumen=tarjeta,
            lista_items=lista,
            btn_confirmar=btn,
            on_cancelar=lambda _: cancelado.append(True),
        )
        self.assertIsInstance(dlg_parcial, ft.AlertDialog)


class TestPreferenciasViews(unittest.TestCase):
    """Verifica los constructores de opciones y diálogo modal de preferencias."""

    def test_construir_opciones_impresoras(self) -> None:
        impresoras = ["Zebra ZD220", "Zebra ZD220", "Brother QL-800", "EPSON TM-T20"]
        opciones, valor = construir_opciones_impresoras(impresoras, "Brother QL-800")
        self.assertEqual(len(opciones), 4)  # 1 default visor + 3 únicas
        self.assertEqual(valor, "Brother QL-800")

        # Impresora no existente en el sistema
        _, valor_fallback = construir_opciones_impresoras(impresoras, "Impresora Inexistente")
        self.assertEqual(valor_fallback, "")

    def test_construir_etiqueta_seccion(self) -> None:
        lbl = construir_etiqueta_seccion("NAVEGACIÓN", "#999999")
        self.assertIsInstance(lbl, ft.Text)
        self.assertEqual(lbl.value, "NAVEGACIÓN")
        self.assertEqual(lbl.color, "#999999")

    def test_construir_dialogo_preferencias(self) -> None:
        interfaz_mock = MagicMock()
        titulo = ft.Text("Preferencias")
        contenido = ft.Column()
        cerrado = []

        dialogo = construir_dialogo_preferencias(
            interfaz_mock,
            titulo_texto=titulo,
            contenido=contenido,
            on_cerrar=lambda _: cerrado.append(True),
        )
        self.assertIsInstance(dialogo, ft.AlertDialog)
        self.assertTrue(dialogo.modal)
        self.assertEqual(len(dialogo.actions), 1)


if __name__ == "__main__":
    unittest.main()

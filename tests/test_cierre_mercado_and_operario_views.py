"""Pruebas unitarias para las vistas desacopladas de Cierre de Mercado y Cierre de Jornada Operario."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

import flet as ft

from src.ui.dialogs.cierre.cierre_mercado_views import (
    construir_dialogo_cierre_mercado,
)
from src.ui.dialogs.cierre.cierre_operario_views import (
    construir_cabecera_resumen_cierre,
    construir_dialogo_cierre_operario,
    construir_vistas_tab_cierre_operario,
)


class TestCierreMercadoAndOperarioViews(unittest.TestCase):
    """Verifica los constructores de modales y vistas para Cierre de Mercado y Cierre de Jornada."""

    def test_construir_dialogo_cierre_mercado(self) -> None:
        interfaz_mock = MagicMock()
        interfaz_mock.boton_dialogo = MagicMock(
            side_effect=lambda texto, handler: ft.Button(texto, on_click=handler)
        )
        tabs = ft.Tabs(length=1, content=ft.Column())
        btn_confirmar = ft.Button("Cerrar Colecta")
        cancelado = []

        dialogo = construir_dialogo_cierre_mercado(
            interfaz_mock,
            ancho_dlg=650,
            tabs=tabs,
            btn_confirmar=btn_confirmar,
            on_cancelar=lambda _: cancelado.append(True),
        )
        self.assertIsInstance(dialogo, ft.AlertDialog)
        self.assertTrue(dialogo.modal)
        self.assertEqual(dialogo.content.width, 650)
        self.assertEqual(len(dialogo.actions), 2)

    def test_construir_cabecera_resumen_cierre_con_y_sin_pedidos(self) -> None:
        interfaz_mock = MagicMock()
        interfaz_mock.texto = "#FFFFFF"
        interfaz_mock.secundario = "#888888"
        interfaz_mock.modo_oscuro = True
        interfaz_mock.page = MagicMock()
        interfaz_mock.page.width = 800

        btn = ft.Button("Cerrar")

        # Con pedidos
        cab_con = construir_cabecera_resumen_cierre(
            interfaz_mock,
            pedidos_pendientes=[MagicMock()],
            total_articulos=15,
            btn_cierre=btn,
        )
        self.assertIsInstance(cab_con, ft.Container)

        # Sin pedidos
        cab_sin = construir_cabecera_resumen_cierre(
            interfaz_mock,
            pedidos_pendientes=[],
            total_articulos=0,
            btn_cierre=btn,
        )
        self.assertIsInstance(cab_sin, ft.Container)

    def test_construir_vistas_tab_cierre_operario(self) -> None:
        interfaz_mock = MagicMock()
        interfaz_mock.texto = "#FFFFFF"
        interfaz_mock.secundario = "#888888"
        cabecera = ft.Container()
        input_correo = ft.TextField()
        items_pend = ft.ListView()
        lista_cierres = ft.ListView()

        vista_pend, vista_hist = construir_vistas_tab_cierre_operario(
            interfaz_mock,
            cabecera_resumen=cabecera,
            correo_cierre_input=input_correo,
            items_pendientes=items_pend,
            lista_cierres=lista_cierres,
        )

        self.assertIsInstance(vista_pend, ft.Container)
        self.assertTrue(vista_pend.visible)
        self.assertIsInstance(vista_hist, ft.Container)
        self.assertFalse(vista_hist.visible)

    def test_construir_dialogo_cierre_operario(self) -> None:
        interfaz_mock = MagicMock()
        interfaz_mock.boton_dialogo = MagicMock(
            side_effect=lambda texto, handler: ft.Button(texto, on_click=handler)
        )
        cuerpo = ft.Column()
        cerrado = []

        dialogo = construir_dialogo_cierre_operario(
            interfaz_mock,
            ancho_dlg=720,
            cuerpo_cierre=cuerpo,
            on_cerrar=lambda _: cerrado.append(True),
        )
        self.assertIsInstance(dialogo, ft.AlertDialog)
        self.assertTrue(dialogo.modal)
        self.assertEqual(dialogo.content.width, 720)
        self.assertEqual(dialogo.content.height, 520)
        self.assertEqual(len(dialogo.actions), 1)


if __name__ == "__main__":
    unittest.main()

"""Pruebas unitarias para las vistas desacopladas de radar de anomalías y gestión de ambientes."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

import flet as ft

from src.anomaly_detector import AlertaConsumoAnomalo
from src.ui.dialogs.anomalias_views import (
    construir_dialogo_anomalias,
    crear_caja_kpi,
    crear_estado_vacio_anomalias,
    crear_tarjeta_alerta,
)
from src.ui.dialogs.gestion_ambientes_views import (
    construir_banner_ambiente,
    construir_dialogo_gestion_ambientes,
    construir_opcion_radio_ambiente,
    construir_selector_ambientes,
)


class TestAnomaliasViews(unittest.TestCase):
    """Verifica los constructores de tarjetas, KPIs y diálogo del radar de anomalías."""

    def test_crear_tarjeta_alerta_critica(self) -> None:
        alerta = AlertaConsumoAnomalo(
            codigo="ART-001",
            nombre="Producto Test",
            tipo="PICO_ANOMALO",
            consumo_detectado=150,
            promedio_historico=20.0,
            desviacion_estandar=5.0,
            stock_actual=10,
            dias_cobertura=1.5,
            severidad="CRITICA",
            mensaje="Desvío crítico detectado",
        )
        card = crear_tarjeta_alerta(alerta, modo_oscuro=True, color_secundario="#AAAAAA")
        self.assertIsInstance(card, ft.Container)
        self.assertIsInstance(card.content, ft.Column)
        # 3 controles en la columna: cabecera con código, mensaje, y fila de consumo
        self.assertEqual(len(card.content.controls), 3)

    def test_crear_tarjeta_alerta_sin_cobertura(self) -> None:
        alerta = AlertaConsumoAnomalo(
            codigo="ART-002",
            nombre="Producto Sin Cobertura",
            tipo="DESCUENTO_MASIVO",
            consumo_detectado=50,
            promedio_historico=10.0,
            desviacion_estandar=2.0,
            stock_actual=40,
            dias_cobertura=None,
            severidad="ALTA",
            mensaje="Salida masiva",
        )
        card = crear_tarjeta_alerta(alerta, modo_oscuro=False, color_secundario="#888888")
        self.assertIsInstance(card, ft.Container)

    def test_crear_caja_kpi(self) -> None:
        ctrl = ft.Text("42")
        kpi = crear_caja_kpi(
            "Test KPI",
            ctrl,
            ft.Icons.BOLT,
            ft.Colors.AMBER_400,
            modo_oscuro=True,
            color_secundario="#888888",
        )
        self.assertIsInstance(kpi, ft.Container)
        self.assertTrue(kpi.expand)

    def test_crear_estado_vacio_anomalias(self) -> None:
        vacio = crear_estado_vacio_anomalias("Sin anomalías", "#777777")
        self.assertIsInstance(vacio, ft.Container)
        self.assertEqual(vacio.content.value, "Sin anomalías")

    def test_construir_dialogo_anomalias(self) -> None:
        interfaz_mock = MagicMock()
        interfaz_mock.borde = "#333333"
        fila_kpis = ft.Row()
        tabs = ft.Tabs(length=1, content=ft.Column())
        callbacks = []

        dialogo = construir_dialogo_anomalias(
            interfaz_mock,
            ancho_dlg=680,
            alto_dlg=480,
            fila_kpis=fila_kpis,
            tabs=tabs,
            on_telegram=lambda _: callbacks.append("telegram"),
            on_actualizar=lambda _: callbacks.append("actualizar"),
            on_cerrar=lambda _: callbacks.append("cerrar"),
        )

        self.assertIsInstance(dialogo, ft.AlertDialog)
        self.assertTrue(dialogo.modal)
        self.assertEqual(dialogo.content.width, 680)
        self.assertEqual(dialogo.content.height, 480)
        self.assertEqual(len(dialogo.actions), 3)


class TestGestionAmbientesViews(unittest.TestCase):
    """Verifica los constructores de banners, selectores y modal de gestión de ambientes."""

    def test_construir_banner_ambiente_qa_y_prod(self) -> None:
        banner_qa = construir_banner_ambiente(es_qa=True, es_oscuro=True, color_texto="#FFFFFF")
        self.assertIsInstance(banner_qa, ft.Container)

        banner_prod = construir_banner_ambiente(es_qa=False, es_oscuro=False, color_texto="#000000")
        self.assertIsInstance(banner_prod, ft.Container)

    def test_construir_opcion_radio_ambiente(self) -> None:
        opcion = construir_opcion_radio_ambiente(
            valor="test_env",
            titulo="Ambiente Test",
            descripcion="Descripción de prueba",
            es_oscuro=True,
            color_secundario="#CCCCCC",
        )
        self.assertIsInstance(opcion, ft.Container)

    def test_construir_selector_ambientes(self) -> None:
        cambios = []
        selector = construir_selector_ambientes(
            "production",
            es_oscuro=True,
            color_secundario="#CCCCCC",
            on_change=lambda e: cambios.append(e),
        )
        self.assertIsInstance(selector, ft.RadioGroup)
        self.assertEqual(selector.value, "production")
        self.assertEqual(len(selector.content.controls), 2)

    def test_construir_dialogo_gestion_ambientes(self) -> None:
        interfaz_mock = MagicMock()
        interfaz_mock.secundario = "#888888"
        banner = ft.Container()
        radio_group = ft.RadioGroup(content=ft.Column())
        btn_reseed = ft.Button("Reseed")
        btn_aplicar = ft.Button("Aplicar")
        cancelado = []

        dialogo = construir_dialogo_gestion_ambientes(
            interfaz_mock,
            ancho_dlg=580,
            banner_estado=banner,
            radio_group=radio_group,
            btn_reseed=btn_reseed,
            btn_aplicar=btn_aplicar,
            on_cancelar=lambda _: cancelado.append(True),
        )

        self.assertIsInstance(dialogo, ft.AlertDialog)
        self.assertTrue(dialogo.modal)
        self.assertEqual(dialogo.content.width, 580)
        self.assertEqual(len(dialogo.actions), 2)


if __name__ == "__main__":
    unittest.main()

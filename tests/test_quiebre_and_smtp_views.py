"""Pruebas unitarias para las vistas desacopladas de quiebre de stock y configuración SMTP."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

import flet as ft

from src.ui.dialogs.quiebre_views import (
    construir_banner_resumen_quiebre,
    construir_dialogo_quiebre,
    construir_tarjeta_item_quiebre,
)
from src.ui.dialogs.smtp_views import (
    construir_dialogo_configuracion_smtp,
    construir_seccion_alertas_programadas,
    construir_seccion_credenciales_smtp,
)


class TestQuiebreViews(unittest.TestCase):
    """Verifica los constructores de tarjetas, banners y diálogo de quiebre de stock."""

    def test_construir_tarjeta_item_quiebre_agotado_desktop(self) -> None:
        card = construir_tarjeta_item_quiebre(
            cod="ART-001",
            nom="Tornillo Hexagonal",
            stk=0,
            s_min=50,
            pedir=100,
            es_movil=False,
            ancho_modal=680,
            modo_oscuro=True,
            color_borde="#333333",
            color_superficie="#1E1E1E",
            color_secundario="#888888",
        )
        self.assertIsInstance(card, ft.Container)
        self.assertIsInstance(card.content, ft.Row)

    def test_construir_tarjeta_item_quiebre_movil(self) -> None:
        card = construir_tarjeta_item_quiebre(
            cod="ART-002",
            nom="Arandela Plana",
            stk=10,
            s_min=40,
            pedir=50,
            es_movil=True,
            ancho_modal=360,
            modo_oscuro=False,
            color_borde="#DDDDDD",
            color_superficie="#FFFFFF",
            color_secundario="#666666",
        )
        self.assertIsInstance(card, ft.Container)
        self.assertIsInstance(card.content, ft.Column)

    def test_construir_banner_resumen_quiebre(self) -> None:
        banner = construir_banner_resumen_quiebre(1250, modo_oscuro=True)
        self.assertIsInstance(banner, ft.Container)

    def test_construir_dialogo_quiebre(self) -> None:
        interfaz_mock = MagicMock()
        interfaz_mock.boton_dialogo = MagicMock(
            side_effect=lambda texto, handler: ft.Button(texto, on_click=handler)
        )
        banner = ft.Container()
        busqueda = ft.Row()
        filtros = ft.Row()
        conteo = ft.Text("Conteo")
        col_items = ft.Column()

        dialogo = construir_dialogo_quiebre(
            interfaz_mock,
            ancho_modal=680,
            total_criticos=5,
            banner_resumen=banner,
            fila_busqueda=busqueda,
            fila_filtros=filtros,
            lbl_conteo=conteo,
            col_items=col_items,
            on_cerrar=MagicMock(),
            on_pedido_excel=MagicMock(),
        )
        self.assertIsInstance(dialogo, ft.AlertDialog)
        self.assertTrue(dialogo.modal)
        self.assertEqual(len(dialogo.actions), 2)


class TestSmtpViews(unittest.TestCase):
    """Verifica los constructores de secciones y diálogo de configuración SMTP."""

    def test_construir_seccion_credenciales_smtp(self) -> None:
        servidor = ft.TextField(label="Servidor")
        puerto = ft.TextField(label="Puerto")
        usuario = ft.TextField(label="Usuario")
        password = ft.TextField(label="Clave")
        tls = ft.Checkbox(label="TLS")
        ssl = ft.Checkbox(label="SSL")

        controles = construir_seccion_credenciales_smtp(
            servidor_input=servidor,
            puerto_input=puerto,
            usuario_input=usuario,
            pass_input=password,
            tls_check=tls,
            ssl_check=ssl,
            color_secundario="#888888",
        )
        self.assertIsInstance(controles, list)
        self.assertGreaterEqual(len(controles), 5)
        self.assertIn(usuario, controles)
        self.assertIn(password, controles)

    def test_construir_seccion_alertas_programadas(self) -> None:
        activo = ft.Checkbox(label="Activo")
        hora = ft.TextField(label="Hora")
        dest = ft.TextField(label="Destinatarios")
        resultado = ft.Text("Resultado")
        prueba_invocada = []

        controles = construir_seccion_alertas_programadas(
            alerta_activo_check=activo,
            alerta_hora_input=hora,
            alerta_dest_input=dest,
            on_enviar_prueba=lambda e: prueba_invocada.append(e),
            resultado_txt=resultado,
            color_texto="#FFFFFF",
        )
        self.assertIsInstance(controles, list)
        self.assertIn(activo, controles)
        self.assertIn(resultado, controles)

    def test_construir_dialogo_configuracion_smtp(self) -> None:
        interfaz_mock = MagicMock()
        interfaz_mock.boton_dialogo = MagicMock(
            side_effect=lambda texto, handler: ft.Button(texto, on_click=handler)
        )
        credenciales = [ft.Text("Credenciales")]
        alertas = [ft.Text("Alertas")]
        btn_probar = ft.Button("Probar")
        btn_guardar = ft.Button("Guardar")

        dialogo = construir_dialogo_configuracion_smtp(
            interfaz_mock,
            ancho_dlg=540,
            controles_credenciales=credenciales,
            controles_alertas=alertas,
            btn_probar=btn_probar,
            btn_guardar=btn_guardar,
            on_cancelar=MagicMock(),
            color_secundario="#888888",
        )
        self.assertIsInstance(dialogo, ft.AlertDialog)
        self.assertTrue(dialogo.modal)
        self.assertEqual(len(dialogo.actions), 3)


if __name__ == "__main__":
    unittest.main()

"""Pruebas unitarias para los constructores modulares de usuarios y picking guiado full."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock

import flet as ft

from src.ui.dialogs.picking_guiado_views import (
    construir_dialogo_picking_full,
    construir_fila_lector_full,
    formatear_progreso_plan_full,
)
from src.ui.dialogs.usuarios_form_builder import (
    construir_dialogo_gestion_usuarios,
    construir_formulario_nuevo_usuario,
)


class TestUsuariosFormBuilder(unittest.TestCase):
    """Verifica la generación de la interfaz modular de administración de usuarios."""

    def setUp(self) -> None:
        self.interfaz_mock = MagicMock()
        self.interfaz_mock.boton_dialogo = MagicMock(
            side_effect=lambda texto, handler: ft.Button(texto, on_click=handler)
        )

    def test_construir_formulario_nuevo_usuario(self) -> None:
        nuevo_usuario = ft.TextField(label="User")
        nuevo_nombre = ft.TextField(label="Nombre")
        nuevo_email = ft.TextField(label="Email")
        nueva_clave = ft.TextField(label="Clave")
        nuevo_rol = ft.Dropdown(label="Rol")
        crear_boton = ft.Button("Crear")
        mensaje = ft.Text("Feedback")

        controles = construir_formulario_nuevo_usuario(
            self.interfaz_mock,
            nuevo_usuario=nuevo_usuario,
            nuevo_nombre=nuevo_nombre,
            nuevo_email=nuevo_email,
            nueva_clave=nueva_clave,
            nuevo_rol=nuevo_rol,
            crear_boton=crear_boton,
            mensaje=mensaje,
        )

        self.assertIsInstance(controles, list)
        self.assertGreaterEqual(len(controles), 6)
        # Primer control es el subtítulo
        self.assertIsInstance(controles[0], ft.Text)
        self.assertIn("Registrar", controles[0].value)
        # Contiene el mensaje y el divisor
        self.assertIn(mensaje, controles)
        self.assertTrue(any(isinstance(c, ft.Divider) for c in controles))

    def test_construir_dialogo_gestion_usuarios(self) -> None:
        controles_form = [ft.Text("Campo 1"), ft.Text("Campo 2")]
        lista_usuarios = ft.Column()

        dialogo = construir_dialogo_gestion_usuarios(
            self.interfaz_mock,
            ancho_dlg=620,
            controles_formulario=controles_form,
            lista_usuarios=lista_usuarios,
        )

        self.assertIsInstance(dialogo, ft.AlertDialog)
        self.assertTrue(dialogo.modal)
        self.assertIsInstance(dialogo.content, ft.Container)
        self.assertEqual(dialogo.content.width, 620)
        self.assertEqual(len(dialogo.actions), 1)


class TestPickingGuiadoFullViews(unittest.TestCase):
    """Verifica los formateadores y componentes del picking guiado para Mercado Envíos Full."""

    def test_formatear_progreso_plan_full(self) -> None:
        texto, valor = formatear_progreso_plan_full(50.0, 5, 10)
        self.assertEqual(texto, "50.0% (5 / 10 un.)")
        self.assertAlmostEqual(valor, 0.5)

        # Clamping superior
        texto_max, valor_max = formatear_progreso_plan_full(120.0, 12, 10)
        self.assertEqual(texto_max, "120.0% (12 / 10 un.)")
        self.assertEqual(valor_max, 1.0)

        # Clamping inferior
        texto_min, valor_min = formatear_progreso_plan_full(-5.0, 0, 10)
        self.assertEqual(texto_min, "-5.0% (0 / 10 un.)")
        self.assertEqual(valor_min, 0.0)

    def test_construir_fila_lector_full(self) -> None:
        lector = ft.TextField(label="Lector")
        cant = ft.TextField(label="Cant")
        llamadas = []

        def callback_escanear(e):
            llamadas.append(e)

        fila = construir_fila_lector_full(lector, cant, callback_escanear)
        self.assertIsInstance(fila, ft.Row)
        self.assertEqual(len(fila.controls), 3)
        self.assertEqual(fila.controls[0], lector)
        self.assertEqual(fila.controls[1], cant)
        self.assertIsInstance(fila.controls[2], ft.IconButton)

        # Invocar handler del botón
        fila.controls[2].on_click("evento_test")
        self.assertEqual(llamadas, ["evento_test"])

    def test_construir_dialogo_picking_full(self) -> None:
        interfaz_mock = MagicMock()
        selector_planes = ft.Dropdown()
        lbl_titulo = ft.Text("Título")
        lbl_progreso = ft.Text("Progreso")
        barra = ft.ProgressBar()
        banner = ft.Container()
        fila_lector = ft.Row()
        lista_items = ft.ListView()
        btn_cierre = ft.Button("Cierre")
        btn_finalizar = ft.Button("Finalizar")
        pausado = []

        dialogo = construir_dialogo_picking_full(
            interfaz_mock,
            ancho_dlg=650,
            selector_planes=selector_planes,
            lbl_plan_titulo=lbl_titulo,
            lbl_progreso_txt=lbl_progreso,
            barra_progreso=barra,
            banner_feedback=banner,
            fila_lector=fila_lector,
            lista_items=lista_items,
            btn_cierre_parcial=btn_cierre,
            btn_finalizar=btn_finalizar,
            on_pausar=lambda _: pausado.append(True),
        )

        self.assertIsInstance(dialogo, ft.AlertDialog)
        self.assertTrue(dialogo.modal)
        self.assertIsInstance(dialogo.content, ft.Container)
        self.assertEqual(dialogo.content.width, 650)
        self.assertEqual(len(dialogo.actions), 2)


if __name__ == "__main__":
    unittest.main()

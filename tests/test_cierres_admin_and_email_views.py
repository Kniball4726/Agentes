"""Pruebas unitarias para helpers de cierres admin y vistas de composición de correo."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, MagicMock

import flet as ft

from src.ui.dialogs.cierre.cierres_admin_cards import (
    construir_barra_metricas_cierres,
    construir_dialogo_cierres_operarios,
    filtrar_cierres_admin,
)
from src.ui.dialogs.email_composer_views import (
    adjuntar_archivos_desde_pc,
    construir_campos_formulario_correo,
)


@dataclass
class CierreDummy:
    id: int
    usuario: str
    created_at: str
    cantidad_pedidos: int
    articulos_totales: int
    resumen_pedidos: str = ""


class TestCierresAdminCards(unittest.TestCase):
    def setUp(self):
        self.interfaz = MagicMock()
        self.interfaz.texto = ft.Colors.WHITE
        self.interfaz.secundario = ft.Colors.GREY_400
        self.interfaz.superficie = ft.Colors.GREY_900
        self.interfaz.borde = ft.Colors.GREY_800
        self.interfaz.fondo_acento = ft.Colors.BLACK
        self.interfaz.modo_oscuro = True
        self.interfaz.boton_dialogo = lambda texto, on_click: ft.TextButton(texto, on_click=on_click)

        self.cierres = [
            CierreDummy(id=101, usuario="juan", created_at="2026-05-10 18:30:00", cantidad_pedidos=5, articulos_totales=20, resumen_pedidos="Cliente A, B"),
            CierreDummy(id=102, usuario="maria", created_at="2026-05-11 19:00:00", cantidad_pedidos=8, articulos_totales=45, resumen_pedidos="Cliente C"),
            CierreDummy(id=103, usuario="carlos", created_at="2026-05-12 17:15:00", cantidad_pedidos=2, articulos_totales=10, resumen_pedidos="Cliente D"),
        ]

    def test_filtrar_cierres_admin(self):
        # Filtro vacío retorna todos
        self.assertEqual(len(filtrar_cierres_admin(self.cierres, "")), 3)
        self.assertEqual(len(filtrar_cierres_admin(self.cierres, "   ")), 3)

        # Filtro por ID
        f_id = filtrar_cierres_admin(self.cierres, "102")
        self.assertEqual(len(f_id), 1)
        self.assertEqual(f_id[0].usuario, "maria")

        # Filtro por #ID
        f_hash = filtrar_cierres_admin(self.cierres, "#101")
        self.assertEqual(len(f_hash), 1)
        self.assertEqual(f_hash[0].usuario, "juan")

        # Filtro por usuario
        f_user = filtrar_cierres_admin(self.cierres, "carlos")
        self.assertEqual(len(f_user), 1)
        self.assertEqual(f_user[0].id, 103)

        # Filtro por resumen
        f_resumen = filtrar_cierres_admin(self.cierres, "Cliente A")
        self.assertEqual(len(f_resumen), 1)
        self.assertEqual(f_resumen[0].usuario, "juan")

        # Filtro sin coincidencias
        f_none = filtrar_cierres_admin(self.cierres, "inexistente")
        self.assertEqual(len(f_none), 0)

    def test_construir_barra_metricas_cierres(self):
        c1 = ft.Text("3")
        c2 = ft.Text("15")
        c3 = ft.Text("75")
        barra = construir_barra_metricas_cierres(self.interfaz, c1, c2, c3)
        self.assertIsNotNone(barra)

    def test_construir_dialogo_cierres_operarios(self):
        cuerpo = ft.Column([ft.Text("Lista")])
        on_cerrar = MagicMock()
        dlg = construir_dialogo_cierres_operarios(
            self.interfaz,
            ancho_modal=600,
            alto_modal=400,
            cuerpo=cuerpo,
            on_cerrar=on_cerrar,
        )
        self.assertIsInstance(dlg, ft.AlertDialog)
        self.assertEqual(len(dlg.actions), 1)


class TestEmailComposerExtended(unittest.TestCase):
    def setUp(self):
        self.interfaz = MagicMock()
        self.interfaz.page = MagicMock()

    def test_construir_campos_formulario_correo(self):
        dest_in, asunto_in, cuerpo_in, msg_err = construir_campos_formulario_correo(
            destinatario_inicial="admin@test.com",
            asunto_inicial="Informe Diario",
            cuerpo_inicial="Hola",
        )
        self.assertEqual(dest_in.value, "admin@test.com")
        self.assertEqual(asunto_in.value, "Informe Diario")
        self.assertEqual(cuerpo_in.value, "Hola")
        self.assertEqual(msg_err.value, "")

    def test_adjuntar_archivos_desde_pc_success(self):
        path1 = Path("/tmp/dummy1.pdf")
        self.interfaz.subir_archivos_desde_pc = AsyncMock(return_value=[path1])
        adjuntos: list[Path] = []
        on_render = MagicMock()
        msg_err = ft.Text()

        asyncio.run(adjuntar_archivos_desde_pc(self.interfaz, adjuntos, on_render, msg_err))

        self.assertIn(path1, adjuntos)
        on_render.assert_called_once()
        self.interfaz.page.update.assert_called_once()
        self.assertEqual(msg_err.value, "")

    def test_adjuntar_archivos_desde_pc_error(self):
        self.interfaz.subir_archivos_desde_pc = AsyncMock(side_effect=RuntimeError("Fallo de explorador"))
        adjuntos: list[Path] = []
        on_render = MagicMock()
        msg_err = ft.Text()

        asyncio.run(adjuntar_archivos_desde_pc(self.interfaz, adjuntos, on_render, msg_err))

        self.assertIn("Error al seleccionar archivo: Fallo de explorador", msg_err.value)
        on_render.assert_not_called()
        self.interfaz.page.update.assert_called_once()


if __name__ == "__main__":
    unittest.main()

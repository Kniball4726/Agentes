"""Pruebas unitarias para las vistas desacopladas de copias de seguridad e informes."""

from __future__ import annotations

from pathlib import Path
import unittest
from unittest.mock import MagicMock

import flet as ft

from src.ui.dialogs.backup_views import (
    construir_banner_acceso_restringido,
    construir_dialogo_backup,
    construir_seccion_espejo,
    construir_seccion_restauracion,
)
from src.ui.dialogs.informes_views import (
    construir_dialogo_informes,
    construir_tarjeta_informe,
    formatear_tamano_archivo,
    obtener_metadatos_informe,
)


class TestBackupViews(unittest.TestCase):
    """Verifica los constructores de secciones, avisos y diálogo de backup."""

    def test_construir_seccion_espejo(self) -> None:
        campo = ft.TextField(label="Ruta")
        probado = []
        fila = construir_seccion_espejo(campo, lambda e: probado.append(e))
        self.assertIsInstance(fila, ft.Row)
        self.assertEqual(len(fila.controls), 2)
        # Ejecutar click del botón
        fila.controls[1].on_click("evento_test")
        self.assertEqual(probado, ["evento_test"])

    def test_construir_seccion_restauracion(self) -> None:
        selector = ft.Dropdown(options=[ft.DropdownOption(key="1", text="bk1.zip")])
        msg = ft.Text("Estado")
        controles = construir_seccion_restauracion(
            selector,
            on_subir_zip=MagicMock(),
            on_restaurar=MagicMock(),
            msg_bk=msg,
            color_secundario="#888888",
        )
        self.assertIsInstance(controles, list)
        self.assertIn(msg, controles)

    def test_construir_banner_acceso_restringido(self) -> None:
        banner = construir_banner_acceso_restringido("#FFFFFF", "#888888")
        self.assertIsInstance(banner, ft.Container)

    def test_construir_dialogo_backup_master_vs_admin(self) -> None:
        interfaz_mock = MagicMock()
        interfaz_mock.boton_dialogo = MagicMock(
            side_effect=lambda texto, handler: ft.Button(texto, on_click=handler)
        )
        seccion_master = [ft.Text("Controles Master")]
        banner = ft.Container()

        # Caso Master
        dlg_master = construir_dialogo_backup(
            interfaz_mock,
            ancho_dlg=560,
            es_master=True,
            seccion_master=seccion_master,
            banner_restringido=banner,
            on_backup=MagicMock(),
            on_cerrar=MagicMock(),
        )
        self.assertIsInstance(dlg_master, ft.AlertDialog)
        self.assertTrue(dlg_master.modal)

        # Caso Admin sin permisos de restauración
        dlg_admin = construir_dialogo_backup(
            interfaz_mock,
            ancho_dlg=560,
            es_master=False,
            seccion_master=seccion_master,
            banner_restringido=banner,
            on_backup=MagicMock(),
            on_cerrar=MagicMock(),
        )
        self.assertIsInstance(dlg_admin, ft.AlertDialog)


class TestInformesViews(unittest.TestCase):
    """Verifica los formateadores y tarjetas del explorador de informes."""

    def test_formatear_tamano_archivo(self) -> None:
        self.assertEqual(formatear_tamano_archivo(512), "512 B")
        self.assertEqual(formatear_tamano_archivo(2048), "2.0 KB")
        self.assertEqual(formatear_tamano_archivo(5 * 1024 * 1024), "5.0 MB")

    def test_obtener_metadatos_informe(self) -> None:
        ico_excel, col_excel, badge_excel = obtener_metadatos_informe(".xlsx")
        self.assertEqual(badge_excel, "EXCEL")

        ico_pdf, col_pdf, badge_pdf = obtener_metadatos_informe(".pdf")
        self.assertEqual(badge_pdf, "PDF")

        ico_csv, col_csv, badge_csv = obtener_metadatos_informe(".csv")
        self.assertEqual(badge_csv, "CSV")

    def test_construir_tarjeta_informe_desktop_y_web(self) -> None:
        interfaz_mock = MagicMock()
        interfaz_mock.texto = "#FFFFFF"
        interfaz_mock.borde = "#333333"
        interfaz_mock.secundario = "#888888"
        interfaz_mock.page = MagicMock()
        interfaz_mock.page.width = 800

        ruta_test = Path("reporte_mensual.xlsx")
        abiertos = []
        carpetas = []

        card_desktop = construir_tarjeta_informe(
            interfaz_mock,
            ruta_test,
            es_oscuro=True,
            es_web=False,
            fecha_str="30/11/2026 10:00",
            tamano_str="12.5 KB",
            on_abrir=lambda r: abiertos.append(r),
            on_abrir_carpeta=lambda r: carpetas.append(r),
        )
        self.assertIsInstance(card_desktop, ft.Container)

        card_web = construir_tarjeta_informe(
            interfaz_mock,
            ruta_test,
            es_oscuro=False,
            es_web=True,
            fecha_str="30/11/2026 10:00",
            tamano_str="12.5 KB",
            on_abrir=lambda r: abiertos.append(r),
            on_abrir_carpeta=None,
        )
        self.assertIsInstance(card_web, ft.Container)

    def test_construir_dialogo_informes(self) -> None:
        interfaz_mock = MagicMock()
        header = ft.Row([ft.Text("Header")])
        filtro = ft.TextField()
        columna = ft.Column()

        dialogo = construir_dialogo_informes(
            interfaz_mock,
            ancho_modal=720,
            alto_modal=520,
            header_row=header,
            barra_filtro=filtro,
            columna_archivos=columna,
            on_cerrar=MagicMock(),
        )
        self.assertIsInstance(dialogo, ft.AlertDialog)
        self.assertTrue(dialogo.modal)
        self.assertEqual(dialogo.content.width, 720)
        self.assertEqual(dialogo.content.height, 520)


if __name__ == "__main__":
    unittest.main()

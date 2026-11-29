"""Diálogo modal interactivo para documentos: Opciones de Windows para descargar o imprimir."""

from __future__ import annotations

import logging
from pathlib import Path
import sys
from typing import Any

import flet as ft

from ...auth import USER_ROLES
from ...core.environment import get_data_dir, get_descuentos_dir
from ...core.security_utils import ruta_en_directorios_permitidos
from ...paths import application_root
from ..components.print_labels import listar_impresoras_sistema
from ..theme import ROJO
from .document_options_helpers import (
    construir_dropdown_impresoras,
    construir_tarjeta_documento_header,
    ejecutar_abrir_carpeta_documento,
    ejecutar_abrir_en_sistema,
    ejecutar_descarga_documento,
    ejecutar_impresion_documento,
    ejecutar_vista_previa_documento,
    formatear_tamano,
    obtener_metadatos_documento,
)

logger = logging.getLogger("stockagent.ui.dialogs")

# Compatibilidad hacia atrás con tests
_formatear_tamano = formatear_tamano

_PARTES_BLOQUEADAS_DOC = {
    ".git",
    ".env",
    ".venv",
    "certs",
    "backups",
    "logs",
    ".clave_secretos",
    "usuarios.sqlite3",
}


def _validar_ruta_documento_opciones(ruta: Path, es_web: bool) -> bool:
    """Verifica que el documento a abrir pertenezca a directorios autorizados."""
    try:
        res = ruta.resolve()
    except OSError:
        return False
    if _PARTES_BLOQUEADAS_DOC.intersection({p.lower() for p in res.parts}):
        return False
    raiz = Path(application_root()).resolve()
    if es_web:
        carpetas_web = [
            get_data_dir() / "pedidos_archivos",
            get_data_dir() / "informes",
            get_descuentos_dir(),
            raiz / "Documentacion",
            raiz / "Fabrica",
            raiz / "StockFisico",
        ]
        return ruta_en_directorios_permitidos(res, carpetas_web)
    return res.is_relative_to(raiz)


def mostrar_dialogo_opciones_documento(interfaz: Any, ruta_archivo: str | Path) -> None:
    """Muestra el diálogo de opciones de Windows (Descargar o Imprimir) para cualquier documento."""
    if hasattr(interfaz, "exigir_roles") and not interfaz.exigir_roles(*USER_ROLES):
        return

    ruta = Path(ruta_archivo)
    if not ruta.exists() or not ruta.is_file():
        interfaz.notificar(f"El documento '{ruta.name}' no se encuentra disponible en disco.")
        return

    es_movil = bool(getattr(interfaz, "es_pantalla_movil", False))
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    es_web = bool(getattr(interfaz.page, "web", False))

    if not _validar_ruta_documento_opciones(ruta, es_web=es_web):
        interfaz.notificar("Acceso denegado: el documento no pertenece a una carpeta autorizada.")
        return

    impresoras_disponibles = (
        listar_impresoras_sistema() if (not es_web and sys.platform == "win32") else []
    )
    meta = obtener_metadatos_documento(ruta)
    dropdown_impresoras = construir_dropdown_impresoras(
        es_web, impresoras=impresoras_disponibles
    )

    # Construcción de la UI del diálogo
    filas_contenido: list[ft.Control] = [
        construir_tarjeta_documento_header(interfaz, ruta, meta, es_oscuro),
        ft.Divider(height=16, color=ft.Colors.TRANSPARENT),
        ft.Text(
            "Selecciona la opción de Windows que deseas realizar:",
            size=12,
            weight=ft.FontWeight.W_500,
            color=interfaz.secundario,
        ),
    ]

    if dropdown_impresoras is not None:
        filas_contenido.append(dropdown_impresoras)

    # Botones principales de acción
    botones_acciones: list[ft.Control] = []
    if not es_web and sys.platform == "win32":
        botones_acciones.append(
            ft.Button(
                "Imprimir en Windows",
                icon=ft.Icons.PRINT,
                style=ft.ButtonStyle(
                    bgcolor=ROJO,
                    color=ft.Colors.WHITE,
                    shape=ft.RoundedRectangleBorder(radius=8),
                    padding=ft.Padding.symmetric(horizontal=16, vertical=12),
                ),
                on_click=lambda _e: ejecutar_impresion_documento(
                    interfaz, ruta, dropdown_impresoras.value if dropdown_impresoras else "", es_web
                ),
            )
        )

    botones_acciones.extend(
        [
            ft.Button(
                "Vista previa de impresión (Ctrl+P)",
                icon=ft.Icons.PREVIEW,
                style=ft.ButtonStyle(
                    bgcolor=ROJO if es_web else None,
                    color=ft.Colors.WHITE if es_web else interfaz.texto,
                    shape=ft.RoundedRectangleBorder(radius=8),
                    padding=ft.Padding.symmetric(horizontal=14, vertical=12),
                ),
                on_click=lambda _e: ejecutar_vista_previa_documento(interfaz, ruta, es_web),
            ),
            ft.Button(
                "Descargar / Guardar archivo",
                icon=ft.Icons.DOWNLOAD,
                style=ft.ButtonStyle(
                    bgcolor=ft.Colors.BLUE_GREY_700,
                    color=ft.Colors.WHITE,
                    shape=ft.RoundedRectangleBorder(radius=8),
                    padding=ft.Padding.symmetric(horizontal=16, vertical=12),
                ),
                on_click=lambda _e: ejecutar_descarga_documento(interfaz, ruta),
            ),
        ]
    )

    if not es_web and sys.platform == "win32":
        botones_acciones.append(
            ft.Button(
                "Abrir con programa de Windows (Excel / Acrobat)",
                icon=ft.Icons.OPEN_IN_NEW,
                style=ft.ButtonStyle(
                    color=interfaz.texto,
                    shape=ft.RoundedRectangleBorder(radius=8),
                    padding=ft.Padding.symmetric(horizontal=14, vertical=12),
                ),
                on_click=lambda _e: ejecutar_abrir_en_sistema(interfaz, ruta, es_web),
            )
        )

    filas_contenido.extend(botones_acciones)

    # Pie de diálogo
    acciones_pie: list[ft.Control] = []
    if not es_web:
        acciones_pie.append(
            ft.IconButton(
                icon=ft.Icons.FOLDER_OPEN,
                tooltip="Mostrar archivo en el Explorador de Windows",
                on_click=lambda _e: ejecutar_abrir_carpeta_documento(interfaz, ruta, es_web),
            )
        )
    acciones_pie.append(
        ft.TextButton(
            "Cancelar",
            on_click=lambda _e: interfaz.page.pop_dialog(),
        )
    )

    ancho_dlg = (
        interfaz.ancho_adaptable(540)
        if hasattr(interfaz, "ancho_adaptable")
        else (340 if es_movil else 540)
    )
    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.PRINT_ROUNDED, color=ROJO, size=24),
                ft.Text(
                    "Opciones de Documento: Descargar o Imprimir",
                    size=16,
                    weight=ft.FontWeight.BOLD,
                    expand=True,
                    max_lines=2,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            spacing=10,
        ),
        content=ft.Container(
            width=ancho_dlg,
            content=ft.Column(filas_contenido, tight=True, spacing=10),
        ),
        actions=acciones_pie,
        actions_alignment=ft.MainAxisAlignment.SPACE_BETWEEN if not es_web else ft.MainAxisAlignment.END,
    )

    interfaz.page.show_dialog(dialogo)


__all__ = [
    "_formatear_tamano",
    "listar_impresoras_sistema",
    "mostrar_dialogo_opciones_documento",
]

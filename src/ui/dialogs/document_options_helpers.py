"""Funciones auxiliares y componentes para el diálogo de opciones de documentos."""

from __future__ import annotations

from datetime import datetime
import logging
import os
from pathlib import Path
import subprocess
import sys
from typing import Any
import urllib.parse

import flet as ft

from ..components.print_labels import imprimir_directo_spooler, listar_impresoras_sistema
from ..theme import ROJO

logger = logging.getLogger("stockagent.ui.dialogs.document_options")


def formatear_tamano(bytes_cant: int) -> str:
    """Devuelve una representación legible del tamaño en bytes."""
    if bytes_cant < 1024:
        return f"{bytes_cant} B"
    elif bytes_cant < 1024 * 1024:
        return f"{bytes_cant / 1024:.1f} KB"
    return f"{bytes_cant / (1024 * 1024):.1f} MB"


def obtener_metadatos_documento(ruta: Path) -> dict[str, Any]:
    """Extrae metadatos, iconos y colores para el archivo indicado."""
    st = ruta.stat()
    tamano_str = formatear_tamano(st.st_size)
    fecha_str = datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M")
    sufijo = ruta.suffix.lower()

    if sufijo in (".xlsx", ".xls"):
        icono_tipo = ft.Icons.TABLE_CHART
        color_tipo = ft.Colors.GREEN_600
        tipo_badge = "Planilla Excel"
    elif sufijo == ".pdf":
        icono_tipo = ft.Icons.PICTURE_AS_PDF
        color_tipo = ROJO
        tipo_badge = "Documento PDF"
    elif sufijo in (".docx", ".doc"):
        icono_tipo = ft.Icons.ARTICLE
        color_tipo = ft.Colors.BLUE_600
        tipo_badge = "Documento Word"
    else:
        icono_tipo = ft.Icons.DESCRIPTION
        color_tipo = ft.Colors.BLUE_400
        tipo_badge = sufijo.replace(".", "").upper()

    return {
        "icono": icono_tipo,
        "color": color_tipo,
        "badge": tipo_badge,
        "tamano": tamano_str,
        "fecha": fecha_str,
    }


def construir_dropdown_impresoras(
    es_web: bool,
    impresoras: list[str] | None = None,
) -> ft.Dropdown | None:
    """Construye el dropdown con impresoras detectadas en Windows si corresponde."""
    if impresoras is None:
        impresoras = listar_impresoras_sistema() if (not es_web and sys.platform == "win32") else []
    if not impresoras:
        return None

    opciones = [ft.DropdownOption(key="", text="-- Impresora predeterminada de Windows --")]
    opciones.extend(ft.DropdownOption(key=imp, text=imp) for imp in impresoras)
    return ft.Dropdown(
        label="Seleccionar impresora de Windows",
        options=opciones,
        value="",
        dense=True,
        expand=True,
        border_radius=8,
    )


def ejecutar_impresion_documento(
    interfaz: Any,
    ruta: Path,
    impresora_sel: str,
    es_web: bool,
) -> None:
    """Envía a imprimir directamente o abre el spooler / vista previa."""
    if es_web:
        ejecutar_vista_previa_documento(interfaz, ruta, es_web=True)
        return

    try:
        if impresora_sel:
            exito = imprimir_directo_spooler(ruta, impresora_sel)
            if exito:
                interfaz.notificar(f"✅ Enviado a imprimir a '{impresora_sel}'.")
                interfaz.page.pop_dialog()
                return
        if sys.platform == "win32":
            os.startfile(str(ruta.resolve()), "print")  # type: ignore[attr-defined]
            interfaz.notificar("✅ Diálogo de impresión de Windows iniciado.")
            interfaz.page.pop_dialog()
            return
    except Exception as exc:
        logger.warning("Fallo al imprimir directamente en Windows: %s", exc)

    ejecutar_vista_previa_documento(interfaz, ruta, es_web=False)


def ejecutar_vista_previa_documento(
    interfaz: Any,
    ruta: Path,
    es_web: bool,
) -> None:
    """Abre la vista previa de impresión web o mediante el visor predeterminado del SO."""
    interfaz.page.pop_dialog()
    if es_web:
        import time
        ts = int(time.time())
        nombre_enc = urllib.parse.quote(ruta.name)
        url_visor = f"/descargas/informes/{nombre_enc}?v={ts}&print=1"
        usr_actual = getattr(interfaz, "usuario_actual", None)
        if usr_actual is not None:
            from ...api.deps import crear_token_documento
            dt = crear_token_documento(usr_actual, recurso=ruta.name)
            url_visor = f"{url_visor}&dt={urllib.parse.quote(dt)}"
        try:
            if hasattr(interfaz, "abrir_url_en_navegador"):
                interfaz.abrir_url_en_navegador(url_visor)
            elif hasattr(interfaz.page, "launch_url"):
                interfaz.page.launch_url(url_visor, web_window_name="_blank")
            return
        except Exception as exc:
            logger.warning("Fallo al abrir vista de impresión web: %s", exc)
            interfaz.notificar("No se pudo abrir la vista previa en el navegador.")
            return

    try:
        if sys.platform == "win32":
            os.startfile(str(ruta.resolve()))  # type: ignore[attr-defined]
        else:
            import webbrowser
            webbrowser.open(ruta.resolve().as_uri())
    except Exception as exc:
        interfaz.notificar(f"No se pudo abrir el documento para imprimir: {exc}")


def ejecutar_descarga_documento(interfaz: Any, ruta: Path) -> None:
    """Inicia la descarga o guardado del documento."""
    interfaz.page.pop_dialog()
    if hasattr(interfaz, "abrir_informe"):
        interfaz.abrir_informe(ruta_especifica=ruta, directo=True)
    else:
        interfaz.notificar(f"Descargando {ruta.name}...")


def ejecutar_abrir_en_sistema(interfaz: Any, ruta: Path, es_web: bool) -> None:
    """Abre el archivo con su aplicación predeterminada del sistema operativo."""
    interfaz.page.pop_dialog()
    if es_web:
        ejecutar_descarga_documento(interfaz, ruta)
        return
    try:
        if sys.platform == "win32":
            os.startfile(str(ruta.resolve()))  # type: ignore[attr-defined]
            interfaz.notificar(f"Abierto en Windows: {ruta.name}")
        else:
            import webbrowser
            webbrowser.open(ruta.resolve().as_uri())
    except Exception as exc:
        interfaz.notificar(f"No se pudo abrir en Windows: {exc}")


def ejecutar_abrir_carpeta_documento(interfaz: Any, ruta: Path, es_web: bool) -> None:
    """Abre el explorador de Windows seleccionando el archivo indicado."""
    interfaz.page.pop_dialog()
    if es_web:
        interfaz.notificar("La exploración de carpetas locales solo está disponible en modo escritorio.")
        return
    try:
        if hasattr(interfaz, "abrir_carpeta_informe"):
            interfaz.abrir_carpeta_informe(ruta)
        elif sys.platform == "win32":
            subprocess.Popen(["explorer.exe", f"/select,{str(ruta.resolve())}"])
    except Exception as exc:
        interfaz.notificar(f"No se pudo abrir el explorador de Windows: {exc}")


def construir_tarjeta_documento_header(
    interfaz: Any,
    ruta: Path,
    meta: dict[str, Any],
    es_oscuro: bool,
) -> ft.Container:
    """Construye la tarjeta visual superior con el icono, nombre, tipo, tamaño y fecha."""
    color_tipo = meta["color"]
    return ft.Container(
        bgcolor=ft.Colors.with_opacity(0.06 if es_oscuro else 0.03, color_tipo),
        border=ft.Border.all(1, ft.Colors.with_opacity(0.18, color_tipo)),
        border_radius=10,
        padding=ft.Padding.symmetric(horizontal=14, vertical=12),
        content=ft.Row(
            [
                ft.Container(
                    width=44,
                    height=44,
                    border_radius=10,
                    bgcolor=ft.Colors.with_opacity(0.16, color_tipo),
                    alignment=ft.Alignment.CENTER,
                    content=ft.Icon(meta["icono"], color=color_tipo, size=24),
                ),
                ft.Column(
                    [
                        ft.Text(
                            ruta.name,
                            size=14,
                            weight=ft.FontWeight.BOLD,
                            color=interfaz.texto,
                            overflow=ft.TextOverflow.ELLIPSIS,
                            max_lines=2,
                        ),
                        ft.Row(
                            [
                                ft.Container(
                                    content=ft.Text(meta["badge"], size=11, color=color_tipo, weight=ft.FontWeight.W_500),
                                    padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                                    border_radius=4,
                                    bgcolor=ft.Colors.with_opacity(0.12, color_tipo),
                                ),
                                ft.Text(f"• {meta['tamano']}", size=11, color=interfaz.secundario),
                                ft.Text(f"• {meta['fecha']}", size=11, color=interfaz.secundario),
                            ],
                            spacing=6,
                            wrap=True,
                            run_spacing=2,
                        ),
                    ],
                    spacing=2,
                    expand=True,
                ),
            ],
            spacing=12,
        ),
    )

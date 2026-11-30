"""Componentes visuales y constructores para el visor y explorador de informes generados."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import flet as ft

from ..design import es_viewport_estrecho, par_accion_tarjeta
from ..theme import ROJO


def formatear_tamano_archivo(bytes_cant: int) -> str:
    """Convierte un tamaño en bytes a una representación legible (B, KB, MB)."""
    if bytes_cant < 1024:
        return f"{bytes_cant} B"
    elif bytes_cant < 1024 * 1024:
        return f"{bytes_cant / 1024:.1f} KB"
    return f"{bytes_cant / (1024 * 1024):.1f} MB"


def obtener_metadatos_informe(sufijo: str) -> tuple[str, str, str]:
    """Retorna (icono, color_icono, tipo_badge) según la extensión del archivo."""
    sufijo_clean = sufijo.lower()
    if sufijo_clean in (".xlsx", ".xls"):
        return ft.Icons.TABLE_CHART, ft.Colors.GREEN_600, "EXCEL"
    elif sufijo_clean == ".pdf":
        return ft.Icons.PICTURE_AS_PDF, ROJO, "PDF"
    return ft.Icons.DESCRIPTION, ft.Colors.BLUE_400, sufijo_clean.replace(".", "").upper()


def construir_tarjeta_informe(
    interfaz: Any,
    ruta: Path,
    *,
    es_oscuro: bool,
    es_web: bool,
    fecha_str: str,
    tamano_str: str,
    on_abrir: Callable[[Path], None],
    on_abrir_carpeta: Callable[[Path], None] | None = None,
) -> ft.Container:
    """Construye una tarjeta individual representativa de un archivo de informe."""
    icono, color_icono, tipo_badge = obtener_metadatos_informe(ruta.suffix)

    botones_item: list[ft.Control] = [
        ft.Button(
            "Abrir" if not es_web else "Descargar",
            icon=ft.Icons.OPEN_IN_NEW if not es_web else ft.Icons.DOWNLOAD,
            style=ft.ButtonStyle(
                bgcolor=ft.Colors.with_opacity(0.12, color_icono),
                color=color_icono,
            ),
            on_click=lambda _e: on_abrir(ruta),
        )
    ]

    if not es_web and on_abrir_carpeta:
        botones_item.append(
            ft.IconButton(
                icon=ft.Icons.FOLDER_OPEN,
                tooltip="Abrir carpeta contenedora",
                icon_color=interfaz.secundario,
                on_click=lambda _e: on_abrir_carpeta(ruta),
            )
        )

    info_informe = ft.Row(
        [
            ft.Container(
                width=38,
                height=38,
                border_radius=8,
                bgcolor=ft.Colors.with_opacity(0.15, color_icono),
                alignment=ft.Alignment.CENTER,
                content=ft.Icon(icono, color=color_icono, size=20),
            ),
            ft.Column(
                [
                    ft.Text(
                        ruta.name,
                        size=13,
                        weight=ft.FontWeight.BOLD,
                        color=interfaz.texto,
                        overflow=ft.TextOverflow.ELLIPSIS,
                        max_lines=2 if es_viewport_estrecho(interfaz, umbral=540.0) else 1,
                    ),
                    ft.Row(
                        [
                            ft.Container(
                                content=ft.Text(
                                    tipo_badge,
                                    size=9,
                                    weight=ft.FontWeight.BOLD,
                                    color=color_icono,
                                ),
                                bgcolor=ft.Colors.with_opacity(0.1, color_icono),
                                padding=ft.Padding.symmetric(horizontal=5, vertical=1),
                                border_radius=4,
                            ),
                            ft.Text(
                                f"{fecha_str} · {tamano_str}",
                                size=11,
                                color=interfaz.secundario,
                            ),
                        ],
                        spacing=6,
                        wrap=True,
                        run_spacing=2,
                    ),
                ],
                spacing=3,
                expand=True,
            ),
        ],
        spacing=12,
        expand=not es_viewport_estrecho(interfaz, umbral=540.0),
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    return ft.Container(
        bgcolor=ft.Colors.with_opacity(0.04 if es_oscuro else 0.02, interfaz.texto),
        border=ft.Border.all(1, ft.Colors.with_opacity(0.12, interfaz.borde)),
        border_radius=10,
        padding=ft.Padding.symmetric(horizontal=12, vertical=10),
        content=par_accion_tarjeta(
            interfaz,
            info_informe,
            ft.Row(botones_item, spacing=4, tight=True, wrap=True),
            umbral=540.0,
            spacing=10,
        ),
    )


def construir_dialogo_informes(
    interfaz: Any,
    *,
    ancho_modal: int,
    alto_modal: int,
    header_row: ft.Row,
    barra_filtro: ft.Control,
    columna_archivos: ft.Column,
    on_cerrar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo del explorador de informes."""
    return ft.AlertDialog(
        modal=True,
        title=header_row,
        content=ft.Container(
            width=ancho_modal,
            height=alto_modal,
            content=ft.Column(
                [
                    barra_filtro,
                    columna_archivos,
                ],
                spacing=10,
                expand=True,
            ),
        ),
        actions=[
            ft.TextButton("Cerrar", on_click=on_cerrar),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )


__all__ = [
    "formatear_tamano_archivo",
    "obtener_metadatos_informe",
    "construir_tarjeta_informe",
    "construir_dialogo_informes",
]

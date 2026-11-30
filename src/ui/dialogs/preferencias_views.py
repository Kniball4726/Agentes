"""Componentes visuales y constructores para el modal de preferencias del usuario."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..theme import ROJO


def construir_opciones_impresoras(
    impresoras: list[str],
    impresora_actual: str,
) -> tuple[list[ft.dropdown.Option], str]:
    """Genera opciones deduplicadas de impresoras y el valor seleccionado válido."""
    unicas = list(dict.fromkeys(impresoras))
    opciones = [ft.dropdown.Option("", "Abrir en visor PDF del sistema")]
    for imp in unicas:
        opciones.append(ft.dropdown.Option(imp, f"🖨️ {imp}"))
    valor = impresora_actual if impresora_actual in unicas else ""
    return opciones, valor


def construir_etiqueta_seccion(texto: str, color_secundario: str) -> ft.Text:
    """Construye una cabecera estilizada de sección para el diálogo de preferencias."""
    return ft.Text(texto, size=11, weight=ft.FontWeight.BOLD, color=color_secundario)


def construir_dialogo_preferencias(
    interfaz: Any,
    *,
    titulo_texto: ft.Text,
    contenido: ft.Column,
    on_cerrar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo de preferencias de usuario."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.TUNE, color=ROJO, size=24),
                titulo_texto,
            ],
            spacing=10,
        ),
        content=contenido,
        actions=[
            ft.Button("Cerrar", on_click=on_cerrar, bgcolor=ROJO, color=ft.Colors.WHITE),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )


__all__ = [
    "construir_opciones_impresoras",
    "construir_etiqueta_seccion",
    "construir_dialogo_preferencias",
]

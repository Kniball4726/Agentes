"""Constructor de formularios y diálogo modal para la administración de usuarios."""

from __future__ import annotations

from typing import Any

import flet as ft

from ..design import grilla_tarjetas_responsiva
from ..theme import ROJO


def construir_formulario_nuevo_usuario(
    interfaz: Any,
    *,
    nuevo_usuario: ft.TextField,
    nuevo_nombre: ft.TextField,
    nuevo_email: ft.TextField,
    nueva_clave: ft.TextField,
    nuevo_rol: ft.Dropdown,
    crear_boton: ft.Button,
    mensaje: ft.Text,
) -> list[ft.Control]:
    """Construye los bloques visuales para el alta de un nuevo usuario en el sistema."""
    return [
        ft.Text("Registrar nuevo usuario", weight=ft.FontWeight.BOLD, size=13),
        grilla_tarjetas_responsiva(
            [nuevo_usuario, nuevo_nombre],
            interfaz=interfaz,
            compacto=False,
            spacing=8,
            run_spacing=8,
        ),
        grilla_tarjetas_responsiva(
            [nuevo_email, nueva_clave],
            interfaz=interfaz,
            compacto=False,
            spacing=8,
            run_spacing=8,
        ),
        ft.Row(
            [nuevo_rol, crear_boton],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            wrap=True,
            run_spacing=6,
        ),
        mensaje,
        ft.Divider(),
        ft.Text("Usuarios existentes", weight=ft.FontWeight.BOLD, size=13),
    ]


def construir_dialogo_gestion_usuarios(
    interfaz: Any,
    *,
    ancho_dlg: int,
    controles_formulario: list[ft.Control],
    lista_usuarios: ft.Column,
) -> ft.AlertDialog:
    """Construye el diálogo modal completo de gestión de usuarios."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.MANAGE_ACCOUNTS, color=ROJO),
                ft.Text("Gestión de usuarios", weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=ancho_dlg,
            content=ft.Column(
                [
                    *controles_formulario,
                    lista_usuarios,
                ],
                tight=True,
                spacing=8,
            ),
        ),
        actions=[interfaz.boton_dialogo("Cerrar", lambda _e: interfaz.page.pop_dialog())],
    )


__all__ = [
    "construir_formulario_nuevo_usuario",
    "construir_dialogo_gestion_usuarios",
]

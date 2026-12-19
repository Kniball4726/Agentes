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


def obtener_usuarios_visibles(
    interfaz: Any,
    actual_es_master: bool,
    actual_es_admin: bool,
    actual: Any,
) -> list[Any]:
    """Consulta el listado de usuarios con retrocompatibilidad entre versiones de UserStore."""
    try:
        return interfaz.user_store.list_users(
            include_master=actual_es_master,
            exclude_other_admins=actual_es_admin,
            current_user_id=actual.id if actual else None,
        )
    except TypeError:
        try:
            return interfaz.user_store.list_users(include_master=actual_es_master)
        except TypeError:
            return interfaz.user_store.list_users()
    except Exception:
        return interfaz.user_store.list_users()


def construir_inputs_nuevo_usuario(
    colores: Any,
    actual_es_master: bool,
    on_crear: Any,
) -> tuple[ft.TextField, ft.TextField, ft.TextField, ft.TextField, ft.Dropdown, ft.Text, ft.Button]:
    """Construye los campos de formulario y botón para dar de alta un nuevo usuario."""
    nuevo_usuario = ft.TextField(label="Nombre de usuario *", expand=True)
    nuevo_nombre = ft.TextField(
        label="Nombre y apellido (identificador en documentos)",
        hint_text="Ej: Juan Pérez",
        expand=True,
    )
    nuevo_email = ft.TextField(
        label="Correo electrónico (opcional)",
        hint_text="Ej: juan@ultratech.com",
        expand=True,
    )
    nueva_clave = ft.TextField(
        label="Contraseña (mínimo 10 caracteres) *",
        password=True,
        can_reveal_password=True,
        expand=True,
    )
    roles_creables = (
        ["administrador", "logistica", "operador", "picker", "despachador", "cadete", "consulta"]
        if actual_es_master
        else ["logistica", "operador", "picker", "despachador", "cadete", "consulta"]
    )
    nuevo_rol = ft.Dropdown(
        label="Rol",
        value="consulta",
        options=[ft.DropdownOption(key=role, text=role.capitalize()) for role in roles_creables],
        width=180,
    )
    mensaje = ft.Text(color=colores.error, size=12)
    crear_boton = ft.Button(
        "Crear usuario",
        icon=ft.Icons.PERSON_ADD,
        bgcolor=ROJO,
        color=ft.Colors.WHITE,
        on_click=on_crear,
    )
    return (
        nuevo_usuario,
        nuevo_nombre,
        nuevo_email,
        nueva_clave,
        nuevo_rol,
        mensaje,
        crear_boton,
    )


__all__ = [
    "construir_dialogo_gestion_usuarios",
    "construir_formulario_nuevo_usuario",
    "construir_inputs_nuevo_usuario",
    "obtener_usuarios_visibles",
]

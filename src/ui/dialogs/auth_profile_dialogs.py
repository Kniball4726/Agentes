"""Diálogos modales de perfil personal y cambio de contraseña del usuario autenticado."""

from __future__ import annotations

from typing import Any

import flet as ft

from ...auth import USER_ROLES, UserStoreError
from ..design import boton_primario, colores_de, fijar_ocupado, limpiar_errores, marcar_error
from ..theme import ROJO


def mostrar_cambiar_mi_clave(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Diálogo modal para que el usuario autenticado cambie su contraseña."""
    if not interfaz.exigir_roles(*USER_ROLES):
        return
    colores = colores_de(interfaz)
    actual_input = ft.TextField(label="Contraseña actual", password=True, can_reveal_password=True, autofocus=True)
    nueva_input = ft.TextField(label="Nueva contraseña (mínimo 10 caracteres)", password=True, can_reveal_password=True)
    confirmar_input = ft.TextField(label="Confirmar nueva contraseña", password=True, can_reveal_password=True)
    msg_error = ft.Text("", color=colores.error, size=12)
    btn_guardar = boton_primario("Guardar nueva clave", None, icono=ft.Icons.SAVE)

    def guardar_clave(_e: ft.Event) -> None:
        if not interfaz.usuario_actual:
            return
        limpiar_errores(actual_input, nueva_input, confirmar_input)
        if (nueva_input.value or "") != (confirmar_input.value or ""):
            marcar_error(confirmar_input, "Las contraseñas nuevas no coinciden.")
            msg_error.value = "Las contraseñas nuevas no coinciden."
            interfaz.page.update()
            return
        fijar_ocupado(btn_guardar, True, "Guardando...")
        try:
            interfaz.user_store.change_password(
                interfaz.usuario_actual.id,
                actual_input.value or "",
                nueva_input.value or "",
            )
            interfaz.order_store.registrar_auditoria(
                usuario=interfaz.usuario_actual.username,
                accion="CAMBIO_CLAVE",
                detalle="El usuario actualizó su propia contraseña",
            )
            interfaz.page.pop_dialog()
            interfaz.notificar("Tu contraseña ha sido actualizada correctamente.")
        except (ValueError, UserStoreError) as err:
            fijar_ocupado(btn_guardar, False)
            msg_error.value = str(err)
            interfaz.page.update()

    btn_guardar.on_click = guardar_clave

    ancho_dlg = interfaz.ancho_adaptable(400) if hasattr(interfaz, "ancho_adaptable") else 400
    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Row([ft.Icon(ft.Icons.KEY, color=ROJO), ft.Text("Cambiar mi contraseña", weight=ft.FontWeight.BOLD)]),
        content=ft.Container(
            width=ancho_dlg,
            content=ft.Column(
                [actual_input, nueva_input, confirmar_input, msg_error],
                tight=True,
                spacing=10,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
        ),
        actions=[
            btn_guardar,
            interfaz.boton_dialogo("Cancelar", lambda _e: interfaz.page.pop_dialog()),
        ],
    )
    interfaz.page.show_dialog(dialogo)


def mostrar_mi_perfil(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Ventana de perfil personal del usuario autenticado."""
    if not interfaz.usuario_actual:
        return
    actual = interfaz.usuario_actual
    nombre_input = ft.TextField(
        label="Nombre y apellido / Identificador en documentos",
        value=actual.nombre,
        hint_text="Ej: Juan Pérez",
        autofocus=True,
    )
    email_input = ft.TextField(
        label="Correo electrónico",
        value=actual.email,
        hint_text="Ej: usuario@ultratech.com",
    )
    msg_error = ft.Text("", color=ft.Colors.RED_400, size=12)

    def guardar_perfil(_e: ft.Event) -> None:
        if not interfaz.usuario_actual:
            return
        try:
            interfaz.user_store.update_user_info(
                interfaz.usuario_actual.id,
                nombre=nombre_input.value or "",
                email=email_input.value or "",
            )
            interfaz.usuario_actual = interfaz.user_store.get_user(interfaz.usuario_actual.id)
            interfaz.page.pop_dialog()
            interfaz.construir()
            interfaz.notificar("Tu perfil ha sido actualizado correctamente.")
        except (ValueError, UserStoreError) as err:
            msg_error.value = str(err)
            interfaz.page.update()

    ancho_perfil = interfaz.ancho_adaptable(420) if hasattr(interfaz, "ancho_adaptable") else 420
    dialogo_perfil = ft.AlertDialog(
        modal=True,
        title=ft.Row([ft.Icon(ft.Icons.BADGE_OUTLINED, color=ROJO), ft.Text("Mi Perfil", weight=ft.FontWeight.BOLD)]),
        content=ft.Container(
            width=ancho_perfil,
            content=ft.Column(
                [
                    ft.Text(f"Usuario: @{actual.username} · Rol: {actual.role.capitalize()}", size=12, color=interfaz.secundario),
                    nombre_input,
                    email_input,
                    msg_error,
                ],
                tight=True,
                spacing=12,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
        ),
        actions=[
            boton_primario("Guardar cambios", guardar_perfil, icono=ft.Icons.SAVE),
            interfaz.boton_dialogo("Cancelar", lambda _e: interfaz.page.pop_dialog()),
        ],
    )
    interfaz.page.show_dialog(dialogo_perfil)

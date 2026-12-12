"""Componentes visuales y constructores para el modal de configuración de SMTP y alertas."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft


def construir_seccion_credenciales_smtp(
    *,
    servidor_input: ft.TextField,
    puerto_input: ft.TextField,
    usuario_input: ft.TextField,
    pass_input: ft.Control,
    tls_check: ft.Checkbox,
    ssl_check: ft.Checkbox,
    color_secundario: str,
) -> list[ft.Control]:
    """Construye los campos de formulario para configurar el host, puerto y credenciales SMTP."""
    return [
        ft.Text(
            "Las credenciales SMTP se almacenan cifradas localmente (Windows DPAPI / Fernet) "
            "o mediante la variable de entorno STOCKAGENT_SMTP_PASSWORD.",
            size=11,
            color=color_secundario,
        ),
        ft.Divider(height=8),
        ft.Row([servidor_input, puerto_input], spacing=8),
        usuario_input,
        pass_input,
        ft.Row([tls_check, ssl_check], spacing=8),
    ]


def construir_seccion_alertas_programadas(
    *,
    alerta_activo_check: ft.Checkbox,
    alerta_hora_input: ft.TextField,
    alerta_dest_input: ft.TextField,
    on_enviar_prueba: Callable[[Any], None],
    resultado_txt: ft.Text,
    color_texto: str,
) -> list[ft.Control]:
    """Construye los controles de programación de reportes y alertas periódicas por correo."""
    return [
        ft.Divider(height=10),
        ft.Text(
            "Alertas Automáticas por Correo:",
            size=12,
            weight=ft.FontWeight.BOLD,
            color=color_texto,
        ),
        alerta_activo_check,
        ft.Row([alerta_hora_input, alerta_dest_input], spacing=8),
        ft.Row(
            [
                ft.TextButton(
                    "Enviar resumen de prueba ahora",
                    icon=ft.Icons.SEND_TIME_EXTENSION,
                    on_click=on_enviar_prueba,
                ),
            ],
            alignment=ft.MainAxisAlignment.END,
        ),
        resultado_txt,
    ]


def construir_dialogo_umbrales_sin_entrega(
    interfaz: Any,
    *,
    ancho_dlg: int,
    alerta_input: ft.TextField,
    critico_input: ft.TextField,
    mensaje_error: ft.Text,
    on_guardar: Callable[[Any], None],
    on_cancelar: Callable[[Any], None],
    color_secundario: str,
) -> ft.AlertDialog:
    """Diálogo exclusivo del Administrador para ajustar los umbrales de envíos sin entrega."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.TIMER, color=color_secundario, size=20),
                ft.Text("Umbrales de envíos sin entrega", weight=ft.FontWeight.BOLD, size=15),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=ancho_dlg,
            content=ft.Column(
                [
                    ft.Text(
                        "Horas desde el despacho para alertar y para marcar el caso como crítico. "
                        "El crítico debe ser mayor que el temprano.",
                        size=11,
                        color=color_secundario,
                    ),
                    ft.Row([alerta_input, critico_input], spacing=8),
                    mensaje_error,
                ],
                tight=True,
                spacing=10,
            ),
        ),
        actions=[
            ft.Button("Guardar umbrales", icon=ft.Icons.SAVE, on_click=on_guardar),
            interfaz.boton_dialogo("Cancelar", on_cancelar),
        ],
    )


def construir_dialogo_configuracion_smtp(
    interfaz: Any,
    *,
    ancho_dlg: int,
    controles_credenciales: list[ft.Control],
    controles_alertas: list[ft.Control],
    btn_probar: ft.Button,
    btn_guardar: ft.Button,
    on_cancelar: Callable[[Any], None],
    color_secundario: str,
) -> ft.AlertDialog:
    """Construye el diálogo modal completo de configuración de SMTP y alertas."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.SETTINGS, color=color_secundario, size=20),
                ft.Text(
                    "Servidor de Correo (SMTP) y Alertas Programadas",
                    weight=ft.FontWeight.BOLD,
                    size=15,
                ),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=ancho_dlg,
            content=ft.Column(
                [
                    *controles_credenciales,
                    *controles_alertas,
                ],
                tight=True,
                spacing=8,
                scroll=ft.ScrollMode.AUTO,
            ),
        ),
        actions=[
            btn_probar,
            btn_guardar,
            interfaz.boton_dialogo("Cancelar", on_cancelar),
        ],
    )


__all__ = [
    "construir_seccion_credenciales_smtp",
    "construir_seccion_alertas_programadas",
    "construir_dialogo_umbrales_sin_entrega",
    "construir_dialogo_configuracion_smtp",
]

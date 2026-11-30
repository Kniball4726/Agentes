"""Componentes visuales y constructores para el diálogo de backup y restauración."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..theme import ROJO


def construir_seccion_espejo(
    input_carpeta_ext: ft.TextField,
    on_probar: Callable[[Any], None],
) -> ft.Row:
    """Construye la fila con campo de entrada y botón para probar y activar respaldo externo."""
    return ft.Row(
        [
            input_carpeta_ext,
            ft.Button(
                "Probar y Guardar Espejo",
                icon=ft.Icons.CLOUD_SYNC,
                tooltip="Verifica permisos y activa el respaldo en espejo hacia red/nube",
                on_click=on_probar,
            ),
        ],
        spacing=6,
    )


def construir_seccion_restauracion(
    selector_restore: ft.Dropdown,
    on_subir_zip: Callable[[Any], None],
    on_restaurar: Callable[[Any], None],
    msg_bk: ft.Text,
    color_secundario: str,
) -> list[ft.Control]:
    """Construye la sección de selección, carga y restauración de un backup .ZIP."""
    return [
        ft.Divider(height=10),
        ft.Text("Restaurar el sistema desde un Backup (.ZIP):", weight=ft.FontWeight.BOLD, size=12),
        ft.Text(
            "Verifica automáticamente PRAGMA integrity_check en todas las bases SQLite antes de restaurar.",
            size=11,
            color=color_secundario,
        ),
        ft.Row(
            [
                selector_restore,
                ft.Button("Subir .ZIP", icon=ft.Icons.UPLOAD_FILE, on_click=on_subir_zip),
            ],
            spacing=6,
        ),
        ft.Row(
            [
                ft.Button(
                    "Verificar y Restaurar Backup Seleccionado",
                    icon=ft.Icons.SETTINGS_BACKUP_RESTORE,
                    on_click=on_restaurar,
                ),
            ],
            alignment=ft.MainAxisAlignment.END,
        ),
        msg_bk,
    ]


def construir_banner_acceso_restringido(
    color_texto: str,
    color_secundario: str,
) -> ft.Container:
    """Construye el banner de advertencia para usuarios sin rol Master."""
    return ft.Container(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.LOCK, size=15, color=color_secundario),
                ft.Text(
                    "Restauración de bases de datos (.ZIP) y rutas externas restringidas al usuario Master.",
                    size=11,
                    color=color_secundario,
                ),
            ],
            spacing=6,
        ),
        padding=ft.Padding.all(8),
        bgcolor=ft.Colors.with_opacity(0.04, color_texto),
        border_radius=6,
    )


def construir_dialogo_backup(
    interfaz: Any,
    *,
    ancho_dlg: int,
    es_master: bool,
    seccion_master: list[ft.Control],
    banner_restringido: ft.Container,
    on_backup: Callable[[Any], None],
    on_cerrar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo de copia de seguridad y restauración."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.BACKUP, color=ft.Colors.BLUE_600),
                ft.Text(
                    "Copia de Seguridad y Restauración (.ZIP)"
                    if es_master
                    else "Copia de Seguridad del Sistema"
                ),
            ]
        ),
        content=ft.Container(
            width=ancho_dlg,
            content=ft.Column(
                [
                    ft.Text("El respaldo completo incluye con verificación de integridad:"),
                    ft.Text(
                        "• 3 Bases SQLite: pedidos.sqlite3, productos.sqlite3 y usuarios.sqlite3",
                        size=12,
                    ),
                    ft.Text(
                        "• Configuraciones (SMTP cifrado, notificaciones) y Excel maestro (Productos.xlsx)",
                        size=12,
                    ),
                    *(seccion_master if es_master else [ft.Divider(height=10), banner_restringido]),
                ],
                tight=True,
                spacing=6,
            ),
        ),
        actions=[
            ft.Button(
                "Generar Nuevo Respaldo Ahora",
                icon=ft.Icons.SAVE,
                bgcolor=ROJO,
                color=ft.Colors.WHITE,
                on_click=on_backup,
            ),
            interfaz.boton_dialogo("Cerrar", on_cerrar),
        ],
    )


__all__ = [
    "construir_seccion_espejo",
    "construir_seccion_restauracion",
    "construir_banner_acceso_restringido",
    "construir_dialogo_backup",
]

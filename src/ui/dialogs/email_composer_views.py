"""Vistas, tarjetas y maquetación para composición y envío de correos con adjuntos."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import flet as ft

from ...paths import application_root
from ..theme import ROJO


def recopilar_adjuntos_iniciales(
    interfaz: Any,
    archivos_iniciales: list[Path] | None,
) -> list[Path]:
    """Reúne los archivos adjuntos iniciales desde argumentos o el estado de la interfaz."""
    adjuntos: list[Path] = []
    if archivos_iniciales:
        for p in archivos_iniciales:
            if p and p.exists() and p not in adjuntos:
                adjuntos.append(p)
    elif getattr(interfaz, "informe_seleccionado", None) and interfaz.informe_seleccionado.exists():
        adjuntos.append(interfaz.informe_seleccionado)
    elif getattr(interfaz, "informes", None):
        adjuntos.append(interfaz.informes[0])
    return adjuntos


def asunto_por_defecto(adjuntos: list[Path]) -> str:
    """Calcula el asunto predeterminado según el primer archivo adjunto o la fecha actual."""
    if adjuntos:
        primero = adjuntos[0].name
        return (
            f"Pedido a Fábrica: {primero}"
            if primero.startswith("Pedido_Fabrica")
            else f"Informe de Depósito: {primero}"
        )
    return f"Informe de Depósito - {datetime.now().strftime('%d/%m/%Y')}"


def cuerpo_por_defecto(interfaz: Any) -> str:
    """Genera la plantilla de saludo y cuerpo de correo institucional."""
    usuario_str = (
        interfaz.usuario_actual.username
        if getattr(interfaz, "usuario_actual", None)
        else "Operador"
    )
    return "\n".join(
        [
            "Estimados,",
            "",
            "Adjunto los documentos e informes solicitados del sistema de depósito.",
            "",
            f"Saludos cordiales,\n{usuario_str}",
        ]
    )


def construir_tarjeta_adjunto(
    interfaz: Any,
    archivo: Path,
    on_quitar: Callable[[Path], None],
) -> ft.Container:
    """Construye la tarjeta visual para un archivo adjunto con icono de extensión y botón de eliminación."""
    ext = archivo.suffix.lower()
    icono = (
        ft.Icons.PICTURE_AS_PDF
        if ext == ".pdf"
        else (ft.Icons.TABLE_CHART if ext in (".xlsx", ".xls") else ft.Icons.ATTACH_FILE)
    )
    color_ico = (
        ft.Colors.RED_600
        if ext == ".pdf"
        else (ft.Colors.GREEN_700 if ext in (".xlsx", ".xls") else ft.Colors.BLUE_GREY_600)
    )
    try:
        tamano_txt = f"{round(archivo.stat().st_size / 1024, 1)} KB"
    except Exception:
        tamano_txt = ""

    return ft.Container(
        content=ft.Row(
            [
                ft.Icon(icono, color=color_ico, size=18),
                ft.Text(
                    archivo.name,
                    size=12,
                    weight=ft.FontWeight.BOLD,
                    color=interfaz.texto,
                    expand=True,
                    no_wrap=True,
                ),
                ft.Text(tamano_txt, size=11, color=interfaz.secundario),
                ft.IconButton(
                    icon=ft.Icons.CLOSE,
                    icon_size=16,
                    icon_color=ft.Colors.RED_400,
                    tooltip="Quitar archivo adjunto",
                    on_click=lambda _e, arch=archivo: on_quitar(arch),
                ),
            ],
            spacing=6,
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
        bgcolor=ft.Colors.with_opacity(0.06, ft.Colors.WHITE)
        if getattr(interfaz, "modo_oscuro", True)
        else ft.Colors.GREY_100,
        padding=ft.Padding.symmetric(horizontal=8, vertical=2),
        border_radius=6,
    )


def construir_placeholder_sin_adjuntos(interfaz: Any) -> ft.Container:
    """Construye el banner de aviso cuando no hay archivos adjuntos en el correo."""
    modo_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    return ft.Container(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.ATTACH_FILE, color=ft.Colors.AMBER_700, size=18),
                ft.Text(
                    "No hay archivos adjuntos. Selecciona uno abajo o examina tu PC.",
                    size=12,
                    color=ft.Colors.AMBER_300 if modo_oscuro else ft.Colors.AMBER_900,
                ),
            ],
            spacing=6,
        ),
        bgcolor=ft.Colors.with_opacity(0.14, ft.Colors.AMBER_500)
        if modo_oscuro
        else ft.Colors.AMBER_50,
        padding=ft.Padding.symmetric(vertical=6, horizontal=8),
        border_radius=6,
    )


def construir_selector_informes(informes: list[Path]) -> ft.Dropdown:
    """Construye el dropdown de informes recientes disponibles para adjuntar."""
    opciones_inf = [
        ft.dropdown.Option(key=str(inf), text=inf.name)
        for inf in informes[:25]
        if inf.exists()
    ]
    return ft.Dropdown(
        label="Informes recientes del sistema",
        options=opciones_inf,
        value=opciones_inf[0].key if opciones_inf else None,
        expand=True,
        dense=True,
    )


def construir_acciones_correo(
    interfaz: Any,
    on_enviar: Callable[[Any], None],
    on_cancelar: Callable[[Any], None],
) -> list[ft.Control]:
    """Construye los botones de acción del diálogo modal de correo."""
    acciones: list[ft.Control] = []
    if getattr(getattr(interfaz, "usuario_actual", None), "role", "") == "master":
        acciones.append(
            ft.IconButton(
                icon=ft.Icons.SETTINGS,
                tooltip="Configurar servidor SMTP (Gmail / Outlook / Servidor propio)",
                on_click=lambda _e: interfaz.mostrar_configuracion_smtp(),
            )
        )
    acciones.extend(
        [
            ft.Button(
                "Enviar Correo",
                icon=ft.Icons.SEND,
                bgcolor=ROJO,
                color=ft.Colors.WHITE,
                on_click=on_enviar,
            ),
            interfaz.boton_dialogo("Cancelar", on_cancelar),
        ]
    )
    return acciones


def construir_dialogo_correo(
    interfaz: Any,
    *,
    titulo: str,
    ancho: int,
    contenedor_adjuntos: ft.Column,
    dropdown_informes: ft.Dropdown,
    on_agregar_dropdown: Callable[[Any], None],
    on_examinar_pc: Callable[[Any], None],
    destinatarios_input: ft.TextField,
    asunto_input: ft.TextField,
    cuerpo_input: ft.TextField,
    msg_error: ft.Text,
    acciones: list[ft.Control],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo de envío de correo."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.EMAIL, color=ft.Colors.BLUE_400, size=22),
                ft.Text(titulo, weight=ft.FontWeight.BOLD, size=16),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=ancho,
            content=ft.Column(
                [
                    ft.Text(
                        "Archivos Adjuntos:",
                        size=12,
                        weight=ft.FontWeight.BOLD,
                        color=interfaz.secundario,
                    ),
                    contenedor_adjuntos,
                    ft.Divider(height=10),
                    ft.Text(
                        "Agregar más archivos:",
                        size=11,
                        weight=ft.FontWeight.BOLD,
                        color=interfaz.secundario,
                    ),
                    ft.Row(
                        [
                            dropdown_informes,
                            ft.Button(
                                "Adjuntar",
                                icon=ft.Icons.ADD,
                                on_click=on_agregar_dropdown,
                            ),
                        ],
                        spacing=6,
                    ),
                    ft.Row(
                        [
                            ft.Button(
                                "Examinar en mi PC...",
                                icon=ft.Icons.FOLDER_OPEN,
                                on_click=on_examinar_pc,
                            )
                        ],
                        alignment=ft.MainAxisAlignment.END,
                    ),
                    ft.Divider(height=10),
                    destinatarios_input,
                    asunto_input,
                    cuerpo_input,
                    msg_error,
                ],
                tight=True,
                spacing=8,
                scroll=ft.ScrollMode.AUTO,
            ),
        ),
        actions=acciones,
    )


def construir_campos_formulario_correo(
    destinatario_inicial: str,
    asunto_inicial: str,
    cuerpo_inicial: str,
) -> tuple[ft.TextField, ft.TextField, ft.TextField, ft.Text]:
    """Construye los campos de formulario para destinatarios, asunto, cuerpo y mensaje de error."""
    destinatarios_input = ft.TextField(
        label="Destinatarios (separar con comas)",
        value=destinatario_inicial,
        hint_text="ej: gerencia@empresa.com, compras@empresa.com",
        prefix_icon=ft.Icons.EMAIL,
        expand=True,
        dense=True,
    )
    asunto_input = ft.TextField(
        label="Asunto",
        value=asunto_inicial,
        prefix_icon=ft.Icons.SUBJECT,
        expand=True,
        dense=True,
    )
    cuerpo_input = ft.TextField(
        label="Mensaje",
        value=cuerpo_inicial,
        multiline=True,
        min_lines=3,
        max_lines=6,
        dense=True,
    )
    msg_error = ft.Text("", size=11, color=ft.Colors.RED_400)
    return destinatarios_input, asunto_input, cuerpo_input, msg_error


async def adjuntar_archivos_desde_pc(
    interfaz: Any,
    adjuntos_lista: list[Path],
    on_render: Callable[[], None],
    msg_error: ft.Text,
) -> None:
    """Invoca la carga de archivos locales desde la PC y los incorpora a la lista de adjuntos."""
    try:
        carpeta_adjuntos = application_root() / "data" / "adjuntos_correo"
        subidos = await interfaz.subir_archivos_desde_pc(
            carpeta_destino=carpeta_adjuntos,
            extensiones=["pdf", "xlsx", "xls", "docx", "doc", "zip", "txt", "png", "jpg"],
            titulo="Seleccionar archivo(s) para adjuntar al correo",
        )
        if subidos:
            for subido in subidos:
                if subido not in adjuntos_lista:
                    adjuntos_lista.append(subido)
            on_render()
            if getattr(interfaz, "page", None):
                interfaz.page.update()
    except Exception as err:
        msg_error.value = f"Error al seleccionar archivo: {err}"
        if getattr(interfaz, "page", None):
            interfaz.page.update()


__all__ = [
    "adjuntar_archivos_desde_pc",
    "asunto_por_defecto",
    "construir_acciones_correo",
    "construir_campos_formulario_correo",
    "construir_dialogo_correo",
    "construir_placeholder_sin_adjuntos",
    "construir_selector_informes",
    "construir_tarjeta_adjunto",
    "cuerpo_por_defecto",
    "recopilar_adjuntos_iniciales",
]

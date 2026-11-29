"""Componentes de UI y subdiálogos para la gestión modal de clientes."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..design import marcar_error
from ..theme import ROJO


def formatear_subtitulo_cliente(cli: Any) -> str:
    """Genera la línea de detalle con código, dirección y fecha de alta."""
    fecha_creado = cli.created_at[:10] if cli.created_at else ""
    sub_partes: list[str] = []
    if cli.codigo:
        sub_partes.append(f"Cód: {cli.codigo}")
    if cli.direccion:
        sub_partes.append(f"📍 {cli.direccion}")
    if fecha_creado:
        sub_partes.append(f"Alta: {fecha_creado}")
    return " | ".join(sub_partes)


def construir_placeholder_clientes(interfaz: Any, busqueda: str) -> ft.Container:
    """Construye el texto informativo cuando la lista de clientes está vacía o sin coincidencias."""
    return ft.Container(
        padding=12,
        content=ft.Text(
            "No se encontraron clientes que coincidan con la búsqueda."
            if busqueda
            else "No hay clientes registrados aún.",
            italic=True,
            color=interfaz.secundario,
            size=12,
        ),
    )


def construir_fila_cliente(
    interfaz: Any,
    cli: Any,
    on_editar: Callable[[Any], None],
    on_eliminar: Callable[[Any], None],
) -> ft.Container:
    """Construye la tarjeta visual interactiva para un cliente con botones de edición y baja."""
    subtitulo = formatear_subtitulo_cliente(cli)
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=10, vertical=6),
        border=ft.Border.all(1, interfaz.borde),
        border_radius=8,
        bgcolor=interfaz.fondo,
        content=ft.Row(
            [
                ft.Icon(ft.Icons.BUSINESS, color=interfaz.secundario, size=18),
                ft.Column(
                    [
                        ft.Text(
                            cli.nombre,
                            weight=ft.FontWeight.W_500,
                            size=13,
                            max_lines=2,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        (
                            ft.Text(
                                subtitulo,
                                size=10,
                                color=interfaz.secundario,
                                max_lines=2,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            )
                            if subtitulo
                            else ft.Container()
                        ),
                    ],
                    spacing=2,
                    expand=True,
                ),
                ft.IconButton(
                    ft.Icons.EDIT_OUTLINED,
                    tooltip="Editar cliente",
                    icon_size=18,
                    on_click=lambda _e: on_editar(cli),
                ),
                ft.IconButton(
                    ft.Icons.DELETE_OUTLINE,
                    tooltip="Dar de baja",
                    icon_size=18,
                    icon_color=ft.Colors.RED_400,
                    on_click=lambda _e: on_eliminar(cli),
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def abrir_dialogo_editar_cliente(
    interfaz: Any,
    cli: Any,
    usr_nom: str,
    on_guardado: Callable[[], None],
) -> None:
    """Abre el diálogo modal secundario para modificar los datos de un cliente."""
    campo_edit = ft.TextField(
        value=cli.nombre,
        label="Nombre del cliente *",
        expand=True,
        autofocus=True,
    )
    campo_cod = ft.TextField(
        value=cli.codigo,
        label="Código de cliente (opcional)",
        dense=True,
    )
    campo_dir = ft.TextField(
        value=cli.direccion,
        label="Dirección (para mapas Google / logística)",
        dense=True,
    )
    err_edit = ft.Text(size=11, color=ft.Colors.RED_400)

    def guardar_edit(_ev: ft.Event) -> None:
        val_nom = (campo_edit.value or "").strip()
        val_cod = (campo_cod.value or "").strip()
        val_dir = (campo_dir.value or "").strip()
        marcar_error(campo_edit, None)
        try:
            interfaz.order_store.actualizar_cliente(
                cli.id,
                val_nom,
                usuario=usr_nom,
                codigo=val_cod,
                direccion=val_dir,
            )
            interfaz.page.pop_dialog()
            interfaz.notificar(f"Cliente '{val_nom}' actualizado.")
            on_guardado()
        except Exception as err:
            err_msg = str(err)
            if "ya existe" in err_msg.lower():
                marcar_error(campo_edit, "El cliente ya existe en el sistema")
            err_edit.value = err_msg
            interfaz.page.update()

    campo_edit.on_submit = guardar_edit
    dlg_edit = ft.AlertDialog(
        modal=True,
        title=ft.Row([ft.Icon(ft.Icons.EDIT, color=ROJO), ft.Text("Editar Cliente")]),
        content=ft.Container(
            width=440,
            content=ft.Column(
                [campo_edit, campo_cod, campo_dir, err_edit],
                tight=True,
                spacing=10,
            ),
        ),
        actions=[
            ft.Button("Guardar", bgcolor=ROJO, color=ft.Colors.WHITE, on_click=guardar_edit),
            interfaz.boton_dialogo("Cancelar", lambda _ev: interfaz.page.pop_dialog()),
        ],
    )
    interfaz.page.show_dialog(dlg_edit)


def abrir_dialogo_eliminar_cliente(
    interfaz: Any,
    cli: Any,
    usr_nom: str,
    on_eliminado: Callable[[], None],
) -> None:
    """Abre el diálogo modal de confirmación destructiva para dar de baja al cliente."""
    def confirmar_borrado(_ev: ft.Event) -> None:
        try:
            interfaz.order_store.eliminar_cliente(cli.id, usuario=usr_nom)
            interfaz.page.pop_dialog()
            interfaz.notificar(f"Cliente '{cli.nombre}' dado de baja.")
            on_eliminado()
        except Exception as err:
            interfaz.page.pop_dialog()
            interfaz.notificar(f"Error al eliminar cliente: {err}")

    dlg_del = ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [ft.Icon(ft.Icons.WARNING_AMBER, color=ROJO), ft.Text("Confirmar Baja de Cliente")]
        ),
        content=ft.Text(
            f"¿Deseas dar de baja al cliente '{cli.nombre}'?\n\n"
            "No se borrará el historial de pedidos anteriores."
        ),
        actions=[
            ft.Button(
                "Dar de baja",
                bgcolor=ROJO,
                color=ft.Colors.WHITE,
                on_click=confirmar_borrado,
            ),
            interfaz.boton_dialogo("Cancelar", lambda _ev: interfaz.page.pop_dialog()),
        ],
    )
    interfaz.page.show_dialog(dlg_del)

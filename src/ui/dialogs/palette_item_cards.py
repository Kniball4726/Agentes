"""Renderizadores de tarjetas de resultados para la Paleta de Comandos (Ctrl+K)."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..theme import FUENTE_MENU, FUENTE_MENU_BOLD, ROJO


def crear_item_acceso_rapido(
    interfaz: Any,
    titulo: str,
    desc: str,
    icono: Any,
    col: Any,
    cb: Any,
    ejecutar_accion: Callable[[Any], None],
) -> ft.Control:
    """Construye una tarjeta de módulo prioritario o acceso directo."""
    return ft.Container(
        bgcolor=interfaz.superficie,
        border=ft.Border.all(1, interfaz.borde),
        border_radius=8,
        padding=ft.Padding.symmetric(horizontal=12, vertical=8),
        ink=True,
        on_click=lambda _e, fn=cb: ejecutar_accion(fn),
        content=ft.Row(
            [
                ft.Icon(icono, color=col, size=20),
                ft.Column(
                    [
                        ft.Text(titulo, weight=ft.FontWeight.BOLD, size=12, color=interfaz.texto, font_family=FUENTE_MENU_BOLD),
                        ft.Text(desc, size=10, color=interfaz.secundario, font_family=FUENTE_MENU),
                    ],
                    spacing=2,
                    expand=True,
                ),
                ft.Container(
                    content=ft.Text("Módulo", size=9, weight=ft.FontWeight.BOLD, color=col, font_family=FUENTE_MENU_BOLD),
                    bgcolor=ft.Colors.with_opacity(0.12, col),
                    padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                    border_radius=4,
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def crear_item_comando(
    interfaz: Any,
    titulo: str,
    desc: str,
    icono: Any,
    col: Any,
    cb: Any,
    ejecutar_accion: Callable[[Any], None],
) -> ft.Control:
    """Construye una tarjeta de comando de navegación del sistema."""
    return ft.Container(
        bgcolor=interfaz.superficie,
        border=ft.Border.all(1, interfaz.borde),
        border_radius=8,
        padding=ft.Padding.symmetric(horizontal=10, vertical=7),
        ink=True,
        on_click=lambda _e, fn=cb: ejecutar_accion(fn),
        content=ft.Row(
            [
                ft.Icon(icono, color=col, size=18),
                ft.Column(
                    [
                        ft.Text(titulo, weight=ft.FontWeight.BOLD, size=12, color=interfaz.texto, font_family=FUENTE_MENU_BOLD),
                        ft.Text(desc, size=10, color=interfaz.secundario, font_family=FUENTE_MENU),
                    ],
                    spacing=2,
                    expand=True,
                ),
                ft.Icon(ft.Icons.KEYBOARD_RETURN, size=14, color=interfaz.secundario),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def crear_item_producto(interfaz: Any, colores: Any, prod: Any) -> ft.Control:
    """Construye una tarjeta con detalles de stock y ubicación de un producto."""
    p_code = str(prod["code"] if hasattr(prod, "__getitem__") else getattr(prod, "codigo", getattr(prod, "code", "")))
    p_name = str(prod["name"] if hasattr(prod, "__getitem__") else getattr(prod, "descripcion", getattr(prod, "name", "")))
    p_stock = int(prod["stock"] if hasattr(prod, "__getitem__") else getattr(prod, "stock_actual", getattr(prod, "stock", 0)))
    p_ubic = str(prod["ubicacion"] if hasattr(prod, "__getitem__") else getattr(prod, "ubicacion", "") or "")

    stk_color = colores.exito if p_stock > 5 else (colores.advertencia if p_stock > 0 else colores.error)
    loc_txt = f" · Ubic: {p_ubic}" if p_ubic else ""

    def copiar_y_notificar(cod_val: str = p_code) -> None:
        if hasattr(interfaz, "copiar_al_portapapeles"):
            interfaz.copiar_al_portapapeles(cod_val)
        elif hasattr(interfaz.page, "set_clipboard"):
            interfaz.page.set_clipboard(cod_val)
        interfaz.notificar(f"Código copiado al portapapeles: {cod_val}")

    return ft.Container(
        bgcolor=interfaz.superficie,
        border=ft.Border.all(1, interfaz.borde),
        border_radius=8,
        padding=ft.Padding.symmetric(horizontal=10, vertical=7),
        ink=True,
        tooltip=f"Clic para copiar código [{p_code}]",
        on_click=lambda _e, cod=p_code: copiar_y_notificar(cod),
        content=ft.Row(
            [
                ft.Icon(ft.Icons.INVENTORY_2, size=18, color=ft.Colors.BLUE_400),
                ft.Column(
                    [
                        ft.Text(f"[{p_code}] {p_name}", weight=ft.FontWeight.BOLD, size=12, color=interfaz.texto, font_family=FUENTE_MENU_BOLD),
                        ft.Text(f"Stock: {p_stock} un.{loc_txt}", size=10, color=stk_color, font_family=FUENTE_MENU),
                    ],
                    spacing=2,
                    expand=True,
                ),
                ft.Container(
                    content=ft.Text(f"{p_stock} un.", size=10, weight=ft.FontWeight.BOLD, color=stk_color, font_family=FUENTE_MENU_BOLD),
                    bgcolor=ft.Colors.with_opacity(0.12, stk_color),
                    padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                    border_radius=4,
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def crear_item_cliente(interfaz: Any, cli: Any, ejecutar_accion: Callable[[Any], None]) -> ft.Control:
    """Construye una tarjeta de cliente para acceso rápido a su ficha."""
    dir_txt = f" · {cli.direccion}" if getattr(cli, "direccion", "") else ""
    cod_txt = f"[{cli.codigo}] " if getattr(cli, "codigo", "") else ""
    return ft.Container(
        bgcolor=interfaz.superficie,
        border=ft.Border.all(1, interfaz.borde),
        border_radius=8,
        padding=ft.Padding.symmetric(horizontal=10, vertical=7),
        ink=True,
        on_click=lambda _e: ejecutar_accion(interfaz.mostrar_gestion_clientes),
        content=ft.Row(
            [
                ft.Icon(ft.Icons.PEOPLE_ALT, size=18, color=ft.Colors.TEAL_400),
                ft.Column(
                    [
                        ft.Text(f"{cod_txt}{cli.nombre}", weight=ft.FontWeight.BOLD, size=12, color=interfaz.texto, font_family=FUENTE_MENU_BOLD),
                        ft.Text(f"Cliente activo{dir_txt}", size=10, color=interfaz.secundario, font_family=FUENTE_MENU),
                    ],
                    spacing=2,
                    expand=True,
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def crear_item_pedido(interfaz: Any, rol: str, pedido: Any) -> ft.Control:
    """Construye una tarjeta de pedido o remito para navegación rápida."""
    n_ped_txt = f"Pedido #{pedido.numero_pedido} · " if getattr(pedido, "numero_pedido", "") else ""
    guia_str = f" · Guía: {pedido.numero_guia}" if getattr(pedido, "numero_guia", "") else ""

    def abrir_ped(ped_obj: Any = pedido) -> None:
        interfaz.page.pop_dialog()
        if rol == "despachador":
            interfaz.mostrar_modulo_despacho()
        elif rol == "operador":
            interfaz.mostrar_dialogo_editar_pedido(ped_obj, al_final=interfaz.actualizar_listas)
        else:
            interfaz.mostrar_detalle_pedido_modal(ped_obj)

    est_color = ROJO if pedido.estado_despacho == "armado" else (
        ft.Colors.BLUE_600 if pedido.estado_despacho == "despachado" else ft.Colors.GREEN_600
    )
    return ft.Container(
        bgcolor=interfaz.superficie,
        border=ft.Border.all(1, interfaz.borde),
        border_radius=8,
        padding=ft.Padding.symmetric(horizontal=10, vertical=7),
        ink=True,
        on_click=lambda _e, ped_obj=pedido: abrir_ped(ped_obj),
        content=ft.Row(
            [
                ft.Icon(ft.Icons.RECEIPT_LONG, size=18, color=ft.Colors.AMBER_400),
                ft.Column(
                    [
                        ft.Text(
                            f"{n_ped_txt}Remito: {pedido.nota_pedido} ({pedido.cliente})",
                            weight=ft.FontWeight.BOLD,
                            size=12,
                            color=interfaz.texto,
                            font_family=FUENTE_MENU_BOLD,
                        ),
                        ft.Text(
                            f"Estado: {pedido.estado_despacho.upper()} · {pedido.bultos} bulto(s){guia_str}",
                            size=10,
                            color=interfaz.secundario,
                            font_family=FUENTE_MENU,
                        ),
                    ],
                    spacing=2,
                    expand=True,
                ),
                ft.Container(
                    content=ft.Text(
                        pedido.estado_despacho.upper(),
                        size=9,
                        weight=ft.FontWeight.BOLD,
                        color=est_color,
                        font_family=FUENTE_MENU_BOLD,
                    ),
                    bgcolor=ft.Colors.with_opacity(0.12, est_color),
                    padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                    border_radius=4,
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

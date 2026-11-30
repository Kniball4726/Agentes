"""Componentes visuales y constructores para el modal de Cierre de Jornada de operario."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ...design import par_accion_tarjeta
from ...theme import ROJO


def construir_cabecera_resumen_cierre(
    interfaz: Any,
    pedidos_pendientes: list[Any],
    total_articulos: int,
    btn_cierre: ft.Button,
) -> ft.Container:
    """Construye la tarjeta superior de resumen de pedidos acumulados listos para cierre."""
    hay_pendientes = bool(pedidos_pendientes)
    col_resumen = ft.Column(
        [
            ft.Text(
                f"{len(pedidos_pendientes)} Pedidos Acumulados" if hay_pendientes else "Sin pedidos acumulados",
                weight=ft.FontWeight.BOLD,
                size=13,
                color=ft.Colors.WHITE if hay_pendientes else interfaz.texto,
            ),
            ft.Text(
                f"Total de {total_articulos} unidades descontadas listas para cerrar jornada."
                if hay_pendientes
                else "Todos los pedidos anteriores están cerrados.",
                size=11,
                color=ft.Colors.WHITE_70 if hay_pendientes else interfaz.secundario,
            ),
        ],
        spacing=2,
        expand=True,
    )
    return ft.Container(
        bgcolor=ROJO if hay_pendientes else (
            ft.Colors.BLUE_GREY_900 if interfaz.modo_oscuro else ft.Colors.BLUE_GREY_100
        ),
        border_radius=8,
        padding=10,
        content=par_accion_tarjeta(interfaz, col_resumen, btn_cierre, umbral=560.0, spacing=10),
    )


def construir_vistas_tab_cierre_operario(
    interfaz: Any,
    cabecera_resumen: ft.Container,
    correo_cierre_input: ft.TextField,
    items_pendientes: ft.ListView,
    lista_cierres: ft.ListView,
) -> tuple[ft.Container, ft.Container]:
    """Construye los contenedores de las pestañas de pendientes e historial."""
    vista_pendientes = ft.Container(
        content=ft.Column(
            [
                cabecera_resumen,
                correo_cierre_input,
                ft.Text(
                    "Pedidos incluidos en este cierre:",
                    size=12,
                    weight=ft.FontWeight.BOLD,
                    color=interfaz.texto,
                ),
                ft.Container(content=items_pendientes, expand=True),
            ],
            spacing=10,
            expand=True,
        ),
        expand=True,
        visible=True,
    )

    vista_historial = ft.Container(
        content=ft.Column(
            [
                ft.Text(
                    "Cierres de jornada anteriores (puedes reimprimir cualquier cierre):",
                    size=12,
                    color=interfaz.secundario,
                ),
                ft.Container(content=lista_cierres, expand=True),
            ],
            spacing=8,
            expand=True,
        ),
        expand=True,
        visible=False,
    )
    return vista_pendientes, vista_historial


def construir_dialogo_cierre_operario(
    interfaz: Any,
    *,
    ancho_dlg: int,
    cuerpo_cierre: ft.Column,
    on_cerrar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo del Cierre de Jornada."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.TASK_ALT, color=ROJO),
                ft.Text("Cierre de Jornada de Pedidos", weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Container(width=ancho_dlg, height=520, content=cuerpo_cierre),
        actions=[interfaz.boton_dialogo("Cerrar", on_cerrar)],
    )


__all__ = [
    "construir_cabecera_resumen_cierre",
    "construir_vistas_tab_cierre_operario",
    "construir_dialogo_cierre_operario",
]

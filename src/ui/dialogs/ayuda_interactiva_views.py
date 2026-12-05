"""Constructores visuales reutilizables para fichas y tarjetas de Ayuda Interactiva."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..help import FichaAyudaBoton
from ..theme import ROJO


def construir_contenido_ficha_ayuda(interfaz: Any, ficha: FichaAyudaBoton) -> ft.Column:
    """Construye el cuerpo visual de una ficha SOP interactiva (propósito, pasos y advertencias)."""
    texto_col = getattr(interfaz, "texto", ft.Colors.WHITE)
    sec_col = getattr(interfaz, "secundario", ft.Colors.GREY_400)
    borde_col = getattr(interfaz, "borde", ft.Colors.GREY_700)
    oscuro = bool(getattr(interfaz, "modo_oscuro", False))

    chips: list[ft.Control] = [
        ft.Container(
            content=ft.Text(ficha.seccion, size=10, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
            bgcolor=ROJO,
            border_radius=6,
            padding=ft.Padding.symmetric(horizontal=8, vertical=2),
        )
    ]
    if ficha.atajo:
        chips.append(
            ft.Container(
                content=ft.Text(f"Atajo: {ficha.atajo}", size=10, weight=ft.FontWeight.BOLD, color=texto_col),
                border=ft.Border.all(1, borde_col),
                border_radius=6,
                padding=ft.Padding.symmetric(horizontal=8, vertical=2),
            )
        )

    bloques: list[ft.Control] = [
        ft.Row(chips, spacing=8, wrap=True),
        ft.Text("¿Qué hace este botón?", size=12, weight=ft.FontWeight.BOLD, color=texto_col),
        ft.Text(ficha.proposito, size=12, color=texto_col),
        ft.Divider(height=6, color=borde_col),
        ft.Text("Procedimiento paso a paso", size=12, weight=ft.FontWeight.BOLD, color=texto_col),
    ]
    for idx, paso in enumerate(ficha.pasos, start=1):
        bloques.append(ft.Text(f"{idx}. {paso}", size=12, color=texto_col))

    bloques.extend([
        ft.Divider(height=6, color=borde_col),
        ft.Text("Resultado esperado", size=12, weight=ft.FontWeight.BOLD, color=texto_col),
        ft.Text(ficha.resultado, size=12, color=sec_col),
    ])
    if ficha.advertencias:
        bloques.append(
            ft.Container(
                bgcolor=ft.Colors.AMBER_900 if oscuro else ft.Colors.AMBER_50,
                border=ft.Border.all(1, ft.Colors.AMBER_400),
                border_radius=8,
                padding=10,
                content=ft.Row(
                    [
                        ft.Icon(
                            ft.Icons.INFO_OUTLINE,
                            size=16,
                            color=ft.Colors.AMBER_400 if oscuro else ft.Colors.AMBER_800,
                        ),
                        ft.Text(
                            ficha.advertencias,
                            size=11,
                            color=ft.Colors.AMBER_100 if oscuro else ft.Colors.AMBER_900,
                            expand=True,
                        ),
                    ],
                    spacing=8,
                ),
            )
        )
    return ft.Column(bloques, tight=True, spacing=6, scroll=ft.ScrollMode.AUTO)


def construir_tarjeta_centro_ayuda(
    interfaz: Any,
    ficha: FichaAyudaBoton,
    *,
    on_ver_pasos: Callable[[Any], None],
    on_ejecutar: Callable[[Any], None] | None = None,
) -> ft.Container:
    """Construye una tarjeta resumida de botón para la lista buscable del Centro de Ayuda."""
    texto_col = getattr(interfaz, "texto", ft.Colors.WHITE)
    sec_col = getattr(interfaz, "secundario", ft.Colors.GREY_400)
    borde_col = getattr(interfaz, "borde", ft.Colors.GREY_700)
    oscuro = bool(getattr(interfaz, "modo_oscuro", False))

    btns_card: list[ft.Control] = [
        ft.TextButton("Ver pasos", icon=ft.Icons.INFO_OUTLINE, on_click=on_ver_pasos)
    ]
    if on_ejecutar is not None:
        btns_card.append(
            ft.TextButton("Ejecutar", icon=ft.Icons.PLAY_ARROW, on_click=on_ejecutar)
        )

    return ft.Container(
        padding=10,
        border_radius=8,
        bgcolor=getattr(interfaz, "fondo_acento", ft.Colors.GREY_900) if oscuro else ft.Colors.GREY_50,
        border=ft.Border.all(1, borde_col),
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(ficha.nombre, size=13, weight=ft.FontWeight.BOLD, color=texto_col, expand=True),
                        ft.Text(ficha.seccion, size=10, color=ROJO, weight=ft.FontWeight.BOLD),
                    ],
                    spacing=6,
                ),
                ft.Text(ficha.resumen, size=12, color=sec_col),
                ft.Row(btns_card, alignment=ft.MainAxisAlignment.END, spacing=4),
            ],
            spacing=4,
        ),
    )


__all__ = ["construir_contenido_ficha_ayuda", "construir_tarjeta_centro_ayuda"]

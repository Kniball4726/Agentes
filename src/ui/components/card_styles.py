"""Sistema modular de tarjetas estilo Syncfusion (Header, Separator, Content, Actions y KPIs) para Flet."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..design import tono_legible
from ..theme import ROJO

RADIO_TARJETA_RAIZ = 12
RADIO_TARJETA_ITEM = 10
RADIO_AVATAR_CARD = 8

_FAMILIAS_TONO_CLARO: tuple[tuple[str, str], ...] = (
    ("deeporange", "DEEP_ORANGE"),
    ("deep_orange", "DEEP_ORANGE"),
    ("lightgreen", "LIGHT_GREEN"),
    ("light_green", "LIGHT_GREEN"),
    ("lightblue", "LIGHT_BLUE"),
    ("light_blue", "LIGHT_BLUE"),
    ("amber", "AMBER"),
    ("yellow", "YELLOW"),
    ("orange", "ORANGE"),
    ("cyan", "CYAN"),
    ("teal", "TEAL"),
    ("green", "GREEN"),
    ("lime", "LIME"),
    ("blue", "BLUE"),
    ("purple", "PURPLE"),
    ("indigo", "INDIGO"),
    ("red", "RED"),
)


def _color_legible_chip(color_acento: Any, modo_oscuro: bool) -> Any:
    """Garantiza contraste WCAG AA en modo claro cuando se pasan tonos claros o medios (ej. AMBER_400/500)."""
    if modo_oscuro:
        return color_acento
    nombre = str(getattr(color_acento, "value", color_acento) or "").lower()
    if any(suf in nombre for suf in ("200", "300", "400", "500")):
        for pref, familia in _FAMILIAS_TONO_CLARO:
            if pref in nombre:
                return tono_legible(familia, False)
    return color_acento


def sombra_tarjeta_sync(modo_oscuro: bool, *, sutil: bool = False) -> list[ft.BoxShadow]:
    """Elevación limpia estilo Syncfusion Card adaptada a modo oscuro y claro."""
    if modo_oscuro:
        return [
            ft.BoxShadow(
                spread_radius=0,
                blur_radius=10 if sutil else 16,
                color=ft.Colors.with_opacity(0.26 if sutil else 0.36, ft.Colors.BLACK),
                offset=ft.Offset(0, 3 if sutil else 5),
            )
        ]
    return [
        ft.BoxShadow(
            spread_radius=0,
            blur_radius=8 if sutil else 14,
            color=ft.Colors.with_opacity(0.06 if sutil else 0.09, ft.Colors.BLACK),
            offset=ft.Offset(0, 2 if sutil else 4),
        )
    ]


def borde_tarjeta_sync(
    interfaz: Any,
    color_acento: Any | None = None,
    *,
    acento_izquierdo: bool = False,
    acento_superior: bool = False,
    grosor_acento: float = 3.0,
) -> ft.Border:
    """Construye borde limpio con franja de acento opcional izquierda o superior."""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    base_color = (
        ft.Colors.with_opacity(0.16, ft.Colors.WHITE)
        if es_oscuro
        else interfaz.borde
    )
    lado_base = ft.BorderSide(1, base_color)
    if color_acento is None:
        return ft.Border.all(1, base_color)
    lado_acento = ft.BorderSide(grosor_acento, color_acento)
    if acento_izquierdo:
        return ft.Border(left=lado_acento, top=lado_base, right=lado_base, bottom=lado_base)
    if acento_superior:
        return ft.Border(top=lado_acento, left=lado_base, right=lado_base, bottom=lado_base)
    return ft.Border.all(1, ft.Colors.with_opacity(0.32 if es_oscuro else 0.28, color_acento))


def avatar_icono_sync(
    icono: Any,
    color_acento: Any,
    *,
    modo_oscuro: bool,
    tamano: int = 38,
    tamano_icono: int = 19,
    radio: int = RADIO_AVATAR_CARD,
) -> ft.Container:
    """Badge de ícono estilo `.e-card-header-image` con fondo translúcido y radio estándar (8 px)."""
    fg = _color_legible_chip(color_acento, modo_oscuro)
    return ft.Container(
        width=tamano,
        height=tamano,
        border_radius=radio,
        bgcolor=ft.Colors.with_opacity(0.16 if modo_oscuro else 0.11, color_acento),
        border=ft.Border.all(1, ft.Colors.with_opacity(0.28 if modo_oscuro else 0.22, color_acento)),
        alignment=ft.Alignment.CENTER,
        content=ft.Icon(icono, color=fg, size=tamano_icono),
    )


def chip_estado_sync(
    texto: str,
    color_acento: Any,
    *,
    modo_oscuro: bool,
    solido: bool = False,
    icono: Any | None = None,
) -> ft.Container:
    """Chip compacto de categoría o estado con contraste seguro en modo claro y oscuro."""
    fg = ft.Colors.WHITE if solido else _color_legible_chip(color_acento, modo_oscuro)
    bg = color_acento if solido else ft.Colors.with_opacity(0.16 if modo_oscuro else 0.11, color_acento)
    borde = None if solido else ft.Border.all(1, ft.Colors.with_opacity(0.35 if modo_oscuro else 0.28, color_acento))
    contenido: ft.Control = (
        ft.Row(
            [
                ft.Icon(icono, size=11, color=fg),
                ft.Text(texto, size=10, weight=ft.FontWeight.BOLD, color=fg, max_lines=1),
            ],
            spacing=4,
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        if icono is not None
        else ft.Text(texto, size=10, weight=ft.FontWeight.BOLD, color=fg, max_lines=1)
    )
    return ft.Container(
        bgcolor=bg,
        border=borde,
        border_radius=12,
        padding=ft.Padding.symmetric(horizontal=8, vertical=2),
        content=contenido,
    )


def tarjeta_kpi_sync(
    interfaz: Any,
    *,
    titulo: str,
    valor_control: ft.Text,
    icono: Any,
    color_acento: Any = ROJO,
    subtitulo_control: ft.Text | None = None,
    subtitulo: str = "",
    compacto: bool = False,
    on_click: Callable[[Any], None] | None = None,
    tooltip: str | None = None,
) -> ft.Container:
    """Tarjeta KPI horizontal apilada estilo Syncfusion (`.e-card.e-card-horizontal`)."""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    valor_control.max_lines = 1
    valor_control.overflow = ft.TextOverflow.ELLIPSIS

    caption_controls: list[ft.Control] = [
        ft.Text(
            titulo.upper(),
            size=9.5 if compacto else 10,
            weight=ft.FontWeight.W_600,
            color=interfaz.secundario,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        ),
        valor_control,
    ]
    if subtitulo_control is not None:
        subtitulo_control.max_lines = 1
        subtitulo_control.overflow = ft.TextOverflow.ELLIPSIS
        caption_controls.append(subtitulo_control)
    elif subtitulo:
        caption_controls.append(
            ft.Text(
                subtitulo,
                size=10,
                color=interfaz.secundario,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
            )
        )

    return ft.Container(
        expand=True,
        bgcolor=interfaz.superficie,
        border=borde_tarjeta_sync(interfaz, color_acento, acento_izquierdo=True, grosor_acento=3.5),
        border_radius=RADIO_TARJETA_RAIZ,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        padding=ft.Padding.symmetric(horizontal=11 if compacto else 13, vertical=10 if compacto else 12),
        shadow=sombra_tarjeta_sync(es_oscuro, sutil=True),
        ink=on_click is not None,
        on_click=on_click,
        tooltip=tooltip,
        content=ft.Row(
            [
                avatar_icono_sync(
                    icono,
                    color_acento,
                    modo_oscuro=es_oscuro,
                    tamano=36 if compacto else 40,
                    tamano_icono=18 if compacto else 20,
                    radio=RADIO_AVATAR_CARD,
                ),
                ft.Column(caption_controls, spacing=2, tight=True, expand=True),
            ],
            spacing=10 if compacto else 12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def tarjeta_accion_rapida_sync(
    interfaz: Any,
    *,
    titulo: str,
    subtitulo: str,
    icono: Any,
    color_acento: Any,
    on_click: Callable[[Any], None],
    cta_texto: str = "Abrir",
) -> ft.Container:
    """Tarjeta de acción rápida con header + pie de acción estilo Syncfusion Action Card."""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    fg_cta = _color_legible_chip(color_acento, es_oscuro)
    return ft.Container(
        bgcolor=interfaz.superficie,
        border=borde_tarjeta_sync(interfaz, color_acento, acento_izquierdo=True, grosor_acento=3.5),
        border_radius=RADIO_TARJETA_RAIZ,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        padding=ft.Padding.symmetric(horizontal=14, vertical=12),
        shadow=sombra_tarjeta_sync(es_oscuro, sutil=True),
        ink=True,
        on_click=on_click,
        content=ft.Row(
            [
                avatar_icono_sync(
                    icono,
                    color_acento,
                    modo_oscuro=es_oscuro,
                    tamano=40,
                    tamano_icono=20,
                    radio=RADIO_AVATAR_CARD,
                ),
                ft.Column(
                    [
                        ft.Text(
                            titulo,
                            size=13,
                            weight=ft.FontWeight.BOLD,
                            color=interfaz.texto,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.Text(
                            subtitulo,
                            size=11,
                            color=interfaz.secundario,
                            max_lines=2,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                    spacing=2,
                    tight=True,
                    expand=True,
                ),
                ft.Container(
                    bgcolor=ft.Colors.with_opacity(0.12 if es_oscuro else 0.08, color_acento),
                    border_radius=16,
                    padding=ft.Padding.symmetric(horizontal=9, vertical=4),
                    content=ft.Row(
                        [
                            ft.Text(cta_texto, size=10, weight=ft.FontWeight.BOLD, color=fg_cta),
                            ft.Icon(ft.Icons.ARROW_FORWARD_IOS, size=10, color=fg_cta),
                        ],
                        spacing=4,
                        tight=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ),
            ],
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def tarjeta_panel_sync(
    interfaz: Any,
    *,
    titulo: str,
    subtitulo: str = "",
    icono: Any = ft.Icons.DASHBOARD_OUTLINED,
    color_acento: Any = ROJO,
    acciones_cabecera: list[ft.Control] | None = None,
    acciones_pie: list[ft.Control] | None = None,
    contenido: ft.Control,
    expand: bool = False,
) -> ft.Container:
    """Contenedor de sección estilo Syncfusion Card (Header + Separator + Content + Actions)."""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    sep_color = ft.Colors.with_opacity(0.14 if es_oscuro else 0.12, interfaz.texto)
    caption = ft.Column(
        [
            ft.Text(
                titulo,
                size=14,
                weight=ft.FontWeight.BOLD,
                color=interfaz.texto,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
            *(
                [
                    ft.Text(
                        subtitulo,
                        size=11,
                        color=interfaz.secundario,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    )
                ]
                if subtitulo
                else []
            ),
        ],
        spacing=1,
        tight=True,
        expand=True,
    )
    cabecera = ft.Row(
        [
            avatar_icono_sync(icono, color_acento, modo_oscuro=es_oscuro, tamano=34, tamano_icono=17, radio=RADIO_AVATAR_CARD),
            caption,
            *(acciones_cabecera or []),
        ],
        spacing=10,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    bloques: list[ft.Control] = [
        cabecera,
        ft.Divider(height=10, color=sep_color),
        contenido,
    ]
    if acciones_pie:
        bloques.extend(
            [
                ft.Divider(height=10, color=sep_color),
                ft.Row(
                    acciones_pie,
                    spacing=8,
                    wrap=True,
                    alignment=ft.MainAxisAlignment.END,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ]
        )
    return ft.Container(
        expand=expand,
        bgcolor=interfaz.superficie,
        border=borde_tarjeta_sync(interfaz, color_acento, acento_superior=True, grosor_acento=2.5),
        border_radius=RADIO_TARJETA_RAIZ,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        padding=14,
        shadow=sombra_tarjeta_sync(es_oscuro),
        content=ft.Column(
            bloques,
            expand=expand,
            tight=not expand,
            spacing=6,
        ),
    )


def tarjeta_item_lista_sync(
    interfaz: Any,
    *,
    titulo: str,
    subtitulo: str = "",
    icono: Any = ft.Icons.DESCRIPTION,
    color_acento: Any = ROJO,
    badge_texto: str = "",
    trailing: ft.Control | None = None,
    on_click: Callable[[Any], None] | None = None,
    tooltip: str | None = None,
) -> ft.Container:
    """Mini-tarjeta para ítems dentro de listas (auditoría, informes, turnos) con borde de acento."""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    fila_titulo: list[ft.Control] = [
        ft.Text(
            titulo,
            size=12,
            weight=ft.FontWeight.W_600,
            color=interfaz.texto,
            max_lines=1,
            no_wrap=True,
            overflow=ft.TextOverflow.ELLIPSIS,
            expand=True,
        )
    ]
    if badge_texto:
        fila_titulo.append(chip_estado_sync(badge_texto, color_acento, modo_oscuro=es_oscuro))

    col_texto = ft.Column(
        [
            ft.Row(fila_titulo, spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            *(
                [
                    ft.Text(
                        subtitulo,
                        size=10.5,
                        color=interfaz.secundario,
                        max_lines=1,
                        no_wrap=True,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    )
                ]
                if subtitulo
                else []
            ),
        ],
        spacing=2,
        tight=True,
        expand=True,
    )
    controles_fila: list[ft.Control] = [
        avatar_icono_sync(icono, color_acento, modo_oscuro=es_oscuro, tamano=34, tamano_icono=17, radio=RADIO_AVATAR_CARD),
        col_texto,
    ]
    if trailing is not None:
        controles_fila.append(trailing)

    return ft.Container(
        bgcolor=interfaz.fondo_acento if es_oscuro else ft.Colors.WHITE,
        border=borde_tarjeta_sync(interfaz, color_acento, acento_izquierdo=True, grosor_acento=3.0),
        border_radius=RADIO_TARJETA_ITEM,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        padding=ft.Padding.symmetric(horizontal=10, vertical=8),
        ink=on_click is not None,
        on_click=on_click,
        tooltip=tooltip,
        content=ft.Row(controles_fila, spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER),
    )


__all__ = [
    "RADIO_AVATAR_CARD",
    "RADIO_TARJETA_ITEM",
    "RADIO_TARJETA_RAIZ",
    "avatar_icono_sync",
    "borde_tarjeta_sync",
    "chip_estado_sync",
    "sombra_tarjeta_sync",
    "tarjeta_accion_rapida_sync",
    "tarjeta_item_lista_sync",
    "tarjeta_kpi_sync",
    "tarjeta_panel_sync",
]

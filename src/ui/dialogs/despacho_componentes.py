"""Componentes visuales reutilizables para el módulo Despacho (pistola QR, bultos y solo lectura)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

import flet as ft

from ...orders import Pedido
from ..components.card_styles import (
    RADIO_AVATAR_CARD,
    RADIO_TARJETA_RAIZ,
    avatar_icono_sync,
    borde_tarjeta_sync,
    chip_estado_sync,
    sombra_tarjeta_sync,
    tarjeta_kpi_sync,
)
from ..design import boton_primario, par_accion_tarjeta, tono_legible
from ..theme import ROJO
from .despacho_modales import abrir_modal_confirmar_despacho_manual

__all__ = [
    "abrir_modal_confirmar_despacho_manual",
    "construir_kpi_despacho",
    "construir_tarjeta_pedido_despachado",
    "construir_tarjeta_pedido_pendiente",
    "es_fecha_hoy",
]


def construir_kpi_despacho(
    interfaz: Any,
    titulo: str,
    valor_control: ft.Text,
    icono: Any,
    color_acento: Any,
) -> ft.Container:
    """Construye una tarjeta KPI estilo Syncfusion para el encabezado del módulo Despacho."""
    return tarjeta_kpi_sync(
        interfaz,
        titulo=titulo,
        valor_control=valor_control,
        icono=icono,
        color_acento=color_acento,
        compacto=True,
    )


def _construir_chips_bultos(
    interfaz: Any,
    total_bultos: int,
    escaneados: list[int],
) -> ft.Control:
    """Renderiza el avance de escaneo bulto por bulto (1/N … N/N)."""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    esc_set = set(escaneados)
    total = max(1, int(total_bultos or 1))
    if total > 12:
        progreso_color = (
            tono_legible("GREEN", es_oscuro)
            if len(esc_set) >= total
            else (tono_legible("AMBER", es_oscuro) if esc_set else interfaz.secundario)
        )
        return ft.Container(
            bgcolor=ft.Colors.with_opacity(0.14, progreso_color),
            border=ft.Border.all(1, ft.Colors.with_opacity(0.4, progreso_color)),
            border_radius=6,
            padding=ft.Padding.symmetric(horizontal=8, vertical=3),
            content=ft.Text(
                f"Bultos verificados: {len(esc_set)}/{total}",
                size=11,
                weight=ft.FontWeight.BOLD,
                color=progreso_color,
            ),
        )

    chips: list[ft.Control] = []
    for idx in range(1, total + 1):
        ok = idx in esc_set
        color_chip = tono_legible("GREEN", es_oscuro) if ok else interfaz.secundario
        chips.append(
            ft.Container(
                bgcolor=ft.Colors.with_opacity(0.18 if ok else 0.06, color_chip),
                border=ft.Border.all(1, ft.Colors.with_opacity(0.6 if ok else 0.25, color_chip)),
                border_radius=6,
                padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                content=ft.Row(
                    [
                        ft.Icon(
                            ft.Icons.CHECK_CIRCLE if ok else ft.Icons.RADIO_BUTTON_UNCHECKED,
                            size=12,
                            color=color_chip,
                        ),
                        ft.Text(
                            f"Bulto {idx}/{total}",
                            size=10,
                            weight=ft.FontWeight.BOLD if ok else ft.FontWeight.W_500,
                            color=color_chip if ok else interfaz.texto,
                        ),
                    ],
                    spacing=3,
                    tight=True,
                ),
            )
        )
    return ft.Row(chips, wrap=True, spacing=5, run_spacing=4)


def construir_tarjeta_pedido_pendiente(
    interfaz: Any,
    pedido: Pedido,
    bultos_escaneados: list[int],
    on_despachar_manual: Callable[[Pedido], None],
    destacado: bool = False,
) -> ft.Container:
    """Renderiza una tarjeta operativa de pedido en estado `armado` listo para despachar."""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    parcial = len(bultos_escaneados) > 0
    guia_txt = f" · Guía: {pedido.numero_guia}" if getattr(pedido, "numero_guia", "") else ""
    fecha_txt = (pedido.created_at or "")[:16]

    info_col = ft.Column(
        [
            ft.Row(
                [
                    ft.Icon(ft.Icons.INVENTORY_2_OUTLINED, size=16, color=ROJO),
                    ft.Text(
                        f"Remito #{pedido.nota_pedido}",
                        size=13,
                        weight=ft.FontWeight.BOLD,
                        color=interfaz.texto,
                    ),
                    chip_estado_sync(
                        f"EN CONTROL ({len(bultos_escaneados)}/{pedido.bultos})"
                        if parcial
                        else f"ARMADO · {pedido.bultos} bulto(s)",
                        ft.Colors.AMBER_500 if parcial else ft.Colors.BLUE_500,
                        modo_oscuro=es_oscuro,
                    ),
                ],
                spacing=8,
                wrap=True,
                run_spacing=4,
            ),
            ft.Text(
                f"Cliente: {pedido.cliente} · {pedido.logistica}{guia_txt}",
                size=12,
                color=interfaz.texto,
                max_lines=2,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
            ft.Text(
                f"Armador: {pedido.armador} · Armado: {fecha_txt}",
                size=11,
                color=interfaz.secundario,
                max_lines=2,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
        ],
        spacing=3,
        expand=True,
    )
    btn_despachar = boton_primario(
        "Despachar manual",
        lambda _e, p=pedido: on_despachar_manual(p),
        icono=ft.Icons.LOCAL_SHIPPING,
        es_movil=bool(getattr(interfaz, "es_pantalla_movil", False)),
    )

    color_acento_card = ROJO if destacado else (ft.Colors.AMBER_500 if parcial else ft.Colors.BLUE_500)
    return ft.Container(
        bgcolor=interfaz.superficie,
        border=borde_tarjeta_sync(
            interfaz,
            color_acento_card,
            acento_izquierdo=True,
            grosor_acento=4.0 if (destacado or parcial) else 3.0,
        ),
        border_radius=RADIO_TARJETA_RAIZ,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        padding=ft.Padding.symmetric(horizontal=13, vertical=11),
        shadow=sombra_tarjeta_sync(es_oscuro, sutil=not destacado),
        content=ft.Column(
            [
                par_accion_tarjeta(interfaz, info_col, btn_despachar, umbral=640.0, spacing=10),
                ft.Divider(height=6, color=ft.Colors.with_opacity(0.10, interfaz.texto)),
                _construir_chips_bultos(interfaz, pedido.bultos, bultos_escaneados),
            ],
            spacing=6,
            tight=True,
        ),
    )


def construir_tarjeta_pedido_despachado(
    interfaz: Any,
    pedido: Pedido,
) -> ft.Container:
    """Renderiza una tarjeta estilo Syncfusion en solo lectura para un pedido ya despachado o entregado."""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    est = (pedido.estado_despacho or "despachado").strip().lower()
    es_entregado = est == "entregado"
    badge_color = ft.Colors.TEAL_500 if es_entregado else ft.Colors.GREEN_500
    fecha_desp = pedido.despachado_at or pedido.created_at or ""
    quien = pedido.despachado_por or "Sin registrar"
    guia_txt = f" · Guía: {pedido.numero_guia}" if getattr(pedido, "numero_guia", "") else ""

    return ft.Container(
        bgcolor=interfaz.superficie,
        border=borde_tarjeta_sync(interfaz, badge_color, acento_izquierdo=True, grosor_acento=3.5),
        border_radius=RADIO_TARJETA_RAIZ,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        padding=ft.Padding.symmetric(horizontal=13, vertical=11),
        shadow=sombra_tarjeta_sync(es_oscuro, sutil=True),
        content=ft.Row(
            [
                avatar_icono_sync(
                    ft.Icons.LOCAL_SHIPPING,
                    badge_color,
                    modo_oscuro=es_oscuro,
                    tamano=38,
                    tamano_icono=19,
                    radio=RADIO_AVATAR_CARD,
                ),
                ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(
                                    f"Remito #{pedido.nota_pedido}",
                                    size=13,
                                    weight=ft.FontWeight.BOLD,
                                    color=interfaz.texto,
                                ),
                                ft.Container(
                                    bgcolor=badge_color,
                                    border_radius=6,
                                    padding=ft.Padding.symmetric(horizontal=7, vertical=2),
                                    content=ft.Text(
                                        est.upper(),
                                        size=10,
                                        weight=ft.FontWeight.BOLD,
                                        color=ft.Colors.WHITE,
                                    ),
                                ),
                                ft.Container(
                                    bgcolor=ft.Colors.with_opacity(0.12, interfaz.texto),
                                    border_radius=6,
                                    padding=ft.Padding.symmetric(horizontal=7, vertical=2),
                                    content=ft.Text(
                                        f"{pedido.bultos} bulto(s)",
                                        size=10,
                                        weight=ft.FontWeight.BOLD,
                                        color=interfaz.texto,
                                    ),
                                ),
                            ],
                            spacing=8,
                            wrap=True,
                        ),
                        ft.Text(
                            f"Cliente: {pedido.cliente} · {pedido.logistica}{guia_txt}",
                            size=12,
                            color=interfaz.texto,
                            max_lines=2,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.Text(
                            f"Despachado por: {quien} · Fecha despacho: {fecha_desp[:16]}",
                            size=11,
                            color=interfaz.secundario,
                            max_lines=2,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                    spacing=3,
                    expand=True,
                ),
            ],
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def es_fecha_hoy(fecha_str: str) -> bool:
    """Devuelve True si el prefijo YYYY-MM-DD de `fecha_str` corresponde a la fecha actual."""
    hoy = datetime.now().strftime("%Y-%m-%d")
    return str(fecha_str or "").strip().startswith(hoy)

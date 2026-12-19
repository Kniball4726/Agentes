"""Componentes visuales auxiliares para el panel operativo del rol `cadete` (Feature 029)."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..components.card_styles import RADIO_TARJETA_ITEM
from ..design import boton_primario


def construir_tarjeta_parada_cadete(
    interfaz: Any,
    item: dict[str, Any],
    *,
    on_aceptar: Callable[[int], None] | None,
    on_abrir_mapa: Callable[[], None],
) -> ft.Container:
    """Construye una tarjeta compacta de parada pendiente o en reparto para el cadete."""
    estado = str(item.get("estado_asignacion") or "pendiente_aceptacion")
    es_pendiente = estado == "pendiente_aceptacion"
    color_badge = ft.Colors.AMBER_700 if es_pendiente else ft.Colors.BLUE_600
    texto_badge = "PENDIENTE QR" if es_pendiente else "EN REPARTO"
    nota = str(item.get("nota_pedido") or "")
    cliente = str(item.get("cliente") or "")
    direccion = str(item.get("direccion") or "Sin dirección cargada")
    logistica = str(item.get("logistica") or "")
    bultos = int(item.get("bultos") or 1)
    pid = int(item["pedido_id"])

    acciones: list[ft.Control] = []
    if es_pendiente and on_aceptar is not None:
        acciones.append(
            boton_primario(
                "Aceptar",
                lambda _e, p=pid: on_aceptar(p),
                icono=ft.Icons.CHECK,
            )
        )
    else:
        acciones.append(
            boton_primario(
                "Entregar en Mapa",
                lambda _e: on_abrir_mapa(),
                icono=ft.Icons.MY_LOCATION,
            )
        )

    return ft.Container(
        content=ft.Row(
            [
                ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(
                                    f"#{nota} · {cliente}",
                                    size=13,
                                    weight=ft.FontWeight.BOLD,
                                    color=interfaz.texto,
                                    expand=True,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                                ft.Container(
                                    content=ft.Text(
                                        texto_badge,
                                        size=10,
                                        weight=ft.FontWeight.BOLD,
                                        color=ft.Colors.WHITE,
                                    ),
                                    padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                                    border_radius=10,
                                    bgcolor=color_badge,
                                ),
                            ],
                            spacing=6,
                        ),
                        ft.Text(
                            direccion,
                            size=12,
                            color=interfaz.secundario,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.Text(
                            f"{logistica} · {bultos} bulto(s)"
                            + (f" · {item['nota']}" if item.get("nota") else ""),
                            size=11,
                            color=interfaz.secundario,
                        ),
                    ],
                    spacing=3,
                    expand=True,
                ),
                *acciones,
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding.symmetric(horizontal=12, vertical=10),
        border_radius=RADIO_TARJETA_ITEM,
        border=ft.Border.all(1, interfaz.borde),
        bgcolor=interfaz.superficie,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
    )


__all__ = ["construir_tarjeta_parada_cadete"]

"""Componentes UI auxiliares para el diálogo de asignación de reparto a cadete (Feature 028)."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..components.card_styles import RADIO_TARJETA_ITEM

_COLOR_ESTADO = {
    "pendiente_aceptacion": ft.Colors.AMBER_700,
    "aceptado": ft.Colors.BLUE_600,
    "entregado": ft.Colors.GREEN_600,
}
_ETIQUETA_ESTADO = {
    "pendiente_aceptacion": "PENDIENTE QR",
    "aceptado": "EN REPARTO",
    "entregado": "ENTREGADO",
}


def construir_fila_pedido_elegible(
    pedido: Any,
    *,
    seleccionado: bool,
    asignacion_actual: dict[str, Any] | None,
    on_toggle: Callable[[int, bool], None],
    interfaz: Any,
) -> ft.Container:
    """Construye una fila seleccionable de pedido precargado apto para reparto."""
    pid = int(pedido.id)
    nota = str(pedido.nota_pedido or f"ID {pid}")
    cliente = str(pedido.cliente or "")
    bultos = int(pedido.bultos or 1)
    logistica = str(getattr(pedido, "logistica", "") or "")
    est_desp = str(getattr(pedido, "estado_despacho", "armado") or "armado").upper()
    info_asig = ""
    if asignacion_actual:
        est_a = _ETIQUETA_ESTADO.get(str(asignacion_actual.get("estado_asignacion", "")), "")
        info_asig = f" · Asignado a {asignacion_actual.get('cadete_username', '')} ({est_a})"

    checkbox = ft.Checkbox(
        value=seleccionado,
        on_change=lambda e, p=pid: on_toggle(p, bool(e.control.value)),
    )
    return ft.Container(
        content=ft.Row(
            [
                checkbox,
                ft.Column(
                    [
                        ft.Text(
                            f"#{nota} · {cliente}",
                            size=13,
                            weight=ft.FontWeight.W_600,
                            color=interfaz.texto,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.Text(
                            f"{logistica} · {bultos} bulto(s) · {est_desp}{info_asig}",
                            size=11,
                            color=interfaz.secundario,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                    spacing=2,
                    expand=True,
                ),
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding.symmetric(horizontal=10, vertical=6),
        border_radius=RADIO_TARJETA_ITEM,
        border=ft.Border.all(1, interfaz.borde),
        bgcolor=interfaz.superficie,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
    )


def construir_fila_asignacion_activa(
    item: dict[str, Any],
    *,
    on_desasignar: Callable[[int], None] | None,
    interfaz: Any,
) -> ft.Container:
    """Muestra una asignación existente con estado, cadete, marca temporal y botón opcional de desasignar."""
    pid = int(item["pedido_id"])
    estado = str(item.get("estado_asignacion") or "pendiente_aceptacion")
    color_chip = _COLOR_ESTADO.get(estado, ft.Colors.BLUE_GREY_500)
    etiqueta_chip = _ETIQUETA_ESTADO.get(estado, estado.upper())
    cadete = str(item.get("cadete_username") or "")
    hora_ref = item.get("entregado_at") or item.get("aceptado_at") or item.get("asignado_at") or ""
    coord_txt = "Ubicado" if item.get("tiene_coordenadas") else "Sin coord."
    motivo_exc = str(item.get("entrega_excepcion_motivo") or "").strip()
    geo_txt = f" · ⚠️ Excepción: {motivo_exc}" if motivo_exc else ""

    acciones: list[ft.Control] = []
    if estado != "entregado" and on_desasignar is not None:
        acciones.append(
            ft.IconButton(
                icon=ft.Icons.LINK_OFF,
                icon_color=ft.Colors.RED_400,
                tooltip="Desasignar pedido",
                on_click=lambda _e, p=pid: on_desasignar(p),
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
                                    f"#{item.get('nota_pedido', '')} · {item.get('cliente', '')}",
                                    size=13,
                                    weight=ft.FontWeight.W_600,
                                    color=interfaz.texto,
                                    expand=True,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                                ft.Container(
                                    content=ft.Text(
                                        etiqueta_chip,
                                        size=10,
                                        weight=ft.FontWeight.BOLD,
                                        color=ft.Colors.WHITE,
                                    ),
                                    padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                                    border_radius=10,
                                    bgcolor=color_chip,
                                ),
                            ],
                            spacing=6,
                        ),
                        ft.Text(
                            f"Cadete: {cadete} · {item.get('bultos', 1)} bulto(s) · {coord_txt} · {hora_ref}{geo_txt}",
                            size=11,
                            color=interfaz.secundario,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                    spacing=3,
                    expand=True,
                ),
                *acciones,
            ],
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding.symmetric(horizontal=10, vertical=8),
        border_radius=RADIO_TARJETA_ITEM,
        border=ft.Border.all(1, interfaz.borde),
        bgcolor=interfaz.superficie,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
    )


def construir_resumen_cadetes_kpi(
    cadetes_carga: list[dict[str, Any]],
    interfaz: Any,
) -> ft.Row:
    """Genera tarjetas compactas de resumen por cadete activo y estado GPS."""
    if not cadetes_carga:
        return ft.Row(
            [
                ft.Text(
                    "No hay usuarios activos con rol 'cadete'. Créalos en Gestión de Usuarios.",
                    size=12,
                    color=ft.Colors.AMBER_600,
                )
            ]
        )
    chips: list[ft.Control] = []
    for c in cadetes_carga[:6]:
        gps_on = bool(c.get("gps_activo"))
        chips.append(
            ft.Container(
                content=ft.Row(
                    [
                        ft.Icon(
                            ft.Icons.GPS_FIXED if gps_on else ft.Icons.DELIVERY_DINING,
                            size=14,
                            color=ft.Colors.GREEN_500 if gps_on else interfaz.secundario,
                        ),
                        ft.Text(
                            f"{c['username']}: {c['pendientes_aceptacion']} pend. / {c['en_reparto']} en calle",
                            size=11,
                            color=interfaz.texto,
                            weight=ft.FontWeight.W_500,
                        ),
                    ],
                    spacing=5,
                    tight=True,
                ),
                padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                border_radius=8,
                border=ft.Border.all(1, ft.Colors.GREEN_500 if gps_on else interfaz.borde),
                bgcolor=interfaz.superficie,
            )
        )
    return ft.Row(chips, wrap=True, spacing=6, run_spacing=6)


__all__ = [
    "construir_fila_asignacion_activa",
    "construir_fila_pedido_elegible",
    "construir_resumen_cadetes_kpi",
]

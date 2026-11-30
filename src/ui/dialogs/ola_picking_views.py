"""Componentes visuales y constructores para el modal de Ola de Picking (Wave Picking)."""

from __future__ import annotations

from typing import Any

import flet as ft

from ..design import par_accion_tarjeta
from ..theme import ROJO


def construir_tarjeta_item_ola(interfaz: Any, item: dict[str, Any]) -> ft.Container:
    """Construye una tarjeta individual de producto dentro de la ruta de ola de picking."""
    ubic_txt = item.get("ubicacion") or "Sin asignar"
    tiene_ubic = bool(item.get("ubicacion"))

    pedidos = item.get("pedidos", [])
    resumen_pedidos_str = " · ".join(
        f"#{p['nota_pedido']} ({p['cantidad']} u.)" for p in pedidos[:3]
    )
    if len(pedidos) > 3:
        resumen_pedidos_str += f" (+{len(pedidos) - 3} pedidos más)"

    stock_fis = int(item.get("stock_fisico", 0) or 0)
    stock_res = int(item.get("stock_reservado", 0) or 0)
    stock_disp = int(item.get("stock_disponible", 0) or 0)
    total_un = int(item.get("total_unidades", 0))

    sub_controles: list[ft.Control] = [
        ft.Text(
            f"[{item.get('codigo', '')}] {item.get('descripcion', '')}",
            weight=ft.FontWeight.BOLD,
            size=12,
            color=interfaz.texto,
            max_lines=2,
            overflow=ft.TextOverflow.ELLIPSIS,
        ),
        ft.Text(
            resumen_pedidos_str,
            size=10,
            color=interfaz.secundario,
            max_lines=2,
            overflow=ft.TextOverflow.ELLIPSIS,
        ),
    ]
    if stock_fis > 0 or stock_res > 0 or item.get("lote_sugerido"):
        disp_color = ft.Colors.RED_400 if stock_disp < total_un else ft.Colors.TEAL_400
        partes_disp = [f"Disp: {stock_disp} u. (Fís: {stock_fis} · Res: {stock_res})"]
        if item.get("lote_sugerido"):
            fv_txt = f" vto {item['vencimiento_sugerido']}" if item.get("vencimiento_sugerido") else ""
            partes_disp.append(f"FEFO: {item['lote_sugerido']}{fv_txt}")
        sub_controles.append(
            ft.Text(
                " | ".join(partes_disp),
                size=10,
                color=disp_color,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
            )
        )

    info_item = ft.Row(
        [
            ft.Container(
                content=ft.Text(
                    ubic_txt,
                    size=10,
                    weight=ft.FontWeight.BOLD,
                    color=ft.Colors.WHITE if tiene_ubic else ft.Colors.BLUE_GREY_200,
                ),
                bgcolor=ft.Colors.TEAL_700 if tiene_ubic else ft.Colors.BLUE_GREY_800,
                padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                border_radius=6,
            ),
            ft.Column(
                sub_controles,
                spacing=2,
                expand=True,
            ),
        ],
        spacing=10,
        expand=True,
    )
    badge_total = ft.Container(
        content=ft.Text(
            f"x{total_un}",
            size=13,
            weight=ft.FontWeight.BOLD,
            color=ft.Colors.WHITE,
        ),
        bgcolor=ROJO,
        padding=ft.Padding.symmetric(horizontal=10, vertical=4),
        border_radius=12,
    )
    return ft.Container(
        bgcolor=interfaz.superficie,
        border=ft.Border.all(1, interfaz.borde),
        border_radius=8,
        padding=ft.Padding.symmetric(horizontal=12, vertical=8),
        content=par_accion_tarjeta(interfaz, info_item, badge_total, umbral=480.0, spacing=8),
    )


def construir_dialogo_ola_picking(
    interfaz: Any,
    *,
    ancho_dlg: int,
    alto_dlg: int,
    total_pedidos: int,
    total_skus: int,
    total_unidades: int,
    lista_controles: list[ft.Control],
    acciones: list[ft.Control],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo para la recolección consolidada por ola."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.WAVES, color=ft.Colors.BLUE_400),
                ft.Column(
                    [
                        ft.Text(
                            "Ola de Picking Consolidada (Wave Picking)",
                            size=16,
                            weight=ft.FontWeight.BOLD,
                            max_lines=2,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.Text(
                            f"{total_pedidos} pedidos agrupados · {total_skus} SKUs · {total_unidades} unidades totales",
                            size=11,
                            color=interfaz.secundario,
                            max_lines=2,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                    spacing=2,
                    expand=True,
                ),
            ],
            spacing=10,
        ),
        content=ft.Container(
            width=ancho_dlg,
            height=alto_dlg,
            content=ft.Column(
                [
                    ft.Text(
                        "Ruta sugerida de recolección agrupada por ubicación física para minimizar el recorrido en galpón:",
                        size=11,
                        color=interfaz.secundario,
                    ),
                    ft.Divider(height=8),
                    ft.Container(
                        content=ft.ListView(lista_controles, spacing=6),
                        expand=True,
                    ),
                ],
                spacing=8,
            ),
        ),
        actions=acciones,
    )


__all__ = [
    "construir_tarjeta_item_ola",
    "construir_dialogo_ola_picking",
]

"""Helpers visuales reutilizables para filas de selección de productos y bultos en carga de pedido."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ...core.remito_descuento_seleccion import LineaRemitoSeleccionable
from ..theme import ROJO


def parsear_entero_estricto(texto: str) -> int | None:
    """Convierte texto a entero estricto (sin decimales ni espacios inválidos); retorna None si falla."""
    limpio = str(texto or "").strip()
    if not limpio:
        return None
    if limpio.startswith(("+", "-")):
        if len(limpio) == 1 or not limpio[1:].isdigit():
            return None
        return int(limpio)
    if not limpio.isdigit():
        return None
    return int(limpio)


def construir_fila_producto_remito(
    interfaz: Any,
    linea: LineaRemitoSeleccionable,
    *,
    on_checkbox: Callable[[dict[str, Any]], None],
    on_ajustar: Callable[[dict[str, Any], int], None],
    on_escribir: Callable[[dict[str, Any]], None],
) -> tuple[ft.Container, dict[str, Any]]:
    """Construye la tarjeta compacta de un SKU del remito con checkbox y selector `- / N / +`."""
    es_movil = bool(getattr(interfaz, "es_pantalla_movil", False))
    secundario = getattr(interfaz, "secundario", ft.Colors.GREY_500)
    borde = getattr(interfaz, "borde", ft.Colors.GREY_400)
    modo_oscuro = bool(getattr(interfaz, "modo_oscuro", False))

    chk = ft.Checkbox(value=True)
    txt_cant = ft.TextField(
        value=str(linea.cantidad_remito),
        width=58,
        dense=True,
        text_align=ft.TextAlign.CENTER,
        keyboard_type=ft.KeyboardType.NUMBER,
        content_padding=ft.Padding.symmetric(horizontal=4, vertical=6),
    )
    btn_menos = ft.IconButton(
        icon=ft.Icons.REMOVE_CIRCLE_OUTLINE,
        icon_size=18,
        tooltip="Reducir cantidad",
        icon_color=secundario,
        visual_density=ft.VisualDensity.COMPACT,
    )
    btn_mas = ft.IconButton(
        icon=ft.Icons.ADD_CIRCLE_OUTLINE,
        icon_size=18,
        tooltip="Aumentar hasta la cantidad del remito",
        icon_color=ROJO,
        disabled=True,
        visual_density=ft.VisualDensity.COMPACT,
    )
    txt_badge = ft.Text("", size=10, weight=ft.FontWeight.W_600, visible=False)

    color_stock = ft.Colors.RED_400 if linea.stock_disponible < linea.cantidad_remito else secundario
    info_stock = f"Remito: {linea.cantidad_remito} u. · Disp: {linea.stock_disponible} u."
    col_info = ft.Column(
        [
            ft.Text(
                f"[{linea.codigo}] {linea.nombre_producto}",
                size=12,
                weight=ft.FontWeight.W_500,
                max_lines=2,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
            ft.Row(
                [ft.Text(info_stock, size=10, color=color_stock), txt_badge],
                spacing=6,
                wrap=True,
            ),
        ],
        spacing=1,
        expand=True,
    )
    controles_cant = ft.Row(
        [btn_menos, txt_cant, btn_mas],
        spacing=0,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        tight=True,
    )
    fila_box = ft.Container(
        bgcolor=ft.Colors.GREY_900 if modo_oscuro else ft.Colors.WHITE,
        border=ft.Border.all(1, borde),
        border_radius=8,
        padding=ft.Padding.symmetric(horizontal=6, vertical=4),
        content=ft.Row(
            [chk, col_info, controles_cant],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=4 if es_movil else 6,
            wrap=es_movil,
        ),
    )

    estado: dict[str, Any] = {
        "linea": linea,
        "checkbox": chk,
        "txt_cantidad": txt_cant,
        "btn_menos": btn_menos,
        "btn_mas": btn_mas,
        "badge": txt_badge,
        "contenedor": fila_box,
        "ultima_cantidad_valida": linea.cantidad_remito,
    }
    chk.on_change = lambda _e, est=estado: on_checkbox(est)
    btn_menos.on_click = lambda _e, est=estado: on_ajustar(est, -1)
    btn_mas.on_click = lambda _e, est=estado: on_ajustar(est, 1)
    txt_cant.on_change = lambda _e, est=estado: on_escribir(est)
    return fila_box, estado


def aplicar_estado_visual_fila_remito(estado: dict[str, Any]) -> None:
    """Sincroniza opacidad, habilitación de controles e insignia visual de una fila de producto."""
    linea: LineaRemitoSeleccionable = estado["linea"]
    activo = bool(estado["checkbox"].value)
    txt_cant: ft.TextField = estado["txt_cantidad"]
    btn_menos: ft.IconButton = estado["btn_menos"]
    btn_mas: ft.IconButton = estado["btn_mas"]
    badge: ft.Text = estado["badge"]
    cont: ft.Container = estado["contenedor"]

    txt_cant.disabled = not activo
    btn_menos.disabled = not activo

    if not activo:
        btn_mas.disabled = True
        cont.opacity = 0.55
        txt_cant.border_color = None
        badge.value = "OMITIDO"
        badge.color = ft.Colors.AMBER_400
        badge.visible = True
        return

    cont.opacity = 1.0
    val = parsear_entero_estricto(txt_cant.value or "")
    if val is None or val < 1 or val > linea.cantidad_remito:
        btn_mas.disabled = False
        txt_cant.border_color = ft.Colors.RED_400
        badge.value = (
            f"Máx {linea.cantidad_remito}"
            if (val is not None and val > linea.cantidad_remito)
            else "Inválido"
        )
        badge.color = ft.Colors.RED_400
        badge.visible = True
        return

    txt_cant.border_color = None
    btn_mas.disabled = val >= linea.cantidad_remito
    if val < linea.cantidad_remito:
        badge.value = f"PARCIAL ({val}/{linea.cantidad_remito})"
        badge.color = ft.Colors.AMBER_400
        badge.visible = True
    else:
        badge.value = ""
        badge.visible = False


def construir_selector_bultos_pedido(interfaz: Any) -> tuple[ft.TextField, ft.Container]:
    """Construye el control compacto `- / N / +` para la cantidad de bultos de un pedido."""
    bultos_input = ft.TextField(
        value="1",
        keyboard_type=ft.KeyboardType.NUMBER,
        text_align=ft.TextAlign.CENTER,
        width=70,
        dense=True,
    )

    def _ajustar_bultos(delta: int) -> None:
        try:
            val = int(bultos_input.value or "1")
        except ValueError:
            val = 1
        bultos_input.value = str(max(1, val + delta))
        interfaz.page.update()

    fila_bultos = ft.Container(
        content=ft.Row(
            [
                ft.Text("Cantidad de bultos *", size=13, weight=ft.FontWeight.W_500),
                ft.Row(
                    [
                        ft.IconButton(
                            icon=ft.Icons.REMOVE_CIRCLE_OUTLINE,
                            tooltip="Restar 1 bulto",
                            icon_color=interfaz.secundario,
                            on_click=lambda _e: _ajustar_bultos(-1),
                        ),
                        bultos_input,
                        ft.IconButton(
                            icon=ft.Icons.ADD_CIRCLE_OUTLINE,
                            tooltip="Sumar 1 bulto",
                            icon_color=ROJO,
                            on_click=lambda _e: _ajustar_bultos(1),
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=2,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding.symmetric(horizontal=10, vertical=4),
        border=ft.Border.all(1, interfaz.borde),
        border_radius=8,
    )
    return bultos_input, fila_bultos


def resumir_estado_filas_remito(filas_estado: list[dict[str, Any]]) -> tuple[int, int, int, int, bool]:
    """Devuelve `(sel_prod, tot_prod, sel_u, tot_u_remito, hay_invalido)` para el resumen en vivo."""
    tot_prod = len(filas_estado)
    tot_u_remito = sum(e["linea"].cantidad_remito for e in filas_estado)
    sel_prod = 0
    sel_u = 0
    hay_invalido = False
    for estado in filas_estado:
        if not bool(estado["checkbox"].value):
            continue
        val = parsear_entero_estricto(estado["txt_cantidad"].value or "")
        if val is None or val < 1 or val > estado["linea"].cantidad_remito:
            hay_invalido = True
            continue
        sel_prod += 1
        sel_u += val
    return sel_prod, tot_prod, sel_u, tot_u_remito, hay_invalido

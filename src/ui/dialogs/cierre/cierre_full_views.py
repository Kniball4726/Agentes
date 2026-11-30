"""Componentes visuales y constructores para el cierre parcial y final de Mercado Full."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

import flet as ft

from ...theme import ROJO


def construir_fila_item_cierre_full(
    cod: str,
    descr: str,
    sol: int,
    pck: int,
    des_it: int,
    *,
    es_oscuro: bool,
    color_sec: str,
) -> ft.Container:
    """Construye una fila individual de resumen para cada ítem en el cierre de Mercado Full."""
    delta_it = max(0, pck - des_it)
    detalle_txt = f"{pck}/{sol} pick."
    if des_it > 0:
        detalle_txt += f" • {des_it} desc."
    if delta_it > 0:
        detalle_txt += f" • +{delta_it} hoy"

    color_texto_delta = (
        ft.Colors.BLUE_300 if delta_it > 0 and es_oscuro
        else (ft.Colors.BLUE_700 if delta_it > 0 else color_sec)
    )

    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=10, vertical=6),
        border_radius=6,
        bgcolor=ft.Colors.WHITE_10 if es_oscuro else ft.Colors.GREY_100,
        content=ft.Row(
            [
                ft.Text(f"[{cod}]", weight=ft.FontWeight.BOLD, size=11, width=80),
                ft.Text(descr, size=11, expand=True, no_wrap=True),
                ft.Text(
                    detalle_txt,
                    size=11,
                    weight=ft.FontWeight.W_600,
                    color=color_texto_delta,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
    )


def construir_tarjeta_resumen_cierre_full(
    lbl_resumen: ft.Text,
    lbl_aviso: ft.Text,
    *,
    es_oscuro: bool,
) -> ft.Container:
    """Construye la tarjeta de aviso y resumen superior del estado del envío."""
    return ft.Container(
        padding=ft.Padding.all(10),
        border_radius=8,
        bgcolor=ft.Colors.WHITE_10 if es_oscuro else ft.Colors.GREY_100,
        content=ft.Column([lbl_resumen, lbl_aviso], spacing=4, tight=True),
    )


def construir_dialogo_cierre_full(
    interfaz: Any,
    *,
    ancho_dlg: int,
    es_final: bool,
    selector_plan: ft.Dropdown,
    tarjeta_resumen: ft.Container,
    lista_items: ft.ListView,
    btn_confirmar: ft.Button,
    on_cancelar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo para el cierre parcial o final de Mercado Full."""
    titulo_texto = "Cierre Final Mercado Full" if es_final else "Cierre Parcial Mercado Full"
    icono_titulo = ft.Icons.FACT_CHECK if es_final else ft.Icons.SAVE
    color_icono = ROJO if es_final else ft.Colors.BLUE_700

    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(icono_titulo, color=color_icono, size=24),
                ft.Text(titulo_texto, size=16, weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=ancho_dlg,
            content=ft.Column(
                [
                    ft.Row([selector_plan]),
                    tarjeta_resumen,
                    ft.Text("Detalle por Artículo:", size=12, weight=ft.FontWeight.BOLD),
                    lista_items,
                ],
                spacing=10,
                tight=True,
            ),
        ),
        actions=[
            ft.TextButton("Cancelar", on_click=on_cancelar),
            btn_confirmar,
        ],
        actions_alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
    )


def calcular_estado_aviso_cierre_full(
    plan: dict[str, Any],
    *,
    es_final: bool,
    es_oscuro: bool,
    cierres_prev_count: int = 0,
) -> tuple[str, str, Any, bool, str]:
    """Calcula el resumen de unidades, mensaje de aviso, color, estado de confirmación y texto de botón.

    Retorna: (resumen_txt, aviso_txt, aviso_color, btn_disabled, btn_content)
    """
    pid = plan.get("id")
    tot = int(plan.get("articulos_totales", 0))
    pick = int(plan.get("articulos_pickeados", 0))
    desc = int(plan.get("articulos_descontados", 0))
    porc = float(plan.get("porcentaje", 0.0))
    pendiente = max(0, pick - desc)

    resumen_txt = (
        f"Envío #{pid}: {pick} / {tot} un. pickeadas ({porc:.1f}%)  •  "
        f"Ya descontadas: {desc} un.  •  Pendientes de descontar: {pendiente} un."
    )

    if es_final:
        if porc < 100.0:
            aviso_txt = (
                f"⚠ Cierre con avance del {porc:.1f}% (incompleto). Se descontarán {pendiente} un. "
                "nuevas y el envío quedará marcado como CERRADO para su despacho final."
            )
            aviso_color = ft.Colors.AMBER_400 if es_oscuro else ft.Colors.ORANGE_800
        else:
            aviso_txt = (
                f"Se descontarán {pendiente} un. pendientes y el envío pasará a estado completado "
                "(listo para Cierre de Mercado)."
            )
            aviso_color = ft.Colors.GREEN_400 if es_oscuro else ft.Colors.GREEN_800
        btn_disabled = (pick <= 0 and desc <= 0)
        btn_content = (
            f"✔ Confirmar Cierre Final ({pendiente} un. nuevas)"
            if pendiente > 0
            else "✔ Confirmar Cierre Final"
        )
    else:
        aviso_txt = (
            f"Se descontarán solo las {pendiente} un. nuevas respecto a cierres anteriores "
            f"(cierres parciales previos: {cierres_prev_count}). El envío seguirá en proceso."
        )
        aviso_color = ft.Colors.BLUE_300 if es_oscuro else ft.Colors.BLUE_800
        btn_disabled = pendiente <= 0
        btn_content = (
            f"📅 Confirmar Cierre Parcial ({pendiente} un.)"
            if pendiente > 0
            else "📅 Sin unidades nuevas para descontar"
        )

    return resumen_txt, aviso_txt, aviso_color, btn_disabled, btn_content


def construir_selector_planes_full(
    planes: list[dict[str, Any]],
    preseleccionado: int | None,
    on_select: Callable[[Any], None] | None = None,
) -> ft.Dropdown:
    """Construye el dropdown de selección de envíos de Mercado Full."""
    return ft.Dropdown(
        label="Envío Mercado Full Activo",
        dense=True,
        expand=True,
        value=str(preseleccionado) if preseleccionado else None,
        options=[
            ft.DropdownOption(
                key=str(p["id"]),
                text=f"#{p['id']} - {p['nombre_envio']} ({float(p.get('porcentaje', 0.0)):.1f}%)",
            )
            for p in planes
        ],
        on_select=on_select,
    )


def resolver_nota_unica_full(order_store: Any, nota_base: str) -> str:
    """Genera una nota de pedido única para el lote descontado de Mercado Full."""
    if not order_store.existe_nota_pedido(nota_base):
        return nota_base
    sufijo = datetime.now().strftime("%H%M%S")
    candidato = f"{nota_base}_{sufijo}"
    indice = 1
    while order_store.existe_nota_pedido(candidato):
        candidato = f"{nota_base}_{sufijo}_{indice}"
        indice += 1
    return candidato


def construir_controles_cierre_full(
    texto_btn: str,
    *,
    es_final: bool,
    color_sec: str,
) -> tuple[ft.Text, ft.Text, ft.ListView, ft.Button]:
    """Construye las etiquetas de resumen, aviso, lista de ítems y botón de confirmación."""
    lbl_resumen = ft.Text("", size=12, weight=ft.FontWeight.W_600)
    lbl_aviso = ft.Text("", size=11, color=color_sec)
    lista_items = ft.ListView(spacing=4, height=220)
    btn_confirmar = ft.Button(
        texto_btn,
        icon=ft.Icons.FACT_CHECK if es_final else ft.Icons.SAVE,
        bgcolor=ROJO if es_final else ft.Colors.BLUE_700,
        color=ft.Colors.WHITE,
        disabled=True,
    )
    return lbl_resumen, lbl_aviso, lista_items, btn_confirmar


def poblar_items_cierre_full(
    items: list[dict[str, Any]],
    lista_items: ft.ListView,
    *,
    es_oscuro: bool,
    color_sec: str,
) -> None:
    """Puebla el ListView con las filas de ítems del plan de Mercado Full."""
    for it in items:
        cod = it["codigo"]
        descr = it["descripcion"]
        sol = int(it["cantidad_solicitada"])
        pck = int(it["cantidad_pickeada"])
        des_it = int(it.get("cantidad_descontada", 0))
        lista_items.controls.append(
            construir_fila_item_cierre_full(
                cod,
                descr,
                sol,
                pck,
                des_it,
                es_oscuro=es_oscuro,
                color_sec=color_sec,
            )
        )


__all__ = [
    "calcular_estado_aviso_cierre_full",
    "construir_controles_cierre_full",
    "construir_dialogo_cierre_full",
    "construir_fila_item_cierre_full",
    "construir_selector_planes_full",
    "construir_tarjeta_resumen_cierre_full",
    "poblar_items_cierre_full",
    "resolver_nota_unica_full",
]

"""Constructores de vista y sincronización de UI para el diálogo de Cierre de Mercado."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ...theme import ROJO


def construir_vista_canal(
    interfaz: Any,
    titulo: str,
    lista_ctrl: ft.ListView,
    resumen_ctrl: ft.Text,
    es_movil: bool,
) -> ft.Column:
    """Construye el contenedor visual para una pestaña de canal (ML o Full)."""
    return ft.Column(
        [
            ft.Text(
                titulo,
                size=12,
                weight=ft.FontWeight.W_500,
                color=interfaz.texto,
            ),
            ft.Container(
                content=lista_ctrl,
                height=260 if not es_movil else 200,
                border=ft.Border.all(1, interfaz.borde),
                border_radius=8,
                padding=6,
            ),
            ft.Container(content=resumen_ctrl, padding=ft.Padding.symmetric(vertical=4)),
        ],
        spacing=6,
    )


def construir_vista_historial(
    interfaz: Any,
    lista_ctrl: ft.ListView,
    es_movil: bool,
) -> ft.Column:
    """Construye el contenedor visual para la pestaña de historial de comprobantes."""
    return ft.Column(
        [
            ft.Text("Historial de comprobantes de cierre emitidos (ML y Full):", size=11, color=interfaz.secundario),
            ft.Container(
                content=lista_ctrl,
                height=280 if not es_movil else 220,
                border=ft.Border.all(1, interfaz.borde),
                border_radius=8,
                padding=6,
            ),
        ],
        spacing=6,
    )


def construir_tabs_cierre(
    vista_ml: ft.Column,
    vista_full: ft.Column,
    vista_historial: ft.Column,
    tab_inicial: int,
    on_tab_change: Callable[[ft.Event], None],
) -> ft.Tabs:
    """Ensambla el control ft.Tabs con las 3 pestañas principales de cierre."""
    tabs = ft.Tabs(
        length=3,
        expand=True,
        selected_index=tab_inicial,
        content=ft.Column(
            expand=True,
            controls=[
                ft.TabBar(
                    tabs=[
                        ft.Tab(label="Mercado Libre (Diario)", icon=ft.Icons.STOREFRONT),
                        ft.Tab(label="Mercado Full (Multidía)", icon=ft.Icons.LOCAL_SHIPPING),
                        ft.Tab(label="Historial de Cierres", icon=ft.Icons.HISTORY),
                    ]
                ),
                ft.TabBarView(expand=True, controls=[vista_ml, vista_full, vista_historial]),
            ],
        ),
    )
    tabs.on_change = on_tab_change
    return tabs


def sincronizar_estado_boton_cierre(
    btn_confirmar: ft.Button,
    tab_activa: int,
    pedidos_ml: list[Any],
    seleccionados_ml: dict[int, bool],
    resumen_ml: ft.Text,
    pedidos_full: list[Any],
    seleccionados_full: dict[int, bool],
    resumen_full: ft.Text,
    interfaz: Any,
) -> None:
    """Actualiza textos, iconos, visibilidad y validación del botón principal según la pestaña activa."""
    if tab_activa == 0:
        # Mercado Libre
        activos = [p for p in pedidos_ml if seleccionados_ml.get(p.id, False)]
        total_u = sum(p.articulos_descontados for p in activos)
        btn_confirmar.visible = True
        btn_confirmar.content = "Cerrar Colecta Mercado Libre"
        btn_confirmar.icon = ft.Icons.STOREFRONT
        btn_confirmar.bgcolor = ROJO
        if not activos:
            resumen_ml.value = "⚠️ Selecciona al menos un paquete de Mercado Libre para cerrar colecta."
            resumen_ml.color = ft.Colors.AMBER_400
            btn_confirmar.disabled = True
        else:
            resumen_ml.value = f"📦 {len(activos)} paquetes de ML seleccionados ({total_u} unidades a certificar)"
            resumen_ml.color = interfaz.texto
            btn_confirmar.disabled = False
    elif tab_activa == 1:
        # Mercado Full
        activos = [p for p in pedidos_full if seleccionados_full.get(p.id, False)]
        total_u = sum(p.articulos_descontados for p in activos)
        btn_confirmar.visible = True
        btn_confirmar.content = "Cerrar Envío Mercado Full (Pallet)"
        btn_confirmar.icon = ft.Icons.LOCAL_SHIPPING
        btn_confirmar.bgcolor = ft.Colors.AMBER_800
        if not activos:
            resumen_full.value = "⚠️ Selecciona al menos un lote de Full para cerrar el envío."
            resumen_full.color = ft.Colors.AMBER_400
            btn_confirmar.disabled = True
        else:
            resumen_full.value = f"🚚 {len(activos)} tandas de Full seleccionadas ({total_u} unidades en el pallet)"
            resumen_full.color = interfaz.texto
            btn_confirmar.disabled = False
    else:
        # Historial
        btn_confirmar.visible = False
        btn_confirmar.disabled = True

    interfaz.page.update()


def construir_dialogo_cierre_mercado(
    interfaz: Any,
    *,
    ancho_dlg: int,
    tabs: ft.Tabs,
    btn_confirmar: ft.Button,
    on_cancelar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal completo de Cierre de Mercado (ML y Full)."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.FACT_CHECK, color=ROJO, size=24),
                ft.Text(
                    "Cierre de Mercado · Descuento Individual",
                    size=16,
                    weight=ft.FontWeight.BOLD,
                    expand=True,
                    max_lines=2,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=ancho_dlg,
            content=tabs,
        ),
        actions=[
            btn_confirmar,
            interfaz.boton_dialogo("Cancelar", on_cancelar),
        ],
    )


__all__ = [
    "construir_vista_canal",
    "construir_vista_historial",
    "construir_tabs_cierre",
    "sincronizar_estado_boton_cierre",
    "construir_dialogo_cierre_mercado",
]


"""Diálogos para supervisión y auditoría de cierres de operarios por administración."""

from __future__ import annotations

from typing import Any

import flet as ft

from .cierres_admin_cards import (
    construir_barra_metricas_cierres,
    construir_dialogo_cierres_operarios,
    construir_estado_vacio_cierres,
    construir_tarjeta_cierre_admin,
    filtrar_cierres_admin,
    mostrar_detalle_pedidos_cierre,
)

# Alias de compatibilidad interna
_filtrar_cierres = filtrar_cierres_admin


def mostrar_dialogo_cierres_operarios(interfaz: Any) -> None:
    """Abre el panel para que el administrador visualice en orden descendente los cierres creados por los operarios."""
    if interfaz.usuario_actual is None or interfaz.usuario_actual.role not in ("administrador", "master"):
        interfaz.notificar("La consulta de cierres de operarios es exclusiva del rol administrador.")
        return

    todos_los_cierres = interfaz.order_store.listar_cierres(limit=250)
    todos_los_cierres.sort(key=lambda c: c.id, reverse=True)

    lista_cierres = ft.ListView(expand=True, spacing=8)
    total_cierres_lbl = ft.Text("0", weight=ft.FontWeight.BOLD, size=14, color=interfaz.texto)
    total_pedidos_lbl = ft.Text("0", weight=ft.FontWeight.BOLD, size=14, color=interfaz.texto)
    total_unidades_lbl = ft.Text("0", weight=ft.FontWeight.BOLD, size=14, color=interfaz.texto)

    def renderizar_lista(filtro: str = "") -> None:
        lista_cierres.controls.clear()
        filtrados = filtrar_cierres_admin(todos_los_cierres, filtro)

        total_cierres_lbl.value = str(len(filtrados))
        total_pedidos_lbl.value = str(sum(c.cantidad_pedidos for c in filtrados))
        total_unidades_lbl.value = str(sum(c.articulos_totales for c in filtrados))

        if not filtrados:
            lista_cierres.controls.append(
                construir_estado_vacio_cierres(interfaz, tiene_filtro=bool((filtro or "").strip()))
            )
        else:
            for c in filtrados:
                lista_cierres.controls.append(
                    construir_tarjeta_cierre_admin(
                        interfaz,
                        c,
                        on_ver_pedidos=lambda cierre_obj: mostrar_detalle_pedidos_cierre(interfaz, cierre_obj),
                    )
                )

        if interfaz.page:
            interfaz.page.update()

    filtro_input = ft.TextField(
        hint_text="Filtrar por operario, # cierre o fecha...",
        prefix_icon=ft.Icons.SEARCH,
        dense=True,
        expand=True,
        border_radius=8,
        content_padding=ft.Padding.symmetric(horizontal=12, vertical=8),
        on_change=lambda e: renderizar_lista(e.control.value),
    )

    def recargar_cierres(_e: ft.Event) -> None:
        nonlocal todos_los_cierres
        todos_los_cierres = interfaz.order_store.listar_cierres(limit=250)
        todos_los_cierres.sort(key=lambda c: c.id, reverse=True)
        renderizar_lista(filtro_input.value)

    boton_recargar = ft.IconButton(
        icon=ft.Icons.REFRESH,
        tooltip="Actualizar lista de cierres",
        icon_color=interfaz.texto,
        on_click=recargar_cierres,
    )

    renderizar_lista("")

    barra_metricas = construir_barra_metricas_cierres(
        interfaz,
        total_cierres_lbl,
        total_pedidos_lbl,
        total_unidades_lbl,
    )

    cuerpo = ft.Column(
        [
            barra_metricas,
            ft.Row([filtro_input, boton_recargar], spacing=8),
            ft.Divider(height=6, color=interfaz.borde),
            ft.Container(content=lista_cierres, expand=True),
        ],
        spacing=10,
        expand=True,
    )

    ancho_modal = (
        interfaz.ancho_adaptable(800)
        if hasattr(interfaz, "ancho_adaptable")
        else (420 if getattr(interfaz, "es_pantalla_movil", False) else 800)
    )
    alto_modal = (
        interfaz.alto_adaptable(540)
        if hasattr(interfaz, "alto_adaptable")
        else (520 if getattr(interfaz, "es_pantalla_movil", False) else 540)
    )

    dialogo = construir_dialogo_cierres_operarios(
        interfaz,
        ancho_modal=ancho_modal,
        alto_modal=alto_modal,
        cuerpo=cuerpo,
        on_cerrar=lambda _e: interfaz.page.pop_dialog(),
    )
    interfaz.page.show_dialog(dialogo)


__all__ = ["mostrar_dialogo_cierres_operarios"]

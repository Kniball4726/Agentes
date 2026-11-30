"""Diálogo y banner de alerta adaptativo para productos en quiebre de stock."""

from __future__ import annotations

import logging
from typing import Any
import flet as ft
from ..theme import ROJO
from .quiebre_banner import actualizar_alerta_quiebre as _actualizar_alerta_quiebre_banner
from .quiebre_views import (
    construir_banner_resumen_quiebre,
    construir_dialogo_quiebre,
    construir_tarjeta_item_quiebre,
)

logger = logging.getLogger(__name__)


def actualizar_alerta_quiebre(interfaz: Any, criticos: list | None = None) -> None:
    """Actualiza y renderiza el banner adaptable de alerta de quiebre de stock en el dashboard."""
    _actualizar_alerta_quiebre_banner(interfaz, criticos, on_ver_detalle=mostrar_detalle_quiebre)


def mostrar_detalle_quiebre(interfaz: Any, criticos: list | None = None) -> None:
    """Muestra el modal detallado, responsivo y con búsqueda para productos en quiebre."""
    if not interfaz.exigir_roles("administrador"):
        return

    if criticos is None:
        try:
            from ...inventory import StockManager

            sm = StockManager(interfaz.menu.ruta_excel_base)
            criticos = sm.obtener_analisis_reposicion(solo_criticos=True)
        except Exception:
            criticos = []

    es_movil = bool(getattr(interfaz, "es_pantalla_movil", False))
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    ancho_modal = (
        interfaz.ancho_adaptable(720, margen=16)
        if hasattr(interfaz, "ancho_adaptable")
        else (340 if es_movil else 680)
    )

    col_items = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, height=360)
    filtro_activo = ["todos"]  # "todos", "agotados", "quiebres"
    filtro_texto = ft.TextField(
        hint_text="Buscar por SKU o descripción...",
        prefix_icon=ft.Icons.SEARCH,
        dense=True,
        expand=True,
    )

    def renderizar_lista() -> None:
        col_items.controls.clear()
        query = (filtro_texto.value or "").strip().lower()

        filtrados = []
        for p in criticos:
            cod = str(p.get("code", "") if isinstance(p, dict) else p["code"]).strip()
            nom = str(p.get("name", "") if isinstance(p, dict) else p["name"]).strip()
            stk = int(p.get("stock", 0) if isinstance(p, dict) else p["stock"])
            es_agotado = stk <= 0

            # Filtro por estado
            if filtro_activo[0] == "agotados" and not es_agotado:
                continue
            if filtro_activo[0] == "quiebres" and es_agotado:
                continue

            # Filtro por texto
            if query and query not in cod.lower() and query not in nom.lower():
                continue

            filtrados.append(p)

        for p in filtrados:
            cod = str(p.get("code", "") if isinstance(p, dict) else p["code"]).strip()
            nom = str(p.get("name", "") if isinstance(p, dict) else p["name"]).strip()
            stk = int(p.get("stock", 0) if isinstance(p, dict) else p["stock"])
            s_min = int(p.get("stock_minimo", 0) if isinstance(p, dict) else p["stock_minimo"])
            pedir = int(
                p.get("cantidad_sugerida_pedir", 0)
                if isinstance(p, dict)
                else p["cantidad_sugerida_pedir"]
            )

            tarjeta = construir_tarjeta_item_quiebre(
                cod,
                nom,
                stk,
                s_min,
                pedir,
                es_movil=es_movil,
                ancho_modal=ancho_modal,
                modo_oscuro=es_oscuro,
                color_borde=interfaz.borde,
                color_superficie=interfaz.superficie,
                color_secundario=interfaz.secundario,
            )
            col_items.controls.append(tarjeta)

        if not col_items.controls:
            col_items.controls.append(
                ft.Container(
                    padding=20,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(
                        "No se encontraron productos críticos con el filtro actual.",
                        color=interfaz.secundario,
                    ),
                )
            )

        lbl_conteo.value = f"Mostrando {len(filtrados)} de {len(criticos)} productos en riesgo"
        interfaz.page.update()

    filtro_texto.on_change = lambda _e: renderizar_lista()

    def set_filtro(modo: str) -> None:
        filtro_activo[0] = modo
        btn_filtro_todos.style = estilo_activo if modo == "todos" else estilo_inactivo
        btn_filtro_agotados.style = estilo_activo if modo == "agotados" else estilo_inactivo
        btn_filtro_quiebres.style = estilo_activo if modo == "quiebres" else estilo_inactivo
        renderizar_lista()

    estilo_activo = ft.ButtonStyle(bgcolor=ROJO, color=ft.Colors.WHITE)
    estilo_inactivo = ft.ButtonStyle(bgcolor=ft.Colors.TRANSPARENT, color=interfaz.texto)

    tot_ag = sum(
        1
        for p in criticos
        if int(p.get("stock", 0) if isinstance(p, dict) else p["stock"]) <= 0
    )
    tot_qb = len(criticos) - tot_ag
    tot_pd = sum(
        int(
            p.get("cantidad_sugerida_pedir", 0)
            if isinstance(p, dict)
            else p["cantidad_sugerida_pedir"]
        )
        for p in criticos
    )

    btn_filtro_todos = ft.Button(
        f"Todos ({len(criticos)})", style=estilo_activo, on_click=lambda _e: set_filtro("todos")
    )
    btn_filtro_agotados = ft.Button(
        f"Agotados ({tot_ag})", style=estilo_inactivo, on_click=lambda _e: set_filtro("agotados")
    )
    btn_filtro_quiebres = ft.Button(
        f"En Quiebre ({tot_qb})", style=estilo_inactivo, on_click=lambda _e: set_filtro("quiebres")
    )

    lbl_conteo = ft.Text(
        f"Mostrando {len(criticos)} productos en riesgo", size=11, color=interfaz.secundario
    )

    banner_resumen_modal = construir_banner_resumen_quiebre(tot_pd, es_oscuro)

    renderizar_lista()

    fila_busqueda = ft.Row([filtro_texto], tight=True)
    fila_filtros = ft.Row(
        [btn_filtro_todos, btn_filtro_agotados, btn_filtro_quiebres], wrap=True, spacing=6
    )

    dialogo = construir_dialogo_quiebre(
        interfaz,
        ancho_modal=ancho_modal,
        total_criticos=len(criticos),
        banner_resumen=banner_resumen_modal,
        fila_busqueda=fila_busqueda,
        fila_filtros=fila_filtros,
        lbl_conteo=lbl_conteo,
        col_items=col_items,
        on_cerrar=lambda _e: interfaz.page.pop_dialog(),
        on_pedido_excel=lambda _e: (
            interfaz.page.pop_dialog(),
            interfaz.generar_pedido_fabrica(),
        ),
    )

    interfaz.page.show_dialog(dialogo)


__all__ = [
    "actualizar_alerta_quiebre",
    "mostrar_detalle_quiebre",
]

"""Diálogo interactivo para el Cierre de Mercado con pestañas dedicadas para Mercado Libre y Mercado Full."""

from __future__ import annotations

import logging
from typing import Any

import flet as ft

from ...theme import ROJO
from .cierre_mercado_cards import (
    renderizar_lista_historial_mercado,
    renderizar_lista_pedidos_mercado,
)
from .cierre_mercado_exec import ejecutar_tarea_cierre_mercado
from .cierre_mercado_views import (
    construir_tabs_cierre,
    construir_vista_canal,
    construir_vista_historial,
    sincronizar_estado_boton_cierre,
)

logger = logging.getLogger("stockagent.ui.cierre_mercado")


def mostrar_dialogo_cierre_mercado(interfaz: Any, tab_inicial: int = 0) -> None:
    """Abre el panel con pestañas 100% aisladas para cerrar Mercado Libre (diario) o Mercado Full (multidía)."""
    if not interfaz.exigir_roles("picker", "operador", "administrador", "master"):
        return

    es_movil = bool(getattr(interfaz, "es_pantalla_movil", False))
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    armador_filtro = (
        interfaz.usuario_actual.username
        if getattr(interfaz, "usuario_actual", None) and interfaz.usuario_actual.role == "picker"
        else None
    )

    tab_activa = [tab_inicial]

    # Estado de Mercado Libre
    pedidos_ml: list[Any] = []
    seleccionados_ml: dict[int, bool] = {}
    lista_ml = ft.ListView(expand=True, spacing=6)
    resumen_ml = ft.Text("", size=12, weight=ft.FontWeight.BOLD, color=interfaz.texto)

    # Estado de Mercado Full
    pedidos_full: list[Any] = []
    seleccionados_full: dict[int, bool] = {}
    lista_full = ft.ListView(expand=True, spacing=6)
    resumen_full = ft.Text("", size=12, weight=ft.FontWeight.BOLD, color=interfaz.texto)

    # Estado de Historial
    lista_historial = ft.ListView(expand=True, spacing=6)

    # Botón principal contextual
    btn_confirmar = ft.Button(
        "Cerrar Colecta Mercado Libre",
        icon=ft.Icons.STOREFRONT,
        bgcolor=ROJO,
        color=ft.Colors.WHITE,
        disabled=True,
    )

    def _sync_estado_boton() -> None:
        sincronizar_estado_boton_cierre(
            btn_confirmar=btn_confirmar,
            tab_activa=tab_activa[0],
            pedidos_ml=pedidos_ml,
            seleccionados_ml=seleccionados_ml,
            resumen_ml=resumen_ml,
            pedidos_full=pedidos_full,
            seleccionados_full=seleccionados_full,
            resumen_full=resumen_full,
            interfaz=interfaz,
        )

    def _recargar_ml() -> None:
        nonlocal pedidos_ml
        try:
            pedidos_ml = interfaz.order_store.listar_pedidos_mercado_pendientes_cierre(
                tipo="MERCADO_LIBRE",
                armador=armador_filtro,
            )
        except Exception as exc:
            logger.warning("Error al listar pedidos ML pendientes: %s", exc)
            pedidos_ml = []
        renderizar_lista_pedidos_mercado(
            lista_ctrl=lista_ml,
            resumen_ctrl=resumen_ml,
            seleccionados=seleccionados_ml,
            pedidos=pedidos_ml,
            interfaz=interfaz,
            es_oscuro=es_oscuro,
            es_full=False,
            on_cambio_seleccion=_sync_estado_boton,
        )

    def _recargar_full() -> None:
        nonlocal pedidos_full
        try:
            pedidos_full = interfaz.order_store.listar_pedidos_mercado_pendientes_cierre(
                tipo="MERCADO_FULL",
                armador=armador_filtro,
            )
        except Exception as exc:
            logger.warning("Error al listar pedidos Full pendientes: %s", exc)
            pedidos_full = []
        renderizar_lista_pedidos_mercado(
            lista_ctrl=lista_full,
            resumen_ctrl=resumen_full,
            seleccionados=seleccionados_full,
            pedidos=pedidos_full,
            interfaz=interfaz,
            es_oscuro=es_oscuro,
            es_full=True,
            on_cambio_seleccion=_sync_estado_boton,
        )

    def _recargar_historial() -> None:
        try:
            cierres = interfaz.order_store.listar_cierres_mercado(limit=30)
        except Exception:
            cierres = []
        renderizar_lista_historial_mercado(
            lista_historial=lista_historial,
            cierres=cierres,
            interfaz=interfaz,
            es_oscuro=es_oscuro,
        )

    async def on_confirmar_cierre(_e: ft.Event) -> None:
        idx = tab_activa[0]
        if idx == 0:
            tipo_m = "MERCADO_LIBRE"
            peds_a_cerrar = [p for p in pedidos_ml if seleccionados_ml.get(p.id, False)]
        elif idx == 1:
            tipo_m = "MERCADO_FULL"
            peds_a_cerrar = [p for p in pedidos_full if seleccionados_full.get(p.id, False)]
        else:
            return

        if not peds_a_cerrar:
            interfaz.notificar("No hay pedidos seleccionados en este canal.")
            return

        btn_confirmar.disabled = True
        interfaz.page.pop_dialog()

        res_cierre: dict[str, Any] = {}

        def tarea() -> None:
            res = ejecutar_tarea_cierre_mercado(
                interfaz=interfaz,
                pedidos_seleccionados=peds_a_cerrar,
                tipo_mercado=tipo_m,
            )
            res_cierre.update(res)

        nombre_tarea = "Cierre Colecta Mercado Libre" if idx == 0 else "Cierre Envío Mercado Full"
        exito = await interfaz.ejecutar_tarea(nombre_tarea, tarea)
        if not exito:
            return

        interfaz.actualizar_listas()
        if hasattr(interfaz, "actualizar_estado"):
            interfaz.actualizar_estado()

        pdf_path = res_cierre.get("pdf_path")
        cid = res_cierre.get("cierre_id", 0)
        tot = res_cierre.get("total_articulos", 0)

        interfaz.notificar(f"✅ {nombre_tarea} #{cid} generado exitosamente ({tot} unidades).")

        # Abre modal con opciones de impresión en Windows / descarga
        if pdf_path and pdf_path.exists():
            interfaz.mostrar_opciones_documento(pdf_path)

    btn_confirmar.on_click = on_confirmar_cierre

    vista_ml = construir_vista_canal(
        interfaz=interfaz,
        titulo="📦 Paquetes de Mercado Libre pistoleados o cargados hoy (Colecta Diaria):",
        lista_ctrl=lista_ml,
        resumen_ctrl=resumen_ml,
        es_movil=es_movil,
    )
    vista_full = construir_vista_canal(
        interfaz=interfaz,
        titulo="🚚 Tandas y planillas de Mercado Envíos Full acumuladas (Pallet Multidía):",
        lista_ctrl=lista_full,
        resumen_ctrl=resumen_full,
        es_movil=es_movil,
    )
    vista_historial = construir_vista_historial(
        interfaz=interfaz,
        lista_ctrl=lista_historial,
        es_movil=es_movil,
    )

    def on_tab_change(e: ft.Event) -> None:
        idx = 0
        try:
            idx = int(e.control.selected_index if hasattr(e.control, "selected_index") else getattr(e, "data", 0) or 0)
        except Exception:
            idx = 0
        tab_activa[0] = idx
        _sync_estado_boton()

    tabs = construir_tabs_cierre(
        vista_ml=vista_ml,
        vista_full=vista_full,
        vista_historial=vista_historial,
        tab_inicial=tab_inicial,
        on_tab_change=on_tab_change,
    )

    ancho_dlg = (
        interfaz.ancho_adaptable(650)
        if hasattr(interfaz, "ancho_adaptable")
        else (340 if es_movil else 650)
    )
    dialogo = ft.AlertDialog(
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
            interfaz.boton_dialogo("Cancelar", lambda _e: interfaz.page.pop_dialog()),
        ],
    )

    _recargar_ml()
    _recargar_full()
    _recargar_historial()
    _sync_estado_boton()
    interfaz.page.show_dialog(dialogo)

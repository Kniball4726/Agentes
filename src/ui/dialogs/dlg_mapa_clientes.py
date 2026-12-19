"""Diálogo Flet del módulo Mapa de Clientes (OpenStreetMap / Leaflet, feature 025)."""

from __future__ import annotations

import os
import threading
from typing import Any

import flet as ft

from ...integrations.osm_geocoder_service import (
    geocodificar_cliente_individual,
    geocodificar_lote_clientes,
)
from ..design import boton_cancelar, boton_primario
from ..thread_safe_ui import ejecutar_en_loop_ui
from .mapa_clientes_views import (
    abrir_mapa_interactivo_navegador,
    construir_dialogo_config_mapa,
    construir_dialogo_coordenadas_manuales,
    construir_dialogo_editar_direccion,
    construir_fila_cliente_mapa,
    construir_kpis_mapa,
)

VARIABLE_KILL_SWITCH = "STOCKAGENT_UI_MAPA_CLIENTES"
_ROLES_LECTURA = ("administrador", "logistica", "operador", "despachador", "cadete", "consulta")
_ROLES_ESCRITURA = ("administrador", "logistica", "operador")
_ROLES_CONFIG = ("administrador", "master")


def mapa_clientes_habilitado() -> bool:
    """Evalúa el kill switch `STOCKAGENT_UI_MAPA_CLIENTES` (activo por defecto)."""
    valor = os.environ.get(VARIABLE_KILL_SWITCH, "1").strip().lower()
    return valor not in ("0", "false", "no", "off")


def mostrar_configuracion_mapa(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Abre el diálogo de configuración global de Mapa de Clientes (`administrador`/`master`)."""
    rol = interfaz.usuario_actual.role if getattr(interfaz, "usuario_actual", None) else ""
    if rol not in _ROLES_CONFIG:
        interfaz.notificar("Solo Administrador o Master pueden configurar el Mapa de Clientes.")
        return
    usuario = interfaz.usuario_actual.username if getattr(interfaz, "usuario_actual", None) else "Sistema"
    interfaz.page.show_dialog(construir_dialogo_config_mapa(interfaz, usuario))


def mostrar_mapa_clientes(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Abre directamente el Mapa Interactivo de Clientes (con fallback al panel Flet)."""
    if not mapa_clientes_habilitado():
        interfaz.notificar("El módulo Mapa de Clientes está deshabilitado por configuración.")
        return
    if getattr(interfaz, "order_store", None) is None:
        interfaz.notificar("No se encontró el almacenamiento de clientes.")
        return
    rol = interfaz.usuario_actual.role if getattr(interfaz, "usuario_actual", None) else "consulta"
    if rol not in _ROLES_LECTURA:
        interfaz.notificar("Tu rol no tiene permisos SoD para consultar el Mapa de Clientes.")
        return
    if abrir_mapa_interactivo_navegador(interfaz):
        interfaz.notificar("Abriendo Mapa Interactivo de Clientes en el navegador...")
        return
    mostrar_panel_gestion_mapa_clientes(interfaz)


def mostrar_panel_gestion_mapa_clientes(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Panel Flet de respaldo con KPIs, geocodificación por lotes y edición de direcciones."""
    if not mapa_clientes_habilitado():
        interfaz.notificar("El módulo Mapa de Clientes está deshabilitado por configuración.")
        return
    store = getattr(interfaz, "order_store", None)
    if store is None:
        interfaz.notificar("No se encontró el almacenamiento de clientes.")
        return

    rol = interfaz.usuario_actual.role if getattr(interfaz, "usuario_actual", None) else "consulta"
    if rol not in _ROLES_LECTURA:
        interfaz.notificar("Tu rol no tiene permisos SoD para consultar el Mapa de Clientes.")
        return

    usuario = interfaz.usuario_actual.username if getattr(interfaz, "usuario_actual", None) else "Sistema"
    puede_editar = rol in _ROLES_ESCRITURA
    puede_config = rol in _ROLES_CONFIG

    filtro_estado = ft.Dropdown(
        label="Vista de clientes",
        value="pendientes",
        dense=True,
        width=210,
        options=[
            ft.dropdown.Option("pendientes", "Sin ubicar / Pendientes"),
            ft.dropdown.Option("todos", "Todos los clientes"),
            ft.dropdown.Option("turno", "Con pedidos en turno"),
            ft.dropdown.Option("despacho", "Listos para despacho"),
        ],
    )
    buscador = ft.TextField(
        hint_text="Buscar cliente, código o dirección...",
        dense=True,
        expand=True,
        prefix_icon=ft.Icons.SEARCH,
    )
    zona_kpis = ft.Container()
    estado_txt = ft.Text("", size=12, color=interfaz.secundario)
    lista = ft.ListView(expand=True, spacing=6, height=340)
    ocupado = {"activo": False}

    def _recargar() -> None:
        resumen = store.contar_estados_geocodificacion_clientes()
        zona_kpis.content = construir_kpis_mapa(resumen, interfaz)
        modo = str(filtro_estado.value or "pendientes")
        filtro_sql = "todos" if modo == "pendientes" else modo
        filas = store.listar_clientes_para_mapa(filtro=filtro_sql, busqueda=buscador.value or "")
        if modo == "pendientes":
            filas = [
                f for f in filas
                if f.get("lat") is None or f.get("geocode_estado") not in ("ok", "manual")
            ]

        lista.controls.clear()
        if not filas:
            lista.controls.append(
                ft.Container(
                    padding=20,
                    alignment=ft.Alignment(0, 0),
                    content=ft.Text(
                        "No hay clientes para mostrar en este filtro.",
                        size=13,
                        color=interfaz.secundario,
                    ),
                )
            )
        else:
            for fila in filas[:120]:
                lista.controls.append(
                    construir_fila_cliente_mapa(
                        fila,
                        puede_editar=puede_editar,
                        al_editar_dir=lambda item: interfaz.page.show_dialog(
                            construir_dialogo_editar_direccion(interfaz, item, usuario, _recargar)
                        ),
                        al_geocodificar=_geocodificar_uno,
                        al_fijar_coords=lambda item: interfaz.page.show_dialog(
                            construir_dialogo_coordenadas_manuales(interfaz, item, usuario, _recargar)
                        ),
                        interfaz=interfaz,
                    )
                )
        estado_txt.value = f"Mostrando {len(filas[:120])} de {len(filas)} cliente(s)."
        interfaz.page.update()

    def _geocodificar_uno(fila: dict[str, Any]) -> None:
        if ocupado["activo"]:
            interfaz.notificar("Ya hay una geocodificación en curso. Esperá un instante.")
            return
        ocupado["activo"] = True
        estado_txt.value = f"Geocodificando '{fila['nombre']}' vía OpenStreetMap..."
        interfaz.page.update()

        def _worker() -> None:
            try:
                res = geocodificar_cliente_individual(
                    store,
                    int(fila["id"]),
                    forzar=True,
                    usuario=usuario,
                )
                mensaje = f"{res['nombre']}: {res['mensaje']}"
            except Exception as exc:
                mensaje = f"No se pudo geocodificar: {exc}"

            def _en_ui() -> None:
                ocupado["activo"] = False
                interfaz.notificar(mensaje)
                _recargar()

            ejecutar_en_loop_ui(interfaz.page, _en_ui)

        threading.Thread(target=_worker, daemon=True).start()

    def _geocodificar_lote(_e: Any = None) -> None:
        if ocupado["activo"]:
            interfaz.notificar("Ya hay una geocodificación en curso.")
            return
        ocupado["activo"] = True
        estado_txt.value = "Geocodificando lote de clientes pendientes (máx. 25, 1 req/seg)..."
        interfaz.page.update()

        def _worker() -> None:
            try:
                res = geocodificar_lote_clientes(store, limite=25, usuario=usuario)
                mensaje = (
                    f"Lote completado: {res['ubicados']} ubicado(s), "
                    f"{res['sin_resultados']} sin resultados, {res['errores']} error(es)."
                )
            except Exception as exc:
                mensaje = f"Error al geocodificar lote: {exc}"

            def _en_ui() -> None:
                ocupado["activo"] = False
                interfaz.notificar(mensaje)
                _recargar()

            ejecutar_en_loop_ui(interfaz.page, _en_ui)

        threading.Thread(target=_worker, daemon=True).start()

    filtro_estado.on_select = lambda _e: _recargar()
    buscador.on_submit = lambda _e: _recargar()

    barra_acciones: list[ft.Control] = [
        boton_primario(
            "Abrir Mapa Interactivo",
            lambda _e: (
                interfaz.notificar("Abriendo Mapa Interactivo en el navegador...")
                if abrir_mapa_interactivo_navegador(interfaz)
                else interfaz.notificar("No se pudo abrir el navegador automáticamente.")
            ),
            icono=ft.Icons.MAP,
        )
    ]
    if puede_editar:
        barra_acciones.append(
            ft.OutlinedButton(
                "Geocodificar pendientes",
                icon=ft.Icons.MY_LOCATION,
                on_click=_geocodificar_lote,
            )
        )
    if puede_config:
        barra_acciones.append(
            ft.TextButton(
                "Configurar Mapa",
                icon=ft.Icons.SETTINGS,
                on_click=lambda _e: interfaz.page.show_dialog(
                    construir_dialogo_config_mapa(interfaz, usuario, _recargar)
                ),
            )
        )

    dlg: ft.AlertDialog

    def _cerrar(_e: Any = None) -> None:
        dlg.open = False
        interfaz.page.update()

    dlg = ft.AlertDialog(
        modal=True,
        title=ft.Row(
            spacing=8,
            controls=[
                ft.Icon(ft.Icons.MAP, size=22),
                ft.Text("Mapa de Clientes (OpenStreetMap)", size=18, weight=ft.FontWeight.BOLD),
            ],
        ),
        content=ft.Container(
            width=760,
            content=ft.Column(
                tight=True,
                spacing=10,
                controls=[
                    zona_kpis,
                    ft.Row(spacing=8, wrap=True, controls=barra_acciones),
                    ft.Row(
                        spacing=8,
                        controls=[
                            filtro_estado,
                            buscador,
                            ft.IconButton(ft.Icons.REFRESH, tooltip="Actualizar", on_click=lambda _e: _recargar()),
                        ],
                    ),
                    estado_txt,
                    lista,
                ],
            ),
        ),
        actions=[boton_cancelar("Cerrar", _cerrar)],
    )
    interfaz.page.show_dialog(dlg)
    _recargar()


__all__ = [
    "VARIABLE_KILL_SWITCH",
    "mapa_clientes_habilitado",
    "mostrar_configuracion_mapa",
    "mostrar_mapa_clientes",
    "mostrar_panel_gestion_mapa_clientes",
]

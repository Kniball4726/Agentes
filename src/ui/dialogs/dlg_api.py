"""Diálogo modal para la gestión de API REST, Claves de Integración y Sesiones (Master)."""

from __future__ import annotations

from typing import Any

import flet as ft

from ...server_app import PUERTO_WEB_DEFAULT, obtener_ip_local, obtener_ip_tailscale
from ..design import colores_de
from ..theme import ROJO
from .api_panel_keys import construir_tab_claves_api
from .api_panel_tabs import (
    construir_tab_docs_estado,
    construir_tab_sesiones,
    formatear_timestamp_api,
)

_formatear_timestamp = formatear_timestamp_api


def mostrar_dialogo_api_master(interfaz: Any, tab_inicial: int = 0) -> None:
    """Abre el panel maestro de API REST: claves API, documentación Swagger y sesiones activas."""
    if not interfaz.exigir_roles("master"):
        return

    user_store = getattr(interfaz, "user_store", None)
    if not user_store:
        interfaz.notificar("❌ No se pudo acceder al almacén de usuarios.")
        return

    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    colores = colores_de(interfaz)
    sec_color = getattr(interfaz, "secundario", colores.secundario)
    bg_activo = ROJO
    bg_inactivo = ft.Colors.BLUE_GREY_800 if es_oscuro else ft.Colors.BLUE_GREY_100
    texto_color = getattr(interfaz, "texto", colores.texto)

    vista_keys, refrescar_lista_claves = construir_tab_claves_api(
        interfaz=interfaz,
        user_store=user_store,
        texto_color=texto_color,
        sec_color=sec_color,
        es_oscuro=es_oscuro,
        colores=colores,
    )
    vista_docs = construir_tab_docs_estado(interfaz, texto_color)
    vista_sesiones, refrescar_lista_sesiones = construir_tab_sesiones(interfaz, user_store, texto_color)

    btn_tab_keys = ft.Button("Claves de API (Keys)", icon=ft.Icons.VPN_KEY)
    btn_tab_docs = ft.Button("Documentación y Estado", icon=ft.Icons.CODE)
    btn_tab_sesiones = ft.Button("Sesiones Conectadas", icon=ft.Icons.DEVICES)

    def cambiar_tab(indice: int) -> None:
        for idx, (vista, btn) in enumerate(((vista_keys, btn_tab_keys), (vista_docs, btn_tab_docs), (vista_sesiones, btn_tab_sesiones))):
            vista.visible = (indice == idx)
            btn.bgcolor = bg_activo if indice == idx else bg_inactivo
            btn.color = ft.Colors.WHITE if indice == idx else texto_color
        if indice == 0:
            refrescar_lista_claves()
        elif indice == 2:
            refrescar_lista_sesiones()
        interfaz.page.update()

    btn_tab_keys.on_click = lambda _e: cambiar_tab(0)
    btn_tab_docs.on_click = lambda _e: cambiar_tab(1)
    btn_tab_sesiones.on_click = lambda _e: cambiar_tab(2)

    w_calc = interfaz.ancho_adaptable(720) if hasattr(interfaz, "ancho_adaptable") else 720
    ancho_dlg = int(w_calc) if isinstance(w_calc, (int, float)) else 720
    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Row([ft.Icon(ft.Icons.API, color=ROJO, size=24), ft.Text("API REST y Servicios de Integración", weight=ft.FontWeight.BOLD, size=16)], spacing=8),
        content=ft.Container(
            width=ancho_dlg,
            content=ft.Column(
                [ft.Row([btn_tab_keys, btn_tab_docs, btn_tab_sesiones], spacing=8, wrap=True, run_spacing=6), ft.Divider(), vista_keys, vista_docs, vista_sesiones],
                tight=True,
                spacing=8,
            ),
        ),
        actions=[interfaz.boton_dialogo("Cerrar", lambda _e: interfaz.page.pop_dialog())],
    )
    interfaz.page.show_dialog(dialogo)
    cambiar_tab(tab_inicial)


def mostrar_gestion_api_keys(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Acceso directo a la pestaña de Gestión de Claves API."""
    mostrar_dialogo_api_master(interfaz, tab_inicial=0)


def mostrar_estado_api(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Acceso directo a la pestaña de Estado y Documentación API."""
    mostrar_dialogo_api_master(interfaz, tab_inicial=1)


def mostrar_sesiones_api(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Acceso directo a la pestaña de Sesiones API Activas."""
    mostrar_dialogo_api_master(interfaz, tab_inicial=2)


__all__ = [
    "PUERTO_WEB_DEFAULT",
    "_formatear_timestamp",
    "mostrar_dialogo_api_master",
    "mostrar_estado_api",
    "mostrar_gestion_api_keys",
    "mostrar_sesiones_api",
    "obtener_ip_local",
    "obtener_ip_tailscale",
]

"""Componentes visuales y lanzador web del módulo Mapa de Clientes (OpenStreetMap)."""

from __future__ import annotations

import asyncio
import inspect
import os
from typing import Any, Callable
import urllib.parse
import webbrowser

import flet as ft

from ..theme import ROJO
from .mapa_clientes_modales import (
    construir_dialogo_config_mapa,
    construir_dialogo_coordenadas_manuales,
    construir_dialogo_editar_direccion,
)

VERDE = ft.Colors.GREEN_700
AMBAR = ft.Colors.AMBER_700
AZUL = ft.Colors.BLUE_700


def _construir_url_absoluta_mapa(dt_query: str) -> str:
    esquema = os.environ.get("STOCKAGENT_SCHEME", "https").strip() or "https"
    puerto = os.environ.get("STOCKAGENT_PORT", "8550").strip() or "8550"
    return f"{esquema}://localhost:{puerto}/mapa-clientes{dt_query}"


def construir_url_mapa_clientes(interfaz: Any) -> str:
    """Construye la URL autenticada `/mapa-clientes?dt=<token>&theme=<dark|light>` para el usuario."""
    usuario = getattr(interfaz, "usuario_actual", None)
    tema = "dark" if bool(getattr(interfaz, "modo_oscuro", True)) else "light"
    partes_query: list[str] = []
    if usuario is not None:
        from ...api.deps import crear_token_documento

        token = crear_token_documento(usuario, recurso="mapa-clientes")
        partes_query.append(f"dt={urllib.parse.quote(token)}")
    partes_query.append(f"theme={tema}")
    dt_query = f"?{'&'.join(partes_query)}"

    if getattr(getattr(interfaz, "page", None), "web", False):
        return f"/mapa-clientes{dt_query}"

    return _construir_url_absoluta_mapa(dt_query)


def abrir_mapa_interactivo_navegador(interfaz: Any) -> bool:
    """Abre `/mapa-clientes` en una pestaña del navegador compatible con Flet 1.0.5 y desktop."""
    url = construir_url_mapa_clientes(interfaz)
    page = getattr(interfaz, "page", None)
    if page is not None and hasattr(page, "launch_url") and callable(page.launch_url):
        try:
            page.launch_url(url, web_window_name="_blank")
            return True
        except TypeError:
            page.launch_url(url)
            return True
        except Exception:
            pass

    if page is not None:
        try:
            launcher = None
            if hasattr(page, "services") and isinstance(page.services, list):
                for svc in page.services:
                    if isinstance(svc, ft.UrlLauncher):
                        launcher = svc
                        break
                if launcher is None:
                    launcher = ft.UrlLauncher()
                    page.services.append(launcher)
                    try:
                        page.update()
                    except Exception:
                        pass
            if launcher is not None:
                if hasattr(page, "run_task") and callable(page.run_task):
                    page.run_task(launcher.launch_url, url, web_only_window_name="_blank")
                    return True
                coro = launcher.launch_url(url, web_only_window_name="_blank")
                if inspect.iscoroutine(coro):
                    try:
                        loop = asyncio.get_event_loop()
                        if loop.is_running():
                            asyncio.create_task(coro)
                        else:
                            loop.run_until_complete(coro)
                        return True
                    except Exception:
                        coro.close()
        except Exception:
            pass

    url_desktop = url if url.startswith(("http://", "https://")) else _construir_url_absoluta_mapa(
        url[len("/mapa-clientes") :] if url.startswith("/mapa-clientes") else ""
    )
    try:
        return bool(webbrowser.open(url_desktop))
    except Exception:
        return False


def construir_kpis_mapa(resumen: dict[str, int], interfaz: Any) -> ft.Row:
    """Genera las 4 tarjetas KPI compactas del estado de geolocalización."""
    tarjetas = [
        ("Ubicados", int(resumen.get("ubicados", 0)), VERDE, ft.Icons.LOCATION_ON),
        ("Pendientes", int(resumen.get("pendientes", 0)), AMBAR, ft.Icons.SCHEDULE),
        ("Sin dirección", int(resumen.get("sin_direccion", 0)), interfaz.secundario, ft.Icons.LOCATION_OFF),
        (
            "No encontrados / Error",
            int(resumen.get("sin_resultados", 0)) + int(resumen.get("error", 0)),
            ROJO,
            ft.Icons.ERROR_OUTLINE,
        ),
    ]
    controles: list[ft.Control] = []
    for titulo, valor, color, icono in tarjetas:
        controles.append(
            ft.Container(
                expand=True,
                padding=10,
                border_radius=10,
                bgcolor=interfaz.superficie,
                border=ft.Border.all(1, interfaz.borde),
                content=ft.Row(
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(icono, color=color, size=20),
                        ft.Column(
                            spacing=1,
                            tight=True,
                            controls=[
                                ft.Text(str(valor), size=18, weight=ft.FontWeight.BOLD, color=interfaz.texto),
                                ft.Text(titulo, size=11, color=interfaz.secundario),
                            ],
                        ),
                    ],
                ),
            )
        )
    return ft.Row(controls=controles, spacing=8, wrap=False)


def _etiqueta_estado(fila: dict[str, Any]) -> tuple[str, str]:
    estado = str(fila.get("geocode_estado") or "pendiente")
    direccion = str(fila.get("direccion") or "").strip()
    if not direccion:
        return ("Sin dirección", "#64748b")
    if estado == "ok":
        return ("Ubicado (OSM)", VERDE)
    if estado == "manual":
        return ("Manual", AZUL)
    if estado == "sin_resultados":
        return ("No encontrado", ROJO)
    if estado == "error":
        return ("Error red", ROJO)
    return ("Pendiente", AMBAR)


def construir_fila_cliente_mapa(
    fila: dict[str, Any],
    *,
    puede_editar: bool,
    al_editar_dir: Callable[[dict[str, Any]], None],
    al_geocodificar: Callable[[dict[str, Any]], None],
    al_fijar_coords: Callable[[dict[str, Any]], None],
    interfaz: Any,
) -> ft.Container:
    """Construye una tarjeta compacta para gestionar la ubicación de un cliente."""
    etiqueta, color_badge = _etiqueta_estado(fila)
    codigo = str(fila.get("codigo") or "").strip()
    titulo = f"{fila['nombre']}" + (f"  (#{codigo})" if codigo else "")
    direccion = str(fila.get("direccion") or "").strip() or "Sin dirección registrada"
    p_turno = int(fila.get("pedidos_turno") or 0)
    p_desp = int(fila.get("pedidos_listos_despacho") or 0)

    chips: list[ft.Control] = [
        ft.Container(
            padding=ft.Padding.symmetric(horizontal=8, vertical=2),
            border_radius=999,
            bgcolor=ft.Colors.with_opacity(0.14, color_badge),
            content=ft.Text(etiqueta, size=11, weight=ft.FontWeight.W_600, color=color_badge),
        )
    ]
    if p_desp > 0:
        chips.append(
            ft.Text(f"Listos despacho: {p_desp}", size=11, weight=ft.FontWeight.W_600, color=VERDE)
        )
    if p_turno > 0:
        chips.append(
            ft.Text(f"Turno: {p_turno}", size=11, weight=ft.FontWeight.W_600, color=AMBAR)
        )

    acciones: list[ft.Control] = []
    if puede_editar:
        acciones.append(
            ft.TextButton(
                "Editar dirección",
                icon=ft.Icons.EDIT_LOCATION_ALT,
                on_click=lambda _e, item=fila: al_editar_dir(item),
            )
        )
        if str(fila.get("direccion") or "").strip():
            acciones.append(
                ft.TextButton(
                    "Geocodificar",
                    icon=ft.Icons.MY_LOCATION,
                    on_click=lambda _e, item=fila: al_geocodificar(item),
                )
            )
        acciones.append(
            ft.TextButton(
                "Coords manuales",
                icon=ft.Icons.PIN_DROP,
                on_click=lambda _e, item=fila: al_fijar_coords(item),
            )
        )

    return ft.Container(
        padding=10,
        border_radius=10,
        bgcolor=interfaz.superficie,
        border=ft.Border.all(1, interfaz.borde),
        content=ft.Column(
            spacing=4,
            tight=True,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text(titulo, size=13, weight=ft.FontWeight.BOLD, color=interfaz.texto, expand=True),
                        ft.Row(spacing=8, controls=chips),
                    ],
                ),
                ft.Text(direccion, size=12, color=interfaz.secundario),
                *([ft.Row(spacing=4, wrap=True, controls=acciones)] if acciones else []),
            ],
        ),
    )


__all__ = [
    "abrir_mapa_interactivo_navegador",
    "construir_dialogo_config_mapa",
    "construir_dialogo_coordenadas_manuales",
    "construir_dialogo_editar_direccion",
    "construir_fila_cliente_mapa",
    "construir_kpis_mapa",
    "construir_url_mapa_clientes",
]

"""Subvistas y diálogos auxiliares para el módulo Mapa de Clientes (OpenStreetMap)."""

from __future__ import annotations

import os
from typing import Any, Callable
import urllib.parse
import webbrowser

import flet as ft

from ...integrations.osm_geocoder_service import MapsConfigStore
from ..design import boton_cancelar, boton_primario
from ..theme import ROJO

VERDE = ft.Colors.GREEN_700
AMBAR = ft.Colors.AMBER_700
AZUL = ft.Colors.BLUE_700


def construir_url_mapa_clientes(interfaz: Any) -> str:
    """Construye la URL autenticada `/mapa-clientes?dt=<token>` para el usuario actual."""
    usuario = getattr(interfaz, "usuario_actual", None)
    dt_query = ""
    if usuario is not None:
        from ...api.deps import crear_token_documento

        token = crear_token_documento(usuario, recurso="mapa-clientes")
        dt_query = f"?dt={urllib.parse.quote(token)}"

    if getattr(getattr(interfaz, "page", None), "web", False):
        return f"/mapa-clientes{dt_query}"

    esquema = os.environ.get("STOCKAGENT_SCHEME", "https").strip() or "https"
    puerto = os.environ.get("STOCKAGENT_PORT", "8550").strip() or "8550"
    return f"{esquema}://localhost:{puerto}/mapa-clientes{dt_query}"


def abrir_mapa_interactivo_navegador(interfaz: Any) -> bool:
    """Abre `/mapa-clientes` en una pestaña del navegador usando token efímero `?dt=`."""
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
    try:
        webbrowser.open(url)
        return True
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


def construir_dialogo_editar_direccion(
    interfaz: Any,
    fila: dict[str, Any],
    usuario: str,
    al_guardar: Callable[[], None],
) -> ft.AlertDialog:
    """Subdiálogo para actualizar la dirección de un cliente (invalida coordenadas en caché)."""
    campo_dir = ft.TextField(
        label="Dirección postal (calle, altura, localidad)",
        value=str(fila.get("direccion") or ""),
        autofocus=True,
        width=420,
    )
    msg_err = ft.Text("", size=12, color=ROJO, visible=False)
    dlg: ft.AlertDialog

    def _cerrar(_e: Any = None) -> None:
        dlg.open = False
        interfaz.page.update()

    def _guardar(_e: Any = None) -> None:
        try:
            interfaz.order_store.actualizar_cliente(
                int(fila["id"]),
                str(fila["nombre"]),
                actualizar_pedidos=False,
                usuario=usuario,
                direccion=campo_dir.value or "",
            )
        except Exception as exc:
            msg_err.value = str(exc)
            msg_err.visible = True
            interfaz.page.update()
            return
        dlg.open = False
        interfaz.page.update()
        interfaz.notificar("Dirección actualizada. El cliente quedó listo para re-geocodificar.")
        al_guardar()

    dlg = ft.AlertDialog(
        modal=True,
        title=ft.Text(f"Editar dirección · {fila['nombre']}", size=16, weight=ft.FontWeight.BOLD),
        content=ft.Column(
            tight=True,
            spacing=8,
            controls=[
                ft.Text(
                    "Al modificar la dirección, las coordenadas previas se invalidarán automáticamente.",
                    size=12,
                    color=interfaz.secundario,
                ),
                campo_dir,
                msg_err,
            ],
        ),
        actions=[
            boton_cancelar("Cancelar", _cerrar),
            boton_primario("Guardar", _guardar, icono=ft.Icons.SAVE),
        ],
    )
    return dlg


def construir_dialogo_coordenadas_manuales(
    interfaz: Any,
    fila: dict[str, Any],
    usuario: str,
    al_guardar: Callable[[], None],
) -> ft.AlertDialog:
    """Subdiálogo para fijar latitud y longitud manuales cuando Nominatim no halla la dirección."""
    campo_lat = ft.TextField(
        label="Latitud (ej. -34.603722)",
        value="" if fila.get("lat") is None else str(fila.get("lat")),
        width=200,
    )
    campo_lng = ft.TextField(
        label="Longitud (ej. -58.381592)",
        value="" if fila.get("lng") is None else str(fila.get("lng")),
        width=200,
    )
    msg_err = ft.Text("", size=12, color=ROJO, visible=False)
    dlg: ft.AlertDialog

    def _cerrar(_e: Any = None) -> None:
        dlg.open = False
        interfaz.page.update()

    def _guardar(_e: Any = None) -> None:
        try:
            lat = float((campo_lat.value or "").strip().replace(",", "."))
            lng = float((campo_lng.value or "").strip().replace(",", "."))
            interfaz.order_store.fijar_coordenadas_manuales_cliente(
                int(fila["id"]),
                lat,
                lng,
                usuario=usuario,
            )
        except Exception as exc:
            msg_err.value = str(exc)
            msg_err.visible = True
            interfaz.page.update()
            return
        dlg.open = False
        interfaz.page.update()
        interfaz.notificar(f"Ubicación manual guardada para '{fila['nombre']}'.")
        al_guardar()

    dlg = ft.AlertDialog(
        modal=True,
        title=ft.Text(f"Coordenadas manuales · {fila['nombre']}", size=16, weight=ft.FontWeight.BOLD),
        content=ft.Column(
            tight=True,
            spacing=8,
            controls=[
                ft.Text(
                    "Ingresá latitud y longitud decimales (se validan rangos y se excluye 0,0).",
                    size=12,
                    color=interfaz.secundario,
                ),
                ft.Row(spacing=8, controls=[campo_lat, campo_lng]),
                msg_err,
            ],
        ),
        actions=[
            boton_cancelar("Cancelar", _cerrar),
            boton_primario("Guardar ubicación", _guardar, icono=ft.Icons.PIN_DROP),
        ],
    )
    return dlg


def construir_dialogo_config_mapa(
    interfaz: Any,
    usuario: str,
    al_guardar: Callable[[], None] | None = None,
) -> ft.AlertDialog:
    """Subdiálogo exclusivo de `administrador`/`master` para configurar región y estado del mapa."""
    store_cfg = MapsConfigStore()
    cfg = store_cfg.cargar()
    sw_habilitado = ft.Switch(label="Habilitar geocodificación con OpenStreetMap / Nominatim", value=cfg.habilitado)
    campo_region = ft.TextField(
        label="Región / sesgo geográfico por defecto",
        value=cfg.region_defecto,
        hint_text="Buenos Aires, Argentina",
        width=400,
    )
    campo_pais = ft.TextField(
        label="Código país ISO-2 (ej. ar)",
        value=cfg.country_code,
        width=180,
    )
    msg_err = ft.Text("", size=12, color=ROJO, visible=False)
    dlg: ft.AlertDialog

    def _cerrar(_e: Any = None) -> None:
        dlg.open = False
        interfaz.page.update()

    def _guardar(_e: Any = None) -> None:
        try:
            nuevo = store_cfg.guardar(
                habilitado=bool(sw_habilitado.value),
                region_defecto=campo_region.value or "",
                country_code=campo_pais.value or "",
            )
            order_store = getattr(interfaz, "order_store", None)
            if order_store is not None and hasattr(order_store, "registrar_auditoria"):
                order_store.registrar_auditoria(
                    usuario,
                    "MAPS_CONFIG_ACTUALIZADA",
                    (
                        f"Config Mapa actualizada: habilitado={nuevo.habilitado}, "
                        f"region='{nuevo.region_defecto}', country='{nuevo.country_code}'"
                    ),
                )
        except Exception as exc:
            msg_err.value = str(exc)
            msg_err.visible = True
            interfaz.page.update()
            return
        dlg.open = False
        interfaz.page.update()
        interfaz.notificar("Configuración de Mapa de Clientes guardada.")
        if callable(al_guardar):
            al_guardar()

    dlg = ft.AlertDialog(
        modal=True,
        title=ft.Text("Configurar Mapa de Clientes (OSM)", size=16, weight=ft.FontWeight.BOLD),
        content=ft.Column(
            tight=True,
            spacing=10,
            controls=[
                ft.Text(
                    "Proveedor 100% gratuito sin API Key (OpenStreetMap + Nominatim con caché SQLite).",
                    size=12,
                    color=interfaz.secundario,
                ),
                sw_habilitado,
                campo_region,
                campo_pais,
                msg_err,
            ],
        ),
        actions=[
            boton_cancelar("Cancelar", _cerrar),
            boton_primario("Guardar configuración", _guardar, icono=ft.Icons.SAVE),
        ],
    )
    return dlg

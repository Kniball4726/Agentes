"""Subdiálogos modales del módulo Mapa de Clientes (dirección, coordenadas y config)."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ...integrations.maps_config_store import MapsConfigStore
from ...integrations.osm_geocoder_service import NominatimGeocoder
from ...integrations.osm_routing_service import limpiar_cache_rutas
from ..design import boton_cancelar, boton_primario
from ..theme import ROJO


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
    sw_habilitado = ft.Switch(
        label="Habilitar geocodificación con OpenStreetMap / Nominatim",
        value=cfg.habilitado,
    )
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
    campo_dep_nombre = ft.TextField(
        label="Nombre del depósito (pin origen)",
        value=cfg.deposito_nombre,
        width=400,
    )
    campo_dep_dir = ft.TextField(
        label="Dirección del depósito",
        value=cfg.deposito_direccion,
        hint_text="Pasteur 731, Buenos Aires, Argentina",
        width=400,
    )
    campo_dep_lat = ft.TextField(
        label="Latitud depósito",
        value=str(cfg.deposito_lat),
        width=195,
    )
    campo_dep_lng = ft.TextField(
        label="Longitud depósito",
        value=str(cfg.deposito_lng),
        width=195,
    )
    campo_radio_m = ft.TextField(
        label="Radio geofence entrega (metros, 50–1000)",
        value=str(cfg.radio_entrega_metros),
        width=260,
    )
    sw_geo_dep = ft.Switch(
        label="Ubicar automáticamente la dirección del depósito al guardar",
        value=False,
    )
    msg_err = ft.Text("", size=12, color=ROJO, visible=False)
    dlg: ft.AlertDialog

    def _cerrar(_e: Any = None) -> None:
        dlg.open = False
        interfaz.page.update()

    def _guardar(_e: Any = None) -> None:
        try:
            dep_lat = float((campo_dep_lat.value or "").strip().replace(",", "."))
            dep_lng = float((campo_dep_lng.value or "").strip().replace(",", "."))
            if sw_geo_dep.value and (campo_dep_dir.value or "").strip():
                geo = NominatimGeocoder().geocode(
                    (campo_dep_dir.value or "").strip(),
                    region_defecto=campo_region.value or "",
                    country_code=campo_pais.value or "",
                )
                if geo.estado != "ok" or geo.lat is None or geo.lng is None:
                    raise ValueError(f"No se pudo ubicar el depósito: {geo.mensaje or geo.estado}")
                dep_lat, dep_lng = geo.lat, geo.lng

            radio_m = int((campo_radio_m.value or "").strip())
            nuevo = store_cfg.guardar(
                habilitado=bool(sw_habilitado.value),
                region_defecto=campo_region.value or "",
                country_code=campo_pais.value or "",
                deposito_nombre=campo_dep_nombre.value or "",
                deposito_direccion=campo_dep_dir.value or "",
                deposito_lat=dep_lat,
                deposito_lng=dep_lng,
                radio_entrega_metros=radio_m,
            )
            limpiar_cache_rutas()
            order_store = getattr(interfaz, "order_store", None)
            if order_store is not None and hasattr(order_store, "registrar_auditoria"):
                order_store.registrar_auditoria(
                    usuario,
                    "MAPS_CONFIG_ACTUALIZADA",
                    (
                        f"Config Mapa actualizada: habilitado={nuevo.habilitado}, "
                        f"region='{nuevo.region_defecto}', country='{nuevo.country_code}', "
                        f"deposito='{nuevo.deposito_nombre}' ({nuevo.deposito_direccion}) "
                        f"[{nuevo.deposito_lat:.6f}, {nuevo.deposito_lng:.6f}]"
                    ),
                )
        except Exception as exc:
            msg_err.value = str(exc)
            msg_err.visible = True
            interfaz.page.update()
            return
        dlg.open = False
        interfaz.page.update()
        interfaz.notificar("Configuración de Mapa y Depósito guardada.")
        if callable(al_guardar):
            al_guardar()

    dlg = ft.AlertDialog(
        modal=True,
        title=ft.Text("Configurar Mapa de Clientes (OSM)", size=16, weight=ft.FontWeight.BOLD),
        content=ft.Column(
            tight=True,
            spacing=8,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Text(
                    "Proveedor 100% gratuito sin API Key (OpenStreetMap + Nominatim + OSRM).",
                    size=12,
                    color=interfaz.secundario,
                ),
                sw_habilitado,
                campo_region,
                campo_pais,
                ft.Divider(height=8),
                campo_dep_nombre,
                campo_dep_dir,
                ft.Row(spacing=8, controls=[campo_dep_lat, campo_dep_lng]),
                campo_radio_m,
                sw_geo_dep,
                msg_err,
            ],
        ),
        actions=[
            boton_cancelar("Cancelar", _cerrar),
            boton_primario("Guardar configuración", _guardar, icono=ft.Icons.SAVE),
        ],
    )
    return dlg

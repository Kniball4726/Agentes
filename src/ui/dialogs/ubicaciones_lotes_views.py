"""Componentes visuales y maquetación de pestañas para gestión de ubicaciones y lotes FEFO."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..theme import ROJO

ZONAS_VALIDAS: tuple[str, ...] = ("picking", "pulmon", "pallet", "recepcion", "cuarentena")


def formatear_resumen_stock_sku(snap: dict[str, Any]) -> str:
    """Genera el texto de resumen consolidado de existencias físicas, reservadas y disponibles."""
    return (
        f"Físico: {snap.get('stock_fisico', 0)} u.  ·  "
        f"Reservado: {snap.get('stock_reservado', 0)} u.  ·  "
        f"Disponible neto: {snap.get('stock_disponible', 0)} u."
    )


def construir_item_ubicacion(
    u: dict[str, Any],
    *,
    card_bg: Any,
    card_border: Any,
    texto_color: Any,
) -> ft.Container:
    """Construye la tarjeta visual para una ubicación multi-zona con saldos y capacidades."""
    princ_tag = " · ⭐ PRINCIPAL" if u.get("es_principal") else ""
    cap_tag = f" / máx {u['capacidad_max']}" if int(u.get("capacidad_max", 0)) > 0 else ""
    return ft.Container(
        bgcolor=card_bg,
        border=card_border,
        border_radius=6,
        padding=8,
        content=ft.Row(
            [
                ft.Text(str(u.get("ubicacion", "")), weight=ft.FontWeight.BOLD, size=12),
                ft.Text(f"[{u.get('tipo_zona', '')}{princ_tag}]", size=11, color=ft.Colors.TEAL_300),
                ft.Text(
                    f"Saldo: {u.get('stock', 0)} u.{cap_tag}",
                    size=11,
                    color=texto_color,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
    )


def construir_item_lote(
    lt: dict[str, Any],
    *,
    card_bg: Any,
    card_border: Any,
    secundario_color: Any,
) -> ft.Container:
    """Construye la tarjeta visual para un lote con indicador de vencimiento FEFO."""
    fv = str(lt.get("fecha_vencimiento") or "") or "Sin vencimiento"
    vencido = bool(lt.get("vencido", False))
    color_v = ft.Colors.RED_400 if vencido else ft.Colors.GREEN_400
    return ft.Container(
        bgcolor=card_bg,
        border=card_border,
        border_radius=6,
        padding=8,
        content=ft.Row(
            [
                ft.Text(str(lt.get("lote", "")), weight=ft.FontWeight.BOLD, size=12),
                ft.Text(f"Ubic: {lt.get('ubicacion') or '-'}", size=11, color=secundario_color),
                ft.Text(f"Vto: {fv}", size=11, color=color_v),
                ft.Text(f"{lt.get('stock', 0)} u. ({lt.get('estado', '')})", size=11),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
    )


def construir_formulario_ubicacion(
    campo_ubic: ft.TextField,
    campo_zona: ft.Dropdown,
    campo_ubic_stock: ft.TextField,
    campo_ubic_cap: ft.TextField,
    chk_principal: ft.Checkbox,
    on_guardar: Callable[[Any], None],
) -> ft.Row:
    """Construye la fila de controles para registrar o actualizar una ubicación física."""
    return ft.Row(
        [
            campo_ubic,
            campo_zona,
            campo_ubic_stock,
            campo_ubic_cap,
            chk_principal,
            ft.Button("Guardar Ubic.", on_click=on_guardar, bgcolor=ROJO, color=ft.Colors.WHITE),
        ],
        spacing=6,
        wrap=True,
    )


def construir_formulario_transferencia(
    campo_origen: ft.Dropdown,
    campo_destino: ft.TextField,
    campo_dest_zona: ft.Dropdown,
    campo_transf_cant: ft.TextField,
    on_transferir: Callable[[Any], None],
) -> ft.Row:
    """Construye la fila de controles para traslados internos de mercadería."""
    return ft.Row(
        [
            campo_origen,
            campo_destino,
            campo_dest_zona,
            campo_transf_cant,
            ft.Button("Transferir", on_click=on_transferir),
        ],
        spacing=6,
        wrap=True,
    )


def construir_formulario_lote(
    campo_lote: ft.TextField,
    campo_lote_cant: ft.TextField,
    campo_lote_fv: ft.TextField,
    campo_lote_ubic: ft.TextField,
    on_guardar: Callable[[Any], None],
) -> ft.Row:
    """Construye la fila de controles para alta y ajuste de lotes FEFO."""
    return ft.Row(
        [
            campo_lote,
            campo_lote_cant,
            campo_lote_fv,
            campo_lote_ubic,
            ft.Button("Registrar Lote", on_click=on_guardar, bgcolor=ROJO, color=ft.Colors.WHITE),
        ],
        spacing=6,
        wrap=True,
    )


def construir_tabs_sku(
    lista_ubicaciones: ft.ListView,
    lista_lotes: ft.ListView,
    form_ubicacion: ft.Row,
    form_transferencia: ft.Row,
    form_lote: ft.Row,
    borde_color: Any,
) -> ft.Tabs:
    """Construye el control de pestañas con vistas divididas de ubicaciones y lotes FEFO."""
    return ft.Tabs(
        length=2,
        expand=True,
        content=ft.Column(
            expand=True,
            controls=[
                ft.TabBar(
                    tabs=[
                        ft.Tab(label="Ubicaciones y Traslados", icon=ft.Icons.WAREHOUSE_OUTLINED),
                        ft.Tab(label="Lotes FEFO", icon=ft.Icons.CALENDAR_MONTH_OUTLINED),
                    ]
                ),
                ft.TabBarView(
                    expand=True,
                    controls=[
                        ft.Column(
                            [
                                lista_ubicaciones,
                                ft.Divider(height=6, color=borde_color),
                                ft.Text("Asignar / actualizar ubicación", size=11, weight=ft.FontWeight.BOLD),
                                form_ubicacion,
                                ft.Text("Transferir existencias entre ubicaciones", size=11, weight=ft.FontWeight.BOLD),
                                form_transferencia,
                            ],
                            spacing=6,
                            scroll=ft.ScrollMode.ADAPTIVE,
                        ),
                        ft.Column(
                            [
                                lista_lotes,
                                ft.Divider(height=6, color=borde_color),
                                ft.Text("Alta / actualización de lote FEFO", size=11, weight=ft.FontWeight.BOLD),
                                form_lote,
                            ],
                            spacing=6,
                            scroll=ft.ScrollMode.ADAPTIVE,
                        ),
                    ],
                ),
            ],
        ),
    )


__all__ = [
    "ZONAS_VALIDAS",
    "formatear_resumen_stock_sku",
    "construir_item_ubicacion",
    "construir_item_lote",
    "construir_formulario_ubicacion",
    "construir_formulario_transferencia",
    "construir_formulario_lote",
    "construir_tabs_sku",
]

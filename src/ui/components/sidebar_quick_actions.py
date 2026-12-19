"""Accesos rápidos estilo Syncfusion sujetos a la escala estándar (`lg` Hero · `md` Estándar)."""

from __future__ import annotations

from typing import Any, Callable
import flet as ft

from ..dialogs.dlg_movimientos_rapidos import (
    mostrar_dialogo_ingreso_rapido,
    mostrar_dialogo_salida_rapida,
)
from ..theme import ROJO
from .sidebar_button_styles import (
    boton_primario_sidebar_sync,
    boton_secundario_sidebar_sync,
    grupo_botones_sidebar_sync,
)


def _segmentos_entrada_salida(interfaz: Any) -> list[dict[str, Any]]:
    return [
        {
            "texto": "Entrada",
            "icono": ft.Icons.ADD_CIRCLE_OUTLINE,
            "color_icono": ft.Colors.GREEN_500,
            "tooltip": "⚡ Entrada Rápida express por escaneo (Devolución, Mov. Interno…)",
            "on_click": lambda _: mostrar_dialogo_ingreso_rapido(interfaz),
        },
        {
            "texto": "Salida",
            "icono": ft.Icons.REMOVE_CIRCLE_OUTLINE,
            "color_icono": ft.Colors.AMBER_600,
            "tooltip": "⚡ Salida Rápida express por escaneo (Rotura, Merma, Muestras…)",
            "on_click": lambda _: mostrar_dialogo_salida_rapida(interfaz),
        },
    ]


def _construir_accesos_master(interfaz: Any) -> list[ft.Control]:
    grupo_seg = grupo_botones_sidebar_sync(
        interfaz,
        [
            {
                "texto": "Usuarios",
                "icono": ft.Icons.MANAGE_ACCOUNTS,
                "color_icono": ft.Colors.BLUE_500,
                "tooltip": "⚡ Gestión y control de cuentas IAM",
                "on_click": lambda _: interfaz.mostrar_gestion_usuarios(),
            },
            {
                "texto": "Auditoría",
                "icono": ft.Icons.SECURITY,
                "color_icono": ROJO,
                "tooltip": "⚡ Registro de eventos y trazabilidad forense",
                "on_click": lambda _: interfaz.mostrar_registro_auditoria(),
            },
        ],
    )
    btn_env = boton_secundario_sidebar_sync(
        texto="Ambientes (Prod / QA)",
        icono=ft.Icons.TUNE,
        color_acento=ft.Colors.AMBER_500,
        tooltip="⚡ Cambiar entre Producción y QA / Pruebas",
        on_click=lambda _: interfaz.mostrar_gestion_ambientes(),
        interfaz=interfaz,
    )
    return [grupo_seg, ft.Row([btn_env])]


def _construir_accesos_operador(interfaz: Any) -> list[ft.Control]:
    btn_pedido = boton_primario_sidebar_sync(
        texto="Cargar Pedido",
        icono=ft.Icons.POST_ADD,
        tamano="lg",
        destacado=True,
        tooltip="⚡ Cargar y escanear remito / armar nuevo pedido (Proceso Principal)",
        on_click=lambda _: interfaz.mostrar_crear_pedido(),
        interfaz=interfaz,
    )
    btn_etiqueta = boton_primario_sidebar_sync(
        texto="Crear Etiqueta",
        icono=ft.Icons.QR_CODE_2,
        tamano="md",
        tooltip="⚡ Crear etiquetas A4 o térmicas con contenido por caja y código QR grande",
        on_click=lambda _: interfaz.mostrar_creador_etiquetas(),
        interfaz=interfaz,
    )
    grupo_stock = grupo_botones_sidebar_sync(interfaz, _segmentos_entrada_salida(interfaz))
    return [
        ft.Row([btn_pedido]),
        ft.Row([btn_etiqueta]),
        grupo_stock,
    ]


def _construir_accesos_picker(interfaz: Any) -> list[ft.Control]:
    btn_ml = boton_primario_sidebar_sync(
        texto="Descontar ML",
        icono=ft.Icons.STOREFRONT,
        tamano="lg",
        destacado=True,
        tooltip="⚡ Descontar y escanear etiquetas de Mercado Libre",
        on_click=lambda _: interfaz.mostrar_descuento_mercado_libre(),
        interfaz=interfaz,
    )
    btn_full = boton_secundario_sidebar_sync(
        texto="Full",
        icono=ft.Icons.LOCAL_SHIPPING,
        color_acento=ft.Colors.AMBER_500,
        tooltip="⚡ Preparación guiada de Mercado Envíos Full (escaneo y validación en tiempo real)",
        on_click=lambda _: interfaz.mostrar_picking_guiado_full(),
        interfaz=interfaz,
    )
    btn_fabrica = boton_secundario_sidebar_sync(
        texto="Ingreso de Fábrica",
        icono=ft.Icons.INVENTORY_2,
        color_acento=ft.Colors.GREEN_500,
        tooltip="⚡ Control de recepción de fábrica por escaneo (validación en tiempo real)",
        on_click=lambda _: interfaz.mostrar_control_ingreso_fabrica(),
        interfaz=interfaz,
    )
    return [
        ft.Row([btn_ml]),
        ft.Row([btn_full]),
        ft.Row([btn_fabrica]),
        grupo_botones_sidebar_sync(interfaz, _segmentos_entrada_salida(interfaz)),
    ]


def _construir_accesos_admin(interfaz: Any) -> list[ft.Control]:
    def _opt(nombre_metodo: str) -> Callable[[Any], None]:
        return lambda _: getattr(interfaz, nombre_metodo)() if hasattr(interfaz, nombre_metodo) else None

    btn_inventario = boton_primario_sidebar_sync(
        texto="Gestionar inventario",
        icono=ft.Icons.INVENTORY,
        tamano="lg",
        destacado=True,
        tooltip="⚡ Consulta interactiva de existencias y niveles de stock en tiempo real",
        on_click=_opt("mostrar_ver_stock"),
        interfaz=interfaz,
    )
    btn_etiqueta = boton_primario_sidebar_sync(
        texto="Crear Etiqueta",
        icono=ft.Icons.QR_CODE_2,
        tamano="md",
        tooltip="⚡ Crear etiquetas A4 o térmicas con contenido por caja y código QR grande",
        on_click=_opt("mostrar_creador_etiquetas"),
        interfaz=interfaz,
    )
    grupo_stock = grupo_botones_sidebar_sync(interfaz, _segmentos_entrada_salida(interfaz))
    return [
        ft.Row([btn_inventario]),
        ft.Row([btn_etiqueta]),
        grupo_stock,
    ]


def construir_acceso_rapido_sidebar(interfaz: Any, rol: str) -> ft.Control | None:
    """Devuelve la botonera de acceso rápido acorde al rol activo o None si no aplica."""
    if rol == "logistica":
        btn_reparto = boton_primario_sidebar_sync(
            texto="Asignar Reparto",
            icono=ft.Icons.DELIVERY_DINING,
            tamano="lg",
            destacado=True,
            tooltip="⚡ Asignar y reasignar pedidos Domicilio / Transporte a cadetes",
            on_click=lambda _: getattr(interfaz, "mostrar_asignacion_reparto", lambda *_a: None)(),
            interfaz=interfaz,
        )
        btn_mapa = boton_secundario_sidebar_sync(
            texto="Mapa de Clientes",
            icono=ft.Icons.MAP,
            color_acento=ft.Colors.BLUE_500,
            tooltip="⚡ Abrir Mapa con GPS en vivo de cadetes y edición de direcciones",
            on_click=lambda _: getattr(interfaz, "mostrar_mapa_clientes", lambda *_a: None)(),
            interfaz=interfaz,
        )
        return ft.Column([ft.Row([btn_reparto]), ft.Row([btn_mapa])], spacing=6, tight=True)
    if rol == "cadete":
        btn_entregas = boton_primario_sidebar_sync(
            texto="Mis Entregas",
            icono=ft.Icons.DELIVERY_DINING,
            tamano="lg",
            destacado=True,
            tooltip="⚡ Ver tus entregas asignadas y aceptar pedidos por QR",
            on_click=lambda _: getattr(interfaz, "mostrar_mis_entregas_cadete", lambda *_a: None)(),
            interfaz=interfaz,
        )
        btn_mapa = boton_secundario_sidebar_sync(
            texto="Mapa de Reparto",
            icono=ft.Icons.MAP,
            color_acento=ft.Colors.BLUE_500,
            tooltip="⚡ Abrir Mapa de Reparto con GPS y geofencing de entrega",
            on_click=lambda _: getattr(interfaz, "mostrar_mapa_clientes", lambda *_a: None)(),
            interfaz=interfaz,
        )
        return ft.Column([ft.Row([btn_entregas]), ft.Row([btn_mapa])], spacing=6, tight=True)
    if rol == "despachador":
        btn_despacho = boton_primario_sidebar_sync(
            texto="Despacho",
            icono=ft.Icons.QR_CODE_SCANNER,
            tamano="lg",
            destacado=True,
            tooltip="⚡ Abrir módulo de Despacho (Pistola QR / Manual)",
            on_click=lambda _: interfaz.mostrar_modulo_despacho(),
            interfaz=interfaz,
        )
        return ft.Column([ft.Row([btn_despacho])], spacing=6, tight=True)
    if rol not in ("operador", "administrador", "picker", "master"):
        return None
    if rol == "master":
        return ft.Column(_construir_accesos_master(interfaz), spacing=6, tight=True)
    if rol == "operador":
        filas = _construir_accesos_operador(interfaz)
    elif rol == "picker":
        filas = _construir_accesos_picker(interfaz)
    else:
        filas = _construir_accesos_admin(interfaz)
    return ft.Column(filas, spacing=6, tight=True)

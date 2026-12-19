"""Construcción de la barra superior horizontal de navegación estilo Syncfusion para StockAgent."""

from pathlib import Path
from typing import Any, Callable
import flet as ft

from ..design import tamano_boton
from ..dialogs.dlg_movimientos_rapidos import (
    mostrar_dialogo_ingreso_rapido,
    mostrar_dialogo_salida_rapida,
)
from ..help import envolver_accion_con_ayuda
from ..theme import FUENTE_MENU, FUENTE_MENU_BOLD, FUENTE_MENU_SEMIBOLD, ROJO, estilo_texto_menu
from .sidebar_button_styles import (
    boton_outline_salir_sync,
    chip_pendiente_sidebar_sync,
    color_categoria_sidebar,
    grupo_horizontal_sync,
    pildora_horizontal_sync,
)
from .sidebar_sections import (
    _crear_boton_cierre_jornada,
    obtener_secciones_rol,
    verificar_pendientes_categoria,
)


def _construir_accesos_horizontales_por_rol(interfaz: Any, rol: str) -> list[ft.Control]:
    """Construye los botones rápidos horizontales (Primary + ButtonGroup) con paridad vertical."""
    if rol == "logistica":
        return [
            pildora_horizontal_sync(
                texto="Asignar Reparto",
                icono=ft.Icons.DELIVERY_DINING,
                color_icono=ft.Colors.WHITE,
                color_texto=ft.Colors.WHITE,
                bgcolor=ROJO,
                tooltip="⚡ Asignar, reasignar y supervisar pedidos Domicilio / Transporte",
                on_click=lambda _: getattr(interfaz, "mostrar_asignacion_reparto", lambda *_a: None)(),
                interfaz=interfaz,
            ),
            pildora_horizontal_sync(
                texto="Mapa GPS",
                icono=ft.Icons.MAP,
                color_icono=ft.Colors.WHITE,
                color_texto=ft.Colors.WHITE,
                bgcolor=ROJO,
                tooltip="⚡ Mapa de Clientes con GPS en vivo de cadetes y edición de direcciones",
                on_click=lambda _: getattr(interfaz, "mostrar_mapa_clientes", lambda *_a: None)(),
                interfaz=interfaz,
            ),
            ft.VerticalDivider(width=8, color=interfaz.borde),
        ]

    if rol == "cadete":
        return [
            pildora_horizontal_sync(
                texto="Mis Entregas",
                icono=ft.Icons.DELIVERY_DINING,
                color_icono=ft.Colors.WHITE,
                color_texto=ft.Colors.WHITE,
                bgcolor=ROJO,
                tooltip="⚡ Ver tus entregas asignadas y aceptar pedidos por QR",
                on_click=lambda _: getattr(interfaz, "mostrar_mis_entregas_cadete", lambda *_a: None)(),
                interfaz=interfaz,
            ),
            pildora_horizontal_sync(
                texto="Mapa GPS",
                icono=ft.Icons.MAP,
                color_icono=ft.Colors.WHITE,
                color_texto=ft.Colors.WHITE,
                bgcolor=ROJO,
                tooltip="⚡ Abrir Mapa de Reparto con GPS y confirmación por cercanía",
                on_click=lambda _: getattr(interfaz, "mostrar_mapa_clientes", lambda *_a: None)(),
                interfaz=interfaz,
            ),
            ft.VerticalDivider(width=8, color=interfaz.borde),
        ]

    if rol == "despachador":
        return [
            pildora_horizontal_sync(
                texto="Despacho",
                icono=ft.Icons.QR_CODE_SCANNER,
                color_icono=ft.Colors.WHITE,
                color_texto=ft.Colors.WHITE,
                bgcolor=ROJO,
                tooltip="⚡ Abrir módulo Despacho (Pistola QR / Manual)",
                on_click=lambda _: interfaz.mostrar_modulo_despacho(),
                interfaz=interfaz,
            ),
            ft.VerticalDivider(width=8, color=interfaz.borde),
        ]

    if rol == "master":
        grupo_m = grupo_horizontal_sync(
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
        return [grupo_m, ft.VerticalDivider(width=8, color=interfaz.borde)]

    if rol not in ("operador", "administrador", "picker"):
        return []

    grupo_es = grupo_horizontal_sync(
        interfaz,
        [
            {
                "texto": "Entrada",
                "icono": ft.Icons.ADD_CIRCLE_OUTLINE,
                "color_icono": ft.Colors.GREEN_500,
                "tooltip": "⚡ Entrada Rápida express (Devolución, Mov. Interno…)",
                "on_click": lambda _: mostrar_dialogo_ingreso_rapido(interfaz),
            },
            {
                "texto": "Salida",
                "icono": ft.Icons.REMOVE_CIRCLE_OUTLINE,
                "color_icono": ft.Colors.AMBER_600,
                "tooltip": "⚡ Salida Rápida express (Rotura, Merma, Bajas…)",
                "on_click": lambda _: mostrar_dialogo_salida_rapida(interfaz),
            },
        ],
    )

    botones_h: list[ft.Control] = []
    if rol == "operador":
        botones_h.extend([
            pildora_horizontal_sync(
                texto="Cargar Pedido",
                icono=ft.Icons.POST_ADD,
                color_icono=ft.Colors.WHITE,
                color_texto=ft.Colors.WHITE,
                bgcolor=ROJO,
                tooltip="⚡ Cargar / Armar Pedido (Proceso Principal)",
                on_click=lambda _: interfaz.mostrar_crear_pedido(),
                interfaz=interfaz,
            ),
            pildora_horizontal_sync(
                texto="Crear Etiqueta",
                icono=ft.Icons.QR_CODE_2,
                color_icono=ft.Colors.WHITE,
                color_texto=ft.Colors.WHITE,
                bgcolor=ROJO,
                tooltip="⚡ Crear etiquetas A4 o térmicas con contenido por caja y QR grande",
                on_click=lambda _: interfaz.mostrar_creador_etiquetas(),
                interfaz=interfaz,
            ),
            grupo_es,
        ])
    elif rol == "picker":
        botones_h.extend([
            pildora_horizontal_sync(
                texto="Descontar ML",
                icono=ft.Icons.STOREFRONT,
                color_icono=ft.Colors.WHITE,
                color_texto=ft.Colors.WHITE,
                bgcolor=ROJO,
                tooltip="⚡ Descontar Mercado Libre",
                on_click=lambda _: interfaz.mostrar_descuento_mercado_libre(),
                interfaz=interfaz,
            ),
            pildora_horizontal_sync(
                texto="Full",
                icono=ft.Icons.LOCAL_SHIPPING,
                color_icono=ft.Colors.WHITE,
                color_texto=ft.Colors.WHITE,
                bgcolor=ROJO,
                tooltip="⚡ Preparar Mercado Envíos Full",
                on_click=lambda _: interfaz.mostrar_picking_guiado_full(),
                interfaz=interfaz,
            ),
            grupo_es,
        ])
    elif rol == "administrador":
        def _opt(nombre_metodo: str) -> Callable[[Any], None]:
            return lambda _: getattr(interfaz, nombre_metodo)() if hasattr(interfaz, nombre_metodo) else None

        botones_h.extend([
            pildora_horizontal_sync(
                texto="Gestionar inventario",
                icono=ft.Icons.INVENTORY,
                color_icono=ft.Colors.WHITE,
                color_texto=ft.Colors.WHITE,
                bgcolor=ROJO,
                tooltip="⚡ Consulta de existencias e inventario en tiempo real",
                on_click=_opt("mostrar_ver_stock"),
                interfaz=interfaz,
            ),
            pildora_horizontal_sync(
                texto="Crear Etiqueta",
                icono=ft.Icons.QR_CODE_2,
                color_icono=ft.Colors.WHITE,
                color_texto=ft.Colors.WHITE,
                bgcolor=ROJO,
                tooltip="⚡ Crear etiquetas A4 o térmicas con contenido por caja y QR grande",
                on_click=_opt("mostrar_creador_etiquetas"),
                interfaz=interfaz,
            ),
            grupo_es,
        ])

    botones_h.append(ft.VerticalDivider(width=8, color=interfaz.borde))
    return botones_h


def construir_sidebar_horizontal_controls(interfaz: Any) -> list[ft.Control]:
    """Genera los controles de la barra horizontal con menús desplegables e íconos semánticos."""
    if interfaz.usuario_actual is None:
        raise ValueError("No hay un usuario autenticado para construir la barra de navegación.")
    logo_path = Path(__file__).resolve().parent.parent.parent / "img" / "ultratech.png"
    logo_bytes = logo_path.read_bytes() if logo_path.exists() else b""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))

    secciones = obtener_secciones_rol(interfaz)
    rol = interfaz.usuario_actual.role

    conteo_cierre = 0
    if hasattr(interfaz, "order_store") and interfaz.order_store:
        try:
            conteo_dict = interfaz.order_store.contar_pedidos_pendientes_cierre_por_tipo()
            conteo_cierre = int(conteo_dict.get("total", 0))
        except Exception:
            conteo_cierre = 0

    menu_bar_controls: list[ft.Control] = []
    estilo_item_menu = ft.ButtonStyle(text_style=estilo_texto_menu())
    estilo_submenu = ft.ButtonStyle(text_style=estilo_texto_menu("semibold"))

    for sec in secciones:
        color_cat = color_categoria_sidebar(sec.titulo, es_oscuro)
        menu_items: list[ft.Control] = []
        for texto, icono, accion in sec.items:
            etiqueta_item = (
                f"Cierre de Jornada ({conteo_cierre})" if conteo_cierre > 0 else "Cierre de Jornada"
            ) if (sec.es_control_cierre and texto == "Cierre de Jornada") else texto
            menu_items.append(
                ft.MenuItemButton(
                    leading=ft.Icon(icono, size=16, color=color_cat),
                    content=ft.Text(etiqueta_item, font_family=FUENTE_MENU),
                    style=estilo_item_menu,
                    on_click=envolver_accion_con_ayuda(interfaz, texto, accion),
                )
            )

        tiene_pendientes_h, tooltip_h = verificar_pendientes_categoria(interfaz, sec.titulo)
        punto_rojo_h = chip_pendiente_sidebar_sync(tooltip_h, tiene_pendientes_h)
        if not isinstance(getattr(interfaz, "puntos_pendientes_horizontal", None), dict):
            interfaz.puntos_pendientes_horizontal = {}
        if isinstance(interfaz.puntos_pendientes_horizontal, dict):
            interfaz.puntos_pendientes_horizontal[sec.titulo] = punto_rojo_h

        if sec.es_control_cierre:
            interfaz.badge_h_seccion_cierre = punto_rojo_h

        header_content = ft.Row(
            [
                ft.Text(
                    sec.titulo,
                    size=12,
                    weight=ft.FontWeight.W_600,
                    font_family=FUENTE_MENU_SEMIBOLD,
                ),
                punto_rojo_h,
            ],
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        header_content.value = sec.titulo

        menu_bar_controls.append(
            ft.SubmenuButton(
                content=header_content,
                leading=ft.Icon(sec.icono, size=16, color=color_cat),
                style=estilo_submenu,
                controls=menu_items,
            )
        )

    menu_bar = ft.MenuBar(
        style=ft.MenuStyle(
            bgcolor=ft.Colors.TRANSPARENT,
            elevation=0,
            padding=ft.Padding.symmetric(horizontal=4, vertical=2),
        ),
        controls=menu_bar_controls,
    )

    controls: list[ft.Control] = [
        ft.Row(
            [
                ft.Container(
                    width=28,
                    height=28,
                    border_radius=8,
                    bgcolor=ft.Colors.GREY_900 if es_oscuro else ft.Colors.RED_50,
                    border=ft.Border.all(
                        1,
                        ft.Colors.with_opacity(0.18, ft.Colors.WHITE) if es_oscuro else ft.Colors.RED_100,
                    ),
                    alignment=ft.Alignment.CENTER,
                    content=ft.Image(src=logo_bytes, width=28, height=28, fit=ft.BoxFit.CONTAIN),
                ),
                ft.Text(
                    "StockAgent",
                    size=14,
                    weight=ft.FontWeight.BOLD,
                    color=interfaz.texto,
                    font_family=FUENTE_MENU_BOLD,
                ),
                ft.Container(
                    content=ft.Text(
                        f"{rol}".upper(),
                        size=9,
                        weight=ft.FontWeight.BOLD,
                        color=ft.Colors.WHITE,
                        font_family=FUENTE_MENU_BOLD,
                    ),
                    bgcolor=ROJO,
                    padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                    border_radius=4,
                ),
            ],
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        ft.VerticalDivider(width=16, color=interfaz.borde),
        ft.IconButton(
            icon=ft.Icons.SEARCH,
            icon_size=18,
            icon_color=interfaz.secundario,
            tooltip="Búsqueda rápida (Ctrl + K / F2)",
            on_click=lambda _: interfaz.mostrar_command_palette(),
        ),
        ft.VerticalDivider(width=8, color=interfaz.borde),
    ]

    controls.extend(_construir_accesos_horizontales_por_rol(interfaz, rol))
    controls.append(menu_bar)

    if rol == "operador":
        btn_cierre_directo = _crear_boton_cierre_jornada(interfaz, ancho=None)
        btn_cierre_directo.height = tamano_boton("sm").height
        controls.extend([
            ft.VerticalDivider(width=12, color=interfaz.borde),
            btn_cierre_directo,
        ])

    btn_salir_h = boton_outline_salir_sync(interfaz, ancho=None, tamano="sm")
    controls.extend([
        ft.VerticalDivider(width=12, color=interfaz.borde),
        btn_salir_h,
    ])
    return controls

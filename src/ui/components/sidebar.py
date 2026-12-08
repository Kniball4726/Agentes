"""Panel de navegación lateral (Sidebar) interactivo para StockAgent."""

from pathlib import Path
from typing import Any, Callable
import flet as ft

from ..help import envolver_accion_con_ayuda, obtener_tooltip_boton
from ..theme import FUENTE_MENU, FUENTE_MENU_BOLD, ROJO, estilo_boton_menu_sidebar
from ..user_preferences import (
    guardar_preferencia_usuario,
    obtener_preferencias_usuario,
)
from .sidebar_sections import (
    SeccionMenu,
    obtener_secciones_rol,
    _obtener_seccion_predeterminada,
    verificar_pendientes_categoria,
    actualizar_puntos_pendientes_sidebar,
    _crear_boton_cierre_jornada,
)
from .sidebar_horizontal import construir_sidebar_horizontal_controls
from .sidebar_quick_actions import construir_acceso_rapido_sidebar


def _crear_boton_salir_sidebar(interfaz: Any) -> ft.OutlinedButton:
    """Construye el botón 'Salir' visible en el pie del menú lateral para todos los roles."""
    def _al_salir(evento: Any) -> None:
        cerrar_drawer = getattr(interfaz, "cerrar_drawer_si_movil", None)
        if callable(cerrar_drawer):
            cerrar_drawer()
        interfaz.cerrar_sesion(evento)

    return ft.OutlinedButton(
        content="Salir",
        icon=ft.Icons.LOGOUT,
        width=218,
        height=44 if getattr(interfaz, "es_pantalla_movil", False) else 38,
        tooltip="Cerrar sesión y volver al inicio de sesión",
        style=ft.ButtonStyle(
            color=ROJO,
            icon_color=ROJO,
            side=ft.BorderSide(1, ft.Colors.with_opacity(0.45, ROJO)),
            shape=ft.RoundedRectangleBorder(radius=8),
            overlay_color=ft.Colors.with_opacity(0.08, ROJO),
        ),
        on_click=_al_salir,
    )


def construir_sidebar_controls(interfaz: Any) -> list[ft.Control]:
    """Genera la lista de controles para el panel lateral organizados en menús desplegables tipo acordeón."""
    if interfaz.usuario_actual is None:
        raise ValueError("No hay un usuario autenticado para construir el menú lateral.")
    logo_path = Path(__file__).resolve().parent.parent.parent / "img" / "ultratech.png"
    logo_bytes = logo_path.read_bytes() if logo_path.exists() else b""

    controls: list[ft.Control] = [
        ft.Row(
            [
                ft.Container(
                    width=42,
                    height=42,
                    border_radius=12,
                    bgcolor=ft.Colors.GREY_900 if interfaz.modo_oscuro else ft.Colors.RED_50,
                    border=ft.Border.all(
                        1,
                        ft.Colors.with_opacity(0.18, ft.Colors.WHITE) if interfaz.modo_oscuro else ft.Colors.RED_100,
                    ),
                    alignment=ft.Alignment.CENTER,
                    content=ft.Image(
                        src=logo_bytes,
                        width=42,
                        height=42,
                        fit=ft.BoxFit.CONTAIN,
                    ),
                ),
                ft.Column(
                    [
                        ft.Text(
                            "StockAgent",
                            size=18,
                            weight=ft.FontWeight.BOLD,
                            color=interfaz.texto,
                            font_family=FUENTE_MENU_BOLD,
                        ),
                        ft.Text(
                            "Panel de control",
                            size=11,
                            color=interfaz.secundario,
                            font_family=FUENTE_MENU,
                        ),
                    ],
                    spacing=2,
                ),
            ],
            spacing=10,
        ),
        ft.Text(
            f"{interfaz.usuario_actual.nombre_identificador} · {interfaz.usuario_actual.role}",
            size=11,
            color=interfaz.secundario,
            font_family=FUENTE_MENU,
        ),
        ft.Divider(height=16, color=interfaz.borde),
        ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.SEARCH, size=15, color=ROJO),
                    ft.Text(
                        "Buscar módulo...",
                        size=11,
                        color=interfaz.secundario,
                        expand=True,
                        font_family=FUENTE_MENU,
                    ),
                    ft.Container(
                        content=ft.Text(
                            "F2",
                            size=9,
                            weight=ft.FontWeight.BOLD,
                            color=interfaz.secundario,
                            font_family=FUENTE_MENU_BOLD,
                        ),
                        padding=ft.Padding.symmetric(horizontal=4, vertical=1),
                        border=ft.Border.all(1, ft.Colors.with_opacity(0.25, interfaz.borde)),
                        border_radius=4,
                    ),
                ],
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(horizontal=10, vertical=7),
            border_radius=8,
            border=ft.Border.all(1, ft.Colors.with_opacity(0.3, interfaz.borde)),
            bgcolor=ft.Colors.with_opacity(0.04, interfaz.texto),
            tooltip="Búsqueda Rápida Universal (Ctrl + K o F2)",
            on_click=lambda _: interfaz.mostrar_command_palette(),
            ink=True,
        ),
        ft.Container(height=4),
    ]

    secciones = obtener_secciones_rol(interfaz)
    username = interfaz.usuario_actual.username
    rol = interfaz.usuario_actual.role

    bloque_acceso_rapido = construir_acceso_rapido_sidebar(interfaz, rol)
    if bloque_acceso_rapido is not None:
        controls.append(bloque_acceso_rapido)
        controls.append(ft.Container(height=4))

    prefs = obtener_preferencias_usuario(username)
    seccion_abierta_pref = prefs.get("seccion_abierta")
    seccion_por_defecto = _obtener_seccion_predeterminada(rol)

    # Si el usuario tiene una sección preferida guardada, abrir esa; si no, abrir la predeterminada del rol
    seccion_a_abrir = seccion_abierta_pref if seccion_abierta_pref is not None else seccion_por_defecto

    lista_tiles: list[ft.ExpansionTile] = []

    def _crear_callback_acordeon(tile_obj: ft.ExpansionTile, nombre_sec: str) -> Callable[[Any], None]:
        def al_cambiar(e: Any) -> None:
            esta_abierto = str(e.data).lower() in ("true", "1")
            if esta_abierto:
                for t in lista_tiles:
                    if t is not tile_obj:
                        t.expanded = False
                guardar_preferencia_usuario(username, "seccion_abierta", nombre_sec)
            else:
                guardar_preferencia_usuario(username, "seccion_abierta", "")
            if hasattr(interfaz, "page") and interfaz.page:
                try:
                    interfaz.page.update()
                except Exception:
                    pass
        return al_cambiar

    for sec in secciones:
        esta_expandido = (sec.titulo == seccion_a_abrir)
        sec_buttons: list[ft.Control] = []

        for texto, icono, accion in sec.items:
            if sec.es_control_cierre and texto == "Cierre de Jornada":
                sec_buttons.append(_crear_boton_cierre_jornada(interfaz, ancho=218))
            else:
                accion_envuelta = envolver_accion_con_ayuda(interfaz, texto, accion)
                btn = interfaz.boton(texto, icono, accion_envuelta)
                btn.icon = None
                btn.bgcolor = ft.Colors.TRANSPARENT
                btn.color = interfaz.texto
                btn.elevation = 0
                btn.height = 44 if getattr(interfaz, "es_pantalla_movil", False) else 36
                btn.style = estilo_boton_menu_sidebar(interfaz.texto)
                tooltip_ayuda = obtener_tooltip_boton(texto, rol)
                if tooltip_ayuda and not getattr(btn, "tooltip", None):
                    btn.tooltip = tooltip_ayuda
                sec_buttons.append(btn)

        # Encabezado del título con punto rojo indicador si hay pendientes
        tiene_pendientes, tooltip_pendientes = verificar_pendientes_categoria(interfaz, sec.titulo)
        punto_rojo = ft.Container(
            width=7,
            height=7,
            border_radius=4,
            bgcolor=ROJO,
            tooltip=tooltip_pendientes if tiene_pendientes else None,
            visible=tiene_pendientes,
        )
        if not isinstance(getattr(interfaz, "puntos_pendientes_sidebar", None), dict):
            interfaz.puntos_pendientes_sidebar = {}
        if isinstance(interfaz.puntos_pendientes_sidebar, dict):
            interfaz.puntos_pendientes_sidebar[sec.titulo] = punto_rojo

        if sec.es_control_cierre:
            interfaz.badge_seccion_cierre = punto_rojo

        titulo_tile = ft.Row(
            [
                ft.Text(
                    sec.titulo,
                    size=11,
                    weight=ft.FontWeight.BOLD,
                    color=interfaz.texto,
                    font_family=FUENTE_MENU_BOLD,
                ),
                punto_rojo,
            ],
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        titulo_tile.value = sec.titulo

        tile = ft.ExpansionTile(
            title=titulo_tile,
            leading=ft.Icon(sec.icono, size=18, color=ROJO),
            controls=sec_buttons,
            controls_padding=ft.Padding.only(left=2, right=2, top=4, bottom=6),
            tile_padding=ft.Padding.symmetric(horizontal=4, vertical=0),
            maintain_state=True,
            expanded=esta_expandido,
            dense=True,
            shape=ft.RoundedRectangleBorder(radius=8, side=ft.BorderSide(0, ft.Colors.TRANSPARENT)),
            collapsed_shape=ft.RoundedRectangleBorder(radius=8, side=ft.BorderSide(0, ft.Colors.TRANSPARENT)),
        )
        tile.on_change = _crear_callback_acordeon(tile, sec.titulo)
        lista_tiles.append(tile)
        controls.append(tile)

    controls.extend(
        [
            ft.Divider(height=14, color=interfaz.borde),
            _crear_boton_salir_sidebar(interfaz),
            ft.Container(height=6),
            ft.Row(
                [
                    ft.Icon(ft.Icons.CIRCLE, color=ft.Colors.GREEN_600, size=10),
                    ft.Text(
                        "Agente local activo",
                        size=12,
                        color=interfaz.secundario,
                        font_family=FUENTE_MENU,
                    ),
                ],
                spacing=8,
            ),
        ]
    )
    return controls


__all__ = [
    "SeccionMenu",
    "obtener_secciones_rol",
    "_obtener_seccion_predeterminada",
    "verificar_pendientes_categoria",
    "actualizar_puntos_pendientes_sidebar",
    "_crear_boton_cierre_jornada",
    "construir_sidebar_controls",
    "construir_sidebar_horizontal_controls",
]

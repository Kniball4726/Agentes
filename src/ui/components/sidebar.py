"""Panel de navegación lateral (Sidebar) estilo Syncfusion con íconos semánticos para StockAgent."""

from pathlib import Path
from typing import Any, Callable
import flet as ft

from ..design import RADIO_BOTON_ESTANDAR, altura_boton
from ..help import envolver_accion_con_ayuda, obtener_tooltip_boton
from ..theme import FUENTE_MENU, FUENTE_MENU_BOLD, ROJO
from ..user_preferences import (
    guardar_preferencia_usuario,
    obtener_preferencias_usuario,
)
from .sidebar_button_styles import (
    boton_outline_salir_sync,
    chip_pendiente_sidebar_sync,
    color_categoria_sidebar,
    estilo_boton_flat_icono_sync,
)
from .sidebar_horizontal import construir_sidebar_horizontal_controls
from .sidebar_quick_actions import construir_acceso_rapido_sidebar
from .sidebar_sections import (
    SeccionMenu,
    _crear_boton_cierre_jornada,
    _obtener_seccion_predeterminada,
    actualizar_puntos_pendientes_sidebar,
    obtener_secciones_rol,
    verificar_pendientes_categoria,
)


def _crear_boton_salir_sidebar(interfaz: Any) -> ft.Button:
    """Construye el botón 'Salir' destacado (estilo Cargar Pedido) en el pie del menú lateral."""
    return boton_outline_salir_sync(interfaz, ancho=218, tamano="lg")


def construir_sidebar_controls(interfaz: Any) -> list[ft.Control]:
    """Genera la lista de controles para el panel lateral organizados en menús desplegables tipo acordeón."""
    if interfaz.usuario_actual is None:
        raise ValueError("No hay un usuario autenticado para construir el menú lateral.")
    logo_path = Path(__file__).resolve().parent.parent.parent / "img" / "ultratech.png"
    logo_bytes = logo_path.read_bytes() if logo_path.exists() else b""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    es_movil = bool(getattr(interfaz, "es_pantalla_movil", False))
    alto_md = altura_boton("md", es_movil=es_movil)

    controls: list[ft.Control] = [
        ft.Row(
            [
                ft.Container(
                    width=42,
                    height=42,
                    border_radius=12,
                    bgcolor=ft.Colors.GREY_900 if es_oscuro else ft.Colors.RED_50,
                    border=ft.Border.all(
                        1,
                        ft.Colors.with_opacity(0.18, ft.Colors.WHITE) if es_oscuro else ft.Colors.RED_100,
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
        ft.OutlinedButton(
            width=218,
            height=alto_md,
            tooltip="Búsqueda Rápida Universal (Ctrl + K o F2)",
            on_click=lambda _: interfaz.mostrar_command_palette(),
            style=ft.ButtonStyle(
                bgcolor=ft.Colors.with_opacity(0.04, interfaz.texto),
                side=ft.BorderSide(1, ft.Colors.with_opacity(0.32, interfaz.borde)),
                shape=ft.RoundedRectangleBorder(radius=RADIO_BOTON_ESTANDAR),
                padding=ft.Padding.symmetric(horizontal=10, vertical=0),
                overlay_color=ft.Colors.with_opacity(0.10, interfaz.texto),
            ),
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.SEARCH, size=15, color=ROJO),
                    ft.Text(
                        "Buscar módulo…",
                        size=11.5,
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
                        padding=ft.Padding.symmetric(horizontal=5, vertical=1),
                        border=ft.Border.all(1, ft.Colors.with_opacity(0.28, interfaz.borde)),
                        border_radius=4,
                    ),
                ],
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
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
    titulos_validos = {s.titulo for s in secciones}
    seccion_a_abrir = (
        seccion_abierta_pref
        if (seccion_abierta_pref in titulos_validos or seccion_abierta_pref == "")
        else seccion_por_defecto
    )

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
        color_cat = color_categoria_sidebar(sec.titulo, es_oscuro)
        sec_buttons: list[ft.Control] = []

        for texto, icono, accion in sec.items:
            if sec.es_control_cierre and texto == "Cierre de Jornada":
                sec_buttons.append(_crear_boton_cierre_jornada(interfaz, ancho=218))
            else:
                accion_envuelta = envolver_accion_con_ayuda(interfaz, texto, accion)
                btn = interfaz.boton(texto, icono, accion_envuelta)
                btn.icon = icono
                btn.icon_color = color_cat
                btn.bgcolor = ft.Colors.TRANSPARENT
                btn.color = interfaz.texto
                btn.elevation = 0
                btn.height = alto_md
                btn.style = estilo_boton_flat_icono_sync(
                    interfaz.texto,
                    color_cat,
                    modo_oscuro=es_oscuro,
                )
                tooltip_ayuda = obtener_tooltip_boton(texto, rol)
                if tooltip_ayuda and not getattr(btn, "tooltip", None):
                    btn.tooltip = tooltip_ayuda
                sec_buttons.append(btn)

        tiene_pendientes, tooltip_pendientes = verificar_pendientes_categoria(interfaz, sec.titulo)
        punto_rojo = chip_pendiente_sidebar_sync(tooltip_pendientes, tiene_pendientes)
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
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                punto_rojo,
            ],
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        titulo_tile.value = sec.titulo

        tile = ft.ExpansionTile(
            title=titulo_tile,
            leading=ft.Icon(sec.icono, size=18, color=color_cat),
            controls=sec_buttons,
            controls_padding=ft.Padding.only(left=4, right=2, top=4, bottom=6),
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

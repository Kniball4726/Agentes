"""Sistema modular de botones de navegación estilo Syncfusion con escala estándar (`sm`/`md`/`lg`)."""

from __future__ import annotations

import re
from typing import Any, Callable

import flet as ft

from ..design import RADIO_BOTON_ESTANDAR, TamanoBoton, altura_boton, tamano_boton
from ..help import envolver_accion_con_ayuda
from ..theme import FUENTE_MENU_BOLD, ROJO, estilo_texto_menu

_MAPA_COLOR_CATEGORIA: dict[str, tuple[Any, Any]] = {
    # (color_modo_oscuro, color_modo_claro)
    "PEDIDOS Y DEPÓSITO": (ft.Colors.RED_400, ROJO),
    "PREPARACIÓN Y DESPACHO": (ft.Colors.RED_400, ROJO),
    "DESPACHO": (ft.Colors.RED_400, ROJO),
    "SUPERVISIÓN": (ft.Colors.RED_400, ROJO),
    "SEGURIDAD Y ACCESOS": (ft.Colors.RED_400, ROJO),
    "CLIENTES": (ft.Colors.CYAN_400, ft.Colors.CYAN_800),
    "INVENTARIO Y CATÁLOGO": (ft.Colors.GREEN_400, ft.Colors.GREEN_700),
    "FÁBRICA Y CONTROL": (ft.Colors.GREEN_400, ft.Colors.GREEN_700),
    "MOVIMIENTOS DE STOCK": (ft.Colors.GREEN_400, ft.Colors.GREEN_700),
    "PLANIFICACIÓN": (ft.Colors.TEAL_300, ft.Colors.TEAL_700),
    "CANALES E-COMMERCE": (ft.Colors.AMBER_400, ft.Colors.ORANGE_800),
    "PICKING Y E-COMMERCE": (ft.Colors.AMBER_400, ft.Colors.ORANGE_800),
    "INTEGRACIONES": (ft.Colors.AMBER_400, ft.Colors.ORANGE_800),
    "INFORMES": (ft.Colors.BLUE_400, ft.Colors.BLUE_700),
    "INFORMES Y ENVÍO": (ft.Colors.BLUE_400, ft.Colors.BLUE_700),
    "INFORMES Y PEDIDOS": (ft.Colors.BLUE_400, ft.Colors.BLUE_700),
    "COMPARTIR": (ft.Colors.CYAN_400, ft.Colors.CYAN_800),
    "API REST Y SERVICIOS": (ft.Colors.BLUE_400, ft.Colors.BLUE_700),
    "ANALÍTICA": (ft.Colors.PURPLE_300, ft.Colors.PURPLE_700),
    "DATOS Y RESGUARDO": (ft.Colors.PURPLE_300, ft.Colors.PURPLE_700),
    "ADMINISTRACIÓN Y RESGUARDO": (ft.Colors.PURPLE_300, ft.Colors.PURPLE_700),
    "HERRAMIENTAS": (ft.Colors.BLUE_GREY_300, ft.Colors.BLUE_GREY_600),
}

_PATRON_CONTEO = re.compile(r"\b(\d+)\b")


def extraer_etiqueta_pendiente(tooltip: str) -> str:
    """Extrae un contador numérico accesible desde el tooltip de pendientes (ej. '3 pedido(s)' -> '3')."""
    m = _PATRON_CONTEO.search(tooltip or "")
    if not m:
        return "!"
    val = int(m.group(1))
    return "99+" if val > 99 else str(val)


def chip_pendiente_sidebar_sync(tooltip: str, visible: bool) -> ft.Container:
    """Chip numérico compacto accesible (no depende solo de un punto de color)."""
    etiqueta = extraer_etiqueta_pendiente(tooltip) if visible else ""
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=6, vertical=1),
        border_radius=10,
        bgcolor=ROJO,
        tooltip=tooltip if visible else None,
        visible=visible,
        content=ft.Text(
            etiqueta,
            size=9.5,
            weight=ft.FontWeight.BOLD,
            color=ft.Colors.WHITE,
            font_family=FUENTE_MENU_BOLD,
        ),
    )


def color_categoria_sidebar(titulo_seccion: str, modo_oscuro: bool = True) -> Any:
    """Devuelve el color semántico de ícono correspondiente a la categoría funcional."""
    clave = (titulo_seccion or "").strip().upper()
    par = _MAPA_COLOR_CATEGORIA.get(clave)
    if par is not None:
        return par[0] if modo_oscuro else par[1]
    return ft.Colors.RED_400 if modo_oscuro else ROJO


def estilo_boton_flat_icono_sync(
    texto_color: Any,
    color_icono: Any,
    *,
    modo_oscuro: bool = True,
    peso: str = "medium",
    tamano: TamanoBoton = "md",
) -> ft.ButtonStyle:
    """Estilo Syncfusion `e-flat` con ícono a la izquierda tintado y talla estándar."""
    spec = tamano_boton(tamano)
    return ft.ButtonStyle(
        shape=ft.RoundedRectangleBorder(radius=spec.radius),
        overlay_color=ft.Colors.with_opacity(0.14 if modo_oscuro else 0.09, color_icono),
        alignment=ft.Alignment.CENTER_LEFT,
        padding=ft.Padding.symmetric(horizontal=spec.padding_h, vertical=0),
        icon_color=color_icono,
        icon_size=spec.icon_size,
        color=texto_color,
        text_style=estilo_texto_menu(peso, size=spec.font_size),
    )


def boton_primario_sidebar_sync(
    *,
    texto: str,
    icono: ft.IconData,
    tooltip: str,
    on_click: Callable[[Any], Any],
    interfaz: Any = None,
    bgcolor: Any = ROJO,
    tamano: TamanoBoton | None = None,
    destacado: bool = False,
) -> ft.Button:
    """Botón nativo `e-primary e-block` sujeto estrictamente a la escala `sm`/`md`/`lg`."""
    talla: TamanoBoton = tamano if tamano is not None else ("lg" if destacado else "md")
    spec = tamano_boton(talla)
    es_movil = bool(getattr(interfaz, "es_pantalla_movil", False))
    alto = altura_boton(talla, es_movil=es_movil)
    accion_final = envolver_accion_con_ayuda(interfaz, texto, on_click) if interfaz is not None else on_click
    return ft.Button(
        icon=icono,
        icon_color=ft.Colors.WHITE,
        bgcolor=bgcolor,
        color=ft.Colors.WHITE,
        expand=True,
        height=alto,
        elevation=3 if destacado else 1,
        tooltip=tooltip,
        on_click=accion_final,
        style=ft.ButtonStyle(
            bgcolor=bgcolor,
            color=ft.Colors.WHITE,
            icon_color=ft.Colors.WHITE,
            icon_size=spec.icon_size,
            shape=ft.RoundedRectangleBorder(radius=spec.radius),
            padding=ft.Padding.symmetric(horizontal=spec.padding_h, vertical=0),
            overlay_color=ft.Colors.with_opacity(0.18, ft.Colors.WHITE),
            text_style=estilo_texto_menu("bold", size=spec.font_size),
        ),
        content=ft.Row(
            [
                ft.Text(
                    texto,
                    size=spec.font_size,
                    weight=ft.FontWeight.BOLD,
                    color=ft.Colors.WHITE,
                    font_family=FUENTE_MENU_BOLD,
                    max_lines=1,
                    no_wrap=True,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def grupo_botones_sidebar_sync(
    interfaz: Any,
    segmentos: list[dict[str, Any]],
    *,
    tamano: TamanoBoton = "md",
) -> ft.Container:
    """`ButtonGroup` segmentado estilo Syncfusion con talla estándar (`md` = 38 px / 44 px móvil)."""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    es_movil = bool(getattr(interfaz, "es_pantalla_movil", False))
    spec = tamano_boton(tamano)
    alto = altura_boton(tamano, es_movil=es_movil)
    color_borde = getattr(interfaz, "borde", ft.Colors.GREY_700)
    color_texto = getattr(interfaz, "texto", ft.Colors.WHITE)
    tam_txt_seg = max(11.5, spec.font_size - 1.0)
    tam_ico_seg = max(15, spec.icon_size - 2)

    controles_fila: list[ft.Control] = []
    total = len(segmentos)
    r_int = max(0, RADIO_BOTON_ESTANDAR - 1)
    for idx, seg in enumerate(segmentos):
        texto = str(seg["texto"])
        icono = seg["icono"]
        color_ico = seg["color_icono"]
        tooltip = str(seg.get("tooltip", texto))
        on_click = seg["on_click"]
        accion_final = envolver_accion_con_ayuda(interfaz, texto, on_click) if interfaz is not None else on_click

        if idx == 0:
            radio = ft.BorderRadius.only(top_left=r_int, bottom_left=r_int)
        elif idx == total - 1:
            radio = ft.BorderRadius.only(top_right=r_int, bottom_right=r_int)
        else:
            radio = ft.BorderRadius.all(0)

        bg_seg = ft.Colors.with_opacity(0.11 if es_oscuro else 0.07, color_ico)
        controles_fila.append(
            ft.Button(
                expand=True,
                height=alto,
                icon=icono,
                icon_color=color_ico,
                bgcolor=bg_seg,
                color=color_texto,
                elevation=0,
                tooltip=tooltip,
                on_click=accion_final,
                style=ft.ButtonStyle(
                    bgcolor=bg_seg,
                    color=color_texto,
                    icon_color=color_ico,
                    icon_size=tam_ico_seg,
                    shape=ft.RoundedRectangleBorder(radius=radio),
                    padding=ft.Padding.symmetric(horizontal=6, vertical=0),
                    overlay_color=ft.Colors.with_opacity(0.18, color_ico),
                    text_style=estilo_texto_menu("bold", size=tam_txt_seg),
                ),
                content=ft.Row(
                    [
                        ft.Text(
                            texto,
                            size=tam_txt_seg,
                            weight=ft.FontWeight.BOLD,
                            color=color_texto,
                            font_family=FUENTE_MENU_BOLD,
                            max_lines=1,
                            no_wrap=True,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    tight=True,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            )
        )
        if idx < total - 1:
            controles_fila.append(
                ft.Container(
                    width=1,
                    height=alto,
                    bgcolor=ft.Colors.with_opacity(0.45 if es_oscuro else 0.7, color_borde),
                )
            )

    return ft.Container(
        border=ft.Border.all(1, ft.Colors.with_opacity(0.5 if es_oscuro else 0.8, color_borde)),
        border_radius=RADIO_BOTON_ESTANDAR,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Row(controles_fila, spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER),
    )


def boton_secundario_sidebar_sync(
    *,
    texto: str,
    icono: ft.IconData,
    color_acento: Any,
    tooltip: str,
    on_click: Callable[[Any], Any],
    interfaz: Any,
    tamano: TamanoBoton = "md",
) -> ft.Button:
    """Botón nativo `e-outline` con tinte semántico suave y talla estándar."""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    es_movil = bool(getattr(interfaz, "es_pantalla_movil", False))
    spec = tamano_boton(tamano)
    alto = altura_boton(tamano, es_movil=es_movil)
    accion_final = envolver_accion_con_ayuda(interfaz, texto, on_click) if interfaz is not None else on_click
    bg_sec = ft.Colors.with_opacity(0.10 if es_oscuro else 0.07, color_acento)
    return ft.Button(
        expand=True,
        height=alto,
        icon=icono,
        icon_color=color_acento,
        bgcolor=bg_sec,
        color=interfaz.texto,
        elevation=0,
        tooltip=tooltip,
        on_click=accion_final,
        style=ft.ButtonStyle(
            bgcolor=bg_sec,
            color=interfaz.texto,
            icon_color=color_acento,
            icon_size=spec.icon_size,
            side=ft.BorderSide(1, ft.Colors.with_opacity(0.38 if es_oscuro else 0.30, color_acento)),
            shape=ft.RoundedRectangleBorder(radius=spec.radius),
            padding=ft.Padding.symmetric(horizontal=spec.padding_h, vertical=0),
            overlay_color=ft.Colors.with_opacity(0.16, color_acento),
            text_style=estilo_texto_menu("bold", size=spec.font_size),
        ),
        content=ft.Row(
            [
                ft.Text(
                    texto,
                    size=spec.font_size,
                    weight=ft.FontWeight.BOLD,
                    color=interfaz.texto,
                    font_family=FUENTE_MENU_BOLD,
                    max_lines=1,
                    no_wrap=True,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def pildora_horizontal_sync(
    *,
    texto: str,
    icono: ft.IconData,
    color_icono: Any,
    color_texto: Any,
    bgcolor: Any,
    tooltip: str,
    on_click: Callable[[Any], Any],
    interfaz: Any = None,
    border_color: Any | None = None,
    tamano: TamanoBoton = "sm",
) -> ft.Button:
    """Botón compacto nativo talla `sm` (34 px, radio 8 px) para la barra horizontal superior."""
    spec = tamano_boton(tamano)
    accion_final = envolver_accion_con_ayuda(interfaz, texto, on_click) if interfaz is not None else on_click
    return ft.Button(
        icon=icono,
        icon_color=color_icono,
        bgcolor=bgcolor,
        color=color_texto,
        height=spec.height,
        elevation=0,
        tooltip=tooltip,
        on_click=accion_final,
        style=ft.ButtonStyle(
            bgcolor=bgcolor,
            color=color_texto,
            icon_color=color_icono,
            icon_size=spec.icon_size,
            side=ft.BorderSide(1, border_color) if border_color else None,
            shape=ft.RoundedRectangleBorder(radius=spec.radius),
            padding=ft.Padding.symmetric(horizontal=spec.padding_h, vertical=0),
            overlay_color=ft.Colors.with_opacity(0.16, color_icono),
            text_style=estilo_texto_menu("bold", size=spec.font_size),
        ),
        content=ft.Row(
            [
                ft.Text(
                    texto,
                    size=spec.font_size,
                    weight=ft.FontWeight.BOLD,
                    color=color_texto,
                    font_family=FUENTE_MENU_BOLD,
                    max_lines=1,
                    no_wrap=True,
                ),
            ],
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def grupo_horizontal_sync(
    interfaz: Any,
    segmentos: list[dict[str, Any]],
    *,
    tamano: TamanoBoton = "sm",
) -> ft.Container:
    """`ButtonGroup` talla `sm` (34 px, radio 8 px) para la barra horizontal superior."""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    spec = tamano_boton(tamano)
    color_borde = getattr(interfaz, "borde", ft.Colors.GREY_700)
    color_texto = getattr(interfaz, "texto", ft.Colors.WHITE)

    controles_fila: list[ft.Control] = []
    total = len(segmentos)
    for idx, seg in enumerate(segmentos):
        texto = str(seg["texto"])
        icono = seg["icono"]
        color_ico = seg["color_icono"]
        tooltip = str(seg.get("tooltip", texto))
        on_click = seg["on_click"]
        accion_final = envolver_accion_con_ayuda(interfaz, texto, on_click) if interfaz is not None else on_click
        bg_seg = ft.Colors.with_opacity(0.10 if es_oscuro else 0.07, color_ico)
        controles_fila.append(
            ft.Button(
                height=spec.height,
                icon=icono,
                icon_color=color_ico,
                bgcolor=bg_seg,
                color=color_texto,
                elevation=0,
                tooltip=tooltip,
                on_click=accion_final,
                style=ft.ButtonStyle(
                    bgcolor=bg_seg,
                    color=color_texto,
                    icon_color=color_ico,
                    icon_size=spec.icon_size,
                    shape=ft.RoundedRectangleBorder(radius=0),
                    padding=ft.Padding.symmetric(horizontal=spec.padding_h, vertical=0),
                    overlay_color=ft.Colors.with_opacity(0.16, color_ico),
                    text_style=estilo_texto_menu("bold", size=spec.font_size),
                ),
                content=ft.Row(
                    [
                        ft.Text(
                            texto,
                            size=spec.font_size,
                            weight=ft.FontWeight.BOLD,
                            color=color_texto,
                            font_family=FUENTE_MENU_BOLD,
                            max_lines=1,
                            no_wrap=True,
                        ),
                    ],
                    tight=True,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            )
        )
        if idx < total - 1:
            controles_fila.append(
                ft.Container(
                    width=1,
                    height=spec.height,
                    bgcolor=ft.Colors.with_opacity(0.45 if es_oscuro else 0.7, color_borde),
                )
            )

    return ft.Container(
        border=ft.Border.all(1, ft.Colors.with_opacity(0.5 if es_oscuro else 0.8, color_borde)),
        border_radius=spec.radius,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Row(controles_fila, spacing=0, tight=True, vertical_alignment=ft.CrossAxisAlignment.CENTER),
    )


def boton_outline_salir_sync(
    interfaz: Any,
    *,
    ancho: int | None = 218,
    tamano: TamanoBoton = "lg",
) -> ft.Button:
    """Botón primario destacado (`e-primary`, estilo Cargar Pedido) para cerrar sesión en todos los roles."""
    def _al_salir(evento: Any) -> None:
        cerrar_drawer = getattr(interfaz, "cerrar_drawer_si_movil", None)
        if callable(cerrar_drawer):
            cerrar_drawer()
        interfaz.cerrar_sesion(evento)

    es_movil = bool(getattr(interfaz, "es_pantalla_movil", False))
    spec = tamano_boton(tamano)
    alto = altura_boton(tamano, es_movil=es_movil) if tamano != "sm" else spec.height
    return ft.Button(
        content="Salir",
        icon=ft.Icons.LOGOUT,
        icon_color=ft.Colors.WHITE,
        bgcolor=ROJO,
        color=ft.Colors.WHITE,
        width=ancho,
        height=alto,
        elevation=3 if tamano == "lg" else 1,
        tooltip="Cerrar sesión y volver al inicio de sesión",
        style=ft.ButtonStyle(
            bgcolor=ROJO,
            color=ft.Colors.WHITE,
            icon_color=ft.Colors.WHITE,
            icon_size=spec.icon_size,
            shape=ft.RoundedRectangleBorder(radius=spec.radius),
            padding=ft.Padding.symmetric(horizontal=spec.padding_h, vertical=0),
            overlay_color=ft.Colors.with_opacity(0.18, ft.Colors.WHITE),
            text_style=estilo_texto_menu("bold", size=spec.font_size),
        ),
        on_click=_al_salir,
    )

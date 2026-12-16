"""Renderizado de resultados y estado vacío para la barra buscadora del operador."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

import flet as ft

from ...orders.order_search import ResultadoBusquedaPedidos
from ..components.card_styles import (
    RADIO_AVATAR_CARD,
    RADIO_TARJETA_ITEM,
    avatar_icono_sync,
    borde_tarjeta_sync,
    chip_estado_sync,
    sombra_tarjeta_sync,
)
from ..design import boton_cancelar, boton_primario, es_viewport_estrecho
from ..theme import ROJO

_ESTADOS_VISUALES: dict[str, tuple[str, Any]] = {
    "anulado": ("ANULADO", ft.Colors.RED_600),
    "entregado": ("ENTREGADO", ft.Colors.GREEN_600),
    "despachado": ("DESPACHADO", ft.Colors.AMBER_600),
    "parcialmente_despachado": ("PARCIAL", ft.Colors.DEEP_ORANGE_500),
    "devuelto": ("DEVUELTO", ft.Colors.PURPLE_500),
    "en_backorder": ("BACKORDER", ft.Colors.ORANGE_600),
    "reservado": ("RESERVADO", ft.Colors.CYAN_600),
    "armado": ("ARMADO", ft.Colors.BLUE_500),
}


def etiqueta_y_color_estado_pedido(pedido: Any) -> tuple[str, Any]:
    """Devuelve la etiqueta legible y el color de acento según el estado del pedido."""
    if str(getattr(pedido, "estado", "") or "").strip().lower() == "anulado":
        return _ESTADOS_VISUALES["anulado"]
    clave = (
        str(getattr(pedido, "estado_ciclo", "") or "").strip().lower()
        or str(getattr(pedido, "estado_despacho", "") or "").strip().lower()
        or "armado"
    )
    return _ESTADOS_VISUALES.get(clave, (clave.upper(), ft.Colors.BLUE_GREY_500))


def _formatear_fecha_hora(created_at: str) -> str:
    raw = (created_at or "").strip()
    for largo, fmt_in, fmt_out in (
        (16, "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M"),
        (10, "%Y-%m-%d", "%d/%m/%Y"),
    ):
        if len(raw) >= largo:
            try:
                return datetime.strptime(raw[:largo], fmt_in).strftime(fmt_out)
            except ValueError:
                pass
    return raw or "Sin fecha"


def construir_estado_vacio_busqueda_operador(
    interfaz: Any,
    *,
    termino: str,
    solo_turno_actual: bool,
    on_limpiar: Callable[[ft.Event], None],
    on_ampliar_todos: Callable[[ft.Event], None],
) -> ft.Container:
    """Construye el estado vacío claro cuando una búsqueda no devuelve coincidencias."""
    es_movil = bool(getattr(interfaz, "es_pantalla_movil", False))
    subtitulo = (
        "No hay coincidencias en el turno actual. Podés ampliar la búsqueda a Todos."
        if solo_turno_actual
        else "Probá con otro remito, cliente, logística, guía o fecha (DD/MM/AAAA)."
    )
    botones: list[ft.Control] = []
    if solo_turno_actual:
        botones.append(
            boton_primario("Buscar en Todos", on_ampliar_todos, icono=ft.Icons.PUBLIC, es_movil=es_movil)
        )
    botones.append(boton_cancelar("Limpiar búsqueda", on_limpiar, es_movil=es_movil))
    return ft.Container(
        padding=24,
        alignment=ft.Alignment.CENTER,
        content=ft.Column(
            [
                ft.Icon(ft.Icons.SEARCH_OFF, size=34, color=interfaz.secundario),
                ft.Text(
                    f"No se encontraron pedidos para '{termino}'.",
                    size=13,
                    weight=ft.FontWeight.BOLD,
                    color=interfaz.texto,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Text(subtitulo, size=11, color=interfaz.secundario, text_align=ft.TextAlign.CENTER),
                ft.Row(botones, spacing=8, wrap=True, alignment=ft.MainAxisAlignment.CENTER),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
            tight=True,
        ),
    )


def _construir_badge_bultos_resultado(
    interfaz: Any,
    ped: Any,
    *,
    bultos_val: int,
    es_turno_actual: bool,
    on_recargar: Callable[[], None],
) -> ft.Container:
    return ft.Container(
        content=ft.Text(f"{bultos_val} bulto(s)", size=10, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
        bgcolor=ft.Colors.BLUE_GREY_700,
        padding=ft.Padding.symmetric(horizontal=6, vertical=2),
        border_radius=10,
        ink=es_turno_actual,
        tooltip="Clic para ajuste rápido de bultos" if es_turno_actual else None,
        on_click=(
            (lambda _e, p_obj=ped: interfaz.mostrar_dialogo_ajuste_bultos_express(p_obj, al_final=on_recargar))
            if es_turno_actual
            else None
        ),
    )


def _construir_acciones_resultado(
    interfaz: Any,
    ped: Any,
    *,
    bultos_val: int,
    es_anulado: bool,
    on_recargar: Callable[[], None],
) -> list[ft.Control]:
    if es_anulado:
        return []
    acciones: list[ft.Control] = [
        ft.IconButton(
            icon=ft.Icons.EDIT_OUTLINED,
            icon_size=17,
            width=30,
            height=30,
            style=ft.ButtonStyle(padding=0),
            tooltip="Modificar pedido",
            icon_color=ft.Colors.BLUE_400,
            on_click=lambda _e, p_obj=ped: interfaz.mostrar_dialogo_editar_pedido(p_obj, al_final=on_recargar),
        )
    ]
    if bultos_val > 0:
        acciones.append(
            ft.IconButton(
                icon=ft.Icons.QR_CODE_2,
                icon_size=17,
                width=30,
                height=30,
                style=ft.ButtonStyle(padding=0),
                tooltip="Reimprimir rótulos QR",
                icon_color=ft.Colors.TEAL_400,
                on_click=lambda _e, p_obj=ped: interfaz.imprimir_rotulos_pedido(p_obj),
            )
        )
    return acciones


def _construir_bloque_info_resultado(
    interfaz: Any,
    ped: Any,
    *,
    es_oscuro: bool,
    es_estrecho: bool,
    es_anulado: bool,
    es_turno_actual: bool,
    etiqueta_est: str,
    color_est: Any,
    badge_bultos: ft.Container,
) -> ft.Row:
    num_p = f"Pedido #{ped.numero_pedido} · " if getattr(ped, "numero_pedido", "") else ""
    titulo_card = f"{num_p}Remito: {ped.nota_pedido}"
    fecha_fmt = _formatear_fecha_hora(str(getattr(ped, "created_at", "") or ""))
    guia_txt = f" · Guía: {ped.numero_guia}" if getattr(ped, "numero_guia", "") else ""
    armador_txt = f" · Armador: {ped.armador}" if getattr(ped, "armador", "") else ""

    chips: list[ft.Control] = [
        chip_estado_sync(etiqueta_est, color_est, modo_oscuro=es_oscuro, solido=es_anulado),
    ]
    if es_turno_actual:
        chips.append(chip_estado_sync("Turno actual", ROJO, modo_oscuro=es_oscuro, icono=ft.Icons.BOLT))

    return ft.Row(
        [
            avatar_icono_sync(
                ft.Icons.CANCEL_OUTLINED if es_anulado else ft.Icons.RECEIPT_LONG,
                color_est,
                modo_oscuro=es_oscuro,
                tamano=36,
                tamano_icono=18,
                radio=RADIO_AVATAR_CARD,
            ),
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(
                                titulo_card,
                                weight=ft.FontWeight.BOLD,
                                size=12,
                                color=interfaz.secundario if es_anulado else interfaz.texto,
                            ),
                            *chips,
                            badge_bultos,
                        ],
                        spacing=6,
                        wrap=True,
                        run_spacing=4,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(
                        f"Cliente: {ped.cliente} · {ped.logistica}{guia_txt}",
                        size=11,
                        color=interfaz.secundario,
                        max_lines=2,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                    ft.Text(
                        f"{fecha_fmt}{armador_txt}",
                        size=10,
                        color=interfaz.secundario,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ],
                spacing=2,
                expand=True,
            ),
        ],
        spacing=8,
        expand=not es_estrecho,
    )


def construir_tarjeta_resultado_pedido(
    interfaz: Any,
    ped: Any,
    *,
    on_recargar: Callable[[], None],
) -> ft.Container:
    """Construye una tarjeta compacta Syncfusion para un pedido encontrado en la búsqueda."""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    es_estrecho = es_viewport_estrecho(interfaz, umbral=620.0)
    es_anulado = str(getattr(ped, "estado", "") or "").strip().lower() == "anulado"
    es_turno_actual = getattr(ped, "cierre_id", None) is None and not es_anulado
    etiqueta_est, color_est = etiqueta_y_color_estado_pedido(ped)
    bultos_val = int(getattr(ped, "bultos", 0) or 0)

    badge_bultos = _construir_badge_bultos_resultado(
        interfaz, ped, bultos_val=bultos_val, es_turno_actual=es_turno_actual, on_recargar=on_recargar
    )
    bloque_info = _construir_bloque_info_resultado(
        interfaz,
        ped,
        es_oscuro=es_oscuro,
        es_estrecho=es_estrecho,
        es_anulado=es_anulado,
        es_turno_actual=es_turno_actual,
        etiqueta_est=etiqueta_est,
        color_est=color_est,
        badge_bultos=badge_bultos,
    )
    acciones = _construir_acciones_resultado(
        interfaz, ped, bultos_val=bultos_val, es_anulado=es_anulado, on_recargar=on_recargar
    )

    if es_estrecho:
        fila_acciones = [ft.Row(acciones, spacing=4, alignment=ft.MainAxisAlignment.END)] if acciones else []
        contenido: ft.Control = ft.Column([bloque_info, *fila_acciones], spacing=6, tight=True)
    else:
        fila_acciones = [ft.Row(acciones, spacing=4, tight=True)] if acciones else []
        contenido = ft.Row(
            [bloque_info, *fila_acciones],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    return ft.Container(
        bgcolor=interfaz.fondo_acento if es_oscuro else ft.Colors.WHITE,
        border=borde_tarjeta_sync(interfaz, color_est, acento_izquierdo=True, grosor_acento=3.0),
        border_radius=RADIO_TARJETA_ITEM,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        padding=ft.Padding.symmetric(horizontal=11, vertical=9),
        shadow=sombra_tarjeta_sync(es_oscuro, sutil=True),
        ink=True,
        tooltip="Clic para ver el detalle completo del pedido",
        on_click=lambda _e, p_obj=ped: interfaz.mostrar_detalle_pedido_modal(p_obj),
        content=contenido,
    )


def renderizar_resultados_busqueda_operador(
    interfaz: Any,
    lista_destino: ft.ListView,
    resultado: ResultadoBusquedaPedidos,
    *,
    on_limpiar: Callable[[ft.Event], None],
    on_ampliar_todos: Callable[[ft.Event], None],
    on_recargar: Callable[[], None],
) -> str:
    """Puebla `lista_destino` con los resultados y retorna el texto de resumen."""
    lista_destino.controls.clear()
    alcance_txt = "Turno actual" if resultado.solo_turno_actual else "Todos"
    if not resultado.pedidos:
        lista_destino.controls.append(
            construir_estado_vacio_busqueda_operador(
                interfaz,
                termino=resultado.termino_normalizado,
                solo_turno_actual=resultado.solo_turno_actual,
                on_limpiar=on_limpiar,
                on_ampliar_todos=on_ampliar_todos,
            )
        )
        return f"Sin coincidencias en {alcance_txt}"

    for ped in resultado.pedidos:
        lista_destino.controls.append(
            construir_tarjeta_resultado_pedido(interfaz, ped, on_recargar=on_recargar)
        )

    visibles = len(resultado.pedidos)
    if resultado.truncado:
        return f"Mostrando {visibles} de {resultado.total} pedidos ({alcance_txt})"
    sufijo = "pedido encontrado" if resultado.total == 1 else "pedidos encontrados"
    return f"{resultado.total} {sufijo} ({alcance_txt})"


__all__ = [
    "construir_estado_vacio_busqueda_operador",
    "construir_tarjeta_resultado_pedido",
    "etiqueta_y_color_estado_pedido",
    "renderizar_resultados_busqueda_operador",
]

"""Dashboard 2×2 dedicado en solo lectura para el rol Consulta (estilo Syncfusion Cards)."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..design import boton_cancelar, boton_primario, es_viewport_estrecho, grilla_tarjetas_responsiva
from ..theme import ROJO
from .card_styles import (
    RADIO_TARJETA_RAIZ,
    chip_estado_sync,
    tarjeta_item_lista_sync,
    tarjeta_kpi_sync,
    tarjeta_panel_sync,
)
from .consulta_data_loader import (
    RegistroConsulta,
    cargar_registros_consulta,
    obtener_items_detalle_consulta,
)

_CONFIG_TARJETAS_CONSULTA: tuple[tuple[str, str, str, Any, Any], ...] = (
    (
        "pedidos_preparados",
        "Pedidos Preparados",
        "Remitos mayoristas, canjes y comprobantes de turno",
        ft.Icons.LOCAL_SHIPPING,
        ROJO,
    ),
    (
        "fabrica",
        "Pedidos de Fábrica",
        "Ingresos de planta, planes y reposición sugerida",
        ft.Icons.FACTORY,
        ft.Colors.GREEN_500,
    ),
    (
        "mercado_libre",
        "Mercado Libre",
        "Órdenes ML, cierres de mercado e informes de canal",
        ft.Icons.STOREFRONT,
        ft.Colors.AMBER_500,
    ),
    (
        "mercado_full",
        "Mercado Full",
        "Planes de envío Full, avances y archivos de despacho",
        ft.Icons.INVENTORY_2,
        ft.Colors.BLUE_500,
    ),
)


def _abrir_ficha_solo_lectura(interfaz: Any, reg: RegistroConsulta) -> None:
    """Abre un modal 100% solo lectura con metadatos, renglones de artículos y botón Abrir documento."""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    items = obtener_items_detalle_consulta(getattr(interfaz, "order_store", None), reg)

    filas_meta: list[ft.Control] = [
        ft.Row(
            [
                ft.Text(f"{k}:", size=12, weight=ft.FontWeight.BOLD, color=interfaz.secundario, width=135),
                ft.Text(v, size=12, color=interfaz.texto, expand=True),
            ],
            spacing=8,
        )
        for k, v in reg.resumen_extra
    ]
    if reg.fecha:
        filas_meta.insert(
            0,
            ft.Row(
                [
                    ft.Text("Fecha:", size=12, weight=ft.FontWeight.BOLD, color=interfaz.secundario, width=135),
                    ft.Text(reg.fecha, size=12, color=interfaz.texto, expand=True),
                ],
                spacing=8,
            ),
        )

    bloques: list[ft.Control] = [
        ft.Row(
            [
                chip_estado_sync(reg.estado, reg.color_estado, modo_oscuro=es_oscuro),
                chip_estado_sync("SOLO LECTURA", ft.Colors.BLUE_GREY_400, modo_oscuro=es_oscuro, icono=ft.Icons.VISIBILITY),
            ],
            spacing=8,
        ),
        ft.Container(
            bgcolor=ft.Colors.with_opacity(0.05, interfaz.texto),
            border=ft.Border.all(1, interfaz.borde),
            border_radius=10,
            padding=12,
            content=ft.Column(filas_meta, spacing=5, tight=True),
        ),
    ]

    if items:
        filas_items = [
            ft.Row(
                [
                    ft.Text(str(it.get("codigo", "")), size=11, weight=ft.FontWeight.BOLD, color=ROJO, width=82),
                    ft.Text(
                        str(it.get("descripcion", "")),
                        size=11,
                        color=interfaz.texto,
                        expand=True,
                        max_lines=2,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                    ft.Text(str(it.get("cantidad", "")), size=11, weight=ft.FontWeight.BOLD, color=interfaz.texto),
                ],
                spacing=8,
            )
            for it in items[:80]
        ]
        bloques.extend([
            ft.Text(f"Artículos ({len(items)})", size=12, weight=ft.FontWeight.BOLD, color=interfaz.texto),
            ft.Container(
                height=min(220, max(72, len(filas_items) * 28 + 16)),
                border=ft.Border.all(1, interfaz.borde),
                border_radius=8,
                padding=8,
                content=ft.ListView(controls=filas_items, spacing=5, expand=True),
            ),
        ])

    acciones: list[ft.Control] = []
    if reg.ruta_documento is not None:
        ruta_doc = reg.ruta_documento

        def _abrir_doc(_e: Any) -> None:
            interfaz.abrir_informe(ruta_especifica=ruta_doc)

        acciones.append(
            boton_primario(
                "Abrir documento",
                _abrir_doc,
                icono=ft.Icons.OPEN_IN_NEW,
                es_movil=bool(getattr(interfaz, "es_pantalla_movil", False)),
            )
        )
    acciones.append(
        boton_cancelar(
            "Cerrar",
            lambda _e: interfaz.page.pop_dialog(),
            es_movil=bool(getattr(interfaz, "es_pantalla_movil", False)),
        )
    )

    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Text(reg.titulo, size=15, weight=ft.FontWeight.BOLD, max_lines=2),
        content=ft.Container(
            width=560,
            content=ft.Column(bloques, spacing=10, tight=True, scroll=ft.ScrollMode.AUTO),
        ),
        actions=acciones,
        actions_alignment=ft.MainAxisAlignment.END,
    )
    interfaz.page.show_dialog(dialogo)


def construir_vista_consulta_clasificada(interfaz: Any) -> tuple[ft.Control, Callable[[], None]]:
    """Construye el panel 2×2 de solo lectura del rol Consulta con buscador y filtro de fechas."""
    es_movil = bool(getattr(interfaz, "es_pantalla_movil", False))
    es_estrecho = es_viewport_estrecho(interfaz, umbral=900.0)
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))

    campo_busqueda = ft.TextField(
        hint_text="Buscar remito, cliente, fábrica, ML, Full o archivo...",
        prefix_icon=ft.Icons.SEARCH,
        dense=True,
        expand=True,
        border_radius=10,
    )
    campo_desde = ft.TextField(
        label="Desde",
        hint_text="YYYY-MM-DD",
        dense=True,
        width=136 if not es_movil else None,
        expand=es_movil,
        border_radius=10,
    )
    campo_hasta = ft.TextField(
        label="Hasta",
        hint_text="YYYY-MM-DD",
        dense=True,
        width=136 if not es_movil else None,
        expand=es_movil,
        border_radius=10,
    )

    contadores_cat: dict[str, ft.Text] = {}
    listas_cat: dict[str, ft.ListView] = {}
    kpis_controls: list[ft.Control] = []
    tarjetas_paneles: list[ft.Control] = []

    for clave, titulo, subtitulo, icono, color in _CONFIG_TARJETAS_CONSULTA:
        txt_cnt = ft.Text("0", size=22, weight=ft.FontWeight.BOLD, color=interfaz.texto)
        contadores_cat[clave] = txt_cnt
        kpis_controls.append(
            tarjeta_kpi_sync(
                interfaz,
                titulo=titulo,
                valor_control=txt_cnt,
                icono=icono,
                color_acento=color,
                subtitulo="Solo lectura",
                compacto=True,
            )
        )
        lv = ft.ListView(spacing=6, height=250 if (es_movil or es_estrecho) else 270)
        listas_cat[clave] = lv
        tarjetas_paneles.append(
            tarjeta_panel_sync(
                interfaz,
                titulo=titulo,
                subtitulo=subtitulo,
                icono=icono,
                color_acento=color,
                contenido=lv,
                expand=False,
            )
        )

    def refrescar(_e: Any = None) -> None:
        datos = cargar_registros_consulta(
            interfaz,
            texto=campo_busqueda.value or "",
            fecha_desde=campo_desde.value or "",
            fecha_hasta=campo_hasta.value or "",
        )
        totales_resumen: list[str] = []
        for clave, titulo, _sub, icono, color in _CONFIG_TARJETAS_CONSULTA:
            registros = datos.get(clave, [])
            contadores_cat[clave].value = str(len(registros))
            totales_resumen.append(f"{titulo}: {len(registros)}")
            lv = listas_cat[clave]
            lv.controls.clear()
            if not registros:
                lv.controls.append(
                    ft.Container(
                        padding=14,
                        content=ft.Text(
                            "Sin registros ni documentos para el filtro actual.",
                            size=12,
                            color=interfaz.secundario,
                        ),
                    )
                )
                continue

            for reg in registros:
                trailing_ctrl: ft.Control | None = None
                if reg.ruta_documento is not None:
                    ruta_doc = reg.ruta_documento
                    trailing_ctrl = ft.IconButton(
                        icon=ft.Icons.OPEN_IN_NEW,
                        icon_size=17,
                        icon_color=color,
                        tooltip=f"Abrir documento ({ruta_doc.name})",
                        on_click=lambda _ev, r=ruta_doc: interfaz.abrir_informe(ruta_especifica=r),
                    )
                sub_line = f"{reg.subtitulo} · {reg.fecha}" if reg.fecha else reg.subtitulo
                lv.controls.append(
                    tarjeta_item_lista_sync(
                        interfaz,
                        titulo=reg.titulo,
                        subtitulo=sub_line,
                        icono=icono,
                        color_acento=color,
                        badge_texto=reg.estado,
                        trailing=trailing_ctrl,
                        on_click=lambda _ev, item=reg: _abrir_ficha_solo_lectura(interfaz, item),
                        tooltip="Clic para ver ficha en solo lectura",
                    )
                )

        if hasattr(interfaz, "pendientes_texto") and interfaz.pendientes_texto is not None:
            interfaz.pendientes_texto.value = "Panel Consulta (Solo Lectura) · " + " · ".join(totales_resumen)
        if getattr(interfaz, "page", None) and getattr(interfaz.page, "controls", None):
            try:
                interfaz.page.update()
            except Exception:
                pass

    def _limpiar(_e: Any = None) -> None:
        campo_busqueda.value = ""
        campo_desde.value = ""
        campo_hasta.value = ""
        refrescar()

    campo_busqueda.on_change = refrescar
    campo_busqueda.on_submit = refrescar
    campo_desde.on_submit = refrescar
    campo_hasta.on_submit = refrescar

    barra_filtros = ft.Container(
        bgcolor=interfaz.superficie,
        border=ft.Border.all(1, interfaz.borde),
        border_radius=RADIO_TARJETA_RAIZ,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        padding=ft.Padding.symmetric(horizontal=12, vertical=10),
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Icon(ft.Icons.ASSESSMENT, size=18, color=ROJO),
                        ft.Text(
                            "Centro de Consulta Documental y Operativa",
                            size=14,
                            weight=ft.FontWeight.BOLD,
                            color=interfaz.texto,
                            expand=True,
                        ),
                        chip_estado_sync(
                            "SOLO LECTURA",
                            ft.Colors.BLUE_400,
                            modo_oscuro=es_oscuro,
                            icono=ft.Icons.VISIBILITY,
                        ),
                    ],
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Row(
                    [
                        campo_busqueda,
                        campo_desde,
                        campo_hasta,
                        ft.IconButton(
                            icon=ft.Icons.FILTER_ALT,
                            tooltip="Aplicar filtro",
                            icon_color=ROJO,
                            on_click=refrescar,
                        ),
                        ft.IconButton(
                            icon=ft.Icons.CLEAR_ALL,
                            tooltip="Limpiar filtros",
                            icon_color=interfaz.secundario,
                            on_click=_limpiar,
                        ),
                    ],
                    spacing=8,
                    wrap=es_movil or es_estrecho,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ],
            spacing=8,
            tight=True,
        ),
    )

    fila_kpis = grilla_tarjetas_responsiva(
        kpis_controls,
        interfaz=interfaz,
        compacto=True,
        cols={"xs": 6, "md": 6, "lg": 3},
        spacing=10,
        run_spacing=10,
    )
    grilla_2x2 = grilla_tarjetas_responsiva(
        tarjetas_paneles,
        interfaz=interfaz,
        compacto=False,
        cols={"xs": 12} if es_movil else {"xs": 12, "md": 12, "lg": 6},
        spacing=12,
        run_spacing=12,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )

    vista = ft.Column(
        [barra_filtros, fila_kpis, grilla_2x2],
        spacing=12,
        tight=True,
    )
    refrescar()
    return vista, refrescar

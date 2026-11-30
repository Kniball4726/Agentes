"""Módulo exclusivo Despacho: control operativo QR/manual (despachador) y consulta solo lectura (administrador)."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ...orders import Pedido
from ..design import grilla_tarjetas_responsiva, par_accion_tarjeta
from ..theme import ROJO
from .despacho_acciones import (
    aplicar_resultado_escaneo_qr,
    construir_barra_filtros_despacho,
    construir_kpis_despacho,
    filtrar_pedidos_despacho,
)
from .despacho_componentes import (
    abrir_modal_confirmar_despacho_manual,
    es_fecha_hoy,
)
from .despacho_feedback import (
    COLORES_FEEDBACK,
    actualizar_estilos_tabs,
    construir_banner_feedback,
    construir_banner_solo_lectura,
)
from .despacho_vista_builder import (
    construir_dialogo_modulo_despacho,
    construir_lista_pedidos_render,
)

_COLORES_FEEDBACK = COLORES_FEEDBACK


def construir_vista_modulo_despacho(
    interfaz: Any,
    *,
    modo_dialogo: bool = False,
) -> tuple[ft.Control, Callable[[], None]]:
    """Construye la vista del módulo Despacho según el rol activo (`despachador` o `administrador`).

    - `despachador`: modo operativo completo (pistola lectora QR con control bulto por bulto + despacho manual).
    - `administrador`: modo estrictamente de solo lectura que muestra únicamente pedidos ya despachados.
    """
    rol = str(getattr(getattr(interfaz, "usuario_actual", None), "role", "")).strip().lower()
    solo_lectura = rol == "administrador"
    puede_despachar = rol == "despachador"

    estado_ui: dict[str, Any] = {
        "vista": "despachados" if solo_lectura else "pendientes",
        "solo_hoy": False,
        "pedido_destacado_id": None,
        "pedido_requiere_manual": None,
    }

    (kpi_val_1, kpi_val_2, kpi_val_3, kpi_val_4), kpis_cards = construir_kpis_despacho(
        interfaz, solo_lectura
    )
    fila_kpis = grilla_tarjetas_responsiva(
        kpis_cards,
        interfaz=interfaz,
        compacto=True,
        spacing=8,
        run_spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )

    es_movil = bool(getattr(interfaz, "es_pantalla_movil", False))
    lista_pedidos = ft.ListView(
        expand=not (es_movil and not modo_dialogo),
        height=340 if (modo_dialogo or es_movil) else None,
        spacing=8,
    )
    campo_filtro = ft.TextField(
        label="Buscar por N° de remito, cliente, transporte o despachador",
        prefix_icon=ft.Icons.SEARCH,
        dense=True,
        expand=True,
    )
    chk_solo_hoy = ft.Checkbox(label="Solo despachados hoy", value=False, visible=solo_lectura)
    campo_qr = ft.TextField(
        label="Pistola lectora QR / Código de remito",
        hint_text="Escanee el rótulo QR de cada bulto (ej: REMITO:0001-00012345|...|BULTO:1/3) y presione Enter",
        prefix_icon=ft.Icons.QR_CODE_SCANNER,
        autofocus=puede_despachar,
        expand=True,
    )

    banner_feedback, _fijar_feedback, btn_manual_desde_scan = construir_banner_feedback(
        interfaz=interfaz,
        puede_despachar=puede_despachar,
        estado_ui=estado_ui,
    )

    btn_tab_pendientes = ft.Button(
        content="Pendientes de Despacho",
        icon=ft.Icons.PENDING_ACTIONS,
        bgcolor=ROJO,
        color=ft.Colors.WHITE,
    )
    btn_tab_despachados = ft.Button(
        content="Despachados",
        icon=ft.Icons.CHECK_CIRCLE_OUTLINE,
        bgcolor=ft.Colors.TRANSPARENT,
        color=interfaz.texto,
    )

    def _abrir_manual(pedido: Pedido) -> None:
        if not puede_despachar or not interfaz.exigir_roles("despachador"):
            return

        def _al_confirmar(exito: bool, msg: str) -> None:
            _fijar_feedback(msg, tipo="ok" if exito else "error")
            estado_ui["pedido_destacado_id"] = None
            refrescar()
            if hasattr(interfaz, "sincronizar_sesiones"):
                try:
                    interfaz.sincronizar_sesiones()
                except Exception:
                    pass
            try:
                campo_qr.focus()
            except Exception:
                pass

        abrir_modal_confirmar_despacho_manual(interfaz, pedido, _al_confirmar)

    btn_manual_desde_scan.on_click = lambda _e: (
        _abrir_manual(estado_ui["pedido_requiere_manual"])
        if estado_ui["pedido_requiere_manual"] is not None
        else None
    )

    def refrescar(_e: Any = None) -> None:
        order_store = getattr(interfaz, "order_store", None)
        if order_store is None:
            return

        filtro = (campo_filtro.value or "").strip().lower()
        despachados = order_store.listar_pedidos_por_estado_despacho(
            estados=("despachado", "entregado"), limit=300
        )
        despachados_hoy = [
            p for p in despachados if es_fecha_hoy(p.despachado_at or p.created_at)
        ]
        bultos_hoy = sum(max(1, int(p.bultos or 1)) for p in despachados_hoy)
        mapa_bultos: dict[int, list[int]] = {}

        if solo_lectura:
            kpi_val_1.value = str(len(despachados_hoy))
            kpi_val_2.value = str(bultos_hoy)
            kpi_val_3.value = str(len(despachados))
            kpi_val_4.value = str(sum(max(1, int(p.bultos or 1)) for p in despachados))
            origen = despachados_hoy if chk_solo_hoy.value else despachados
        else:
            pendientes = order_store.listar_pedidos_por_estado_despacho(
                estados=("armado",), limit=300
            )
            mapa_bultos = order_store.obtener_mapa_bultos_escaneados([p.id for p in pendientes])
            kpi_val_1.value = str(len(pendientes))
            kpi_val_2.value = str(
                sum(1 for p in pendientes if len(mapa_bultos.get(p.id, [])) > 0)
            )
            kpi_val_3.value = str(len(despachados_hoy))
            kpi_val_4.value = str(bultos_hoy)
            btn_tab_pendientes.content = f"Pendientes ({len(pendientes)})"
            btn_tab_despachados.content = f"Despachados ({len(despachados)})"
            origen = pendientes if estado_ui["vista"] == "pendientes" else despachados

        filtrados = filtrar_pedidos_despacho(origen, filtro)
        lista_pedidos.controls.clear()
        lista_pedidos.controls.extend(
            construir_lista_pedidos_render(
                interfaz,
                filtrados=filtrados,
                mapa_bultos=mapa_bultos,
                solo_lectura=solo_lectura,
                vista=estado_ui["vista"],
                destacado_id=estado_ui["pedido_destacado_id"],
                on_despachar_manual=_abrir_manual,
            )
        )

        if not solo_lectura:
            actualizar_estilos_tabs(
                btn_tab_pendientes, btn_tab_despachados, estado_ui["vista"], interfaz
            )
        if getattr(interfaz, "page", None):
            try:
                interfaz.page.update()
            except Exception:
                pass

    def _procesar_qr(_e: ft.Event | None = None) -> None:
        if not puede_despachar or not interfaz.exigir_roles("despachador"):
            return
        raw = (campo_qr.value or "").strip()
        if not raw:
            return
        usuario_nom = (
            interfaz.usuario_actual.nombre_identificador
            if interfaz.usuario_actual
            else "Despachador"
        )
        res = interfaz.order_store.registrar_escaneo_bulto_despacho(
            codigo_qr_o_remito=raw, usuario=usuario_nom
        )
        campo_qr.value = ""
        aplicar_resultado_escaneo_qr(interfaz, res, estado_ui, _fijar_feedback)
        refrescar()
        try:
            campo_qr.focus()
        except Exception:
            pass

    campo_qr.on_submit = _procesar_qr
    campo_filtro.on_change = refrescar
    chk_solo_hoy.on_change = refrescar
    btn_tab_pendientes.on_click = lambda _e: (
        estado_ui.__setitem__("vista", "pendientes"),
        refrescar(),
    )
    btn_tab_despachados.on_click = lambda _e: (
        estado_ui.__setitem__("vista", "despachados"),
        refrescar(),
    )

    bloques: list[ft.Control] = []
    if solo_lectura:
        bloques.append(construir_banner_solo_lectura(interfaz))
    else:
        btn_registrar_qr = ft.Button(
            content="Registrar QR",
            icon=ft.Icons.QR_CODE_SCANNER,
            bgcolor=ROJO,
            color=ft.Colors.WHITE,
            height=46,
            on_click=_procesar_qr,
        )
        bloques.append(
            par_accion_tarjeta(interfaz, campo_qr, btn_registrar_qr, umbral=600.0, spacing=8)
        )
        bloques.append(banner_feedback)

    bloques.append(fila_kpis)
    bloques.append(
        construir_barra_filtros_despacho(
            interfaz,
            solo_lectura=solo_lectura,
            btn_tab_pendientes=btn_tab_pendientes,
            btn_tab_despachados=btn_tab_despachados,
            campo_filtro=campo_filtro,
            chk_solo_hoy=chk_solo_hoy,
            on_refrescar=refrescar,
        )
    )
    bloques.append(lista_pedidos)
    refrescar()

    contenedor = ft.Container(
        expand=not (es_movil and not modo_dialogo),
        bgcolor=interfaz.superficie if not modo_dialogo else None,
        border=ft.Border.all(1, interfaz.borde) if not modo_dialogo else None,
        border_radius=14 if not modo_dialogo else 0,
        padding=16 if not modo_dialogo else 0,
        content=ft.Column(
            bloques,
            expand=not (es_movil and not modo_dialogo),
            spacing=10,
            tight=modo_dialogo or es_movil,
        ),
    )
    return contenedor, refrescar


def mostrar_modulo_despacho(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Abre el módulo exclusivo Despacho: operativo para `despachador`, solo lectura para `administrador`."""
    if not interfaz.exigir_roles("despachador", "administrador"):
        return

    rol = str(getattr(getattr(interfaz, "usuario_actual", None), "role", "")).strip().lower()
    es_solo_lectura = rol == "administrador"
    vista, _refrescar = construir_vista_modulo_despacho(interfaz, modo_dialogo=True)

    ancho_dlg = interfaz.ancho_adaptable(820) if hasattr(interfaz, "ancho_adaptable") else 820
    alto_dlg = interfaz.alto_adaptable(560) if hasattr(interfaz, "alto_adaptable") else 560
    dlg = construir_dialogo_modulo_despacho(
        interfaz,
        vista_contenido=vista,
        es_solo_lectura=es_solo_lectura,
        ancho_dlg=ancho_dlg,
        alto_dlg=alto_dlg,
    )
    interfaz.page.show_dialog(dlg)


__all__ = [
    "construir_vista_modulo_despacho",
    "mostrar_modulo_despacho",
]

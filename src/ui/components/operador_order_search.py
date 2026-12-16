"""Barra buscadora de pedidos dedicada al panel principal del rol Operador."""

from __future__ import annotations

from dataclasses import dataclass
import os
from typing import Any

import flet as ft

from ...orders.order_search import (
    DEFAULT_LIMIT_BUSQUEDA_PEDIDOS,
    normalizar_termino_busqueda,
    validar_rol_busqueda_panel_operador,
)
from ..dashboard.busqueda_operador_view import renderizar_resultados_busqueda_operador
from ..design import (
    RADIO_BOTON_ESTANDAR,
    es_viewport_estrecho,
    fila_cabecera_responsiva,
)
from ..theme import ROJO
from ..thread_safe_ui import ejecutar_en_loop_ui
from .card_styles import RADIO_TARJETA_RAIZ, sombra_tarjeta_sync, tarjeta_panel_sync
from .debounce import Debouncer

ENV_BUSCADOR_PEDIDOS_OPERADOR = "STOCKAGENT_UI_BUSCADOR_PEDIDOS_OPERADOR"
ALTURA_BARRA_BUSCADOR_OPERADOR_PX = 66


@dataclass
class _EstadoBuscadorOperador:
    """Estado de búsqueda persistido por sesión de usuario durante refrescos del dashboard."""

    username: str
    termino: str = ""
    solo_turno_actual: bool = False
    debouncer: Debouncer | None = None


def buscador_operador_habilitado() -> bool:
    """Retorna True si el kill switch del buscador del operador está activo."""
    raw = os.environ.get(ENV_BUSCADOR_PEDIDOS_OPERADOR, "1").strip().lower()
    return raw not in ("0", "false", "no", "off")


def _obtener_estado_buscador(interfaz: Any) -> _EstadoBuscadorOperador:
    usuario = getattr(interfaz, "usuario_actual", None)
    username = str(getattr(usuario, "username", "") or "")
    estado = getattr(interfaz, "_buscador_pedidos_operador_estado", None)
    if not isinstance(estado, _EstadoBuscadorOperador) or estado.username != username:
        if isinstance(estado, _EstadoBuscadorOperador) and estado.debouncer is not None:
            estado.debouncer.cancel()
        estado = _EstadoBuscadorOperador(username=username)
        interfaz._buscador_pedidos_operador_estado = estado
    elif estado.debouncer is not None:
        estado.debouncer.cancel()
    estado.debouncer = Debouncer(0.25)
    return estado


def _estilo_chip_alcance(interfaz: Any, activo: bool) -> ft.ButtonStyle:
    borde = ft.BorderSide(1, ROJO if activo else interfaz.borde)
    return ft.ButtonStyle(
        bgcolor=ft.Colors.with_opacity(0.16, ROJO) if activo else ft.Colors.TRANSPARENT,
        color=interfaz.texto if activo else interfaz.secundario,
        side=borde,
        shape=ft.RoundedRectangleBorder(radius=RADIO_BOTON_ESTANDAR),
        padding=ft.Padding.symmetric(horizontal=10, vertical=6),
    )


class _BuscadorPedidosOperadorController:
    """Controlador cohesivo de estado, eventos y composición de la barra del operador."""

    def __init__(
        self,
        interfaz: Any,
        contenedor_tarjetas: ft.Control,
        *,
        apilar_vertical: bool,
        altura_desktop: int | None,
    ) -> None:
        self.interfaz = interfaz
        self.contenedor_tarjetas = contenedor_tarjetas
        self.apilar_vertical = apilar_vertical
        self.altura_desktop = altura_desktop
        self.estado = _obtener_estado_buscador(interfaz)
        self.es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
        self.es_estrecho = bool(apilar_vertical or es_viewport_estrecho(interfaz, umbral=900.0))

        self.campo_busqueda = ft.TextField(
            value=self.estado.termino,
            hint_text="Buscar pedido por remito, N° pedido, cliente, logística, guía o fecha (DD/MM/AAAA)...",
            prefix_icon=ft.Icons.SEARCH,
            dense=True,
            expand=True,
            border_radius=8,
            content_padding=ft.Padding.symmetric(horizontal=12, vertical=8),
            bgcolor=interfaz.fondo_acento if self.es_oscuro else ft.Colors.WHITE,
            border_color=interfaz.borde,
            color=interfaz.texto,
            on_change=self._al_escribir,
            on_submit=self._al_enviar,
        )
        self.btn_limpiar = ft.IconButton(
            icon=ft.Icons.CLEAR,
            icon_size=18,
            icon_color=interfaz.secundario,
            tooltip="Limpiar búsqueda y volver a las tarjetas",
            visible=bool(self.estado.termino),
            on_click=lambda _e: self.restaurar_tarjetas(actualizar_pagina=True),
        )
        self.btn_todos = ft.OutlinedButton(
            "Todos",
            icon=ft.Icons.ALL_INBOX,
            on_click=lambda _e: self.cambiar_alcance(False),
        )
        self.btn_turno = ft.OutlinedButton(
            "Turno actual",
            icon=ft.Icons.TODAY,
            on_click=lambda _e: self.cambiar_alcance(True),
        )
        self.btn_historial = ft.OutlinedButton(
            "Abrir en Historial",
            icon=ft.Icons.OPEN_IN_NEW,
            tooltip="Abrir Historial de Pedidos con esta búsqueda precargada",
            style=ft.ButtonStyle(
                color=interfaz.texto,
                side=ft.BorderSide(1, interfaz.borde),
                shape=ft.RoundedRectangleBorder(radius=RADIO_BOTON_ESTANDAR),
                padding=ft.Padding.symmetric(horizontal=10, vertical=6),
            ),
            on_click=self.abrir_en_historial,
        )
        self.texto_resumen = ft.Text("Escribí un criterio para buscar pedidos", size=11, color=interfaz.secundario)
        self.lista_resultados = ft.ListView(
            expand=not apilar_vertical,
            height=320 if apilar_vertical else None,
            spacing=6,
        )
        self.barra_busqueda = self._construir_barra()
        self.contenedor_resultados = self._construir_panel_resultados()
        self._actualizar_estilos_alcance()

    def _actualizar_estilos_alcance(self) -> None:
        self.btn_todos.style = _estilo_chip_alcance(self.interfaz, not self.estado.solo_turno_actual)
        self.btn_turno.style = _estilo_chip_alcance(self.interfaz, self.estado.solo_turno_actual)

    def _actualizar_pagina(self) -> None:
        page = getattr(self.interfaz, "page", None)
        if page is not None and getattr(page, "controls", None):
            try:
                page.update()
            except Exception:
                pass

    def _construir_barra(self) -> ft.Container:
        fila_campo = ft.Row(
            [self.campo_busqueda, self.btn_limpiar],
            spacing=4,
            expand=not self.es_estrecho,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        fila_controles = ft.Row(
            [self.btn_todos, self.btn_turno, self.btn_historial],
            spacing=6,
            wrap=True,
            run_spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        contenido: ft.Control = (
            ft.Column([fila_campo, fila_controles], spacing=8, tight=True)
            if self.es_estrecho
            else ft.Row([fila_campo, fila_controles], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        )
        return ft.Container(
            bgcolor=self.interfaz.superficie,
            border=ft.Border.all(1, self.interfaz.borde),
            border_radius=RADIO_TARJETA_RAIZ,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            padding=ft.Padding.symmetric(horizontal=12, vertical=8),
            shadow=sombra_tarjeta_sync(self.es_oscuro, sutil=True),
            content=contenido,
        )

    def _construir_panel_resultados(self) -> ft.Container:
        cabecera = fila_cabecera_responsiva(
            self.texto_resumen,
            ft.Row(
                [
                    ft.TextButton("Abrir en Historial", icon=ft.Icons.OPEN_IN_NEW, on_click=self.abrir_en_historial),
                    ft.TextButton(
                        "Limpiar",
                        icon=ft.Icons.CLEAR,
                        on_click=lambda _e: self.restaurar_tarjetas(actualizar_pagina=True),
                    ),
                ],
                spacing=4,
                tight=True,
            ),
            spacing=8,
            run_spacing=4,
        )
        contenido = ft.Column(
            [cabecera, self.lista_resultados],
            expand=not self.apilar_vertical,
            tight=self.apilar_vertical,
            spacing=8,
        )
        tarjeta = tarjeta_panel_sync(
            self.interfaz,
            titulo="Resultados de búsqueda de pedidos",
            subtitulo="Coincidencias ordenadas de la más reciente a la más antigua",
            icono=ft.Icons.SEARCH,
            color_acento=ROJO,
            contenido=contenido,
            expand=not self.apilar_vertical,
        )
        return ft.Container(
            content=tarjeta,
            visible=False,
            height=None if self.apilar_vertical else self.altura_desktop,
            expand=not self.apilar_vertical,
        )

    def restaurar_tarjetas(self, *, actualizar_pagina: bool = True) -> None:
        if self.estado.debouncer is not None:
            self.estado.debouncer.cancel()
        self.estado.termino = ""
        self.campo_busqueda.value = ""
        self.btn_limpiar.visible = False
        self.contenedor_resultados.visible = False
        self.contenedor_tarjetas.visible = True
        self.lista_resultados.controls.clear()
        self.texto_resumen.value = ""
        if actualizar_pagina:
            self._actualizar_pagina()

    def abrir_en_historial(self, _e: Any = None) -> None:
        termino_actual = normalizar_termino_busqueda(self.campo_busqueda.value or self.estado.termino)
        if hasattr(self.interfaz, "mostrar_historial_pedidos"):
            try:
                self.interfaz.mostrar_historial_pedidos(termino_inicial=termino_actual)
            except TypeError:
                self.interfaz.mostrar_historial_pedidos()

    def _recargar_tras_accion(self) -> None:
        if hasattr(self.interfaz, "actualizar_listas"):
            self.interfaz.actualizar_listas()
        else:
            self.ejecutar_busqueda(self.estado.termino, forzar_corto=True, actualizar_pagina=True)

    def ejecutar_busqueda(
        self,
        termino_raw: str,
        *,
        forzar_corto: bool = False,
        actualizar_pagina: bool = True,
    ) -> None:
        termino = normalizar_termino_busqueda(termino_raw)
        self.estado.termino = termino
        self.btn_limpiar.visible = bool(termino)

        if not termino:
            self.contenedor_resultados.visible = False
            self.contenedor_tarjetas.visible = True
            self.lista_resultados.controls.clear()
            self.texto_resumen.value = ""
            if actualizar_pagina:
                self._actualizar_pagina()
            return

        if len(termino) < 2 and not forzar_corto:
            if actualizar_pagina:
                self._actualizar_pagina()
            return

        rol_activo = str(getattr(getattr(self.interfaz, "usuario_actual", None), "role", "") or "").lower()
        validar_rol_busqueda_panel_operador(rol_activo)

        order_store = getattr(self.interfaz, "order_store", None)
        if order_store is None or not hasattr(order_store, "buscar_pedidos"):
            return

        resultado = order_store.buscar_pedidos(
            termino,
            solo_turno_actual=self.estado.solo_turno_actual,
            incluir_anulados=not self.estado.solo_turno_actual,
            limit=DEFAULT_LIMIT_BUSQUEDA_PEDIDOS,
            rol=rol_activo,
        )
        self.texto_resumen.value = renderizar_resultados_busqueda_operador(
            self.interfaz,
            self.lista_resultados,
            resultado,
            on_limpiar=lambda _ev: self.restaurar_tarjetas(actualizar_pagina=True),
            on_ampliar_todos=lambda _ev: self.cambiar_alcance(False),
            on_recargar=self._recargar_tras_accion,
        )
        self.contenedor_tarjetas.visible = False
        self.contenedor_resultados.visible = True
        if actualizar_pagina:
            self._actualizar_pagina()

    def cambiar_alcance(self, solo_turno: bool) -> None:
        if self.estado.solo_turno_actual == solo_turno:
            return
        self.estado.solo_turno_actual = solo_turno
        self._actualizar_estilos_alcance()
        termino_actual = normalizar_termino_busqueda(self.campo_busqueda.value or self.estado.termino)
        if termino_actual:
            self.ejecutar_busqueda(termino_actual, forzar_corto=True, actualizar_pagina=True)
        else:
            self._actualizar_pagina()

    def _al_escribir(self, e: Any) -> None:
        valor = str(getattr(e.control, "value", "") or "")
        if not valor.strip():
            self.restaurar_tarjetas(actualizar_pagina=True)
            return
        self.btn_limpiar.visible = True
        if self.estado.debouncer is not None:
            self.estado.debouncer.debounce(
                lambda texto=valor: ejecutar_en_loop_ui(
                    getattr(self.interfaz, "page", None),
                    lambda: self.ejecutar_busqueda(texto, forzar_corto=False, actualizar_pagina=True),
                )
            )

    def _al_enviar(self, e: Any) -> None:
        if self.estado.debouncer is not None:
            self.estado.debouncer.cancel()
        valor = str(getattr(e.control, "value", "") or self.campo_busqueda.value or "")
        self.ejecutar_busqueda(valor, forzar_corto=True, actualizar_pagina=True)

    def registrar_en_interfaz(self) -> ft.Column:
        self.interfaz._panel_busqueda_operador_cont = self.contenedor_resultados
        self.interfaz._refrescar_buscador_operador = (
            lambda: self.ejecutar_busqueda(self.estado.termino, forzar_corto=True, actualizar_pagina=False)
            if self.estado.termino
            else None
        )
        self.interfaz._buscador_operador_api = {
            "campo_busqueda": self.campo_busqueda,
            "btn_limpiar": self.btn_limpiar,
            "btn_todos": self.btn_todos,
            "btn_turno": self.btn_turno,
            "btn_historial": self.btn_historial,
            "lista_resultados": self.lista_resultados,
            "texto_resumen": self.texto_resumen,
            "contenedor_resultados": self.contenedor_resultados,
            "contenedor_tarjetas": self.contenedor_tarjetas,
            "ejecutar_busqueda": self.ejecutar_busqueda,
            "restaurar_tarjetas": self.restaurar_tarjetas,
            "cambiar_alcance": self.cambiar_alcance,
            "abrir_en_historial": self.abrir_en_historial,
        }
        if self.estado.termino:
            self.ejecutar_busqueda(self.estado.termino, forzar_corto=True, actualizar_pagina=False)
        return ft.Column(
            [self.barra_busqueda, self.contenedor_resultados, self.contenedor_tarjetas],
            spacing=10,
            expand=not self.apilar_vertical,
            tight=self.apilar_vertical,
        )


def construir_bloque_buscador_operador(
    interfaz: Any,
    contenedor_tarjetas: ft.Control,
    *,
    apilar_vertical: bool = False,
    altura_desktop: int | None = None,
) -> ft.Control:
    """Envuelve las dos tarjetas del operador con una barra buscadora y panel de resultados."""
    usuario = getattr(interfaz, "usuario_actual", None)
    rol = str(getattr(usuario, "role", "") or "").strip().lower()
    if rol != "operador" or not buscador_operador_habilitado():
        interfaz._refrescar_buscador_operador = None
        interfaz._panel_busqueda_operador_cont = None
        interfaz._buscador_operador_api = None
        return contenedor_tarjetas

    controlador = _BuscadorPedidosOperadorController(
        interfaz,
        contenedor_tarjetas,
        apilar_vertical=apilar_vertical,
        altura_desktop=altura_desktop,
    )
    return controlador.registrar_en_interfaz()


__all__ = [
    "ALTURA_BARRA_BUSCADOR_OPERADOR_PX",
    "ENV_BUSCADOR_PEDIDOS_OPERADOR",
    "buscador_operador_habilitado",
    "construir_bloque_buscador_operador",
]

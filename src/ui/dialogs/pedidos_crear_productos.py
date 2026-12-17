"""Componente modular Flet para seleccionar productos y ajustar cantidades al cargar un remito."""

from __future__ import annotations

import os
from typing import Any, Callable

import flet as ft

from ...core.exceptions import OrderValidationError
from ...core.remito_descuento_seleccion import (
    MAX_OBSERVACION_SELECCION_CHARS,
    DecisionLineaRemito,
    LineaRemitoSeleccionable,
    ResumenSeleccionRemito,
    construir_lineas_seleccionables_remito,
    validar_y_aplicar_seleccion_remito,
)
from ..design import colores_de
from ..theme import ROJO
from .pedidos_crear_productos_fila import (
    aplicar_estado_visual_fila_remito,
    construir_fila_producto_remito,
    parsear_entero_estricto,
    resumir_estado_filas_remito,
)

ENV_UI_SELECCION_PRODUCTOS_REMITO = "STOCKAGENT_UI_SELECCION_PRODUCTOS_REMITO"


def seleccion_productos_remito_habilitada() -> bool:
    """Indica si el selector de productos del remito está habilitado (kill switch por env)."""
    valor = str(os.environ.get(ENV_UI_SELECCION_PRODUCTOS_REMITO, "1") or "1").strip().lower()
    return valor not in ("0", "false", "no", "off")


class SelectorProductosRemito:
    """Panel reactivo dentro del diálogo de pedido para elegir qué productos y cantidades descontar."""

    def __init__(
        self,
        interfaz: Any,
        on_cambio: Callable[[], None] | None = None,
    ) -> None:
        self.interfaz = interfaz
        self._on_cambio = on_cambio
        self._habilitado = seleccion_productos_remito_habilitada()
        self._cargado = False
        self._lineas_catalogadas: list[LineaRemitoSeleccionable] = []
        self._lineas_no_catalogadas: list[LineaRemitoSeleccionable] = []
        self._filas_estado: list[dict[str, Any]] = []

        self.txt_resumen = ft.Text("", size=11, weight=ft.FontWeight.W_600)
        self.txt_aviso_vacio = ft.Text("", size=11, color=ft.Colors.RED_400, visible=False)
        self.txt_no_catalogados = ft.Text("", size=11, color=ft.Colors.AMBER_400, visible=False)
        self.lista_filas = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO)
        self.caja_lista = ft.Container(content=self.lista_filas, height=200)
        self.input_observacion = ft.TextField(
            label="Motivo del ajuste (opcional)",
            hint_text="ej: falta física en estantería o entrega parcial",
            max_length=MAX_OBSERVACION_SELECCION_CHARS,
            dense=True,
            visible=False,
        )

        self.btn_todos = ft.TextButton("Todos", icon=ft.Icons.SELECT_ALL, on_click=self.seleccionar_todos)
        self.btn_restablecer = ft.TextButton(
            "Restablecer", icon=ft.Icons.RESTART_ALT, on_click=self.restablecer_original
        )

        self.contenedor = ft.Container(
            visible=False,
            bgcolor=ft.Colors.BLUE_GREY_900 if getattr(interfaz, "modo_oscuro", False) else ft.Colors.GREY_50,
            border=ft.Border.all(1, getattr(interfaz, "borde", ft.Colors.GREY_400)),
            border_radius=10,
            padding=10,
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Row(
                                [ft.Icon(ft.Icons.FACT_CHECK_OUTLINED, size=18, color=ROJO), ft.Text("Productos a descontar", size=13, weight=ft.FontWeight.BOLD)],
                                spacing=6,
                            ),
                            ft.Row([self.btn_todos, self.btn_restablecer], spacing=2),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        wrap=True,
                    ),
                    self.txt_resumen,
                    self.caja_lista,
                    self.txt_aviso_vacio,
                    self.txt_no_catalogados,
                    self.input_observacion,
                ],
                spacing=6,
                tight=True,
            ),
        )

    @property
    def habilitado(self) -> bool:
        return self._habilitado

    @property
    def filas_estado(self) -> list[dict[str, Any]]:
        return self._filas_estado

    @property
    def lineas_catalogadas(self) -> list[LineaRemitoSeleccionable]:
        return list(self._lineas_catalogadas)

    @property
    def lineas_no_catalogadas(self) -> list[LineaRemitoSeleccionable]:
        return list(self._lineas_no_catalogadas)

    def limpiar(self, *, actualizar_ui: bool = True) -> None:
        """Limpia y oculta el selector (al cambiar de comprobante o ante error/duplicado)."""
        self._cargado = False
        self._lineas_catalogadas.clear()
        self._lineas_no_catalogadas.clear()
        self._filas_estado.clear()
        self.lista_filas.controls.clear()
        self.txt_resumen.value, self.txt_aviso_vacio.value, self.txt_no_catalogados.value = "", "", ""
        self.txt_aviso_vacio.visible = self.txt_no_catalogados.visible = False
        self.input_observacion.value, self.input_observacion.visible = "", False
        self.contenedor.visible = False
        if actualizar_ui and getattr(self.interfaz, "page", None):
            self.interfaz.page.update()

    def cargar_desde_documento(self, datos_doc: Any, stock_manager: Any) -> None:
        """Construye la lista seleccionable a partir del documento parseado (todos marcados por defecto)."""
        if not self._habilitado or datos_doc is None:
            self.limpiar(actualizar_ui=False)
            return

        catalogadas, no_catalogadas = construir_lineas_seleccionables_remito(datos_doc, stock_manager)
        self._cargado = True
        self._lineas_catalogadas = catalogadas
        self._lineas_no_catalogadas = no_catalogadas
        self._filas_estado.clear()
        self.lista_filas.controls.clear()
        self.input_observacion.value = ""

        for linea in catalogadas:
            fila_ctrl, estado = construir_fila_producto_remito(
                self.interfaz,
                linea,
                on_checkbox=self._al_cambiar_checkbox,
                on_ajustar=self._ajustar_cantidad,
                on_escribir=self._al_escribir_cantidad,
            )
            self._filas_estado.append(estado)
            self.lista_filas.controls.append(fila_ctrl)

        if not catalogadas:
            self.caja_lista.height = 48
            self.lista_filas.controls.append(
                ft.Text("No se detectaron productos del catálogo activo en este comprobante.", size=12, color=ft.Colors.AMBER_400)
            )
        else:
            self.caja_lista.height = min(220, max(76, len(catalogadas) * 58))

        if no_catalogadas:
            ejemplos = ", ".join(f"[{nc.codigo}]" if nc.codigo else nc.nombre_producto[:28] for nc in no_catalogadas[:4])
            extra = f" (+{len(no_catalogadas) - 4})" if len(no_catalogadas) > 4 else ""
            self.txt_no_catalogados.value = f"Fuera de catálogo ({len(no_catalogadas)}, no descontables): {ejemplos}{extra}"
            self.txt_no_catalogados.visible = True
        else:
            self.txt_no_catalogados.value, self.txt_no_catalogados.visible = "", False

        self.contenedor.visible = True
        self._actualizar_resumen(notificar_ui=False)

    def _al_cambiar_checkbox(self, estado: dict[str, Any]) -> None:
        linea: LineaRemitoSeleccionable = estado["linea"]
        if bool(estado["checkbox"].value):
            restaurar = max(1, min(linea.cantidad_remito, int(estado.get("ultima_cantidad_valida") or linea.cantidad_remito)))
            estado["txt_cantidad"].value = str(restaurar)
            estado["ultima_cantidad_valida"] = restaurar
        aplicar_estado_visual_fila_remito(estado)
        self._actualizar_resumen()

    def _ajustar_cantidad(self, estado: dict[str, Any], delta: int) -> None:
        linea: LineaRemitoSeleccionable = estado["linea"]
        actual = parsear_entero_estricto(estado["txt_cantidad"].value or "")
        if actual is None:
            actual = int(estado.get("ultima_cantidad_valida") or linea.cantidad_remito)
        nuevo = actual + delta
        if nuevo <= 0:
            estado["checkbox"].value = False
            estado["txt_cantidad"].value = "0"
        else:
            acotado = min(linea.cantidad_remito, nuevo)
            estado["checkbox"].value = True
            estado["txt_cantidad"].value = str(acotado)
            estado["ultima_cantidad_valida"] = acotado
        aplicar_estado_visual_fila_remito(estado)
        self._actualizar_resumen()

    def _al_escribir_cantidad(self, estado: dict[str, Any]) -> None:
        linea: LineaRemitoSeleccionable = estado["linea"]
        val = parsear_entero_estricto(estado["txt_cantidad"].value or "")
        if val == 0:
            estado["checkbox"].value = False
        elif val is not None and 1 <= val <= linea.cantidad_remito:
            estado["ultima_cantidad_valida"] = val
        aplicar_estado_visual_fila_remito(estado)
        self._actualizar_resumen()

    def seleccionar_todos(self, _e: Any = None) -> None:
        """Marca todos los productos catalogados restaurando su última cantidad válida."""
        for estado in self._filas_estado:
            linea: LineaRemitoSeleccionable = estado["linea"]
            restaurar = max(1, min(linea.cantidad_remito, int(estado.get("ultima_cantidad_valida") or linea.cantidad_remito)))
            estado["checkbox"].value = True
            estado["txt_cantidad"].value = str(restaurar)
            estado["ultima_cantidad_valida"] = restaurar
            aplicar_estado_visual_fila_remito(estado)
        self._actualizar_resumen()

    def restablecer_original(self, _e: Any = None) -> None:
        """Marca todos los productos y restablece todas las cantidades al 100% del remito."""
        for estado in self._filas_estado:
            linea: LineaRemitoSeleccionable = estado["linea"]
            estado["checkbox"].value = True
            estado["txt_cantidad"].value = str(linea.cantidad_remito)
            estado["ultima_cantidad_valida"] = linea.cantidad_remito
            aplicar_estado_visual_fila_remito(estado)
        self.input_observacion.value = ""
        self._actualizar_resumen()

    def _actualizar_resumen(self, *, notificar_ui: bool = True) -> None:
        sel_prod, tot_prod, sel_u, tot_u_remito, hay_invalido = resumir_estado_filas_remito(self._filas_estado)
        tiene_ajustes = tot_prod > 0 and (sel_prod < tot_prod or sel_u < tot_u_remito)
        colores = colores_de(self.interfaz)

        if tot_prod == 0:
            self.txt_resumen.value, self.txt_resumen.color = "0 productos catalogados detectados", ft.Colors.AMBER_400
            self.txt_aviso_vacio.visible, self.input_observacion.visible = False, False
        elif hay_invalido:
            self.txt_resumen.value = f"{sel_prod}/{tot_prod} prod. · Revisá las cantidades marcadas en rojo"
            self.txt_resumen.color = ft.Colors.RED_400
            self.txt_aviso_vacio.visible, self.input_observacion.visible = False, True
        elif sel_prod == 0 or sel_u == 0:
            self.txt_resumen.value = f"0/{tot_prod} prod. · 0/{tot_u_remito} u. (Sin productos seleccionados)"
            self.txt_resumen.color = ft.Colors.RED_400
            self.txt_aviso_vacio.value = "Seleccioná al menos un producto con cantidad mayor a cero para confirmar."
            self.txt_aviso_vacio.visible, self.input_observacion.visible = True, False
        elif tiene_ajustes:
            self.txt_resumen.value = f"{sel_prod}/{tot_prod} prod. · {sel_u}/{tot_u_remito} u. (Selección parcial)"
            self.txt_resumen.color = ft.Colors.AMBER_400
            self.txt_aviso_vacio.visible, self.input_observacion.visible = False, True
        else:
            self.txt_resumen.value = f"{sel_prod}/{tot_prod} prod. · {sel_u}/{tot_u_remito} u. (Remito completo)"
            self.txt_resumen.color = colores.exito
            self.txt_aviso_vacio.visible, self.input_observacion.visible = False, False

        if notificar_ui:
            if callable(self._on_cambio):
                self._on_cambio()
            if getattr(self.interfaz, "page", None):
                self.interfaz.page.update()

    def obtener_seleccion_validada(self) -> tuple[dict[str, int], ResumenSeleccionRemito] | None:
        """Valida los controles actuales y retorna `(seleccion_cantidades, resumen)` o `None` si inactivo."""
        if not self._habilitado or not self._cargado:
            return None
        if not self._lineas_catalogadas:
            raise OrderValidationError("El comprobante no contiene productos catalogados para descontar.", campo="seleccion")

        decisiones: list[DecisionLineaRemito] = []
        for estado in self._filas_estado:
            linea: LineaRemitoSeleccionable = estado["linea"]
            if not bool(estado["checkbox"].value):
                decisiones.append(DecisionLineaRemito(codigo=linea.codigo, seleccionado=False, cantidad_descontar=0))
                continue
            val = parsear_entero_estricto(estado["txt_cantidad"].value or "")
            if val is None:
                raise OrderValidationError(
                    f"Ingresá una cantidad entera válida para [{linea.codigo}] {linea.nombre_producto}.",
                    campo="cantidad",
                )
            decisiones.append(DecisionLineaRemito(codigo=linea.codigo, seleccionado=True, cantidad_descontar=val))

        return validar_y_aplicar_seleccion_remito(
            self._lineas_catalogadas,
            decisiones,
            observacion=str(self.input_observacion.value or ""),
        )

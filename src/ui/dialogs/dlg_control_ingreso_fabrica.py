"""Diálogo para el control y recepción guiada de mercadería de fábrica por escaneo."""

from __future__ import annotations

import logging
from typing import Any

import flet as ft

from .control_ingreso_fabrica_views import (
    construir_dialogo_control_fabrica,
    construir_fila_lector,
    formatear_etiqueta_cierre_parcial,
    formatear_progreso_remito,
)
from .ingreso_fabrica_archivo import resolver_stock_manager_fabrica
from .picking_plan_shared import (
    actualizar_banner_resultado_escaneo,
    construir_banner_escaneo_inicial,
    construir_fila_picking_guiado,
    safe_focus,
)

logger = logging.getLogger(__name__)


def _registrar_items_en_stock(interfaz: Any, items: dict[str, int], contexto: str) -> None:
    if not items:
        return
    sm = resolver_stock_manager_fabrica(interfaz)(interfaz.menu.ruta_excel_base)
    try:
        sm.registrar_ingreso_fabrica(items, sobrescribir=False)
    except Exception as exc_sm:
        logger.warning("Error al registrar %s en stock: %s", contexto, exc_sm)


class _ControlIngresoFabricaController:
    """Controlador de estado y eventos para el control guiado de remitos de fábrica."""

    def __init__(self, interfaz: Any) -> None:
        self.interfaz = interfaz
        self.es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
        self.picker_nom = (
            interfaz.usuario_actual.nombre_identificador
            if getattr(interfaz, "usuario_actual", None)
            else "Picker"
        )
        planes_activos = interfaz.order_store.listar_planes_ingreso_fabrica(estado="en_proceso")
        planes_pendientes = interfaz.order_store.listar_planes_ingreso_fabrica(estado="pendiente")
        candidatos = planes_activos + planes_pendientes
        self.plan_actual_id: int | None = candidatos[0]["id"] if candidatos else None

        self.lbl_plan_titulo = ft.Text(
            "Control de Recepción de Fábrica",
            size=15,
            weight=ft.FontWeight.BOLD,
            color=interfaz.texto,
        )
        self.lbl_progreso_txt = ft.Text(
            "0.0% (0 / 0 un.)",
            size=13,
            weight=ft.FontWeight.BOLD,
            color=ft.Colors.GREEN_400,
        )
        self.barra_progreso = ft.ProgressBar(
            value=0.0,
            color=ft.Colors.GREEN_600,
            bgcolor=ft.Colors.GREY_300,
            height=10,
        )
        self.banner_feedback = construir_banner_escaneo_inicial(
            "Escanee cada bulto o producto recibido para verificarlo contra el remito.",
            self.es_oscuro,
        )
        self.txt_cantidad = ft.TextField(
            value="1",
            label="Cant.",
            dense=True,
            width=70,
            text_align=ft.TextAlign.CENTER,
        )
        self.txt_lector = ft.TextField(
            label="Escanear Código de Barras o SKU recibido...",
            dense=True,
            expand=True,
            autofocus=True,
            on_submit=self.procesar_escaneo,
        )
        self.lista_items = ft.ListView(expand=True, spacing=4, height=250)
        self.btn_cierre_parcial = ft.Button(
            "📅 Cierre Parcial del Día",
            icon=ft.Icons.SAVE,
            bgcolor=ft.Colors.AMBER_800,
            color=ft.Colors.WHITE,
            disabled=True,
            on_click=self.al_cierre_parcial,
        )
        self.btn_confirmar_stock = ft.Button(
            "✔ Finalizar Cierre Definitivo",
            icon=ft.Icons.CHECK_CIRCLE,
            bgcolor=ft.Colors.GREEN_700,
            color=ft.Colors.WHITE,
            disabled=True,
            on_click=self.al_confirmar_ingreso_stock,
        )
        self.selector_planes_fabrica = ft.Dropdown(
            label="Remito de Fábrica a Controlar",
            options=[
                ft.dropdown.Option(
                    key=str(p["id"]),
                    text=f"#{p['id']} - {p['nombre_remito']} ({p['porcentaje']}%)",
                )
                for p in candidatos
            ],
            value=str(self.plan_actual_id) if self.plan_actual_id else None,
            dense=True,
            expand=True,
            on_select=self._al_cambiar_plan_dropdown,
        )
        self.actualizar_vista_plan()

    def _renderizar_sin_plan(self) -> None:
        self.lbl_plan_titulo.value = "No hay remitos de fábrica pendientes de control."
        self.lbl_progreso_txt.value = ""
        self.barra_progreso.value = 0.0
        self.lista_items.controls.clear()
        self.txt_lector.disabled = True
        self.btn_cierre_parcial.disabled = True
        self.btn_confirmar_stock.disabled = True
        self.interfaz.page.update()

    def actualizar_vista_plan(self) -> None:
        pid = self.plan_actual_id
        if not pid:
            self._renderizar_sin_plan()
            return

        plan = self.interfaz.order_store.obtener_plan_ingreso_fabrica(pid)
        if not plan:
            return

        porc = float(plan.get("porcentaje", 0.0))
        tot = int(plan.get("articulos_esperados", 0))
        ctrl = int(plan.get("articulos_controlados", 0))
        ingr = int(plan.get("articulos_ingresados", 0))
        pend_ingreso = max(0, ctrl - ingr)

        self.lbl_plan_titulo.value = f"📥 #{plan['id']} - {plan['nombre_remito']}"
        txt_progreso, valor_barra = formatear_progreso_remito(
            porcentaje=porc,
            articulos_controlados=ctrl,
            articulos_esperados=tot,
            articulos_ingresados=ingr,
        )
        self.lbl_progreso_txt.value = txt_progreso
        self.barra_progreso.value = valor_barra

        self.btn_cierre_parcial.disabled = pend_ingreso <= 0
        self.btn_cierre_parcial.content = formatear_etiqueta_cierre_parcial(pend_ingreso)
        self.btn_confirmar_stock.disabled = ctrl <= 0

        self.lista_items.controls.clear()
        for it in self.interfaz.order_store.obtener_items_plan_ingreso_fabrica(pid):
            ctrl_it = it["cantidad_controlada"]
            ingr_it = it.get("cantidad_ingresada", 0)
            cant_txt = f"{ctrl_it} / {it['cantidad_esperada']} un."
            if ingr_it > 0:
                cant_txt += f" ({ingr_it} en stock)"
            self.lista_items.controls.append(
                construir_fila_picking_guiado(
                    codigo=it["codigo"],
                    descripcion=it["descripcion"],
                    cant_txt=cant_txt,
                    completado=bool(it["completado"]),
                    en_progreso=ctrl_it > 0,
                    color_texto_base=self.interfaz.texto,
                    es_oscuro=self.es_oscuro,
                )
            )
        self.interfaz.page.update()

    def procesar_escaneo(self, _e: ft.Event) -> None:
        codigo = (self.txt_lector.value or "").strip()
        pid = self.plan_actual_id
        if not codigo or not pid:
            return

        try:
            cant_val = max(1, int(self.txt_cantidad.value or 1))
        except ValueError:
            cant_val = 1

        res = self.interfaz.order_store.registrar_escaneo_item_ingreso_fabrica(
            plan_id=pid,
            codigo_escaneado=codigo,
            cantidad=cant_val,
            picker=self.picker_nom,
        )

        self.txt_lector.value = ""
        self.txt_cantidad.value = "1"
        safe_focus(self.interfaz, self.txt_lector)

        if res["exito"]:
            actualizar_banner_resultado_escaneo(
                self.banner_feedback,
                True,
                f"✔ {res['codigo']} ({res['descripcion']}): {res['cantidad_actual']} / {res['cantidad_esperada']} un. controladas.",
                self.es_oscuro,
            )
            self.interfaz.sincronizar_sesiones(
                aviso_colaborativo=f"📦 Fábrica #{pid}: {self.picker_nom} verificó {res['codigo']} ({res['porcentaje']}%)"
            )
        else:
            actualizar_banner_resultado_escaneo(
                self.banner_feedback,
                False,
                f"⛔ {res.get('mensaje', 'Error en control')}",
                self.es_oscuro,
            )

        self.actualizar_vista_plan()

    def _al_cambiar_plan_dropdown(self, _e: ft.Event) -> None:
        if self.selector_planes_fabrica.value:
            self.plan_actual_id = int(self.selector_planes_fabrica.value)
            self.actualizar_vista_plan()

    async def al_cierre_parcial(self, _e: ft.Event) -> None:
        pid = self.plan_actual_id
        if not pid:
            return

        def ejecutar() -> None:
            res_parcial = self.interfaz.order_store.registrar_cierre_parcial_ingreso_fabrica(
                pid, picker=self.picker_nom
            )
            if not res_parcial.get("exito"):
                return
            _registrar_items_en_stock(
                self.interfaz,
                res_parcial.get("items_a_ingresar", {}),
                "cierre parcial",
            )
            total_u = res_parcial.get("articulos_ingresados_parcial", 0)
            self.interfaz.sincronizar_sesiones(
                aviso_colaborativo=f"📦 Cierre parcial remito #{pid} por {self.picker_nom}: +{total_u} un. verificadas ingresadas al stock central."
            )

        await self.interfaz.ejecutar_tarea(f"Registrando Cierre Parcial Fábrica #{pid}", ejecutar)
        self.interfaz.actualizar_estado()
        self.actualizar_vista_plan()
        self.interfaz.notificar(
            f"¡Cierre parcial del remito #{pid} registrado! Las unidades verificadas ya ingresaron al stock central."
        )

    async def al_confirmar_ingreso_stock(self, _e: ft.Event) -> None:
        pid = self.plan_actual_id
        if not pid:
            return
        if not self.interfaz.order_store.obtener_plan_ingreso_fabrica(pid):
            return

        self.interfaz.page.pop_dialog()

        def ejecutar() -> None:
            res_fin = self.interfaz.order_store.finalizar_plan_ingreso_fabrica(
                pid, picker=self.picker_nom
            )
            items_controlados = res_fin.get("items_controlados", {})
            _registrar_items_en_stock(self.interfaz, items_controlados, "ingreso en catálogo central")
            total_u = sum(items_controlados.values()) if items_controlados else 0
            total_total = res_fin.get("articulos_controlados", 0)
            self.interfaz.sincronizar_sesiones(
                aviso_colaborativo=f"🎉 Ingreso de fábrica #{pid} completado por {self.picker_nom}: total verificado {total_total} un. ({total_u} un. en cierre final)."
            )

        await self.interfaz.ejecutar_tarea(f"Finalizando Ingreso de Fábrica #{pid}", ejecutar)
        self.interfaz.actualizar_estado()
        self.interfaz.notificar(f"¡Ingreso de fábrica #{pid} completado y cerrado definitivamente!")

    def construir_dialogo(self) -> ft.AlertDialog:
        ancho = (
            self.interfaz.ancho_adaptable(680)
            if hasattr(self.interfaz, "ancho_adaptable")
            else 680
        )
        fila_lector = construir_fila_lector(
            txt_lector=self.txt_lector,
            txt_cantidad=self.txt_cantidad,
            on_escanear=self.procesar_escaneo,
        )
        return construir_dialogo_control_fabrica(
            self.interfaz,
            ancho=ancho,
            selector_planes=self.selector_planes_fabrica,
            lbl_plan_titulo=self.lbl_plan_titulo,
            lbl_progreso_txt=self.lbl_progreso_txt,
            barra_progreso=self.barra_progreso,
            banner_feedback=self.banner_feedback,
            fila_lector=fila_lector,
            lista_items=self.lista_items,
            btn_cierre_parcial=self.btn_cierre_parcial,
            btn_confirmar_stock=self.btn_confirmar_stock,
            on_pausar=lambda _: self.interfaz.page.pop_dialog(),
        )

    def mostrar(self) -> None:
        self.interfaz.page.show_dialog(self.construir_dialogo())
        self.interfaz.page.update()
        safe_focus(self.interfaz, self.txt_lector)


def mostrar_control_ingreso_fabrica(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Ventana interactiva para que el picker controle físicamente el remito de fábrica por escaneo."""
    if not interfaz.exigir_roles("picker", "administrador", "operador", "master"):
        return

    _ControlIngresoFabricaController(interfaz).mostrar()


__all__ = ["mostrar_control_ingreso_fabrica"]

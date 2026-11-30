"""Diálogo modal para el Centro Unificado de Reportes de StockAgent."""

from __future__ import annotations

from datetime import datetime
import logging
from pathlib import Path
from typing import Any

import flet as ft

from ...paths import application_root
from .reportes_config import (
    DESCRIPCIONES_REPORTE as _DESCRIPCIONES_REPORTE,
    REPORTES_CON_PERIODO,
    VISIBILIDAD_CAMPOS_REPORTE,
    ejecutar_generacion_reporte,
    resolver_rango_fechas as _resolver_rango_fechas,
)
from .reportes_views import (
    cargar_opciones_transporte,
    construir_botones_formato,
    construir_dialogo_reportes,
    construir_encabezado_reportes,
    crear_controles_parametros,
)

logger = logging.getLogger(__name__)

# Compatibilidad interna
_cargar_opciones_transporte = cargar_opciones_transporte
_crear_controles_parametros = crear_controles_parametros
_construir_encabezado_reportes = construir_encabezado_reportes


def mostrar_centro_reportes(interfaz: Any) -> None:
    """Abre la ventana modal del Centro Unificado de Reportes."""
    if not interfaz.usuario_actual:
        interfaz.notificar("Debes iniciar sesión para acceder a los reportes.")
        return

    usuario_nombre = (
        getattr(interfaz.usuario_actual, "display_name", None)
        or getattr(interfaz.usuario_actual, "username", "Operador")
    )
    carpeta_informes = Path(application_root()) / "data" / "informes"
    carpeta_informes.mkdir(parents=True, exist_ok=True)
    hoy_str = datetime.now().strftime("%Y-%m-%d")

    ctrls = crear_controles_parametros(interfaz, hoy_str)
    tipo_reporte = ctrls["tipo_reporte"]
    preset_periodo = ctrls["preset_periodo"]
    fila_fechas_custom = ctrls["fila_fechas_custom"]

    def _actualizar_visibilidad_fechas(_e: ft.Event | None = None) -> None:
        usa_fechas = tipo_reporte.value in REPORTES_CON_PERIODO
        preset_periodo.visible = usa_fechas
        fila_fechas_custom.visible = usa_fechas and preset_periodo.value == "personalizado"
        if interfaz.page:
            interfaz.page.update()

    def al_cambiar_tipo(_e: ft.Event | None = None) -> None:
        sel = str(tipo_reporte.value or "stock_critico")
        ctrls["descripcion_reporte"].value = _DESCRIPCIONES_REPORTE.get(sel, "")
        visibles = set(VISIBILIDAD_CAMPOS_REPORTE.get(sel, ()))
        for clave in (
            "transporte_filtro",
            "modo_movimiento",
            "orden_movimientos",
            "sku_kardex_input",
            "chk_conteo_ciego",
            "filtro_ubicacion_input",
            "ventana_rotacion",
        ):
            ctrls[clave].visible = clave in visibles
        _actualizar_visibilidad_fechas()

    tipo_reporte.on_select = al_cambiar_tipo
    preset_periodo.on_select = _actualizar_visibilidad_fechas

    estado_indicador = ft.Text("", size=12, color=ft.Colors.GREEN_400, visible=False)
    progreso = ft.ProgressBar(visible=False, height=4)

    def ejecutar_generacion(formato: str) -> None:
        progreso.visible = True
        estado_indicador.visible = True
        estado_indicador.value = f"Generando reporte en formato {formato.upper()}..."
        estado_indicador.color = interfaz.secundario
        if interfaz.page:
            interfaz.page.update()

        try:
            preset_val = str(preset_periodo.value or "hoy")
            f_desde, f_hasta = _resolver_rango_fechas(
                preset_val,
                str(ctrls["fecha_desde_input"].value or ""),
                str(ctrls["fecha_hasta_input"].value or ""),
            )
            params = {
                "f_desde": f_desde,
                "f_hasta": f_hasta,
                "preset": preset_val,
                "orden": str(ctrls["orden_movimientos"].value or "catalog"),
                "modo": str(ctrls["modo_movimiento"].value or "ambos"),
                "conteo_ciego": bool(ctrls["chk_conteo_ciego"].value),
                "filtro_ubicacion": str(ctrls["filtro_ubicacion_input"].value or ""),
                "sku_kardex": str(ctrls["sku_kardex_input"].value or ""),
                "dias_rotacion": int(ctrls["ventana_rotacion"].value or 30),
                "transporte": ctrls["transporte_filtro"].value,
            }
            ruta_generada = ejecutar_generacion_reporte(
                str(tipo_reporte.value or ""),
                interfaz=interfaz,
                carpeta=carpeta_informes,
                formato=formato,
                usuario=usuario_nombre,
                params=params,
            )

            progreso.visible = False
            if ruta_generada and ruta_generada.exists():
                estado_indicador.value = f"Reporte generado con éxito: {ruta_generada.name}"
                estado_indicador.color = ft.Colors.GREEN_400
                if interfaz.page:
                    interfaz.page.update()
                interfaz.abrir_informe(ruta_especifica=ruta_generada)
            else:
                estado_indicador.value = "No se pudo generar el reporte solicitado."
                estado_indicador.color = ft.Colors.RED_400
                if interfaz.page:
                    interfaz.page.update()
        except Exception as exc:
            logger.error("Error al generar reporte: %s", exc, exc_info=True)
            progreso.visible = False
            estado_indicador.value = f"Error al generar reporte: {exc}"
            estado_indicador.color = ft.Colors.RED_400
            if interfaz.page:
                interfaz.page.update()

    btn_pdf, btn_excel = construir_botones_formato(
        on_generar_pdf=lambda _: ejecutar_generacion("pdf"),
        on_generar_excel=lambda _: ejecutar_generacion("xlsx"),
    )

    contenido = ft.Container(
        width=600,
        padding=16,
        content=ft.Column(
            [
                construir_encabezado_reportes(interfaz),
                ft.Divider(color=interfaz.borde),
                ft.Text(
                    "Parámetros del Reporte",
                    weight=ft.FontWeight.BOLD,
                    size=13,
                    color=interfaz.texto,
                ),
                tipo_reporte,
                ft.Container(
                    content=ctrls["descripcion_reporte"],
                    padding=ft.Padding.only(left=4, bottom=6),
                ),
                ctrls["transporte_filtro"],
                ctrls["modo_movimiento"],
                ctrls["orden_movimientos"],
                preset_periodo,
                fila_fechas_custom,
                ctrls["sku_kardex_input"],
                ctrls["chk_conteo_ciego"],
                ctrls["filtro_ubicacion_input"],
                ctrls["ventana_rotacion"],
                ft.Container(height=6),
                progreso,
                estado_indicador,
                ft.Container(height=10),
                ft.Text(
                    "Selecciona el formato de salida:",
                    size=12,
                    weight=ft.FontWeight.W_500,
                    color=interfaz.texto,
                ),
                ft.Row([btn_pdf, btn_excel], spacing=12, alignment=ft.MainAxisAlignment.START),
            ],
            spacing=10,
            tight=True,
            scroll=ft.ScrollMode.AUTO,
        ),
    )

    dialogo = construir_dialogo_reportes(
        interfaz,
        contenido=contenido,
        on_cerrar=lambda _e: interfaz.page.pop_dialog(),
    )
    interfaz.page.show_dialog(dialogo)


__all__ = ["mostrar_centro_reportes"]

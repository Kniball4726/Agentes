"""Componentes de presentación y controles del Centro Unificado de Reportes."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..theme import ROJO
from .reportes_config import (
    DESCRIPCIONES_REPORTE,
    OPCIONES_REPORTE,
    opciones_dropdown,
)


def cargar_opciones_transporte() -> list[ft.DropdownOption]:
    """Carga la lista de empresas de transporte configuradas para el filtrado opcional."""
    opciones = [ft.DropdownOption("TODOS", "Todos los transportes")]
    try:
        from ...orders import LOGISTICA_OPCIONES

        for log in LOGISTICA_OPCIONES:
            opciones.append(ft.DropdownOption(log, log))
    except Exception:
        pass
    return opciones


def crear_controles_parametros(interfaz: Any, hoy_str: str) -> dict[str, Any]:
    """Construye los controles de entrada parametrizables para los distintos tipos de reporte."""
    tipo_reporte = ft.Dropdown(
        label="Seleccionar Tipo de Reporte",
        value="stock_critico",
        options=opciones_dropdown(OPCIONES_REPORTE),
        dense=True,
        expand=True,
    )
    descripcion_reporte = ft.Text(
        DESCRIPCIONES_REPORTE["stock_critico"],
        size=12,
        color=interfaz.secundario,
    )
    transporte_filtro = ft.Dropdown(
        label="Filtrar por Transporte / Logística (Opcional)",
        value="TODOS",
        options=cargar_opciones_transporte(),
        dense=True,
        visible=False,
    )
    modo_movimiento = ft.Dropdown(
        label="Vista / Contenido del Reporte",
        value="ambos",
        options=opciones_dropdown(
            (
                ("ambos", "Consolidado (Salidas + Ingresos)"),
                ("cierre_admin", "Consolidado Administrador (Suma Total)"),
                ("salidas", "Sólo Salidas de Stock"),
                ("ingresos", "Sólo Ingresos de Stock"),
            )
        ),
        dense=True,
        visible=False,
    )
    orden_movimientos = ft.Dropdown(
        label="Ordenamiento",
        value="catalog",
        options=opciones_dropdown(
            (
                ("catalog", "Orden de Catálogo"),
                ("ubicacion", "Por Ubicación"),
                ("volume", "Por Mayor Volumen"),
                ("alpha", "Alfabético"),
            )
        ),
        dense=True,
        visible=False,
    )
    preset_periodo = ft.Dropdown(
        label="Período",
        value="hoy",
        options=opciones_dropdown(
            (
                ("hoy", "Jornada de Hoy"),
                ("ayer", "Ayer"),
                ("7d", "Últimos 7 días"),
                ("30d", "Últimos 30 días"),
                ("personalizado", "Rango personalizado (AAAA-MM-DD)"),
            )
        ),
        dense=True,
        visible=False,
    )
    fecha_desde_input = ft.TextField(
        label="Desde (AAAA-MM-DD)", value=hoy_str, dense=True, expand=True
    )
    fecha_hasta_input = ft.TextField(
        label="Hasta (AAAA-MM-DD)", value=hoy_str, dense=True, expand=True
    )
    fila_fechas_custom = ft.Row([fecha_desde_input, fecha_hasta_input], spacing=8, visible=False)
    sku_kardex_input = ft.TextField(
        label="Código SKU o nombre del producto",
        hint_text="ej: UT-2156 o Taladro",
        dense=True,
        visible=False,
    )
    chk_conteo_ciego = ft.Checkbox(
        label="Conteo ciego (ocultar stock actual del sistema para control real)",
        value=True,
        visible=False,
    )
    filtro_ubicacion_input = ft.TextField(
        label="Filtrar por pasillo / ubicación (opcional)",
        hint_text="ej: A-01",
        dense=True,
        visible=False,
    )
    ventana_rotacion = ft.Dropdown(
        label="Ventana de análisis",
        value="30",
        options=opciones_dropdown(
            (
                ("7", "Últimos 7 días"),
                ("15", "Últimos 15 días"),
                ("30", "Últimos 30 días"),
                ("60", "Últimos 60 días"),
                ("90", "Últimos 90 días"),
            )
        ),
        dense=True,
        visible=False,
    )
    return {
        "tipo_reporte": tipo_reporte,
        "descripcion_reporte": descripcion_reporte,
        "transporte_filtro": transporte_filtro,
        "modo_movimiento": modo_movimiento,
        "orden_movimientos": orden_movimientos,
        "preset_periodo": preset_periodo,
        "fecha_desde_input": fecha_desde_input,
        "fecha_hasta_input": fecha_hasta_input,
        "fila_fechas_custom": fila_fechas_custom,
        "sku_kardex_input": sku_kardex_input,
        "chk_conteo_ciego": chk_conteo_ciego,
        "filtro_ubicacion_input": filtro_ubicacion_input,
        "ventana_rotacion": ventana_rotacion,
    }


def construir_encabezado_reportes(interfaz: Any) -> ft.Row:
    """Construye el título y subtítulo del Centro Unificado de Reportes."""
    return ft.Row(
        [
            ft.Icon(ft.Icons.ASSESSMENT, size=28, color=ROJO),
            ft.Column(
                [
                    ft.Text(
                        "Centro Unificado de Reportes",
                        size=18,
                        weight=ft.FontWeight.BOLD,
                        color=interfaz.texto,
                    ),
                    ft.Text(
                        "Genera informes operativos, de stock, movimientos y auditoría para imprimir o exportar.",
                        size=11,
                        color=interfaz.secundario,
                    ),
                ],
                spacing=2,
                expand=True,
            ),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def construir_botones_formato(
    on_generar_pdf: Callable[[Any], None],
    on_generar_excel: Callable[[Any], None],
) -> tuple[ft.Button, ft.Button]:
    """Crea los botones de exportación a PDF y planilla Excel."""
    btn_pdf = ft.Button(
        "Generar PDF (Ver / Imprimir)",
        icon=ft.Icons.PICTURE_AS_PDF,
        bgcolor=ROJO,
        color=ft.Colors.WHITE,
        height=42,
        on_click=on_generar_pdf,
        tooltip="Abre el informe en el visor web para visualizar o imprimir directamente",
    )
    btn_excel = ft.Button(
        "Exportar Excel (.xlsx)",
        icon=ft.Icons.TABLE_CHART,
        bgcolor=ft.Colors.GREEN_700,
        color=ft.Colors.WHITE,
        height=42,
        on_click=on_generar_excel,
        tooltip="Exporta los datos tabulados a una planilla de cálculo Excel",
    )
    return btn_pdf, btn_excel


def construir_dialogo_reportes(
    interfaz: Any,
    contenido: ft.Container,
    on_cerrar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal principal de reportes."""
    return ft.AlertDialog(
        content=contenido,
        actions=[interfaz.boton_dialogo("Cerrar", on_cerrar)],
        actions_alignment=ft.MainAxisAlignment.END,
    )


__all__ = [
    "cargar_opciones_transporte",
    "crear_controles_parametros",
    "construir_encabezado_reportes",
    "construir_botones_formato",
    "construir_dialogo_reportes",
]

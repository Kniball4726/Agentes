"""Diálogo modal para el Radar de Consumo Anómalo y Detección de Desvíos de Demanda."""

from __future__ import annotations

from typing import Any
import flet as ft

from ...anomaly_detector import (
    AlertaConsumoAnomalo,
    ejecutar_diagnostico_integral_anomalias,
    notificar_anomalias_detectadas,
)
from ..design import grilla_tarjetas_responsiva
from .anomalias_views import (
    construir_dialogo_anomalias,
    crear_caja_kpi,
    crear_estado_vacio_anomalias,
    crear_tarjeta_alerta,
)


def mostrar_dialogo_anomalias(interfaz: Any, _e: ft.Event | None = None) -> None:
    """Ventana analítica para visualizar desvíos de demanda, picos inusuales y velocidad de agotamiento."""
    if not interfaz.exigir_roles("administrador", "master"):
        return

    modo_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    color_sec = getattr(interfaz, "secundario", ft.Colors.GREY_400)

    # Contenedores de las 3 categorías
    lista_picos = ft.ListView(expand=True, spacing=6, height=330)
    lista_masivos = ft.ListView(expand=True, spacing=6, height=330)
    lista_agotamiento = ft.ListView(expand=True, spacing=6, height=330)

    # Indicadores KPI
    kpi_picos = ft.Text("0", size=20, weight=ft.FontWeight.BOLD, color=ft.Colors.AMBER_400)
    kpi_masivos = ft.Text("0", size=20, weight=ft.FontWeight.BOLD, color=ft.Colors.RED_400)
    kpi_agotamiento = ft.Text("0", size=20, weight=ft.FontWeight.BOLD, color=ft.Colors.ORANGE_400)

    alertas_actuales: dict[str, list[AlertaConsumoAnomalo]] = {
        "picos": [],
        "descuentos_masivos": [],
        "agotamiento": [],
    }

    def actualizar_datos() -> None:
        try:
            from ...inventory import StockManager

            sm = StockManager(interfaz.menu.ruta_excel_base)
            diag = ejecutar_diagnostico_integral_anomalias(sm.product_store)
        except Exception as e:
            interfaz.notificar(f"Error al analizar anomalías: {e}")
            return

        alertas_actuales["picos"] = diag.get("picos", [])
        alertas_actuales["descuentos_masivos"] = diag.get("descuentos_masivos", [])
        alertas_actuales["agotamiento"] = diag.get("agotamiento", [])

        # Actualizar contadores KPI
        kpi_picos.value = str(len(alertas_actuales["picos"]))
        kpi_masivos.value = str(len(alertas_actuales["descuentos_masivos"]))
        kpi_agotamiento.value = str(len(alertas_actuales["agotamiento"]))

        # Renderizar Picos
        lista_picos.controls.clear()
        if not alertas_actuales["picos"]:
            lista_picos.controls.append(
                crear_estado_vacio_anomalias(
                    "✅ No se detectaron picos anómalos de demanda hoy.", color_sec
                )
            )
        else:
            for a in alertas_actuales["picos"]:
                lista_picos.controls.append(
                    crear_tarjeta_alerta(a, modo_oscuro=modo_oscuro, color_secundario=color_sec)
                )

        # Renderizar Descuentos Masivos
        lista_masivos.controls.clear()
        if not alertas_actuales["descuentos_masivos"]:
            lista_masivos.controls.append(
                crear_estado_vacio_anomalias(
                    "✅ No hay comprobantes con salidas individuales superiores al 50% de stock.",
                    color_sec,
                )
            )
        else:
            for a in alertas_actuales["descuentos_masivos"]:
                lista_masivos.controls.append(
                    crear_tarjeta_alerta(a, modo_oscuro=modo_oscuro, color_secundario=color_sec)
                )

        # Renderizar Agotamiento Acelerado
        lista_agotamiento.controls.clear()
        if not alertas_actuales["agotamiento"]:
            lista_agotamiento.controls.append(
                crear_estado_vacio_anomalias(
                    "✅ Ningún artículo presenta proyección crítica de agotamiento (< 3 días).",
                    color_sec,
                )
            )
        else:
            for a in alertas_actuales["agotamiento"]:
                lista_agotamiento.controls.append(
                    crear_tarjeta_alerta(a, modo_oscuro=modo_oscuro, color_secundario=color_sec)
                )

        interfaz.page.update()

    def enviar_alertas_telegram(_e: ft.Event | None = None) -> None:
        todas = (
            alertas_actuales["picos"]
            + alertas_actuales["descuentos_masivos"]
            + alertas_actuales["agotamiento"]
        )
        if not todas:
            interfaz.notificar("No hay anomalías detectadas para notificar.")
            return

        from ...inventory import StockManager

        sm = StockManager(interfaz.menu.ruta_excel_base)
        enviadas = notificar_anomalias_detectadas(todas, sm.product_store, notificar_telegram=True)
        interfaz.notificar(
            f"Se registraron y despacharon {enviadas} alertas analíticas correctamente."
        )

    fila_kpis = grilla_tarjetas_responsiva(
        [
            crear_caja_kpi(
                "Picos de Demanda",
                kpi_picos,
                ft.Icons.BOLT,
                ft.Colors.AMBER_400,
                modo_oscuro=modo_oscuro,
                color_secundario=color_sec,
            ),
            crear_caja_kpi(
                "Descuentos > 50%",
                kpi_masivos,
                ft.Icons.WARNING_ROUNDED,
                ft.Colors.RED_400,
                modo_oscuro=modo_oscuro,
                color_secundario=color_sec,
            ),
            crear_caja_kpi(
                "Agotamiento < 3d",
                kpi_agotamiento,
                ft.Icons.HOURGLASS_BOTTOM,
                ft.Colors.ORANGE_400,
                modo_oscuro=modo_oscuro,
                color_secundario=color_sec,
            ),
        ],
        interfaz=interfaz,
        compacto=True,
        spacing=8,
        run_spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )

    tabs = ft.Tabs(
        length=3,
        expand=True,
        content=ft.Column(
            expand=True,
            controls=[
                ft.TabBar(
                    tabs=[
                        ft.Tab(label="Picos Inusuales", icon=ft.Icons.BOLT),
                        ft.Tab(label="Descuentos Masivos", icon=ft.Icons.OUTPUT),
                        ft.Tab(label="Agotamiento Acelerado", icon=ft.Icons.HOURGLASS_EMPTY),
                    ]
                ),
                ft.TabBarView(
                    expand=True,
                    controls=[lista_picos, lista_masivos, lista_agotamiento],
                ),
            ],
        ),
    )

    ancho_dlg = interfaz.ancho_adaptable(680) if hasattr(interfaz, "ancho_adaptable") else 680
    alto_dlg = interfaz.alto_adaptable(480) if hasattr(interfaz, "alto_adaptable") else 480
    dialogo = construir_dialogo_anomalias(
        interfaz,
        ancho_dlg=ancho_dlg,
        alto_dlg=alto_dlg,
        fila_kpis=fila_kpis,
        tabs=tabs,
        on_telegram=enviar_alertas_telegram,
        on_actualizar=lambda _e: actualizar_datos(),
        on_cerrar=lambda _e: interfaz.page.pop_dialog(),
    )

    interfaz.page.show_dialog(dialogo)
    actualizar_datos()


__all__ = ["mostrar_dialogo_anomalias"]

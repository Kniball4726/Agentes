"""Tarjeta compacta de analítica conversacional del chatbot para el panel de Métricas."""

from __future__ import annotations

from typing import Any

import flet as ft

from ..design import grilla_tarjetas_responsiva
from .analytics_widgets import (
    tarjeta_kpi_analytics as _tarjeta_kpi,
    tarjeta_tabla_metrica as _tarjeta_tabla_metrica,
)


def construir_bloque_analitica_chatbot(interfaz: Any, dias: int = 30) -> ft.Container:
    """Construye una sección compacta con métricas del asistente bot (últimos N días)."""
    store = getattr(interfaz, "order_store", None)
    if store is None or not hasattr(store, "obtener_metricas_chatbot"):
        return _tarjeta_tabla_metrica(
            interfaz,
            "Analítica del Asistente Bot",
            ft.Column(),
            mensaje_vacio="Analítica del asistente no disponible",
        )

    m = store.obtener_metricas_chatbot(dias=dias)
    total = int(m.get("total_interacciones", 0) or 0)
    if total == 0:
        return _tarjeta_tabla_metrica(
            interfaz,
            f"Analítica del Asistente Bot (últimos {dias} días)",
            ft.Column(),
            mensaje_vacio="Sin interacciones del chatbot registradas en este período",
        )

    kpis_bot = grilla_tarjetas_responsiva(
        [
            _tarjeta_kpi(interfaz, "Consultas Bot", str(total), ft.Icons.SMART_TOY, ft.Colors.INDIGO_400),
            _tarjeta_kpi(
                interfaz,
                "Reconocimiento",
                f"{m.get('tasa_reconocimiento', 0.0)}%",
                ft.Icons.CHECK_CIRCLE_OUTLINE,
                ft.Colors.GREEN_500,
            ),
            _tarjeta_kpi(
                interfaz,
                "Fallback",
                f"{m.get('tasa_fallback', 0.0)}%",
                ft.Icons.HELP_OUTLINE,
                ft.Colors.AMBER_600,
            ),
            _tarjeta_kpi(
                interfaz,
                "Escalamientos",
                f"{m.get('tasa_escalamiento', 0.0)}%",
                ft.Icons.FORUM,
                ft.Colors.ORANGE_500,
            ),
            _tarjeta_kpi(
                interfaz,
                "Utilidad",
                f"{m.get('tasa_utilidad', 0.0)}%" if m.get("total_feedback", 0) else "N/A",
                ft.Icons.THUMB_UP_ALT_OUTLINED,
                ft.Colors.TEAL_500,
            ),
        ],
        interfaz=interfaz,
        compacto=True,
        spacing=8,
        run_spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )

    detalle = ft.Column(spacing=4)
    por_rol = m.get("fallback_por_rol") or []
    if por_rol:
        detalle.controls.append(
            ft.Text("Fallback por rol:", size=11, weight=ft.FontWeight.BOLD, color=interfaz.texto)
        )
        for item in por_rol[:4]:
            detalle.controls.append(
                ft.Text(
                    f"• {item['rol'].capitalize()}: {item['tasa_fallback']}% fallback "
                    f"({item['fallbacks']}/{item['total']} · {item['escalados']} escalado/s)",
                    size=11,
                    color=interfaz.secundario,
                )
            )

    sin_cob = m.get("top_sin_cobertura") or []
    if sin_cob:
        detalle.controls.append(
            ft.Text("Consultas sin cobertura:", size=11, weight=ft.FontWeight.BOLD, color=interfaz.texto)
        )
        for consulta, veces in sin_cob[:4]:
            detalle.controls.append(
                ft.Text(
                    f"• ({veces}x) \"{consulta[:70]}\"",
                    size=11,
                    color=interfaz.secundario,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                )
            )

    cuerpo = ft.Column([kpis_bot, detalle], spacing=8)
    return _tarjeta_tabla_metrica(
        interfaz,
        f"Analítica del Asistente Bot (últimos {dias} días)",
        cuerpo,
    )


__all__ = ["construir_bloque_analitica_chatbot"]

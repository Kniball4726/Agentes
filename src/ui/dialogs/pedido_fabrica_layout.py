"""Piezas de presentación compartidas por la revisión del pedido a fábrica."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import flet as ft

from ..design import boton_cancelar

ANCHO_DIALOGO = 920


def es_compacto(interfaz: Any) -> bool:
    """True si la ventana es angosta y la tabla debe usar el modo resumido."""
    try:
        movil = getattr(interfaz, "es_pantalla_movil", False)
    except Exception:
        movil = False
    if isinstance(movil, bool) and movil:
        return True
    ancho = getattr(getattr(interfaz, "page", None), "width", None)
    try:
        return isinstance(ancho, (int, float)) and 0 < float(ancho) < 760
    except (TypeError, ValueError):
        return False


def ancho_ajustado(interfaz: Any) -> int:
    """Ancho del diálogo acotado al tamaño real de la ventana."""
    ancho = getattr(getattr(interfaz, "page", None), "width", None)
    try:
        if isinstance(ancho, (int, float)) and ancho > 0:
            return max(320, min(ANCHO_DIALOGO, int(ancho) - 48))
    except (TypeError, ValueError):
        pass
    return ANCHO_DIALOGO


@dataclass
class BarraTotales:
    """Resumen vivo: total, cantidad de productos y diferencia contra la sugerencia."""

    control: ft.Container
    sugerido: int
    _total: ft.Text
    _productos: ft.Text
    _diferencia: ft.Text
    _colores: Any

    def actualizar(self, total: int, productos: int) -> None:
        self._total.value = f"{total} u."
        self._productos.value = f"{productos} producto{'s' if productos != 1 else ''}"
        diferencia = total - self.sugerido
        if diferencia == 0:
            self._diferencia.value = "Sin cambios respecto de la sugerencia"
            self._diferencia.color = self._colores.secundario
        else:
            signo = "+" if diferencia > 0 else ""
            self._diferencia.value = f"Diferencia: {signo}{diferencia} u."
            self._diferencia.color = (
                self._colores.exito if diferencia < 0 else self._colores.advertencia
            )


def crear_barra_totales(colores: Any, sugerido: int) -> BarraTotales:
    total = ft.Text("0 u.", size=16, weight=ft.FontWeight.BOLD, color=colores.texto)
    productos = ft.Text("0 productos", size=11, color=colores.secundario)
    diferencia = ft.Text("Sin cambios", size=11, color=colores.secundario)

    control = ft.Container(
        content=ft.Row(
            [
                ft.Column([total, productos], spacing=0),
                ft.Container(expand=True),
                diferencia,
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding.symmetric(horizontal=12, vertical=8),
        border=ft.Border.all(1, colores.borde),
        border_radius=8,
        bgcolor=colores.superficie_suave,
    )
    return BarraTotales(
        control=control,
        sugerido=sugerido,
        _total=total,
        _productos=productos,
        _diferencia=diferencia,
        _colores=colores,
    )


def mostrar_sin_reposicion(interfaz: Any) -> None:
    """Avisa que no hay productos críticos y no permite generar una planilla vacía."""
    page = interfaz.page
    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Text("Pedido a fábrica"),
        content=ft.Text(
            "No hay productos que requieran reposición en este momento. "
            "No se generó ninguna planilla.",
            size=12,
        ),
        actions=[boton_cancelar("Cerrar", lambda _e: page.pop_dialog())],
    )
    page.show_dialog(dialogo)

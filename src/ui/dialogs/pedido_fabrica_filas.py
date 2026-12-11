"""Filas editables de la vista previa del pedido a fábrica (solo presentación)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import flet as ft

from ...stock.pedido_fabrica_revision import MAX_CANTIDAD_LINEA, LineaRevision
from ..design import campo_numerico, marcar_error

ANCHO_CANTIDAD = 92


def _chip(texto: str, color: Any, fondo: Any) -> ft.Container:
    return ft.Container(
        content=ft.Text(texto, size=10, weight=ft.FontWeight.BOLD, color=color),
        bgcolor=fondo,
        border_radius=6,
        padding=ft.Padding.symmetric(horizontal=6, vertical=2),
    )


@dataclass
class FilaRevision:
    """Fila de la tabla de revisión con su campo de cantidad asociado."""

    linea: LineaRevision
    campo: ft.TextField
    chip: ft.Container
    control: ft.Control
    _etiqueta_chip: Callable[[int], tuple[str, Any, Any]] = field(repr=False)

    @property
    def codigo(self) -> str:
        return self.linea.codigo

    def cantidad(self) -> int | None:
        """Cantidad ingresada, o ``None`` si el campo está vacío o no es numérico."""
        texto = str(getattr(self.campo, "value", "") or "").strip()
        if not texto:
            return None
        try:
            return int(texto)
        except ValueError:
            return None

    def marcar(self, mensaje: str | None) -> None:
        marcar_error(self.campo, mensaje)

    def refrescar(self) -> None:
        """Actualiza el chip de estado según la cantidad ingresada."""
        cantidad = self.cantidad()
        texto, color, fondo = self._etiqueta_chip(-1 if cantidad is None else cantidad)
        self.chip.content.value = texto
        self.chip.content.color = color
        self.chip.bgcolor = fondo


def _etiqueta_estado(linea: LineaRevision, colores: Any) -> Callable[[int], tuple[str, Any, Any]]:
    def _resolver(cantidad: int) -> tuple[str, Any, Any]:
        if cantidad < 0 or cantidad > MAX_CANTIDAD_LINEA:
            return ("Inválida", colores.error, colores.fondo_error)
        if cantidad == 0:
            return ("Excluido", colores.advertencia, colores.fondo_advertencia)
        if cantidad == linea.sugerida:
            return ("Sugerida", colores.secundario, colores.superficie_suave)
        if cantidad < linea.sugerida:
            return ("Reduce", colores.advertencia, colores.fondo_advertencia)
        return ("Aumenta", colores.exito, colores.fondo_exito)

    return _resolver


def _texto_celda(valor: Any, ancho: int, colores: Any, *, align: Any = None) -> ft.Text:
    return ft.Text(
        str(valor),
        size=11,
        color=colores.texto,
        width=ancho,
        text_align=align or ft.TextAlign.CENTER,
        no_wrap=True,
    )


def crear_fila_revision(
    interfaz: Any,
    linea: LineaRevision,
    *,
    colores: Any,
    compacto: bool = False,
    al_cambiar: Callable[[], None] | None = None,
) -> FilaRevision:
    """Construye una fila de revisión con su campo de cantidad editable."""
    campo = campo_numerico(
        "Cantidad",
        valor=linea.confirmada,
        width=ANCHO_CANTIDAD,
        dense=True,
        text_size=12,
        text_align=ft.TextAlign.CENTER,
        on_change=(lambda _e: al_cambiar()) if al_cambiar else None,
    )
    etiqueta_chip = _etiqueta_estado(linea, colores)
    texto_chip, color_chip, fondo_chip = etiqueta_chip(linea.confirmada)
    chip = _chip(texto_chip, color_chip, fondo_chip)

    titulo = ft.Column(
        [
            ft.Text(
                linea.nombre or linea.codigo,
                size=12,
                weight=ft.FontWeight.W_600,
                color=colores.texto,
                max_lines=2,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
            ft.Text(
                f"Cód. {linea.codigo} · Sugerida {linea.sugerida} · Stock {linea.stock}",
                size=10,
                color=colores.secundario,
            ),
        ],
        spacing=1,
        expand=True,
    )

    if compacto:
        contenido = ft.Row(
            [
                titulo,
                ft.Column(
                    [campo, chip],
                    spacing=4,
                    horizontal_alignment=ft.CrossAxisAlignment.END,
                ),
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
    else:
        contenido = ft.Row(
            [
                _texto_celda(linea.codigo, 96, colores, align=ft.TextAlign.LEFT),
                titulo,
                _texto_celda(linea.stock, 58, colores),
                _texto_celda(linea.minimo, 52, colores),
                _texto_celda(linea.maximo, 52, colores),
                _texto_celda(linea.backorder, 62, colores),
                campo,
                ft.Container(content=chip, width=78, alignment=ft.Alignment.CENTER),
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    control = ft.Container(
        content=contenido,
        padding=ft.Padding.symmetric(horizontal=10, vertical=6),
        border=ft.Border.only(bottom=ft.BorderSide(1, colores.borde)),
    )

    fila = FilaRevision(
        linea=linea,
        campo=campo,
        chip=chip,
        control=control,
        _etiqueta_chip=etiqueta_chip,
    )
    return fila


def crear_encabezado_revision(interfaz: Any, *, colores: Any, compacto: bool = False) -> ft.Control:
    """Encabezado de columnas de la tabla de revisión."""
    def _titulo(texto: str, ancho: int, align: Any = ft.TextAlign.CENTER) -> ft.Text:
        return ft.Text(
            texto,
            size=10,
            weight=ft.FontWeight.BOLD,
            color=colores.secundario,
            width=ancho,
            text_align=align,
        )

    if compacto:
        columnas = [
            ft.Text(
                "Producto",
                size=10,
                weight=ft.FontWeight.BOLD,
                color=colores.secundario,
                expand=True,
            ),
            _titulo("A pedir", ANCHO_CANTIDAD),
        ]
    else:
        columnas = [
            _titulo("CÓDIGO", 96, ft.TextAlign.LEFT),
            ft.Text(
                "PRODUCTO",
                size=10,
                weight=ft.FontWeight.BOLD,
                color=colores.secundario,
                expand=True,
            ),
            _titulo("STOCK", 58),
            _titulo("MÍN.", 52),
            _titulo("MÁX.", 52),
            _titulo("BACKORDER", 62),
            _titulo("A PEDIR", ANCHO_CANTIDAD),
            _titulo("ESTADO", 78),
        ]

    return ft.Container(
        content=ft.Row(
            columnas,
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding.symmetric(horizontal=10, vertical=8),
        bgcolor=colores.superficie_suave,
        border=ft.Border.only(bottom=ft.BorderSide(1, colores.borde)),
    )

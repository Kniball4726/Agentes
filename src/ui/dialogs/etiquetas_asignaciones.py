"""Controles para distribuir productos del remito entre cajas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import flet as ft

from ...labels import (
    MAX_BULTOS_ETIQUETA_MANUAL,
    AsignacionProductoCaja,
    ProductoRemitoEtiquetable,
)


class PanelAsignacionesCajas:
    """Permite asignar productos del remito y su lote/vencimiento a cada caja."""

    def __init__(self, interfaz: Any, bultos_iniciales: int = 1) -> None:
        self.interfaz = interfaz
        self._productos: tuple[ProductoRemitoEtiquetable, ...] = ()
        self._filas_por_caja: list[list[dict[str, Any]]] = []
        self.lista_cajas = ft.Column(spacing=10, tight=True)
        self.contenedor = ft.Container(
            content=ft.Column(
                [
                    ft.Text(
                        "Productos y trazabilidad por caja",
                        size=13,
                        weight=ft.FontWeight.BOLD,
                        color=interfaz.texto,
                    ),
                    self.lista_cajas,
                ],
                spacing=8,
                tight=True,
            ),
            padding=10,
            border_radius=8,
            border=ft.Border.all(1, interfaz.borde),
            bgcolor=ft.Colors.BLUE_GREY_900 if getattr(interfaz, "modo_oscuro", True) else ft.Colors.GREY_50,
        )
        self.sincronizar_cantidad(bultos_iniciales, actualizar_ui=False)

    def establecer_productos(self, productos: tuple[ProductoRemitoEtiquetable, ...]) -> None:
        self._productos = tuple(productos)
        self._actualizar_ui()

    def sincronizar_cantidad(self, nueva_cantidad: int, *, actualizar_ui: bool = True) -> None:
        cantidad = max(1, min(MAX_BULTOS_ETIQUETA_MANUAL, int(nueva_cantidad)))
        while len(self._filas_por_caja) < cantidad:
            self._filas_por_caja.append([])
        self._filas_por_caja = self._filas_por_caja[:cantidad]
        self._actualizar_ui(actualizar_ui=actualizar_ui)

    def _opciones_producto(self, fila_actual: dict[str, Any]) -> list[ft.DropdownOption]:
        opciones: list[ft.DropdownOption] = []
        for producto in self._productos:
            asignado_otros = sum(
                self._leer_cantidad(fila)
                for filas in self._filas_por_caja
                for fila in filas
                if fila is not fila_actual and fila["producto"].value == str(producto.linea_id)
            )
            disponible = max(0, producto.cantidad - asignado_otros)
            descripcion = f"{producto.nombre} ({producto.codigo}) · quedan {disponible}"
            opciones.append(ft.DropdownOption(key=str(producto.linea_id), text=descripcion))
        return opciones

    @staticmethod
    def _leer_cantidad(fila: dict[str, Any]) -> int:
        try:
            return max(0, int(str(fila["cantidad"].value or "").strip()))
        except ValueError:
            return 0

    def _actualizar_disponibilidad(self, fila: dict[str, Any]) -> None:
        seleccion = fila["producto"].value
        producto = next((p for p in self._productos if str(p.linea_id) == str(seleccion)), None)
        if producto is None:
            fila["disponible"].value = ""
            return
        otros = sum(
            self._leer_cantidad(otra)
            for filas in self._filas_por_caja
            for otra in filas
            if otra is not fila and otra["producto"].value == str(producto.linea_id)
        )
        fila["disponible"].value = (
            f"Disponible para esta asignación: {max(0, producto.cantidad - otros)} "
            f"de {producto.cantidad}"
        )

    def _crear_fila(self, indice_caja: int) -> dict[str, Any]:
        fila: dict[str, Any] = {}
        producto = ft.Dropdown(
            label="Producto del remito *",
            options=[],
            dense=True,
            expand=True,
            on_select=lambda _e: self._al_editar(),
        )
        cantidad = ft.TextField(
            label="Cant. *",
            keyboard_type=ft.KeyboardType.NUMBER,
            width=78,
            dense=True,
            on_change=lambda _e: self._al_editar(),
        )
        lote = ft.TextField(
            label="Lote *",
            hint_text="N.º de lote",
            expand=True,
            dense=True,
        )
        vencimiento = ft.TextField(
            label="Vencimiento *",
            hint_text="DD/MM/AAAA",
            width=128,
            dense=True,
        )
        disponible = ft.Text("", size=11, color=self.interfaz.secundario)
        btn_quitar = ft.IconButton(
            icon=ft.Icons.DELETE_OUTLINE,
            tooltip="Quitar asignación",
            icon_color=ft.Colors.RED_400,
            on_click=lambda _e: self._quitar_fila(fila, indice_caja),
        )
        fila.update(
            producto=producto,
            cantidad=cantidad,
            lote=lote,
            vencimiento=vencimiento,
            disponible=disponible,
            control=ft.Container(
                content=ft.Column(
                    [
                        ft.Row([producto, cantidad, btn_quitar], wrap=True, spacing=6),
                        ft.Row([lote, vencimiento], wrap=True, spacing=6),
                        disponible,
                    ],
                    spacing=4,
                    tight=True,
                ),
                padding=6,
                border=ft.Border.all(1, self.interfaz.borde),
                border_radius=6,
            ),
        )
        return fila

    def _quitar_fila(self, fila: dict[str, Any], indice_caja: int) -> None:
        self._filas_por_caja[indice_caja].remove(fila)
        self._actualizar_ui()

    def _al_editar(self) -> None:
        self._actualizar_ui()

    def _actualizar_ui(self, *, actualizar_ui: bool = True) -> None:
        controles: list[ft.Control] = []
        for indice_caja, filas in enumerate(self._filas_por_caja):
            titulo = ft.Text(f"Caja {indice_caja + 1}", weight=ft.FontWeight.BOLD, size=12)
            boton_agregar = ft.OutlinedButton(
                "Agregar producto",
                icon=ft.Icons.ADD,
                on_click=lambda _e, idx=indice_caja: self._agregar_fila(idx),
            )
            for fila in filas:
                fila["producto"].options = self._opciones_producto(fila)
                self._actualizar_disponibilidad(fila)
            controles.append(
                ft.Container(
                    content=ft.Column(
                        [ft.Row([titulo, boton_agregar], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)]
                        + [fila["control"] for fila in filas],
                        spacing=6,
                        tight=True,
                    ),
                    padding=8,
                    border_radius=6,
                    border=ft.Border.all(1, self.interfaz.borde),
                )
            )
        self.lista_cajas.controls = controles
        if actualizar_ui and getattr(self.interfaz, "page", None):
            self.interfaz.page.update()

    def _agregar_fila(self, indice_caja: int) -> None:
        self._filas_por_caja[indice_caja].append(self._crear_fila(indice_caja))
        self._actualizar_ui()

    def obtener_asignaciones(self) -> tuple[tuple[AsignacionProductoCaja, ...], ...]:
        asignaciones_por_caja: list[tuple[AsignacionProductoCaja, ...]] = []
        for indice_caja, filas in enumerate(self._filas_por_caja, start=1):
            asignaciones: list[AsignacionProductoCaja] = []
            for fila in filas:
                producto_id = fila["producto"].value
                cantidad_raw = str(fila["cantidad"].value or "").strip()
                lote = str(fila["lote"].value or "").strip()
                vencimiento_raw = str(fila["vencimiento"].value or "").strip()
                if not producto_id:
                    if cantidad_raw or lote or vencimiento_raw:
                        raise ValueError(f"Selecciona el producto de la asignación en la caja {indice_caja}.")
                    continue
                try:
                    cantidad = int(cantidad_raw)
                except ValueError as exc:
                    raise ValueError(f"Ingresa una cantidad entera para la caja {indice_caja}.") from exc
                if not lote:
                    raise ValueError(f"Debes ingresar el lote del producto en la caja {indice_caja}.")
                try:
                    vencimiento = datetime.strptime(vencimiento_raw, "%d/%m/%Y").date()
                except ValueError as exc:
                    raise ValueError(
                        f"Ingresa un vencimiento válido (DD/MM/AAAA) para la caja {indice_caja}."
                    ) from exc
                asignaciones.append(
                    AsignacionProductoCaja(
                        linea_id=int(producto_id),
                        cantidad=cantidad,
                        lote=lote,
                        fecha_vencimiento=vencimiento,
                    )
                )
            asignaciones_por_caja.append(tuple(asignaciones))
        return tuple(asignaciones_por_caja)

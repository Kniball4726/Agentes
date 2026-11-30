"""Componentes de interfaz y tarjetas visuales para movimientos rápidos de stock."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import flet as ft


@dataclass
class TarjetaProductoMovimiento:
    """Estructura interactiva que encapsula la tarjeta del producto y sus etiquetas reactivas."""

    container: ft.Container
    lbl_nombre: ft.Text
    lbl_codigo: ft.Text
    lbl_barras: ft.Text
    lbl_stock_actual: ft.Text
    lbl_stock_proyectado: ft.Text
    producto_seleccionado: dict[str, Any] = field(default_factory=dict)

    def limpiar(self) -> None:
        """Restablece los campos informativos a su estado inicial sin selección."""
        self.producto_seleccionado.clear()
        self.lbl_nombre.value = "Ningún producto seleccionado"
        self.lbl_codigo.value = "SKU: -"
        self.lbl_barras.value = "Código de barras: -"
        self.lbl_stock_actual.value = "Stock actual: -"
        self.lbl_stock_proyectado.value = "Stock resultante: -"

    def cargar_datos(self, datos: dict[str, Any]) -> None:
        """Carga los datos de un producto localizado y actualiza las etiquetas."""
        self.producto_seleccionado.clear()
        self.producto_seleccionado.update(datos)
        self.lbl_nombre.value = str(datos.get("nombre", ""))
        self.lbl_codigo.value = f"SKU: {datos.get('codigo', '-')}"
        barras = datos.get("barcode") or "Sin código"
        self.lbl_barras.value = f"Código de barras: {barras}"
        self.lbl_stock_actual.value = f"Stock actual: {datos.get('stock_actual', 0)} u."

    def actualizar_proyeccion(self, qty: int, *, es_ingreso: bool, color_tema: str) -> None:
        """Calcula el stock proyectado resultante según el sentido del movimiento."""
        if not self.producto_seleccionado:
            self.lbl_stock_proyectado.value = "Stock resultante: -"
            return
        actual = int(self.producto_seleccionado.get("stock_actual", 0))
        resultante = (actual + qty) if es_ingreso else (actual - qty)
        self.lbl_stock_proyectado.value = f"Stock resultante: {resultante} u."
        self.lbl_stock_proyectado.color = (
            ft.Colors.RED_600 if (not es_ingreso and resultante < 0) else color_tema
        )


def construir_tarjeta_producto_movimiento(
    interfaz: Any,
    color_tema: str,
) -> TarjetaProductoMovimiento:
    """Construye el contenedor visual y las etiquetas informativas del producto seleccionado."""
    lbl_prod_nombre = ft.Text(
        "Ningún producto seleccionado",
        size=13,
        weight=ft.FontWeight.BOLD,
        color=interfaz.texto,
    )
    lbl_prod_codigo = ft.Text("SKU: -", size=12, color=interfaz.secundario)
    lbl_prod_barras = ft.Text("Código de barras: -", size=12, color=interfaz.secundario)
    lbl_prod_stock_actual = ft.Text(
        "Stock actual: -",
        size=13,
        weight=ft.FontWeight.W_500,
        color=interfaz.texto,
    )
    lbl_prod_stock_proyectado = ft.Text(
        "Stock resultante: -",
        size=13,
        weight=ft.FontWeight.BOLD,
        color=color_tema,
    )

    tarjeta_container = ft.Container(
        content=ft.Column(
            [
                ft.Row(
                    [ft.Icon(ft.Icons.INVENTORY_2_OUTLINED, size=20, color=color_tema), lbl_prod_nombre],
                    spacing=8,
                ),
                ft.Row([lbl_prod_codigo, lbl_prod_barras], spacing=20),
                ft.Row(
                    [
                        lbl_prod_stock_actual,
                        ft.Icon(ft.Icons.ARROW_FORWARD, size=14, color=interfaz.secundario),
                        lbl_prod_stock_proyectado,
                    ],
                    spacing=10,
                ),
            ],
            spacing=4,
            tight=True,
        ),
        padding=10,
        border_radius=8,
        border=ft.Border.all(1, ft.Colors.with_opacity(0.3, interfaz.borde)),
        bgcolor=ft.Colors.with_opacity(0.04, interfaz.texto),
    )

    return TarjetaProductoMovimiento(
        container=tarjeta_container,
        lbl_nombre=lbl_prod_nombre,
        lbl_codigo=lbl_prod_codigo,
        lbl_barras=lbl_prod_barras,
        lbl_stock_actual=lbl_prod_stock_actual,
        lbl_stock_proyectado=lbl_prod_stock_proyectado,
    )


def construir_fila_stepper(
    txt_cantidad: ft.TextField,
    on_fijar: Callable[[int], None],
    valores_rapidos: tuple[int, ...] = (1, 5, 10, 50),
) -> ft.Row:
    """Construye los controles de ajuste de cantidad con botones decremento/incremento y sumadores rápidos."""
    def _obtener_int() -> int:
        try:
            return max(1, int(str(txt_cantidad.value or "").strip()))
        except Exception:
            return 1

    return ft.Row(
        [
            ft.IconButton(
                ft.Icons.REMOVE,
                on_click=lambda _: on_fijar(_obtener_int() - 1),
                tooltip="Restar 1",
            ),
            txt_cantidad,
            ft.IconButton(
                ft.Icons.ADD,
                on_click=lambda _: on_fijar(_obtener_int() + 1),
                tooltip="Sumar 1",
            ),
            ft.Container(width=10),
            *[
                ft.Button(
                    f"+{v}",
                    on_click=lambda _e, inc=v: on_fijar(_obtener_int() + inc),
                    height=32,
                )
                for v in valores_rapidos
            ],
        ],
        alignment=ft.MainAxisAlignment.START,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def construir_boton_confirmar(
    *,
    es_ingreso: bool,
    color_tema: str,
    icono_accion: Any,
    on_click: Callable[[Any], None],
) -> ft.Button:
    """Crea el botón principal de confirmación de movimiento con icono y estilo acordes."""
    accion_str = "Entrada" if es_ingreso else "Salida"
    return ft.Button(
        content=ft.Row(
            [
                ft.Icon(icono_accion, size=18, color=ft.Colors.WHITE),
                ft.Text(f"Confirmar {accion_str}", color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD),
            ],
            spacing=6,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        bgcolor=color_tema,
        on_click=on_click,
    )


def construir_campos_formulario_movimiento(
    color_tema: str,
    enum_motivos: Any,
) -> tuple[ft.Switch, ft.TextField, ft.TextField, ft.Dropdown, ft.TextField, ft.Text]:
    """Construye los controles interactivos para captura de SKU, cantidad, motivo y observaciones."""
    switch_modo_continuo = ft.Switch(
        label="Modo pistoleo continuo (automático)",
        value=False,
        active_color=color_tema,
        tooltip="Aplica el movimiento al disparar el código de barras sin presionar Confirmar",
    )
    txt_codigo_busqueda = ft.TextField(
        label="Escanear Código de Barras o ingresar SKU",
        hint_text="Enfoque aquí con la lectora o escriba y presione Enter",
        autofocus=True,
        dense=True,
        text_size=13,
        expand=True,
    )
    txt_cantidad = ft.TextField(
        value="1",
        label="Cantidad",
        text_align=ft.TextAlign.CENTER,
        dense=True,
        width=100,
        text_size=14,
    )
    dropdown_motivo = ft.Dropdown(
        label="Motivo obligatorio *",
        hint_text="Seleccione un motivo justificado...",
        dense=True,
        text_size=13,
        expand=True,
        options=[ft.dropdown.Option(m.value) for m in enum_motivos],
    )
    txt_observaciones = ft.TextField(
        label="Observaciones / Detalle adicional (opcional)",
        hint_text="Ej: Remito provisorio, cliente García, caja golpeada...",
        multiline=True,
        min_lines=2,
        max_lines=3,
        dense=True,
        text_size=12,
    )
    texto_estado = ft.Text("", size=12, italic=True)
    return (
        switch_modo_continuo,
        txt_codigo_busqueda,
        txt_cantidad,
        dropdown_motivo,
        txt_observaciones,
        texto_estado,
    )


def construir_dialogo_movimiento_rapido(
    interfaz: Any,
    *,
    titulo_texto: str,
    color_tema: str,
    icono_accion: Any,
    contenido: ft.Column,
    on_cerrar: Callable[[Any], None],
    btn_confirmar: ft.Button,
) -> ft.AlertDialog:
    """Construye el diálogo modal principal para el movimiento rápido de stock."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(icono_accion, color=color_tema, size=24),
                ft.Text(titulo_texto, weight=ft.FontWeight.BOLD, size=18, color=interfaz.texto),
            ],
            spacing=10,
        ),
        content=contenido,
        actions=[ft.Button("Cerrar / Cancelar", on_click=on_cerrar), btn_confirmar],
        actions_alignment=ft.MainAxisAlignment.END,
    )


__all__ = [
    "TarjetaProductoMovimiento",
    "construir_boton_confirmar",
    "construir_campos_formulario_movimiento",
    "construir_dialogo_movimiento_rapido",
    "construir_fila_stepper",
    "construir_tarjeta_producto_movimiento",
]

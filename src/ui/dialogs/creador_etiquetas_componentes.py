"""Componentes modulares para el Creador de Etiquetas Manuales con contenido por caja y QR grande."""

from __future__ import annotations

from typing import Any

import flet as ft

from ...labels.manual_labels import MAX_BULTOS_ETIQUETA_MANUAL
from ...orders import LOGISTICA_OPCIONES
from ..theme import ROJO


class PanelContenidosCajas:
    """Gestiona los campos de descripción individual por caja y la acción 'Aplicar a todas'."""

    def __init__(self, interfaz: Any, bultos_iniciales: int = 1) -> None:
        self.interfaz = interfaz
        self._cantidad: int = max(1, min(MAX_BULTOS_ETIQUETA_MANUAL, int(bultos_iniciales)))
        self._campos: list[ft.TextField] = []

        self.input_general = ft.TextField(
            label="Descripción rápida común (opcional)",
            hint_text="Ej: 12x Proteína 1kg + 6x Creatina 300g",
            dense=True,
            expand=True,
        )
        self.btn_aplicar_todas = ft.OutlinedButton(
            "Aplicar a todas",
            icon=ft.Icons.COPY_ALL,
            tooltip="Copia esta descripción a todas las cajas",
            on_click=self.aplicar_a_todas,
        )
        self.lista_campos = ft.Column(spacing=8, tight=True)
        self.contenedor = ft.Container(
            content=ft.Column(
                [
                    ft.Text(
                        "Contenido dentro de cada caja",
                        size=13,
                        weight=ft.FontWeight.BOLD,
                        color=interfaz.texto,
                    ),
                    ft.Row(
                        [self.input_general, self.btn_aplicar_todas],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Container(
                        content=ft.Column([self.lista_campos], scroll=ft.ScrollMode.AUTO, height=190),
                        padding=ft.Padding.only(top=4),
                    ),
                ],
                spacing=6,
                tight=True,
            ),
            padding=10,
            border_radius=8,
            border=ft.Border.all(1, interfaz.borde),
            bgcolor=ft.Colors.BLUE_GREY_900 if getattr(interfaz, "modo_oscuro", True) else ft.Colors.GREY_50,
        )
        self.sincronizar_cantidad(self._cantidad, actualizar_ui=False)

    def _crear_campo_caja(self, idx: int, total: int, valor_inicial: str = "") -> ft.TextField:
        return ft.TextField(
            label=f"Caja {idx} de {total} — ¿Qué contiene esta caja?",
            hint_text="Ej: 10x Whey Vainilla, 5x Shaker Rojo...",
            value=valor_inicial,
            multiline=True,
            min_lines=2,
            max_lines=4,
            dense=True,
            expand=True,
        )

    def sincronizar_cantidad(self, nueva_cantidad: int, *, actualizar_ui: bool = True) -> None:
        """Ajusta dinámicamente la cantidad de campos preservando el texto ya escrito."""
        cant = max(1, min(MAX_BULTOS_ETIQUETA_MANUAL, int(nueva_cantidad)))
        valores_previos = [str(c.value or "") for c in self._campos]
        self._cantidad = cant
        self._campos = [
            self._crear_campo_caja(
                i + 1,
                cant,
                valores_previos[i] if i < len(valores_previos) else "",
            )
            for i in range(cant)
        ]
        self.lista_campos.controls = list(self._campos)
        if actualizar_ui and getattr(self.interfaz, "page", None):
            self.interfaz.page.update()

    def aplicar_a_todas(self, _e: Any = None) -> None:
        """Copia el texto de descripción rápida común a todos los campos de caja."""
        texto = (self.input_general.value or "").strip()
        if not texto and self._campos:
            texto = (self._campos[0].value or "").strip()
        for campo in self._campos:
            campo.value = texto
        if getattr(self.interfaz, "page", None):
            self.interfaz.page.update()

    def establecer_contenidos(self, textos: list[str]) -> None:
        """Precarga una lista de textos en los campos activos."""
        if not textos:
            return
        for i, campo in enumerate(self._campos):
            campo.value = textos[i] if i < len(textos) else textos[-1]
        if getattr(self.interfaz, "page", None):
            self.interfaz.page.update()

    def obtener_contenidos(self) -> tuple[str, ...]:
        """Retorna una tupla con el contenido de cada caja en orden `1..N`."""
        return tuple(str(c.value or "").strip() for c in self._campos)


def buscar_datos_pedido_por_remito(order_store: Any, remito: str) -> dict[str, Any] | None:
    """Consulta un pedido existente por número de remito para precargar la etiqueta manual."""
    rem_limpio = str(remito or "").strip()
    if not rem_limpio or order_store is None:
        return None
    buscar_fn = getattr(order_store, "buscar_pedido_por_nota", None)
    if not callable(buscar_fn):
        return None
    pedido = buscar_fn(rem_limpio)
    if pedido is None:
        return None

    direccion = ""
    try:
        for cli in order_store.listar_clientes():
            if str(cli.nombre).strip().lower() == str(pedido.cliente).strip().lower():
                direccion = str(getattr(cli, "direccion", "") or "").strip()
                break
    except Exception:
        pass

    resumen_items = ""
    try:
        items_fn = getattr(order_store, "listar_items_pedido", None)
        if callable(items_fn):
            filas_items = items_fn(pedido.id)
            lineas = [
                f"{int(it['cantidad'])}x {str(it['nombre_producto'] or it['codigo']).strip()}"
                for it in filas_items[:12]
            ]
            resumen_items = "\n".join(lineas)
    except Exception:
        pass

    return {
        "cliente": str(pedido.cliente or "").strip(),
        "direccion": direccion,
        "bultos": max(1, int(getattr(pedido, "bultos", 1) or 1)),
        "logistica": str(getattr(pedido, "logistica", "") or "").strip(),
        "fecha_retiro": str(getattr(pedido, "fecha_retiro", "") or "").strip(),
        "contenido_sugerido": resumen_items,
    }


def precargar_datos_pedido_en_etiqueta(
    interfaz: Any,
    remito: str,
    selector_cliente: Any,
    direccion_input: ft.TextField,
    bultos_input: ft.TextField,
    selector_logistica: ft.Dropdown,
    selector_fecha: Any,
    panel_cajas: PanelContenidosCajas,
    mensaje_estado: ft.Text,
) -> None:
    """Aplica al modo manual los datos del pedido encontrado por remito."""
    datos = buscar_datos_pedido_por_remito(getattr(interfaz, "order_store", None), remito)
    if not datos:
        mensaje_estado.value = "No se encontró un pedido registrado con ese remito; podés completar los datos manualmente."
        mensaje_estado.color = ft.Colors.AMBER_400
        interfaz.page.update()
        return
    selector_cliente.value = datos["cliente"]
    if datos["direccion"]:
        direccion_input.value = datos["direccion"]
    bultos_input.value = str(datos["bultos"])
    panel_cajas.sincronizar_cantidad(datos["bultos"], actualizar_ui=False)
    if datos["logistica"] in LOGISTICA_OPCIONES:
        selector_logistica.value = datos["logistica"]
    if datos["fecha_retiro"]:
        selector_fecha.value = datos["fecha_retiro"]
    if datos["contenido_sugerido"]:
        panel_cajas.input_general.value = datos["contenido_sugerido"]
        panel_cajas.establecer_contenidos([datos["contenido_sugerido"]])
    mensaje_estado.value = f"✓ Datos precargados desde el pedido '{remito.strip()}'."
    mensaje_estado.color = ft.Colors.GREEN_400
    interfaz.page.update()


def construir_fila_bultos_etiqueta(
    interfaz: Any,
    bultos_input: ft.TextField,
    on_ajustar: Any,
) -> ft.Container:
    """Construye el control compacto `− / N / +` para cantidad de bultos."""
    return ft.Container(
        content=ft.Row(
            [
                ft.Text("Cantidad de bultos *", size=13, weight=ft.FontWeight.W_500),
                ft.Row(
                    [
                        ft.IconButton(
                            icon=ft.Icons.REMOVE_CIRCLE_OUTLINE,
                            tooltip="Restar 1 bulto",
                            icon_color=interfaz.secundario,
                            on_click=lambda _e: on_ajustar(-1),
                        ),
                        bultos_input,
                        ft.IconButton(
                            icon=ft.Icons.ADD_CIRCLE_OUTLINE,
                            tooltip="Sumar 1 bulto",
                            icon_color=ROJO,
                            on_click=lambda _e: on_ajustar(1),
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=2,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding.symmetric(horizontal=10, vertical=4),
        border=ft.Border.all(1, interfaz.borde),
        border_radius=8,
    )

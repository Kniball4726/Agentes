"""Carga y lectura de comprobantes para el flujo de etiquetas trazables."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Callable

import flet as ft

from ...labels import ProductoRemitoEtiquetable
from ...paths import get_data_dir
from .pedidos_crear_modales import parsear_comprobante_pedido

logger = logging.getLogger("stockagent.ui.etiquetas_remito")

EXTENSIONES_COMPROBANTE = ["pdf", "xlsx", "xls", "docx"]


class CargadorRemitoEtiquetas:
    """Adjunta un comprobante y expone sus datos sin efectos del flujo de pedidos."""

    def __init__(
        self,
        interfaz: Any,
        on_cargado: Callable[[Any, tuple[ProductoRemitoEtiquetable, ...]], None],
    ) -> None:
        self.interfaz = interfaz
        self.on_cargado = on_cargado
        self.documento: Any = None
        self.productos: tuple[ProductoRemitoEtiquetable, ...] = ()
        self.archivo: Path | None = None
        self.estado = ft.Text(
            "Adjunta un remito o comprobante para cargar sus productos.",
            size=12,
            color=interfaz.secundario,
        )
        self.boton = ft.Button(
            "Adjuntar remito",
            icon=ft.Icons.ATTACH_FILE,
            on_click=self.seleccionar_comprobante,
        )
        self.contenedor = ft.Container(
            padding=10,
            border=ft.Border.all(1, interfaz.borde),
            border_radius=8,
            content=ft.Column(
                [
                    ft.Text("Comprobante para etiquetado", weight=ft.FontWeight.W_500),
                    ft.Row([self.boton, self.estado], wrap=True, spacing=10),
                ],
                spacing=6,
            ),
        )

    async def seleccionar_comprobante(self, _evento: Any = None) -> None:
        try:
            archivos = await self.interfaz.subir_archivos_desde_pc(
                carpeta_destino=get_data_dir() / "pedidos_archivos",
                extensiones=EXTENSIONES_COMPROBANTE,
                titulo="Seleccionar comprobante (.pdf, .xlsx, .xls o .docx)",
                notificar_cambio_estado=False,
            )
            if not archivos:
                return
            archivo = archivos[0]
            documento = parsear_comprobante_pedido(
                archivo,
                self.interfaz.menu.ruta_excel_base,
                self.interfaz,
            )
            if documento is None:
                raise ValueError("No se pudieron extraer datos del comprobante.")

            items = tuple(getattr(documento, "items", ()) or ())
            if not items:
                raise ValueError("El comprobante no contiene productos que puedan asignarse a cajas.")

            productos = tuple(
                ProductoRemitoEtiquetable(
                    linea_id=indice,
                    codigo=str(getattr(item, "codigo", "") or "").strip(),
                    nombre=str(getattr(item, "descripcion", "") or getattr(item, "codigo", "") or "").strip(),
                    cantidad=int(item.cantidad),
                )
                for indice, item in enumerate(items)
            )
            self.documento = documento
            self.productos = productos
            self.archivo = archivo
            self.estado.value = f"Comprobante: {archivo.name} · {len(productos)} producto(s) leído(s)."
            self.estado.color = ft.Colors.GREEN_400
            self.on_cargado(documento, productos)
        except Exception as exc:
            self.documento = None
            self.productos = ()
            self.archivo = None
            self.estado.value = f"No se pudo cargar el comprobante: {exc}"
            self.estado.color = ft.Colors.RED_400
            logger.exception("No se pudo cargar el comprobante para etiquetas")
        finally:
            if getattr(self.interfaz, "page", None):
                self.interfaz.page.update()

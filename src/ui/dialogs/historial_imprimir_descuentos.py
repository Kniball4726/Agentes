"""Ventana modular para consultar y reimprimir comprobantes PDF de descuentos procesados."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import flet as ft

from ..theme import ROJO


def mostrar_imprimir_descuentos(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Ventana para consultar y reimprimir comprobantes PDF de descuentos procesados."""
    if interfaz.usuario_actual is None or interfaz.usuario_actual.role != "operador":
        interfaz.notificar("La impresión de descuentos es una función exclusiva del rol operador.")
        return

    pedidos = interfaz.order_store.listar_pedidos(limit=200)
    todos_informes = interfaz.menu._obtener_generados()
    informes_descuento_pdf = [
        r
        for r in sorted(todos_informes, key=lambda x: x.stat().st_mtime_ns, reverse=True)
        if r.name.startswith("Descuento") and r.suffix.lower() == ".pdf"
    ]
    ultimo_pdf: Path | None = informes_descuento_pdf[0] if informes_descuento_pdf else None

    items_contenido = ft.ListView(expand=True, spacing=10)
    if ultimo_pdf:
        items_contenido.controls.append(
            ft.Container(
                bgcolor=ROJO,
                border_radius=8,
                padding=12,
                content=ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text("ÚLTIMO DESCUENTO GENERADO", size=10, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE_70),
                                ft.Text(ultimo_pdf.name, size=13, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                        ft.Button(
                            "Imprimir / Abrir PDF",
                            icon=ft.Icons.PRINT,
                            bgcolor=ft.Colors.WHITE,
                            color=ROJO,
                            on_click=lambda _e, r=ultimo_pdf: interfaz.abrir_informe(ruta_especifica=r),
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            )
        )

    items_contenido.controls.append(
        ft.Text("Lista de Pedidos Descontados", size=14, weight=ft.FontWeight.BOLD, color=interfaz.texto)
    )

    if not pedidos:
        items_contenido.controls.append(
            ft.Text("Aún no hay pedidos descontados para mostrar o imprimir.", color=interfaz.secundario, size=13)
        )
    else:
        for p in pedidos:
            num_ped_txt = (
                f"Pedido #{p.numero_pedido} · Remito: {p.nota_pedido}"
                if getattr(p, "numero_pedido", "")
                else f"Remito / Factura: {p.nota_pedido}"
            )
            pdf_archivo: Path | None = None
            if getattr(p, "archivo_descuento", ""):
                candidato = interfaz.menu.carpeta_descuentos / p.archivo_descuento
                if candidato.exists():
                    pdf_archivo = candidato
            if not pdf_archivo and ultimo_pdf:
                pdf_archivo = ultimo_pdf

            boton_rotulo = ft.IconButton(
                icon=ft.Icons.QR_CODE_2,
                tooltip="Imprimir Rótulos de Bultos con QR",
                icon_color=ft.Colors.AMBER_700 if not interfaz.modo_oscuro else ft.Colors.AMBER_400,
                on_click=lambda _e, ped=p: interfaz.imprimir_rotulos_pedido(ped),
            )
            boton_imprimir = (
                ft.IconButton(
                    icon=ft.Icons.PRINT,
                    tooltip="Abrir / Imprimir informe PDF de este descuento",
                    icon_color=ROJO,
                    on_click=(lambda _e, r=pdf_archivo: interfaz.abrir_informe(ruta_especifica=r)) if pdf_archivo else None,
                )
                if pdf_archivo
                else ft.Container()
            )
            items_contenido.controls.append(
                ft.Container(
                    bgcolor=interfaz.fondo_acento if interfaz.modo_oscuro else ft.Colors.GREY_50,
                    border=ft.Border.all(1, interfaz.borde),
                    border_radius=8,
                    padding=10,
                    content=ft.Row(
                        [
                            ft.Column(
                                [
                                    ft.Row(
                                        [
                                            ft.Text(num_ped_txt, weight=ft.FontWeight.BOLD, size=13, color=interfaz.texto),
                                            ft.Text(f"Cliente: {p.cliente}", size=12, weight=ft.FontWeight.W_500, color=interfaz.texto),
                                        ],
                                        spacing=12,
                                    ),
                                    ft.Row(
                                        [
                                            ft.Text(f"Logística: {p.logistica}", size=11, color=interfaz.secundario),
                                            ft.Text(f"Bultos: {p.bultos}", size=11, color=interfaz.secundario),
                                            ft.Text(f"Descuento: {p.resumen_items}", size=11, weight=ft.FontWeight.W_500, color=ft.Colors.GREEN_400),
                                            ft.Text(f"Fecha: {p.created_at[:16]}", size=11, color=interfaz.secundario),
                                        ],
                                        spacing=12,
                                    ),
                                ],
                                spacing=4,
                                expand=True,
                            ),
                            ft.Row([boton_rotulo, boton_imprimir], spacing=2),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                )
            )

    dialogo = ft.AlertDialog(
        title=ft.Row([ft.Icon(ft.Icons.PRINT, color=ROJO), ft.Text("Imprimir Descuentos de Pedidos", weight=ft.FontWeight.BOLD)], spacing=8),
        content=ft.Container(width=680, height=480, content=items_contenido),
        actions=[interfaz.boton_dialogo("Cerrar", lambda _e: interfaz.page.pop_dialog())],
    )
    interfaz.page.show_dialog(dialogo)


__all__ = ["mostrar_imprimir_descuentos"]

"""Diálogo para generación de planillas Excel de pedido sugerido a fábrica."""

import os
from pathlib import Path
from typing import Any

import flet as ft

from ...stock.pedido_fabrica_generacion import recolectar_items_pedido_fabrica
from ...stock.pedido_fabrica_revision import RevisionPedidoFabrica, construir_revision
from ..theme import ROJO
from ._shared import resolve_stock_manager, safe_focus as safe_focus
from .pedido_fabrica_revision import mostrar_revision_pedido_fabrica

KILL_SWITCH = "STOCKAGENT_UI_PEDIDO_FABRICA_REVISION"
_VALORES_DESHABILITADOS = {"0", "false", "no", "off"}


def _get_stock_manager(interfaz: Any = None):
    return resolve_stock_manager(interfaz)


def _revision_habilitada() -> bool:
    """El kill switch permite volver al flujo directo sin desplegar código."""
    return str(os.getenv(KILL_SWITCH, "1")).strip().lower() not in _VALORES_DESHABILITADOS


def generar_pedido_fabrica(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Abre la revisión del pedido a fábrica y genera la planilla al confirmar."""
    if not interfaz.exigir_roles("administrador"):
        return

    try:
        sm = _get_stock_manager(interfaz)(interfaz.menu.ruta_excel_base)
        items, huella = recolectar_items_pedido_fabrica(sm, solo_criticos=True)
    except Exception as e:
        interfaz.notificar(f"Error al calcular el pedido a fábrica: {e}")
        return

    if not _revision_habilitada():
        _generar_directo(interfaz, sm, items)
        return

    def _abrir_revision() -> None:
        items_actuales, huella_actual = recolectar_items_pedido_fabrica(
            sm, solo_criticos=True
        )
        mostrar_revision_pedido_fabrica(
            interfaz,
            stock_manager=sm,
            order_store=getattr(interfaz, "order_store", None),
            items=items_actuales,
            huella=huella_actual,
            al_confirmar=lambda ruta, revision: _mostrar_exito(interfaz, ruta, revision),
            al_recalcular=_abrir_revision,
        )

    mostrar_revision_pedido_fabrica(
        interfaz,
        stock_manager=sm,
        order_store=getattr(interfaz, "order_store", None),
        items=items,
        huella=huella,
        al_confirmar=lambda ruta, revision: _mostrar_exito(interfaz, ruta, revision),
        al_recalcular=_abrir_revision,
    )


def _generar_directo(interfaz: Any, sm: Any, items: list[dict[str, Any]]) -> None:
    """Flujo histórico: genera la planilla sin vista previa (kill switch)."""
    try:
        ruta_excel = sm.generar_pedido_sugerido_fabrica(solo_criticos=True)
        interfaz.actualizar_estado()
        interfaz.seleccionar_informe(ruta_excel)
    except Exception as e:
        interfaz.notificar(f"Error al generar pedido a fábrica: {e}")
        return
    _mostrar_exito(interfaz, ruta_excel, construir_revision(items))


def _mostrar_exito(
    interfaz: Any,
    ruta_excel: Path,
    revision: RevisionPedidoFabrica,
) -> None:
    cant_productos = revision.productos
    total_unidades = revision.total_confirmado
    detalle = (
        f"{cant_productos} producto{'s' if cant_productos != 1 else ''} · "
        f"{total_unidades} unidades confirmadas para alcanzar el stock máximo."
    )

    contenido = ft.Column(
        [
            ft.Row(
                [
                    ft.Icon(ft.Icons.CHECK_CIRCLE, color=ft.Colors.GREEN_400, size=32),
                    ft.Column(
                        [
                            ft.Text(
                                "¡Pedido a fábrica generado con éxito!",
                                weight=ft.FontWeight.BOLD,
                                size=15,
                                color=interfaz.texto,
                            ),
                            ft.Text(detalle, size=12, color=interfaz.secundario),
                        ],
                        spacing=2,
                    ),
                ],
                spacing=12,
            ),
            ft.Divider(height=16),
            ft.Container(
                bgcolor=interfaz.superficie,
                border=ft.Border.all(1, interfaz.borde),
                border_radius=8,
                padding=12,
                content=ft.Column(
                    [
                        ft.Text(
                            "Archivo Excel disponible en 'Informes generados':",
                            size=11,
                            color=interfaz.secundario,
                            weight=ft.FontWeight.BOLD,
                        ),
                        ft.Text(
                            str(ruta_excel.name),
                            size=12,
                            weight=ft.FontWeight.BOLD,
                            color=(
                                ft.Colors.BLUE_300
                                if interfaz.modo_oscuro
                                else ft.Colors.BLUE_700
                            ),
                        ),
                        ft.Text(f"Carpeta: {ruta_excel.parent}", size=11, color=interfaz.secundario),
                    ],
                    spacing=4,
                ),
            ),
        ],
        tight=True,
        width=500,
        spacing=10,
    )

    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.FACT_CHECK, color=ROJO, size=24),
                ft.Text("Sugerencia de Pedido a Fábrica"),
            ],
            spacing=8,
        ),
        content=contenido,
        actions=[
            interfaz.boton_dialogo("Cerrar", lambda _e: interfaz.page.pop_dialog()),
            interfaz.boton_dialogo(
                "Abrir Excel",
                lambda _e: (
                    interfaz.page.pop_dialog(),
                    interfaz.abrir_informe(ruta_especifica=ruta_excel),
                ),
            ),
            interfaz.boton_dialogo(
                "Enviar correo",
                lambda _e: (
                    interfaz.page.pop_dialog(),
                    interfaz.compartir_correo(ruta_especifica=ruta_excel),
                ),
            ),
            interfaz.boton_dialogo(
                "WhatsApp",
                lambda _e: (
                    interfaz.page.pop_dialog(),
                    interfaz.compartir_whatsapp(ruta_especifica=ruta_excel),
                ),
            ),
        ],
    )
    interfaz.page.show_dialog(dialogo)

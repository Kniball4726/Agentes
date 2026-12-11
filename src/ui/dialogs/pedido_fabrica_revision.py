"""Vista previa editable del pedido a fábrica antes de generar la planilla."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import flet as ft

from ...core.exceptions import (
    PedidoFabricaDesactualizadoError,
    PedidoFabricaError,
)
from ...stock.pedido_fabrica_generacion import generar_pedido_fabrica_confirmado
from ...stock.pedido_fabrica_revision import (
    RevisionPedidoFabrica,
    construir_revision,
    validar_cantidades,
)
from ..design import (
    boton_cancelar,
    boton_primario,
    colores_de,
    fijar_ocupado,
    limpiar_errores,
    marcar_error,
)
from .pedido_fabrica_filas import (
    FilaRevision,
    crear_encabezado_revision,
    crear_fila_revision,
)
from .pedido_fabrica_layout import (
    ancho_ajustado,
    crear_barra_totales,
    es_compacto,
    mostrar_sin_reposicion,
)

logger = logging.getLogger(__name__)

ALTO_LISTA = 340


def mostrar_revision_pedido_fabrica(
    interfaz: Any,
    *,
    stock_manager: Any,
    order_store: Any,
    items: Sequence[dict[str, Any]],
    huella: str,
    al_confirmar: Callable[[Path, RevisionPedidoFabrica], None],
    al_recalcular: Callable[[], None] | None = None,
) -> None:
    """Abre el diálogo de revisión. No genera ningún archivo hasta confirmar."""
    colores = colores_de(interfaz)
    compacto = es_compacto(interfaz)
    revision_inicial = construir_revision(items)

    if revision_inicial.vacia:
        mostrar_sin_reposicion(interfaz)
        return

    page = interfaz.page
    filas: list[FilaRevision] = []
    en_curso = [False]

    barra = crear_barra_totales(colores, revision_inicial.total_sugerido)
    aviso = ft.Text("", size=11, color=colores.error, visible=False)

    observacion = ft.TextField(
        label="Observación del pedido",
        hint_text="Obligatoria si ajustás alguna cantidad",
        dense=True,
        multiline=True,
        min_lines=1,
        max_lines=3,
        text_size=12,
    )

    def _mostrar_aviso(texto: str) -> None:
        aviso.value = texto
        aviso.visible = bool(texto)
        page.update()

    def _recalcular(_evento: Any = None) -> None:
        total = 0
        productos = 0
        for fila in filas:
            fila.refrescar()
            cantidad = fila.cantidad()
            if cantidad is None or cantidad < 0:
                continue
            total += cantidad
            if cantidad > 0:
                productos += 1
        barra.actualizar(total, productos)
        page.update()

    for linea in revision_inicial.lineas:
        filas.append(
            crear_fila_revision(
                interfaz,
                linea,
                colores=colores,
                compacto=compacto,
                al_cambiar=_recalcular,
            )
        )

    lista = ft.ListView(
        controls=[fila.control for fila in filas],
        height=260 if compacto else ALTO_LISTA,
        spacing=0,
        padding=0,
        auto_scroll=False,
    )

    def _cerrar(_evento: Any = None) -> None:
        page.pop_dialog()

    def _cantidades_ingresadas() -> tuple[dict[str, int], bool]:
        cantidades: dict[str, int] = {}
        valido = True
        for fila in filas:
            cantidad = fila.cantidad()
            if cantidad is None:
                fila.marcar("Ingresá un número entero.")
                valido = False
                continue
            fila.marcar(None)
            cantidades[fila.codigo] = cantidad
        return cantidades, valido

    def _ofrecer_recalcular() -> None:
        def _recalcular_y_volver(_e: Any = None) -> None:
            page.pop_dialog()
            page.pop_dialog()
            if callable(al_recalcular):
                al_recalcular()

        dialogo = ft.AlertDialog(
            modal=True,
            title=ft.Text("Los datos de stock cambiaron"),
            content=ft.Text(
                "El análisis de reposición se actualizó desde que abriste la vista previa. "
                "Recalculá la sugerencia antes de generar la planilla.",
                size=12,
            ),
            actions=[
                boton_cancelar("Cancelar", lambda _e: page.pop_dialog()),
                boton_primario("Recalcular", _recalcular_y_volver, ft.Icons.REFRESH),
            ],
        )
        page.show_dialog(dialogo)

    def _confirmar(_evento: Any = None) -> None:
        if en_curso[0]:
            return
        _mostrar_aviso("")
        limpiar_errores(observacion)

        cantidades, valido = _cantidades_ingresadas()
        if not valido:
            _mostrar_aviso("Revisá las cantidades marcadas en rojo.")
            return

        try:
            revision = construir_revision(items, cantidades)
        except PedidoFabricaError as exc:
            _mostrar_aviso(exc.mensaje)
            return

        errores = validar_cantidades(revision)
        if errores:
            _mostrar_aviso(errores[0])
            return

        if revision.hay_ajustes and not str(observacion.value or "").strip():
            marcar_error(observacion, "La observación es obligatoria cuando hay ajustes.")
            _mostrar_aviso("Indicá el motivo de los cambios de cantidad.")
            return

        en_curso[0] = True
        fijar_ocupado(boton_generar, True, "Generando…")
        page.update()
        try:
            ruta = generar_pedido_fabrica_confirmado(
                stock_manager=stock_manager,
                order_store=order_store,
                usuario=_nombre_usuario(interfaz),
                cantidades=cantidades,
                observacion=str(observacion.value or ""),
                huella_esperada=huella,
            )
        except PedidoFabricaDesactualizadoError:
            fijar_ocupado(boton_generar, False)
            _ofrecer_recalcular()
            return
        except PedidoFabricaError as exc:
            _mostrar_aviso(exc.mensaje)
            return
        except Exception:
            logger.exception("Error al generar el pedido a fábrica")
            _mostrar_aviso("No se pudo generar la planilla. Reintentá sin cerrar la vista previa.")
            return
        finally:
            en_curso[0] = False
            fijar_ocupado(boton_generar, False)
            page.update()

        page.pop_dialog()
        al_confirmar(ruta, revision)

    barra.actualizar(revision_inicial.total_confirmado, revision_inicial.productos)

    contenido = ft.Column(
        [
            ft.Text(
                f"{len(revision_inicial.lineas)} productos sugeridos · "
                f"{revision_inicial.total_sugerido} unidades",
                size=11,
                color=colores.secundario,
            ),
            ft.Container(
                content=ft.Column(
                    [
                        crear_encabezado_revision(interfaz, colores=colores, compacto=compacto),
                        lista,
                    ],
                    spacing=0,
                ),
                border=ft.Border.all(1, colores.borde),
                border_radius=8,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            ),
            barra.control,
            observacion,
            aviso,
            ft.Text(
                "El archivo se genera recién al confirmar. Cancelar no registra cambios.",
                size=10,
                color=colores.secundario,
            ),
        ],
        spacing=10,
        tight=True,
        width=ancho_ajustado(interfaz),
        scroll=ft.ScrollMode.AUTO,
    )

    boton_generar = boton_primario("Generar planilla", _confirmar, ft.Icons.DOWNLOAD)
    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.INVENTORY_2, color=colores.marca, size=22),
                ft.Text("Revisión del pedido a fábrica", size=16, weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=contenido,
        actions=[
            boton_cancelar("Cancelar", _cerrar),
            boton_generar,
        ],
    )
    page.show_dialog(dialogo)


def _nombre_usuario(interfaz: Any) -> str:
    usuario = getattr(interfaz, "usuario_actual", None)
    nombre = getattr(usuario, "username", None) or getattr(usuario, "nombre", None)
    return str(nombre or "").strip()

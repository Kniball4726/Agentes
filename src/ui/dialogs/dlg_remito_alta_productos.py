"""Diálogo modular Flet para alta en posición o reactivación guiada de productos desde un remito."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Sequence

import flet as ft

from ...inventory.remito_catalog_onboarding import (
    ProductoDetectadoRemito,
    ResultadoAltaRemito,
    SolicitudProductoRemito,
    detectar_productos_no_catalogados,
    procesar_alta_productos_desde_remito,
    validar_solicitud_producto_remito,
)
from ..theme import ROJO
from ._shared import resolve_stock_manager
from .remito_alta_componentes import (
    construir_tarjeta_producto_remito,
    listar_catalogo_referencia,
)


def verificar_y_ofrecer_alta_productos_remito(
    interfaz: Any,
    datos_doc: Any,
    arch_candidato: Path,
    on_completado: Callable[[ResultadoAltaRemito], None] | None = None,
) -> None:
    """Detecta códigos ausentes/inactivos tras leer un remito PDF/Excel y abre el modal si aplica."""
    if not (getattr(datos_doc, "items", None) or []):
        return
    try:
        sm = resolve_stock_manager(interfaz)(ruta_excel_base=interfaz.menu.ruta_excel_base)
        p_store = getattr(sm, "product_store", None)
        if p_store is None:
            return
        detectados = detectar_productos_no_catalogados(datos_doc, p_store)
        if not detectados:
            return
        remito_ref = str(getattr(datos_doc, "numero_remito", "") or arch_candidato.name).strip()
        mostrar_dialogo_alta_productos_remito(
            interfaz,
            detectados=detectados,
            remito_origen=remito_ref,
            stock_manager=sm,
            on_completado=on_completado,
        )
    except Exception:
        pass


def mostrar_dialogo_alta_productos_remito(
    interfaz: Any,
    *,
    detectados: Sequence[ProductoDetectadoRemito],
    remito_origen: str,
    stock_manager: Any,
    on_completado: Callable[[ResultadoAltaRemito], None] | None = None,
) -> None:
    """Despliega un modal consultando al operario si desea agregar o reactivar códigos ausentes."""
    if not detectados or not getattr(interfaz, "page", None):
        return

    catalogo_ref = listar_catalogo_referencia(stock_manager)
    catalogo_vacio = len(catalogo_ref) == 0
    mensaje_error = ft.Text("", color=ft.Colors.RED_400, size=12)

    tarjetas: list[ft.Control] = []
    filas_estado: list[dict[str, Any]] = []
    for prod in detectados:
        tarjeta, estado_fila = construir_tarjeta_producto_remito(interfaz, prod, catalogo_ref)
        tarjetas.append(tarjeta)
        filas_estado.append(estado_fila)

    def _confirmar(_e: Any) -> None:
        solicitudes: list[SolicitudProductoRemito] = []
        for fila in filas_estado:
            if not bool(fila["checkbox"].value):
                continue
            prod: ProductoDetectadoRemito = fila["producto"]
            nombre_val = (fila["txt_nombre"].value or "").strip()
            stock_txt = (fila["txt_stock"].value or "").strip() or "0"
            try:
                stock_int = int(stock_txt)
            except ValueError:
                mensaje_error.value = f"El stock inicial de [{prod.codigo}] debe ser un número entero."
                interfaz.page.update()
                return

            sol = SolicitudProductoRemito(
                codigo=prod.codigo,
                nombre=nombre_val,
                stock_inicial=stock_int,
                estado=prod.estado,
                codigo_referencia=fila["obtener_ref"](),
            )
            try:
                validar_solicitud_producto_remito(sol, catalogo_vacio=catalogo_vacio)
            except ValueError as err_val:
                mensaje_error.value = str(err_val)
                interfaz.page.update()
                return
            solicitudes.append(sol)

        if not solicitudes:
            interfaz.page.pop_dialog()
            return

        usuario_obj = getattr(interfaz, "usuario_actual", None)
        rol_usr = getattr(usuario_obj, "role", "") if usuario_obj else ""
        nom_usr = (
            getattr(usuario_obj, "nombre_identificador", None)
            or getattr(usuario_obj, "username", "Operario")
            if usuario_obj
            else "Operario"
        )
        try:
            res = procesar_alta_productos_desde_remito(
                solicitudes=solicitudes,
                rol_usuario=rol_usr,
                usuario=str(nom_usr),
                remito_origen=remito_origen,
                stock_manager=stock_manager,
                order_store=getattr(interfaz, "order_store", None),
            )
        except Exception as exc:
            mensaje_error.value = str(exc)
            interfaz.page.update()
            return

        interfaz.page.pop_dialog()
        partes: list[str] = []
        if res.creados:
            partes.append(f"{len(res.creados)} nuevo(s) agregado(s)")
        if res.reactivados:
            partes.append(f"{len(res.reactivados)} reactivado(s)")
        if res.ya_existentes:
            partes.append(f"{len(res.ya_existentes)} ya existía(n)")
        if partes and hasattr(interfaz, "notificar"):
            interfaz.notificar(
                f"Catálogo actualizado desde remito '{remito_origen}': {', '.join(partes)}.",
                color=ft.Colors.GREEN_700,
            )
        if res.total_aplicados > 0 and hasattr(interfaz, "sincronizar_sesiones"):
            interfaz.sincronizar_sesiones(
                aviso_colaborativo=f"🆕 {nom_usr} actualizó {res.total_aplicados} producto(s) desde remito {remito_origen}"
            )
        if callable(on_completado):
            on_completado(res)

    n_nuevos = sum(1 for p in detectados if p.estado == "nuevo")
    n_inactivos = sum(1 for p in detectados if p.estado == "inactivo")
    resumen_hdr = (
        f"Se detectaron {len(detectados)} código(s) fuera del catálogo activo "
        f"({n_nuevos} nuevo(s), {n_inactivos} inactivo(s)). "
        "Confirmá cuáles querés incorporar antes de armar el pedido:"
    )

    ancho_dlg = interfaz.ancho_adaptable(560) if hasattr(interfaz, "ancho_adaptable") else 560
    dlg = ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.ADD_SHOPPING_CART_ROUNDED, color=ROJO),
                ft.Text("Productos no encontrados en catálogo", weight=ft.FontWeight.BOLD, size=16),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=ancho_dlg,
            content=ft.Column(
                [
                    ft.Text(resumen_hdr, size=12, color=interfaz.secundario),
                    ft.Column(tarjetas, spacing=8, scroll=ft.ScrollMode.AUTO, height=320),
                    mensaje_error,
                ],
                tight=True,
                spacing=10,
            ),
        ),
        actions=[
            interfaz.boton_dialogo("Omitir por ahora", lambda _e: interfaz.page.pop_dialog()),
            ft.Button(
                "Confirmar seleccionados",
                icon=ft.Icons.CHECK_CIRCLE,
                bgcolor=ROJO,
                color=ft.Colors.WHITE,
                on_click=_confirmar,
            ),
        ],
    )
    interfaz.page.show_dialog(dlg)

"""Servicios modulares para Control Guiado Mercado Full e Ingreso de Fábrica en móvil (RF-13)."""

from __future__ import annotations

import logging
from typing import Any, Literal

from ..core.backorder_allocator import asignar_backorders_fifo_por_ingreso
from ..core.exceptions import OrderValidationError
from .mobile_scanner_core import (
    MAX_CANTIDAD_ITEM_MOVIL,
    resolver_producto_escaner,
    sincronizar_stock_manager as _sincronizar_stock_manager,
    validar_rol_escaner_stock,
)

logger = logging.getLogger("stockagent.inventory.mobile_plans")

TipoPlanGuiado = Literal["full", "fabrica"]


def _validar_tipo_plan(tipo: str) -> TipoPlanGuiado:
    norm = str(tipo or "").strip().lower()
    if norm not in ("full", "fabrica"):
        raise OrderValidationError("Tipo de plan inválido (debe ser 'full' o 'fabrica').", campo="tipo")
    return norm  # type: ignore[return-value]


def _normalizar_plan(tipo: TipoPlanGuiado, raw: dict[str, Any]) -> dict[str, Any]:
    if tipo == "full":
        return {
            "id": int(raw["id"]),
            "tipo": "full",
            "nombre": str(raw.get("nombre_envio") or f"Plan Full #{raw['id']}"),
            "archivo": str(raw.get("archivo_excel") or ""),
            "estado": str(raw.get("estado") or "pendiente"),
            "unidades_esperadas": int(raw.get("articulos_totales") or 0),
            "unidades_hechas": int(raw.get("articulos_pickeados") or 0),
            "unidades_aplicadas": int(raw.get("articulos_descontados") or 0),
            "porcentaje": float(raw.get("porcentaje") or 0.0),
            "picker_asignado": str(raw.get("picker_asignado") or ""),
            "created_at": str(raw.get("created_at") or ""),
        }
    return {
        "id": int(raw["id"]),
        "tipo": "fabrica",
        "nombre": str(raw.get("nombre_remito") or f"Remito Fábrica #{raw['id']}"),
        "archivo": str(raw.get("archivo_remito") or ""),
        "estado": str(raw.get("estado") or "pendiente"),
        "unidades_esperadas": int(raw.get("articulos_esperados") or 0),
        "unidades_hechas": int(raw.get("articulos_controlados") or 0),
        "unidades_aplicadas": int(raw.get("articulos_ingresados") or 0),
        "porcentaje": float(raw.get("porcentaje") or 0.0),
        "picker_asignado": str(raw.get("picker_asignado") or ""),
        "created_at": str(raw.get("created_at") or ""),
    }


def _normalizar_items(tipo: TipoPlanGuiado, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    salida: list[dict[str, Any]] = []
    for r in rows:
        if tipo == "full":
            esperada = int(r.get("cantidad_solicitada") or 0)
            actual = int(r.get("cantidad_pickeada") or 0)
        else:
            esperada = int(r.get("cantidad_esperada") or 0)
            actual = int(r.get("cantidad_controlada") or 0)
        salida.append(
            {
                "id": int(r["id"]),
                "codigo": str(r.get("codigo") or ""),
                "descripcion": str(r.get("descripcion") or ""),
                "esperada": esperada,
                "actual": actual,
                "completado": bool(r.get("completado")),
            }
        )
    return salida


def listar_planes_guiados_movil(order_store: Any, tipo: str, rol: str) -> list[dict[str, Any]]:
    """Lista planes activos (`en_proceso`) y pendientes (`pendiente`) de Full o Fábrica."""
    validar_rol_escaner_stock(rol)
    tipo_ok = _validar_tipo_plan(tipo)
    if tipo_ok == "full":
        activos = order_store.listar_planes_mercado_full(estado="en_proceso")
        pendientes = order_store.listar_planes_mercado_full(estado="pendiente")
    else:
        activos = order_store.listar_planes_ingreso_fabrica(estado="en_proceso")
        pendientes = order_store.listar_planes_ingreso_fabrica(estado="pendiente")
    return [_normalizar_plan(tipo_ok, p) for p in (activos + pendientes)]


def obtener_detalle_plan_guiado_movil(
    order_store: Any,
    tipo: str,
    plan_id: int,
    rol: str,
) -> dict[str, Any] | None:
    """Devuelve cabecera normalizada + checklist de ítems de un plan Full o Fábrica."""
    validar_rol_escaner_stock(rol)
    tipo_ok = _validar_tipo_plan(tipo)
    if tipo_ok == "full":
        plan = order_store.obtener_plan_mercado_full(plan_id)
        if plan is None:
            return None
        items = order_store.obtener_items_plan_full(plan_id)
    else:
        plan = order_store.obtener_plan_ingreso_fabrica(plan_id)
        if plan is None:
            return None
        items = order_store.obtener_items_plan_ingreso_fabrica(plan_id)
    return {
        "plan": _normalizar_plan(tipo_ok, plan),
        "items": _normalizar_items(tipo_ok, items),
    }


def _resolver_codigo_plan(product_store: Any | None, codigo_raw: str) -> str:
    """Si el código escaneado es un barcode conocido en catálogo, devuelve su SKU canónico."""
    if product_store is not None:
        try:
            sku, _, _ = resolver_producto_escaner(product_store, codigo_raw)
            return sku
        except Exception as exc:
            logger.debug("Código '%s' no resuelto en ProductStore; se usa texto original: %s", codigo_raw, exc)
    return str(codigo_raw or "").strip()


def escanear_item_plan_guiado_movil(
    *,
    order_store: Any,
    product_store: Any | None,
    tipo: str,
    plan_id: int,
    codigo_escaneado: str,
    cantidad: int,
    usuario: str,
    rol: str,
) -> dict[str, Any]:
    """Registra un escaneo en un plan Full o Fábrica resolviendo primero códigos de barras."""
    validar_rol_escaner_stock(rol)
    tipo_ok = _validar_tipo_plan(tipo)
    if isinstance(cantidad, bool) or not isinstance(cantidad, int) or cantidad < 1 or cantidad > MAX_CANTIDAD_ITEM_MOVIL:
        raise OrderValidationError(
            f"Cantidad inválida ({cantidad}). Debe ser entero entre 1 y {MAX_CANTIDAD_ITEM_MOVIL}.",
            campo="cantidad",
        )

    cod_resuelto = _resolver_codigo_plan(product_store, codigo_escaneado)
    if tipo_ok == "full":
        res = order_store.registrar_escaneo_item_plan(
            plan_id, cod_resuelto, cantidad=cantidad, picker=usuario
        )
    else:
        res = order_store.registrar_escaneo_item_ingreso_fabrica(
            plan_id, cod_resuelto, cantidad=cantidad, picker=usuario
        )

    detalle = obtener_detalle_plan_guiado_movil(order_store, tipo_ok, plan_id, rol)
    exito = bool(res.get("exito"))
    mensaje = str(res.get("mensaje") or "")
    if exito and not mensaje:
        cod_item = res.get("codigo", cod_resuelto)
        cant_act = res.get("cantidad_actual", res.get("cantidad_pickeada", 0))
        cant_esp = res.get("cantidad_esperada", res.get("cantidad_solicitada", 0))
        mensaje = f"[{cod_item}] verificado: {cant_act}/{cant_esp} u."

    return {
        "ok": exito,
        "motivo": str(res.get("motivo") or ""),
        "mensaje": mensaje,
        "plan": detalle["plan"] if detalle else None,
        "items": detalle["items"] if detalle else [],
    }


def ajustar_item_plan_guiado_movil(
    *,
    order_store: Any,
    tipo: str,
    plan_id: int,
    codigo: str,
    nueva_cantidad: int,
    usuario: str,
    rol: str,
) -> dict[str, Any]:
    """Ajusta manualmente la cantidad pickeada/controlada de una línea del plan."""
    validar_rol_escaner_stock(rol)
    tipo_ok = _validar_tipo_plan(tipo)
    if isinstance(nueva_cantidad, bool) or not isinstance(nueva_cantidad, int) or nueva_cantidad < 0:
        raise OrderValidationError("La nueva cantidad debe ser un entero >= 0.", campo="cantidad")

    if tipo_ok == "full":
        res = order_store.ajustar_cantidad_item_plan(plan_id, codigo, nueva_cantidad, picker=usuario)
    else:
        res = order_store.ajustar_cantidad_item_ingreso_fabrica(plan_id, codigo, nueva_cantidad, picker=usuario)

    detalle = obtener_detalle_plan_guiado_movil(order_store, tipo_ok, plan_id, rol)
    return {
        "ok": bool(res.get("exito")),
        "motivo": str(res.get("motivo") or ""),
        "mensaje": f"Cantidad de [{codigo}] actualizada a {res.get('cantidad_actual', nueva_cantidad)} u."
        if res.get("exito")
        else str(res.get("mensaje") or "No se pudo ajustar la línea del plan."),
        "plan": detalle["plan"] if detalle else None,
        "items": detalle["items"] if detalle else [],
    }


def cerrar_plan_guiado_movil(
    *,
    order_store: Any,
    product_store: Any,
    stock_manager: Any | None,
    tipo: str,
    plan_id: int,
    tipo_cierre: str,
    usuario: str,
    rol: str,
) -> dict[str, Any]:
    """Ejecuta cierre parcial o final de un plan Full/Fábrica aplicando el delta exacto de stock."""
    validar_rol_escaner_stock(rol)
    tipo_ok = _validar_tipo_plan(tipo)
    cierre_norm = str(tipo_cierre or "").strip().lower()
    if cierre_norm not in ("parcial", "final"):
        raise OrderValidationError("tipo_cierre inválido (debe ser 'parcial' o 'final').", campo="tipo_cierre")

    if tipo_ok == "full":
        res = (
            order_store.registrar_cierre_parcial_mercado_full(plan_id, picker=usuario)
            if cierre_norm == "parcial"
            else order_store.registrar_cierre_final_mercado_full(plan_id, picker=usuario)
        )
        if not res.get("exito"):
            return {
                "ok": False,
                "mensaje": str(res.get("mensaje") or "No hay unidades nuevas pickeadas para cerrar."),
                "unidades_aplicadas": 0,
                "backorders_asignados": 0,
                "estado_plan": str(res.get("estado") or ""),
            }
        delta_items: dict[str, int] = dict(res.get("delta_items") or {})
        actualizaciones: dict[str, int] = {}
        movimientos: list[tuple[str, str, int, str]] = []
        for cod, cant in delta_items.items():
            cant_i = int(cant or 0)
            if cant_i <= 0:
                continue
            prod = product_store.get_product(cod)
            if prod is None:
                continue
            stk_nvo = int(prod["stock"]) - cant_i
            actualizaciones[cod] = stk_nvo
            movimientos.append((cod, str(prod["name"]), -cant_i, "mercado_full"))
        if actualizaciones:
            product_store.update_stocks(actualizaciones)
            product_store.register_movements(
                movimientos,
                usuario=usuario,
                detalle=f"[Móvil · Cierre {cierre_norm} Full #{plan_id}]",
            )
            _sincronizar_stock_manager(stock_manager, actualizaciones)
        total_delta = sum(int(v) for v in delta_items.values() if int(v) > 0)
        return {
            "ok": True,
            "mensaje": f"Cierre {cierre_norm} Full #{plan_id} completado (-{total_delta} u.).",
            "unidades_aplicadas": total_delta,
            "backorders_asignados": 0,
            "estado_plan": str(res.get("estado") or ("completado" if cierre_norm == "final" else "en_proceso")),
        }

    res = (
        order_store.registrar_cierre_parcial_ingreso_fabrica(plan_id, picker=usuario)
        if cierre_norm == "parcial"
        else order_store.finalizar_plan_ingreso_fabrica(plan_id, picker=usuario)
    )
    if not res.get("exito"):
        return {
            "ok": False,
            "mensaje": str(res.get("mensaje") or "No hay unidades nuevas controladas para acreditar."),
            "unidades_aplicadas": 0,
            "backorders_asignados": 0,
            "estado_plan": str(res.get("estado") or ""),
        }

    items_ing: dict[str, int] = dict(res.get("items_a_ingresar") or res.get("items_controlados") or {})
    actualizaciones = {}
    movimientos = []
    items_fifo: dict[str, int] = {}
    for cod, cant in items_ing.items():
        cant_i = int(cant or 0)
        if cant_i <= 0:
            continue
        prod = product_store.get_product(cod)
        if prod is None:
            continue
        actualizaciones[cod] = int(prod["stock"]) + cant_i
        items_fifo[cod] = cant_i
        movimientos.append((cod, str(prod["name"]), cant_i, "ingreso_fabrica"))

    backorders_asignados = 0
    if actualizaciones:
        product_store.update_stocks(actualizaciones)
        product_store.register_movements(
            movimientos,
            usuario=usuario,
            detalle=f"[Móvil · Cierre {cierre_norm} Fábrica #{plan_id}]",
        )
        _sincronizar_stock_manager(stock_manager, actualizaciones)
        if items_fifo:
            try:
                res_fifo = asignar_backorders_fifo_por_ingreso(
                    order_store=order_store,
                    items_ingresados=items_fifo,
                    product_store=product_store,
                    usuario=usuario,
                    rol=rol,
                )
                if isinstance(res_fifo, dict):
                    backorders_asignados = len(res_fifo.get("asignaciones", []))
            except Exception as exc_fifo:
                logger.warning("Error FIFO tras cierre fábrica móvil #%s: %s", plan_id, exc_fifo)

    total_ing = sum(items_fifo.values())
    return {
        "ok": True,
        "mensaje": f"Cierre {cierre_norm} Fábrica #{plan_id} completado (+{total_ing} u.).",
        "unidades_aplicadas": total_ing,
        "backorders_asignados": backorders_asignados,
        "estado_plan": "completado" if cierre_norm == "final" else "en_proceso",
    }

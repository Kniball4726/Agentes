"""Filtrado de reportes de descuento y formateo de auditoría para selección parcial de remito."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import is_dataclass, replace
from types import SimpleNamespace
from typing import Any, Callable

from .exceptions import OrderValidationError

MAX_AJUSTES_EN_DETALLE_AUDITORIA = 15


def _normalizar_codigo(codigo_raw: Any) -> str:
    cod = str(codigo_raw or "").strip()
    if cod.endswith(".0"):
        cod = cod[:-2]
    return cod


def _clonar_descuento_con_cantidad(item: Any, nueva_cantidad: int) -> Any:
    """Devuelve una copia del registro de descuento con cantidad y `stock_nuevo` recalculados."""
    stock_ant = int(getattr(item, "stock_anterior", getattr(item, "stock_original", 0)) or 0)
    stock_nuevo = stock_ant - int(nueva_cantidad)
    if is_dataclass(item) and not isinstance(item, type):
        return replace(item, cantidad_descontada=int(nueva_cantidad), stock_nuevo=stock_nuevo)
    attrs = {
        "codigo": str(getattr(item, "codigo", "") or ""),
        "nombre_producto": str(getattr(item, "nombre_producto", "") or ""),
        "fila_excel": int(getattr(item, "fila_excel", 0) or 0),
        "stock_anterior": stock_ant,
        "cantidad_descontada": int(nueva_cantidad),
        "stock_nuevo": stock_nuevo,
        "es_nuevo_agregado": bool(getattr(item, "es_nuevo_agregado", False)),
    }
    return SimpleNamespace(**attrs)


def filtrar_reporte_descuento_por_seleccion(
    reporte: Any,
    seleccion_cantidades: Mapping[str, int] | None,
    *,
    normalizar_codigo_fn: Callable[[Any], str] = _normalizar_codigo,
) -> Any:
    """Filtra y recalcula los descuentos del reporte según `{codigo: cantidad}` sin mutar el original."""
    if seleccion_cantidades is None:
        return reporte

    cantidades_norm: dict[str, int] = {}
    for cod_raw, cant_raw in seleccion_cantidades.items():
        cod = normalizar_codigo_fn(cod_raw)
        if not cod:
            continue
        if isinstance(cant_raw, bool) or not isinstance(cant_raw, int):
            raise OrderValidationError(
                f"Cantidad inválida para el código [{cod}] en la selección.",
                campo="cantidad",
            )
        if cant_raw < 0:
            raise OrderValidationError(
                f"La cantidad para el código [{cod}] no puede ser negativa.",
                campo="cantidad",
            )
        if cant_raw > 0:
            cantidades_norm[cod] = cant_raw

    if not cantidades_norm:
        raise OrderValidationError(
            "Debes seleccionar al menos un producto con cantidad mayor a cero para descontar.",
            campo="seleccion",
        )

    rep_stock = getattr(reporte, "reporte_stock", None)
    descuentos_orig = list(getattr(rep_stock, "descuentos_aplicados", None) or [])
    disponibles_por_codigo = {
        normalizar_codigo_fn(getattr(d, "codigo", "")): d for d in descuentos_orig
    }

    for cod, cant_sel in cantidades_norm.items():
        if cod not in disponibles_por_codigo:
            raise OrderValidationError(
                f"El código [{cod}] seleccionado no coincide con el catálogo del comprobante.",
                campo="codigo",
            )
        cant_max = int(getattr(disponibles_por_codigo[cod], "cantidad_descontada", 0) or 0)
        if cant_sel > cant_max:
            raise OrderValidationError(
                f"La cantidad para [{cod}] ({cant_sel}) supera la declarada en el remito ({cant_max}).",
                campo="cantidad",
            )

    descuentos_filtrados: list[Any] = []
    for d in descuentos_orig:
        cod = normalizar_codigo_fn(getattr(d, "codigo", ""))
        cant_sel = cantidades_norm.get(cod, 0)
        if cant_sel > 0:
            descuentos_filtrados.append(_clonar_descuento_con_cantidad(d, cant_sel))

    if not descuentos_filtrados:
        raise OrderValidationError(
            "Debes seleccionar al menos un producto con cantidad mayor a cero para descontar.",
            campo="seleccion",
        )

    if is_dataclass(rep_stock) and not isinstance(rep_stock, type):
        nuevo_rep_stock = replace(rep_stock, descuentos_aplicados=descuentos_filtrados)
    else:
        nuevo_rep_stock = SimpleNamespace(
            descuentos_aplicados=descuentos_filtrados,
            archivo_guardado=getattr(rep_stock, "archivo_guardado", ""),
            archivo_pdf=getattr(rep_stock, "archivo_pdf", None),
            alertas=list(getattr(rep_stock, "alertas", None) or []),
        )

    if is_dataclass(reporte) and not isinstance(reporte, type):
        return replace(reporte, reporte_stock=nuevo_rep_stock)

    return SimpleNamespace(
        total_documentos=getattr(reporte, "total_documentos", 1),
        documentos_verificados=list(getattr(reporte, "documentos_verificados", None) or []),
        items_consolidados=getattr(reporte, "items_consolidados", {}),
        duplicados_detectados=list(getattr(reporte, "duplicados_detectados", None) or []),
        reporte_stock=nuevo_rep_stock,
    )


def construir_resumen_items_pedido(
    cantidad_productos: int,
    total_unidades: int,
    resumen_seleccion: Any = None,
    *,
    solo_reserva: bool = False,
) -> str:
    """Construye el texto de `resumen_items` preservando el formato estándar cuando no hay ajustes."""
    sufijo_reserva = " reservadas" if solo_reserva else ""
    if resumen_seleccion is not None and resumen_seleccion.tiene_ajustes:
        return (
            f"{cantidad_productos} productos ({total_unidades} un.{sufijo_reserva} "
            f"· parcial de {resumen_seleccion.total_unidades_remito} u. remito)"
        )
    return f"{cantidad_productos} productos ({total_unidades} un.{sufijo_reserva})"


def formatear_detalle_auditoria_seleccion(
    nota_pedido: str,
    resumen: Any,
) -> str:
    """Genera un detalle legible e inmutable para `logs_auditoria` y `pedido_eventos`."""
    if resumen is None or not resumen.tiene_ajustes:
        return ""

    omitidos = [a for a in resumen.ajustes if a.tipo == "omitido"]
    reducidos = [a for a in resumen.ajustes if a.tipo == "reducido"]

    partes: list[str] = [
        (
            f"Remito {str(nota_pedido or '').strip()}: selección parcial "
            f"({resumen.total_unidades_descontar}/{resumen.total_unidades_remito} u., "
            f"{resumen.lineas_seleccionadas}/{resumen.total_lineas_catalogadas} prod.)"
        )
    ]

    if omitidos:
        muestra_om = omitidos[:MAX_AJUSTES_EN_DETALLE_AUDITORIA]
        txt_om = ", ".join(f"[{a.codigo}] {a.nombre_producto} ({a.cantidad_remito}->0)" for a in muestra_om)
        if len(omitidos) > MAX_AJUSTES_EN_DETALLE_AUDITORIA:
            txt_om += f" (+{len(omitidos) - MAX_AJUSTES_EN_DETALLE_AUDITORIA} más)"
        partes.append(f"Omitidos: {txt_om}")

    if reducidos:
        muestra_red = reducidos[:MAX_AJUSTES_EN_DETALLE_AUDITORIA]
        txt_red = ", ".join(
            f"[{a.codigo}] {a.nombre_producto} ({a.cantidad_remito}->{a.cantidad_descontar})"
            for a in muestra_red
        )
        if len(reducidos) > MAX_AJUSTES_EN_DETALLE_AUDITORIA:
            txt_red += f" (+{len(reducidos) - MAX_AJUSTES_EN_DETALLE_AUDITORIA} más)"
        partes.append(f"Reducidos: {txt_red}")

    if resumen.observacion:
        partes.append(f"Obs: {resumen.observacion}")

    return " | ".join(partes)

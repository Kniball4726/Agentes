"""Casos de uso de dominio para los 5 modos lectores de stock de StockAgent Móvil."""

from __future__ import annotations

from collections.abc import Sequence
import logging
from typing import Any, Literal

from ..core.exceptions import OrderValidationError
from ..webhook_manager import despachar_evento_webhook
from .mobile_scanner_core import (
    LOTES_RAPIDOS_CARGA,
    MAX_CANTIDAD_ITEM_MOVIL,
    MAX_ITEMS_LOTE_MOVIL,
    MAX_OBSERVACION_MOVIL_CHARS,
    ROLES_ESCANER_STOCK_MOVIL,
    MotivoIngresoRapido,
    MotivoSalidaRapida,
    asignar_fifo_seguro,
    consolidar_items_lote,
    ejecutar_idempotente,
    resolver_producto_escaner,
    sanitizar_observacion_movil,
    sincronizar_stock_manager,
    validar_client_tx_id,
    validar_rol_escaner_stock,
)

logger = logging.getLogger("stockagent.inventory.mobile_scanner")
_sincronizar_stock_manager = sincronizar_stock_manager


def ejecutar_carga_productos_movil(
    *,
    product_store: Any,
    order_store: Any | None,
    stock_manager: Any | None,
    client_tx_id: str,
    items: Sequence[tuple[str, int]],
    usuario: str,
    rol: str,
    observacion: str = "",
) -> dict[str, Any]:
    """Suma stock por lote desde Terminal Lector Móvil, dispara FIFO de backorders y audita."""
    validar_rol_escaner_stock(rol)
    obs = sanitizar_observacion_movil(observacion)
    lineas = consolidar_items_lote(product_store, items)

    def _aplicar() -> dict[str, Any]:
        actualizaciones: dict[str, int] = {}
        movimientos: list[tuple[str, str, int, str]] = []
        resultados: list[dict[str, Any]] = []
        items_fifo: dict[str, int] = {}

        for ln in lineas:
            cod = ln["codigo"]
            nom = ln["nombre"]
            stk_ant = int(ln["stock_anterior"])
            cant = int(ln["cantidad"])
            stk_nvo = stk_ant + cant
            actualizaciones[cod] = stk_nvo
            items_fifo[cod] = cant
            movimientos.append((cod, nom, cant, "ingreso_fabrica"))
            resultados.append(
                {
                    "codigo": cod,
                    "nombre": nom,
                    "cantidad": cant,
                    "stock_anterior": stk_ant,
                    "stock_nuevo": stk_nvo,
                }
            )

        product_store.update_stocks(actualizaciones)
        detalle_mov = f"[Móvil · Carga de Productos] {obs}".strip()
        product_store.register_movements(movimientos, usuario=usuario, detalle=detalle_mov)
        sincronizar_stock_manager(stock_manager, actualizaciones)

        backorders_asignados = asignar_fifo_seguro(
            order_store=order_store,
            product_store=product_store,
            items_ingresados=items_fifo,
            usuario=usuario,
            rol=rol,
            contexto="carga móvil",
        )

        total_u = sum(r["cantidad"] for r in resultados)
        if order_store is not None and callable(getattr(order_store, "registrar_auditoria", None)):
            resumen_cods = ", ".join(f"{r['codigo']}(+{r['cantidad']})" for r in resultados[:10])
            order_store.registrar_auditoria(
                usuario=usuario,
                accion="MOVIL_CARGA_PRODUCTOS",
                detalle=f"Ingreso móvil {len(resultados)} SKU ({total_u} u.): {resumen_cods}"
                + (f" | Obs: {obs}" if obs else ""),
            )

        return {
            "ok": True,
            "mensaje": f"Carga registrada: {len(resultados)} producto(s), +{total_u} u.",
            "total_unidades": total_u,
            "backorders_asignados": backorders_asignados,
            "resultados": resultados,
            "alertas_quiebre": [],
        }

    return ejecutar_idempotente(order_store, client_tx_id, "MOVIL_CARGA_PRODUCTOS", "carga_productos", _aplicar)


def ejecutar_descuento_canal_movil(
    *,
    canal: Literal["mercado_libre", "mercado_full"],
    product_store: Any,
    order_store: Any | None,
    stock_manager: Any | None,
    client_tx_id: str,
    items: Sequence[tuple[str, int]],
    usuario: str,
    rol: str,
    observacion: str = "",
) -> dict[str, Any]:
    """Aplica descuento en lote de Mercado Libre o Mercado Full desde móvil (permite <= 0 con alerta)."""
    validar_rol_escaner_stock(rol)
    obs = sanitizar_observacion_movil(observacion)
    lineas = consolidar_items_lote(product_store, items)

    es_full = canal == "mercado_full"
    accion_audit = "MOVIL_MERCADO_FULL" if es_full else "MOVIL_MERCADO_LIBRE"
    tipo_origen = "MercadoFull" if es_full else "MercadoLibre"
    etiqueta = "Mercado Full" if es_full else "Mercado Libre"

    def _aplicar() -> dict[str, Any]:
        actualizaciones: dict[str, int] = {}
        movimientos: list[tuple[str, str, int, str]] = []
        detalles_despacho: list[tuple[str, int, int, int]] = []
        resultados: list[dict[str, Any]] = []
        alertas_quiebre: list[dict[str, Any]] = []

        for ln in lineas:
            cod = ln["codigo"]
            nom = ln["nombre"]
            stk_ant = int(ln["stock_anterior"])
            cant = int(ln["cantidad"])
            stk_nvo = stk_ant - cant
            actualizaciones[cod] = stk_nvo
            movimientos.append((cod, nom, -cant, canal))
            detalles_despacho.append((cod, cant, stk_ant, stk_nvo))
            fila_res = {
                "codigo": cod,
                "nombre": nom,
                "cantidad": cant,
                "stock_anterior": stk_ant,
                "stock_nuevo": stk_nvo,
                "quiebre": stk_nvo <= 0,
            }
            resultados.append(fila_res)
            if stk_nvo <= 0:
                alertas_quiebre.append(fila_res)

        product_store.update_stocks(actualizaciones)
        detalle_mov = f"[Móvil · {etiqueta}] {obs}".strip()
        product_store.register_movements(movimientos, usuario=usuario, detalle=detalle_mov)
        if callable(getattr(product_store, "record_dispatch", None)):
            try:
                product_store.record_dispatch(
                    tipo_origen=tipo_origen,
                    nombre_archivo=f"Movil_{tipo_origen}_{client_tx_id[:12]}",
                    total_articulos=sum(r["cantidad"] for r in resultados),
                    detalles=detalles_despacho,
                    usuario=usuario,
                )
            except Exception as exc_disp:
                logger.warning("No se pudo registrar despacho móvil %s: %s", tipo_origen, exc_disp)
        sincronizar_stock_manager(stock_manager, actualizaciones)

        total_u = sum(r["cantidad"] for r in resultados)
        if order_store is not None and callable(getattr(order_store, "registrar_auditoria", None)):
            resumen_cods = ", ".join(f"{r['codigo']}(-{r['cantidad']})" for r in resultados[:10])
            order_store.registrar_auditoria(
                usuario=usuario,
                accion=accion_audit,
                detalle=f"Descuento móvil {etiqueta} {len(resultados)} SKU ({total_u} u.): {resumen_cods}"
                + (f" | Obs: {obs}" if obs else ""),
            )

        return {
            "ok": True,
            "mensaje": f"{etiqueta} descontado: {len(resultados)} producto(s), -{total_u} u.",
            "total_unidades": total_u,
            "backorders_asignados": 0,
            "resultados": resultados,
            "alertas_quiebre": alertas_quiebre,
        }

    return ejecutar_idempotente(order_store, client_tx_id, accion_audit, canal, _aplicar)


def ejecutar_movimiento_rapido_movil(
    *,
    es_ingreso: bool,
    product_store: Any,
    order_store: Any | None,
    stock_manager: Any | None,
    client_tx_id: str,
    codigo: str,
    cantidad: int,
    motivo: str,
    usuario: str,
    rol: str,
    observacion: str = "",
) -> dict[str, Any]:
    """Registra una Entrada Rápida o Salida Rápida desde móvil con motivo obligatorio e idempotencia."""
    validar_rol_escaner_stock(rol)
    if isinstance(cantidad, bool) or not isinstance(cantidad, int) or cantidad < 1 or cantidad > MAX_CANTIDAD_ITEM_MOVIL:
        raise OrderValidationError(
            f"La cantidad debe ser un entero entre 1 y {MAX_CANTIDAD_ITEM_MOVIL}.",
            campo="cantidad",
        )

    enum_motivos = MotivoIngresoRapido if es_ingreso else MotivoSalidaRapida
    motivo_limpio = str(motivo or "").strip()
    motivos_validos = [m.value for m in enum_motivos]
    if motivo_limpio not in motivos_validos:
        raise OrderValidationError(
            f"Motivo inválido o faltante. Opciones permitidas: {', '.join(motivos_validos)}.",
            campo="motivo",
        )

    obs = sanitizar_observacion_movil(observacion)
    cod, nom, stk_ant = resolver_producto_escaner(product_store, codigo)
    accion_audit = "MOVIL_ENTRADA_RAPIDA" if es_ingreso else "MOVIL_SALIDA_RAPIDA"

    def _aplicar() -> dict[str, Any]:
        delta = cantidad if es_ingreso else -cantidad
        stk_nvo = stk_ant + delta
        product_store.update_stocks({cod: stk_nvo})
        mtype = "ingreso_rapido" if es_ingreso else "salida_rapida"
        detalle_mov = f"[Móvil · {motivo_limpio}] {obs}".strip()
        product_store.register_movements([(cod, nom, delta, mtype)], usuario=usuario, detalle=detalle_mov)
        sincronizar_stock_manager(stock_manager, {cod: stk_nvo})

        backorders_asignados = (
            asignar_fifo_seguro(
                order_store=order_store,
                product_store=product_store,
                items_ingresados={cod: cantidad},
                usuario=usuario,
                rol=rol,
                contexto="entrada rápida móvil",
            )
            if es_ingreso
            else 0
        )

        if order_store is not None and callable(getattr(order_store, "registrar_auditoria", None)):
            order_store.registrar_auditoria(
                usuario=usuario,
                accion=accion_audit,
                detalle=f"[{motivo_limpio}] {cod} ({nom}) x{cantidad} u." + (f" - {obs}" if obs else ""),
            )

        try:
            despachar_evento_webhook(
                "MOVIMIENTO_RAPIDO",
                {
                    "origen": "movil",
                    "tipo": "ingreso" if es_ingreso else "salida",
                    "codigo": cod,
                    "nombre": nom,
                    "cantidad": cantidad,
                    "motivo": motivo_limpio,
                    "usuario": usuario,
                },
            )
        except Exception as exc_wh:
            logger.debug("Webhook MOVIMIENTO_RAPIDO móvil omitido: %s", exc_wh)

        return {
            "ok": True,
            "mensaje": f"{'Entrada' if es_ingreso else 'Salida'} registrada: [{cod}] {nom} ({'+' if es_ingreso else '-'}{cantidad} u.).",
            "codigo": cod,
            "nombre": nom,
            "cantidad": cantidad,
            "stock_anterior": stk_ant,
            "stock_nuevo": stk_nvo,
            "quiebre": (not es_ingreso) and stk_nvo <= 0,
            "backorders_asignados": backorders_asignados,
        }

    return ejecutar_idempotente(order_store, client_tx_id, accion_audit, cod, _aplicar)


__all__ = [
    "LOTES_RAPIDOS_CARGA",
    "MAX_CANTIDAD_ITEM_MOVIL",
    "MAX_ITEMS_LOTE_MOVIL",
    "MAX_OBSERVACION_MOVIL_CHARS",
    "MotivoIngresoRapido",
    "MotivoSalidaRapida",
    "ROLES_ESCANER_STOCK_MOVIL",
    "ejecutar_carga_productos_movil",
    "ejecutar_descuento_canal_movil",
    "ejecutar_movimiento_rapido_movil",
    "resolver_producto_escaner",
    "sanitizar_observacion_movil",
    "validar_client_tx_id",
    "validar_rol_escaner_stock",
]

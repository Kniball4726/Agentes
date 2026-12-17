"""Orquestador transaccional 1-clic de armado parcial (Envío #1) + Backorder automático por faltante."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any, Callable

from .remito_descuento_seleccion import (
    ResumenSeleccionRemito,
    filtrar_reporte_descuento_por_seleccion,
    formatear_detalle_auditoria_seleccion,
    validar_rol_seleccion_descuento_remito,
)
from .stock_order_tx import (
    _registrar_fallo_compensacion_en_cola,
    _validar_datos_basicos_pedido,
)

logger = logging.getLogger("stockagent.tx.partial")


def planificar_armado_parcial_y_backorder(
    descuentos_simulados: list[Any],
    product_store: Any | None,
) -> dict[str, Any]:
    """Calcula por cada SKU del comprobante cuánto puede armarse hoy y cuánto pasa a backorder.

    Respeta el disponible neto (`Físico - Reservado`) para no pisar reservas activas ni
    generar existencias negativas.
    """
    agrupado: dict[str, dict[str, Any]] = {}
    for item in descuentos_simulados or []:
        cod = str(getattr(item, "codigo", "") or "").strip()
        nom = str(getattr(item, "nombre_producto", "") or cod).strip()
        cant = int(getattr(item, "cantidad_descontada", 0) or 0)
        if not cod or cant <= 0:
            continue
        if cod not in agrupado:
            agrupado[cod] = {"codigo": cod, "nombre": nom, "solicitado": 0}
        agrupado[cod]["solicitado"] += cant

    plan_lineas: list[dict[str, Any]] = []
    total_disponible = 0
    total_faltante = 0

    for cod, info in agrupado.items():
        solicitado = int(info["solicitado"])
        stock_fisico = 0
        stock_disponible = 0
        if product_store is not None and hasattr(product_store, "obtener_resumen_stock_disponible"):
            try:
                resumen = product_store.obtener_resumen_stock_disponible(cod)
                stock_fisico = int(resumen.get("stock_fisico", 0) or 0)
                stock_disponible = max(0, int(resumen.get("stock_disponible", 0) or 0))
            except Exception as exc:
                logger.debug("No se pudo consultar disponible neto de SKU '%s': %s", cod, exc)
                stock_disponible = 0
        elif product_store is not None and hasattr(product_store, "get_product"):
            prod = product_store.get_product(cod)
            if prod is not None:
                stock_fisico = int(prod["stock"] or 0)
                stock_disponible = max(0, stock_fisico)

        disp_asignar = min(solicitado, stock_disponible)
        faltante = max(0, solicitado - disp_asignar)
        total_disponible += disp_asignar
        total_faltante += faltante
        plan_lineas.append(
            {
                "codigo": cod,
                "nombre": info["nombre"],
                "solicitado": solicitado,
                "stock_fisico": stock_fisico,
                "disponible_armar": disp_asignar,
                "faltante_backorder": faltante,
            }
        )

    return {
        "lineas": plan_lineas,
        "total_disponible": total_disponible,
        "total_faltante": total_faltante,
        "tiene_faltantes": total_faltante > 0,
    }


def _revertir_descuento_parcial(
    *,
    product_store: Any,
    stock_mgr: Any | None,
    descontados: dict[str, int],
    order_store: Any,
    tx_id: str,
    remito: str,
    usuario: str,
) -> None:
    """Devuelve exactamente las unidades descontadas si falla la persistencia del pedido parcial."""
    if not descontados:
        return
    try:
        if stock_mgr is not None and hasattr(stock_mgr, "registrar_ingreso_fabrica"):
            stock_mgr.registrar_ingreso_fabrica(descontados, sobrescribir=False)
            return
        restaurar: dict[str, int] = {}
        for sku, cant in descontados.items():
            prod = product_store.get_product(sku)
            if prod is not None:
                restaurar[sku] = int(prod["stock"] or 0) + cant
        if restaurar:
            product_store.update_stocks(restaurar)
    except Exception as err_comp:
        logger.error("Error compensando descuento parcial #%s: %s", remito, err_comp)
        _registrar_fallo_compensacion_en_cola(
            order_store,
            tx_id=tx_id,
            tipo_operacion="REINGRESO_STOCK",
            nota_pedido=remito,
            items=dict(descontados),
            error_detalle=str(err_comp),
            usuario=usuario,
        )


def ejecutar_armado_parcial_y_backorder_atomico(
    *,
    order_store: Any,
    stock_mgr_factory: Callable[[], tuple[Any, Any]],
    tx_id: str,
    remito: str,
    num_ped: str,
    cli: str,
    bultos_val: int,
    log: str,
    f_retiro: str,
    armador_nom: str,
    es_agregado: bool,
    tipo_archivo: str,
    nombre_archivo: str,
    hash_comprobante: str,
    prioridad_backorder: str = "normal",
    rol: str = "operador",
    seleccion_cantidades: Mapping[str, int] | None = None,
    resumen_seleccion: ResumenSeleccionRemito | None = None,
) -> dict[str, Any] | None:
    """Ejecuta en 1 clic: descuenta solo lo disponible, registra pedido, crea Envío #1 y encola backorders.

    Retorna diccionario resumen con `pedido`, `envio_1`, `backorders`, `total_disponible` y `total_faltante`,
    o `None` si la transacción ya había sido procesada por idempotencia.
    """
    _validar_datos_basicos_pedido(
        remito=remito,
        cliente=cli,
        bultos=bultos_val,
        logistica=log,
        tipo_archivo=tipo_archivo,
    )
    if seleccion_cantidades is not None or resumen_seleccion is not None:
        validar_rol_seleccion_descuento_remito(rol)
    existe_fn = getattr(order_store, "existe_nota_pedido", None)
    if callable(existe_fn) and existe_fn(remito) is True:
        raise ValueError(f"El comprobante '{remito}' ya fue registrado previamente.")

    registrar_tx_fn = getattr(order_store, "registrar_transaccion_idempotente", None)
    tx_registrada = False
    if tx_id and callable(registrar_tx_fn):
        if registrar_tx_fn(tx_id, "CREAR_PEDIDO_PARCIAL", remito) is False:
            return None
        tx_registrada = True

    stock_mgr = None
    product_store = None
    descontados_reales: dict[str, int] = {}

    try:
        stock_mgr, reporte_raw = stock_mgr_factory()
        reporte = (
            filtrar_reporte_descuento_por_seleccion(reporte_raw, seleccion_cantidades)
            if seleccion_cantidades is not None
            else reporte_raw
        )
        product_store = getattr(stock_mgr, "product_store", None)
        if product_store is None:
            raise ValueError("No se encontró ProductStore disponible para planificar el armado parcial.")

        descuentos_sim = list(getattr(getattr(reporte, "reporte_stock", None), "descuentos_aplicados", []) or [])
        plan = planificar_armado_parcial_y_backorder(descuentos_sim, product_store)
        lineas = plan["lineas"]
        if not lineas:
            raise ValueError("El comprobante no contiene artículos coincidentes con el catálogo.")

        # 1. Descontar únicamente las unidades disponibles netas (nunca stock negativo)
        nuevos_stocks: dict[str, int] = {}
        movimientos: list[tuple[str, str, int, str]] = []
        for ln in lineas:
            cant_disp = int(ln["disponible_armar"])
            if cant_disp <= 0:
                continue
            sku = ln["codigo"]
            prod = product_store.get_product(sku)
            if prod is None:
                continue
            stock_actual = int(prod["stock"] or 0)
            nuevo_stock = max(0, stock_actual - cant_disp)
            real_descontado = stock_actual - nuevo_stock
            if real_descontado > 0:
                nuevos_stocks[sku] = nuevo_stock
                descontados_reales[sku] = real_descontado
                movimientos.append((sku, str(ln["nombre"]), -real_descontado, "DESCUENTO_PARCIAL"))

        if nuevos_stocks:
            product_store.update_stocks(nuevos_stocks)
            if hasattr(product_store, "register_movements") and movimientos:
                product_store.register_movements(
                    movimientos,
                    usuario=armador_nom,
                    detalle=f"Armado parcial + Backorder Pedido #{remito} ({cli})",
                )
            if hasattr(stock_mgr, "programar_sincronizacion_excel"):
                stock_mgr.programar_sincronizacion_excel()

        # 2. Registrar el pedido comercial con las cantidades solicitadas completas
        items_solicitados = [(ln["codigo"], ln["nombre"], int(ln["solicitado"])) for ln in lineas]
        total_disp = sum(descontados_reales.values())
        total_falt = int(plan["total_faltante"])
        ciclo_inicial = "en_backorder" if total_falt > 0 else "armado"
        resumen_items = f"{len(items_solicitados)} productos ({total_disp} armadas, {total_falt} backorder)"

        kwargs_extra: dict[str, Any] = {}
        detalle_parcial = formatear_detalle_auditoria_seleccion(remito, resumen_seleccion)
        if detalle_parcial:
            kwargs_extra["detalle_seleccion_parcial"] = detalle_parcial

        pedido = order_store.registrar_pedido(
            nota_pedido=remito,
            numero_pedido=num_ped,
            cliente=cli,
            bultos=bultos_val,
            logistica=log,
            armador=armador_nom,
            tipo_archivo=tipo_archivo,
            nombre_archivo=nombre_archivo,
            agregado=es_agregado,
            articulos_descontados=total_disp,
            resumen_items=resumen_items,
            fecha_retiro=f_retiro,
            items=items_solicitados,
            archivo_hash=hash_comprobante,
            estado_ciclo=ciclo_inicial,
            rol=rol,
            **kwargs_extra,
        )

        # 3. Mapear líneas creadas para generar Envío #1 (disponibles) y Backorders (faltantes)
        lineas_db = order_store.obtener_lineas_pedido(pedido.id)
        id_por_sku = {str(r["codigo"]): int(r["id"]) for r in lineas_db}

        items_envio_1: list[tuple[int, int]] = []
        for sku, cant_disp in descontados_reales.items():
            item_id = id_por_sku.get(sku)
            if item_id and cant_disp > 0:
                items_envio_1.append((item_id, cant_disp))

        envio_1 = None
        if items_envio_1:
            envio_1 = order_store.crear_envio_parcial(
                pedido.id,
                items_envio_1,
                bultos=bultos_val,
                logistica=log,
                estado_inicial="armado",
                usuario=armador_nom,
                rol=rol,
            )

        backorders_creados: list[dict[str, Any]] = []
        for ln in lineas:
            falt = int(ln["faltante_backorder"])
            item_id = id_por_sku.get(ln["codigo"])
            if item_id and falt > 0:
                bo = order_store.registrar_backorder(
                    pedido.id,
                    item_id,
                    falt,
                    prioridad=prioridad_backorder,
                    usuario=armador_nom,
                    rol=rol,
                )
                backorders_creados.append(bo)

        pedido_final = order_store.obtener_pedido_por_id(pedido.id) or pedido
        return {
            "pedido": pedido_final,
            "envio_1": envio_1,
            "backorders": backorders_creados,
            "total_disponible": total_disp,
            "total_faltante": total_falt,
            "reporte": reporte,
        }
    except Exception:
        if descontados_reales and product_store is not None:
            _revertir_descuento_parcial(
                product_store=product_store,
                stock_mgr=stock_mgr,
                descontados=descontados_reales,
                order_store=order_store,
                tx_id=tx_id,
                remito=remito,
                usuario=armador_nom,
            )
        if tx_registrada and hasattr(order_store, "liberar_transaccion_idempotente"):
            try:
                order_store.liberar_transaccion_idempotente(tx_id)
            except Exception as err_rel:
                logger.warning("No se pudo liberar tx_id parcial '%s': %s", tx_id, err_rel)
        raise


__all__ = [
    "ejecutar_armado_parcial_y_backorder_atomico",
    "planificar_armado_parcial_y_backorder",
]

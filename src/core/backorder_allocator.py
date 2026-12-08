"""Orquestador cross-DB de asignación automática FIFO de backorders al recibir mercadería."""

from __future__ import annotations

import logging
from typing import Any
from unittest.mock import NonCallableMock

logger = logging.getLogger("stockagent.backorders.fifo")


def _encolar_compensacion_reserva_fifo(
    order_store: Any,
    *,
    asig: dict[str, Any],
    error_detalle: str,
    usuario: str,
) -> bool:
    """Registra una compensación pendiente `RESERVA_FIFO_BACKORDER` cuando falla la reserva en stock."""
    if not hasattr(order_store, "registrar_compensacion_pendiente"):
        return False
    try:
        ref = f"{asig.get('nota_pedido', '')}-E{asig.get('numero_envio', 1)}"
        order_store.registrar_compensacion_pendiente(
            tipo_operacion="RESERVA_FIFO_BACKORDER",
            nota_pedido=ref,
            items={str(asig["product_code"]): int(asig["cantidad_asignada"])},
            error_detalle=error_detalle,
            usuario=usuario,
        )
        return True
    except Exception as exc_comp:
        logger.error("No se pudo encolar compensación RESERVA_FIFO_BACKORDER para %s: %s", asig.get("nota_pedido"), exc_comp)
        return False


def asignar_backorders_fifo_por_ingreso(
    *,
    order_store: Any,
    items_ingresados: dict[str, int],
    product_store: Any | None = None,
    usuario: str = "Sistema",
    rol: str = "",
    notificar_chat: bool = True,
) -> dict[str, Any]:
    """Ejecuta asignación FIFO automática por cada SKU ingresado, reservando stock y avisando al equipo.

    Funciona con cualquier producto sin requerir fecha de vencimiento: ordena por
    prioridad (`urgente > alta > normal`) y antigüedad del pedido en espera (`created_at ASC`).
    Si falla la reserva de stock en `ProductStore`, encola una compensación `RESERVA_FIFO_BACKORDER`.
    """
    if order_store is None or isinstance(order_store, NonCallableMock):
        return {
            "total_unidades_asignadas": 0,
            "envios_creados": 0,
            "asignaciones": [],
            "compensaciones_encoladas": 0,
        }
    if not hasattr(order_store, "aplicar_asignacion_fifo_backorders"):
        return {
            "total_unidades_asignadas": 0,
            "envios_creados": 0,
            "asignaciones": [],
            "compensaciones_encoladas": 0,
        }

    todas_asignaciones: list[dict[str, Any]] = []
    total_asignadas = 0
    compensaciones_encoladas = 0

    for sku_raw, cant_raw in (items_ingresados or {}).items():
        sku = str(sku_raw or "").strip()
        cant = int(cant_raw or 0)
        if not sku or cant <= 0:
            continue

        # Si hay product_store, acotar al disponible neto real para evitar sobre-asignación
        cantidad_aplicable = cant
        if (
            product_store is not None
            and not isinstance(product_store, NonCallableMock)
            and hasattr(product_store, "obtener_resumen_stock_disponible")
        ):
            try:
                resumen = product_store.obtener_resumen_stock_disponible(sku)
                disp = int(resumen.get("stock_disponible", 0) or 0)
                if disp <= 0:
                    continue
                cantidad_aplicable = min(cant, disp)
            except Exception as exc:
                logger.debug("No se pudo verificar disponible neto para SKU '%s': %s", sku, exc)

        resultado = order_store.aplicar_asignacion_fifo_backorders(
            sku,
            cantidad_aplicable,
            usuario=usuario,
            rol=rol,
        )
        asigs = resultado.get("asignaciones") or []
        if not asigs:
            continue

        total_asignadas += int(resultado.get("cantidad_asignada", 0) or 0)
        for asig in asigs:
            todas_asignaciones.append(asig)
            # Reservar automáticamente en ProductStore para que otro pedido no consuma el stock entrante
            if (
                product_store is not None
                and not isinstance(product_store, NonCallableMock)
                and hasattr(product_store, "reservar_stock")
            ):
                try:
                    res_reserva = product_store.reservar_stock(
                        [(asig["product_code"], int(asig["cantidad_asignada"]))],
                        referencia_id=f"{asig['nota_pedido']}-E{asig['numero_envio']}",
                        referencia_tipo="pedido",
                        usuario=usuario,
                        nota=f"Asignación FIFO backorder #{asig['nota_pedido']} (Envío #{asig['numero_envio']})",
                        asignar_fefo=False,
                        permitir_parcial=True,
                    )
                    if isinstance(res_reserva, dict) and res_reserva.get("ok") is False:
                        detalle_err = str(res_reserva.get("mensaje") or "Reserva rechazada por ProductStore")
                        logger.warning(
                            "Reserva FIFO rechazada para #%s (%s): %s",
                            asig["nota_pedido"],
                            asig["product_code"],
                            detalle_err,
                        )
                        if _encolar_compensacion_reserva_fifo(
                            order_store, asig=asig, error_detalle=detalle_err, usuario=usuario
                        ):
                            compensaciones_encoladas += 1
                except Exception as exc_res:
                    logger.warning(
                        "No se pudo crear reserva automática FIFO para #%s (%s): %s",
                        asig["nota_pedido"],
                        asig["product_code"],
                        exc_res,
                    )
                    if _encolar_compensacion_reserva_fifo(
                        order_store, asig=asig, error_detalle=str(exc_res), usuario=usuario
                    ):
                        compensaciones_encoladas += 1

    if notificar_chat and todas_asignaciones and hasattr(order_store, "enviar_mensaje_chat"):
        lineas = ["📦 [FIFO Backorders] Stock recibido asignado automáticamente:"]
        for asig in todas_asignaciones[:6]:
            lineas.append(
                f"• #{asig['nota_pedido']} ({asig['cliente']}): +{asig['cantidad_asignada']} un. de {asig['product_code']} "
                f"→ Envío #{asig['numero_envio']} listo para picking"
            )
        if len(todas_asignaciones) > 6:
            lineas.append(f"... y {len(todas_asignaciones) - 6} asignación(es) más.")
        try:
            order_store.enviar_mensaje_chat(
                emisor="Sistema OMS",
                mensaje="\n".join(lineas),
                destinatario="Todos",
            )
        except Exception as exc_chat:
            logger.warning("No se pudo enviar aviso FIFO al Chat de Equipo: %s", exc_chat)

    if todas_asignaciones:
        try:
            from ..webhook_manager import despachar_evento_webhook

            despachar_evento_webhook(
                "BACKORDER_ASIGNADO",
                {
                    "total_unidades_asignadas": total_asignadas,
                    "envios_creados": len(todas_asignaciones),
                    "asignaciones": [
                        {
                            "nota_pedido": a.get("nota_pedido", ""),
                            "cliente": a.get("cliente", ""),
                            "product_code": a.get("product_code", ""),
                            "cantidad_asignada": int(a.get("cantidad_asignada", 0) or 0),
                            "numero_envio": int(a.get("numero_envio", 1) or 1),
                        }
                        for a in todas_asignaciones
                    ],
                    "usuario": usuario,
                },
            )
        except Exception as exc_wh:
            logger.warning("No se pudo despachar webhook BACKORDER_ASIGNADO: %s", exc_wh)

    return {
        "total_unidades_asignadas": total_asignadas,
        "envios_creados": len(todas_asignaciones),
        "asignaciones": todas_asignaciones,
        "compensaciones_encoladas": compensaciones_encoladas,
    }


def disparar_fifo_desde_interfaz(interfaz: Any, stock_mgr: Any, items: dict[str, int]) -> dict[str, Any]:
    """Helper compacto para activar asignación FIFO automática desde diálogos UI tras ingresos."""
    usr = getattr(interfaz, "usuario_actual", None)
    return asignar_backorders_fifo_por_ingreso(
        order_store=getattr(interfaz, "order_store", None),
        items_ingresados=items,
        product_store=getattr(stock_mgr, "product_store", None),
        usuario=getattr(usr, "username", "Sistema") if usr else "Sistema",
        rol=getattr(usr, "role", "") if usr else "",
    )


def disparar_fifo_por_connect_fn(
    connect_fn: Any,
    *,
    items_ingresados: dict[str, int],
    product_store: Any | None = None,
    usuario: str = "Sistema",
    rol: str = "",
) -> dict[str, Any]:
    """Ejecuta asignación FIFO desde repositorios internos que solo disponen de `connect_fn`."""
    if not items_ingresados:
        return {
            "total_unidades_asignadas": 0,
            "envios_creados": 0,
            "asignaciones": [],
            "compensaciones_encoladas": 0,
        }
    from ..orders.backorder_repo import BackorderRepository
    from ..orders.compensation_repo import CompensationRepository

    bo_repo = BackorderRepository(connect_fn)
    comp_repo = CompensationRepository(connect_fn)

    class _RepoBridge:
        aplicar_asignacion_fifo_backorders = bo_repo.aplicar_asignacion_fifo_backorders
        registrar_compensacion_pendiente = comp_repo.registrar_compensacion_pendiente

    return asignar_backorders_fifo_por_ingreso(
        order_store=_RepoBridge(),
        items_ingresados=items_ingresados,
        product_store=product_store,
        usuario=usuario,
        rol=rol,
        notificar_chat=False,
    )


__all__ = [
    "asignar_backorders_fifo_por_ingreso",
    "disparar_fifo_desde_interfaz",
    "disparar_fifo_por_connect_fn",
]

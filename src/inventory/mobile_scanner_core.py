"""Primitivas compartidas, validadores SoD e idempotencia del Terminal Lector Móvil."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from enum import StrEnum
import logging
import re
from typing import Any

from ..core.backorder_allocator import asignar_backorders_fifo_por_ingreso
from ..core.exceptions import OrderValidationError, ProductNotFoundError
from ..core.sanitize_utils import sanitizar_celda_excel
from ..products.barcode_utils import generar_variantes_codigo_lector, normalizar_codigo_lector

logger = logging.getLogger("stockagent.inventory.mobile_scanner")

ROLES_ESCANER_STOCK_MOVIL: frozenset[str] = frozenset({"administrador", "operador", "picker"})
LOTES_RAPIDOS_CARGA: tuple[int, ...] = (1, 12, 24, 36, 48, 60)
MAX_ITEMS_LOTE_MOVIL = 500
MAX_CANTIDAD_ITEM_MOVIL = 100_000
MAX_OBSERVACION_MOVIL_CHARS = 240

_RE_CONTROL_Y_ESPACIOS = re.compile(r"[\x00-\x1f\x7f\s]+")
_RE_TX_ID = re.compile(r"^[A-Za-z0-9_-]{8,80}$")


class MotivoIngresoRapido(StrEnum):
    """Motivos tipificados obligatorios para Entrada Rápida de stock."""

    DEVOLUCION_CLIENTE = "Devolución de Cliente"
    MOVIMIENTO_INTERNO = "Movimiento Interno"
    SOBRANTE_INVENTARIO = "Sobrante de Inventario / Ajuste"
    MUESTRA_SIN_REMITO = "Muestra / Ingreso Especial"


class MotivoSalidaRapida(StrEnum):
    """Motivos tipificados obligatorios para Salida Rápida de stock."""

    ROTURA_MERMA = "Rotura / Merma / Dañado"
    MUESTRA_COMERCIAL = "Muestra Comercial / Exhibición"
    USO_INTERNO = "Consumo / Uso Interno"
    DEVOLUCION_PROVEEDOR = "Devolución a Proveedor"
    FALTANTE_INVENTARIO = "Faltante / Ajuste de Inventario"


def validar_rol_escaner_stock(rol: str) -> None:
    """Exige rol operativo autorizado (`administrador`, `operador`, `picker`; nunca `master`)."""
    rol_norm = str(rol or "").strip().lower()
    if rol_norm not in ROLES_ESCANER_STOCK_MOVIL:
        raise OrderValidationError(
            "Permisos insuficientes (SoD). Solo administrador, operador o picker pueden ejecutar escaneo de stock.",
            campo="rol",
        )


def sanitizar_observacion_movil(observacion: str) -> str:
    """Limpia caracteres de control, acota longitud y neutraliza fórmulas Excel/CSV."""
    limpio = _RE_CONTROL_Y_ESPACIOS.sub(" ", str(observacion or "")).strip()
    if not limpio:
        return ""
    return str(sanitizar_celda_excel(limpio[:MAX_OBSERVACION_MOVIL_CHARS].strip()))


def validar_client_tx_id(client_tx_id: str) -> str:
    """Valida el identificador único enviado por el cliente móvil para garantizar idempotencia."""
    tx = str(client_tx_id or "").strip()
    if not _RE_TX_ID.match(tx):
        raise OrderValidationError(
            "Identificador de transacción inválido (debe tener entre 8 y 80 caracteres alfanuméricos, '-' o '_').",
            campo="client_tx_id",
        )
    return tx


def resolver_producto_escaner(product_store: Any, codigo_raw: str) -> tuple[str, str, int]:
    """Resuelve un SKU o código de barras en `product_store` devolviendo `(codigo, nombre, stock)`."""
    limpio = normalizar_codigo_lector(codigo_raw)
    if not limpio:
        raise ProductNotFoundError(str(codigo_raw or ""))

    variantes = generar_variantes_codigo_lector(codigo_raw) or [limpio]
    for cand in variantes:
        row = product_store.find_product_by_code_or_barcode(cand)
        if row is not None:
            return str(row["code"]).strip(), str(row["name"]).strip(), int(row["stock"])
    raise ProductNotFoundError(limpio)


def consolidar_items_lote(
    product_store: Any,
    items: Sequence[tuple[str, int]],
) -> list[dict[str, Any]]:
    """Resuelve y agrupa ítems de un lote móvil antes de mutar stock (fail-fast)."""
    if not items:
        raise OrderValidationError("Debes incluir al menos un producto en el lote.", campo="items")
    if len(items) > MAX_ITEMS_LOTE_MOVIL:
        raise OrderValidationError(
            f"El lote supera el máximo permitido de {MAX_ITEMS_LOTE_MOVIL} renglones.",
            campo="items",
        )

    agrupado: dict[str, dict[str, Any]] = {}
    orden: list[str] = []
    for codigo_raw, cant_raw in items:
        if isinstance(cant_raw, bool) or not isinstance(cant_raw, int) or cant_raw < 1 or cant_raw > MAX_CANTIDAD_ITEM_MOVIL:
            raise OrderValidationError(
                f"Cantidad inválida ({cant_raw}) para '{codigo_raw}'. Debe ser entero entre 1 y {MAX_CANTIDAD_ITEM_MOVIL}.",
                campo="cantidad",
            )
        cod, nom, stk_actual = resolver_producto_escaner(product_store, codigo_raw)
        if cod not in agrupado:
            agrupado[cod] = {"codigo": cod, "nombre": nom, "stock_anterior": stk_actual, "cantidad": cant_raw}
            orden.append(cod)
        else:
            nueva_cant = agrupado[cod]["cantidad"] + cant_raw
            if nueva_cant > MAX_CANTIDAD_ITEM_MOVIL:
                raise OrderValidationError(
                    f"La cantidad acumulada para [{cod}] supera el límite de {MAX_CANTIDAD_ITEM_MOVIL}.",
                    campo="cantidad",
                )
            agrupado[cod]["cantidad"] = nueva_cant

    return [agrupado[cod] for cod in orden]


def sincronizar_stock_manager(stock_manager: Any | None, actualizaciones: dict[str, int]) -> None:
    """Refresca caché en memoria y programa sincronización diferida con `Productos.xlsx`."""
    if stock_manager is None or not actualizaciones:
        return
    if hasattr(stock_manager, "_actualizar_stocks_en_memoria"):
        try:
            stock_manager._actualizar_stocks_en_memoria(actualizaciones)
        except Exception as exc:
            logger.debug("No se pudo refrescar caché en memoria de StockManager: %s", exc)
    if hasattr(stock_manager, "programar_sincronizacion_excel"):
        try:
            stock_manager.programar_sincronizacion_excel()
        except Exception as exc:
            logger.warning("No se pudo programar sincronización Excel tras operación móvil: %s", exc)


def asignar_fifo_seguro(
    *,
    order_store: Any | None,
    product_store: Any,
    items_ingresados: dict[str, int],
    usuario: str,
    rol: str,
    contexto: str,
) -> int:
    """Dispara asignación FIFO de backorders ante ingresos sin abortar la transacción principal."""
    if order_store is None or not items_ingresados:
        return 0
    try:
        res_fifo = asignar_backorders_fifo_por_ingreso(
            order_store=order_store,
            items_ingresados=items_ingresados,
            product_store=product_store,
            usuario=usuario,
            rol=rol,
        )
        return len(res_fifo.get("asignaciones", [])) if isinstance(res_fifo, dict) else 0
    except Exception as exc_fifo:
        logger.warning("Error asignando backorders FIFO tras %s: %s", contexto, exc_fifo)
        return 0


def ejecutar_idempotente(
    order_store: Any | None,
    client_tx_id: str,
    tipo_op: str,
    referencia: str,
    operacion_fn: Callable[[], dict[str, Any]],
) -> dict[str, Any]:
    """Ejecuta la operación registrando `MOVSCAN_<client_tx_id>` con rollback del tx_id ante fallo."""
    tx_norm = validar_client_tx_id(client_tx_id)
    tx_key = f"MOVSCAN_{tx_norm}"
    tx_registrada = False

    if order_store is not None and callable(getattr(order_store, "registrar_transaccion_idempotente", None)):
        if not order_store.registrar_transaccion_idempotente(tx_key, tipo_op, referencia):
            return {
                "ok": True,
                "ya_procesado": True,
                "client_tx_id": tx_norm,
                "mensaje": "Operación ya procesada anteriormente (idempotencia garantizada).",
                "total_unidades": 0,
                "resultados": [],
                "alertas_quiebre": [],
                "backorders_asignados": 0,
            }
        tx_registrada = True

    try:
        resultado = operacion_fn()
        resultado["client_tx_id"] = tx_norm
        resultado["ya_procesado"] = False
        return resultado
    except Exception:
        if tx_registrada and order_store is not None and callable(getattr(order_store, "liberar_transaccion_idempotente", None)):
            try:
                order_store.liberar_transaccion_idempotente(tx_key)
            except Exception as exc_lib:
                logger.warning("No se pudo liberar tx_id móvil '%s' tras error: %s", tx_key, exc_lib)
        raise

"""Servicio modular de dominio para los 5 modos lectores de stock de StockAgent Móvil.

Centraliza los enums canónicos de motivos (compartidos con Flet Web), resolución de SKU/barcode,
idempotencia por `client_tx_id`, actualizaciones atómicas SQLite-first, trigger FIFO de backorders,
auditoría forense, webhooks y sincronización diferida a Excel.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from enum import StrEnum
import logging
import re
from typing import Any, Literal

from ..core.backorder_allocator import asignar_backorders_fifo_por_ingreso
from ..core.exceptions import OrderValidationError, ProductNotFoundError
from ..core.sanitize_utils import sanitizar_celda_excel
from ..products.barcode_utils import generar_variantes_codigo_lector, normalizar_codigo_lector
from ..webhook_manager import despachar_evento_webhook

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


def _consolidar_items_lote(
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


def _sincronizar_stock_manager(stock_manager: Any | None, actualizaciones: dict[str, int]) -> None:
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


def _ejecutar_idempotente(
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
    lineas = _consolidar_items_lote(product_store, items)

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
        _sincronizar_stock_manager(stock_manager, actualizaciones)

        backorders_asignados = 0
        if order_store is not None and items_fifo:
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
                logger.warning("Error asignando backorders FIFO tras carga móvil: %s", exc_fifo)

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

    return _ejecutar_idempotente(order_store, client_tx_id, "MOVIL_CARGA_PRODUCTOS", "carga_productos", _aplicar)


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
    lineas = _consolidar_items_lote(product_store, items)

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
        _sincronizar_stock_manager(stock_manager, actualizaciones)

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

    return _ejecutar_idempotente(order_store, client_tx_id, accion_audit, canal, _aplicar)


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
        _sincronizar_stock_manager(stock_manager, {cod: stk_nvo})

        backorders_asignados = 0
        if es_ingreso and order_store is not None:
            try:
                res_fifo = asignar_backorders_fifo_por_ingreso(
                    order_store=order_store,
                    items_ingresados={cod: cantidad},
                    product_store=product_store,
                    usuario=usuario,
                    rol=rol,
                )
                if isinstance(res_fifo, dict):
                    backorders_asignados = len(res_fifo.get("asignaciones", []))
            except Exception as exc_fifo:
                logger.warning("Error asignando backorders FIFO tras entrada rápida móvil: %s", exc_fifo)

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

    return _ejecutar_idempotente(order_store, client_tx_id, accion_audit, cod, _aplicar)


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

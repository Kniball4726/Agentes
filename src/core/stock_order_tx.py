"""Coordinadores transaccionales con compensación automática entre Stock (SQLite) y Pedidos (SQLite)."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any, Callable
from unittest.mock import NonCallableMock

from ..orders.models import LOGISTICA_OPCIONES
from .remito_descuento_seleccion import (
    ResumenSeleccionRemito,
    construir_resumen_items_pedido,
    filtrar_reporte_descuento_por_seleccion,
    formatear_detalle_auditoria_seleccion,
    validar_rol_seleccion_descuento_remito,
)

logger = logging.getLogger("stockagent.tx")


def _validar_datos_basicos_pedido(
    *,
    remito: str,
    cliente: str,
    bultos: int,
    logistica: str,
    tipo_archivo: str,
) -> None:
    if not remito.strip():
        raise ValueError("La nota de pedido no puede estar vacía.")
    if not cliente.strip():
        raise ValueError("Debes especificar un cliente.")
    if bultos < 1:
        raise ValueError("La cantidad de bultos debe ser de al menos 1.")
    if logistica not in LOGISTICA_OPCIONES:
        raise ValueError(f"Logística inválida. Opciones permitidas: {', '.join(LOGISTICA_OPCIONES)}")
    if tipo_archivo.lower().strip() not in ("pdf", "excel", "docx"):
        raise ValueError("Tipo de archivo inválido (debe ser pdf, excel o docx).")


def _registrar_fallo_compensacion_en_cola(
    order_store: Any,
    *,
    tx_id: str = "",
    tipo_operacion: str,
    nota_pedido: str,
    items: dict[str, int],
    error_detalle: str,
    usuario: str = "Sistema",
) -> None:
    """Persiste una compensación fallida en la cola duradera si `order_store` lo soporta."""
    if order_store is None or isinstance(order_store, NonCallableMock):
        return
    fn = getattr(order_store, "registrar_compensacion_pendiente", None)
    if not callable(fn):
        return
    try:
        fn(
            tx_id=tx_id,
            tipo_operacion=tipo_operacion,
            nota_pedido=nota_pedido,
            items=items,
            error_detalle=error_detalle,
            usuario=usuario,
        )
    except Exception as err_cola:
        logger.error("No se pudo persistir compensación pendiente para '%s': %s", nota_pedido, err_cola)


def _compensar_descuento_stock(
    stock_mgr: Any,
    descuentos: list[Any],
    *,
    contexto: str,
    order_store: Any = None,
    tx_id: str = "",
    usuario: str = "Sistema",
) -> None:
    """Devuelve al inventario las unidades descontadas cuando falla el registro de pedido."""
    devoluciones: dict[str, int] = {}
    for item in descuentos or []:
        cod = str(getattr(item, "codigo", "") or "").strip()
        cant = int(getattr(item, "cantidad_descontada", 0) or 0)
        if cod and cant > 0:
            devoluciones[cod] = devoluciones.get(cod, 0) + cant
    if not devoluciones:
        return
    try:
        stock_mgr.registrar_ingreso_fabrica(devoluciones, sobrescribir=False)
        logger.warning("Rollback compensatorio de stock ejecutado (%s): %s", contexto, devoluciones)
    except Exception as err_comp:
        logger.error("Error durante compensación de stock (%s): %s", contexto, err_comp)
        _registrar_fallo_compensacion_en_cola(
            order_store,
            tx_id=tx_id,
            tipo_operacion="REINGRESO_STOCK",
            nota_pedido=contexto,
            items=devoluciones,
            error_detalle=str(err_comp),
            usuario=usuario,
        )


def ejecutar_descuento_y_registro_atomico(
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
    archivo_descuento: str,
    hash_comprobante: str,
    seleccion_cantidades: Mapping[str, int] | None = None,
    resumen_seleccion: ResumenSeleccionRemito | None = None,
    rol: str = "operador",
) -> tuple[bool, Any, Any, Any] | None:
    """Ejecuta descuento de stock y registro de pedido con prevalidación y rollback compensatorio.

    Retorna `(True, stock_mgr, reporte, pedido)` si completó con éxito, o `None` si el
    `tx_id` ya había sido procesado por idempotencia. Ante cualquier falla tras descontar
    stock, revierte las cantidades descontadas y libera el `tx_id` fallido.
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
        raise ValueError(f"La nota de pedido '{remito}' ya fue registrada previamente.")

    tx_registrada = False
    reg_tx_fn = getattr(order_store, "registrar_transaccion_idempotente", None)
    if callable(reg_tx_fn) and tx_id:
        if not reg_tx_fn(tx_id, "CREAR_PEDIDO", remito):
            return None
        tx_registrada = True

    descontado = False
    stock_mgr = None
    descuentos_aplicados: list[Any] = []
    try:
        stock_mgr, reporte_raw = stock_mgr_factory()
        reporte = (
            filtrar_reporte_descuento_por_seleccion(reporte_raw, seleccion_cantidades)
            if seleccion_cantidades is not None
            else reporte_raw
        )
        descuentos_aplicados = list(getattr(reporte.reporte_stock, "descuentos_aplicados", []) or [])
        nombre_inf = (
            str(reporte.reporte_stock.archivo_guardado or "").split("/")[-1].split("\\")[-1]
            if getattr(reporte.reporte_stock, "archivo_guardado", "")
            else f"Pedido_{remito}"
        )

        stock_mgr.actualizar_stock_base(
            descuentos=descuentos_aplicados,
            sincronizar_excel=False,
            nombre_archivo=nombre_inf,
            usuario=armador_nom,
        )
        descontado = True

        total_descontado = sum(int(getattr(d, "cantidad_descontada", 0) or 0) for d in descuentos_aplicados)
        resumen_items = construir_resumen_items_pedido(
            len(descuentos_aplicados),
            total_descontado,
            resumen_seleccion,
            solo_reserva=False,
        )
        items_descontados = [
            (d.codigo, d.nombre_producto, d.cantidad_descontada) for d in descuentos_aplicados
        ]
        sin_coincidencia_doc = []
        for doc in getattr(reporte, "documentos_verificados", None) or []:
            sin_coincidencia_doc.extend(getattr(doc, "descripciones_sin_coincidencia", []) or [])

        kwargs_extra: dict[str, Any] = {}
        detalle_parcial = formatear_detalle_auditoria_seleccion(remito, resumen_seleccion)
        if detalle_parcial:
            kwargs_extra["detalle_seleccion_parcial"] = detalle_parcial
            kwargs_extra["rol"] = rol

        pedido_creado = order_store.registrar_pedido(
            nota_pedido=remito,
            numero_pedido=num_ped,
            cliente=cli,
            bultos=bultos_val,
            logistica=log,
            armador=armador_nom,
            tipo_archivo=tipo_archivo,
            nombre_archivo=nombre_archivo,
            agregado=es_agregado,
            articulos_descontados=total_descontado,
            resumen_items=resumen_items,
            fecha_retiro=f_retiro,
            archivo_descuento=archivo_descuento,
            items=items_descontados,
            archivo_hash=hash_comprobante,
            items_sin_coincidencia=sin_coincidencia_doc,
            **kwargs_extra,
        )

        if hasattr(stock_mgr, "programar_sincronizacion_excel"):
            stock_mgr.programar_sincronizacion_excel()

        return True, stock_mgr, reporte, pedido_creado
    except Exception:
        if descontado and stock_mgr is not None:
            _compensar_descuento_stock(
                stock_mgr,
                descuentos_aplicados,
                contexto=remito,
                order_store=order_store,
                tx_id=tx_id,
                usuario=armador_nom,
            )
        if tx_registrada:
            liberar_fn = getattr(order_store, "liberar_transaccion_idempotente", None)
            if callable(liberar_fn):
                try:
                    liberar_fn(tx_id)
                except Exception as err_tx:
                    logger.warning("Error al liberar transacción idempotente '%s' en rollback: %s", tx_id, err_tx)
        raise


def ejecutar_baja_pedido_con_restitucion(
    *,
    restituir_fn: Callable[[], dict[str, int]],
    persistir_baja_fn: Callable[[int], tuple[str, str]],
    revertir_restitucion_fn: Callable[[dict[str, int]], None],
    order_store: Any = None,
    nota_pedido: str = "",
    usuario: str = "Sistema",
) -> tuple[int, str, str]:
    """Restituye stock y ejecuta baja lógica/física compensando el reingreso si falla la baja."""
    devoluciones = restituir_fn() or {}
    unidades = sum(cant for cant in devoluciones.values() if cant > 0)
    try:
        msg_exito, aviso_colab = persistir_baja_fn(unidades)
        return unidades, msg_exito, aviso_colab
    except Exception:
        if devoluciones:
            try:
                revertir_restitucion_fn(devoluciones)
                logger.warning("Rollback compensatorio de restitución ejecutado: %s", devoluciones)
            except Exception as err_rev:
                logger.error("Error al revertir restitución tras fallo en baja de pedido: %s", err_rev)
                _registrar_fallo_compensacion_en_cola(
                    order_store,
                    tipo_operacion="REVERTIR_RESTITUCION",
                    nota_pedido=nota_pedido,
                    items={str(k): int(v) for k, v in devoluciones.items() if int(v) > 0},
                    error_detalle=str(err_rev),
                    usuario=usuario,
                )
        raise


def _obtener_reservas_activas_seguro(
    product_store: Any,
    *,
    referencia_tipo: str | None = None,
    referencia_id: str | None = None,
) -> list[dict[str, Any]]:
    if product_store is None or isinstance(product_store, NonCallableMock):
        return []
    fn = getattr(product_store, "listar_reservas", None)
    if not callable(fn):
        return []
    try:
        res = fn(estado="activa", referencia_tipo=referencia_tipo, referencia_id=referencia_id)
        return res if isinstance(res, list) else []
    except Exception:
        return []


def detectar_conflictos_stock_y_reservas(
    descuentos: list[Any],
    product_store: Any | None,
) -> list[dict[str, Any]]:
    """Detecta quiebres físicos y colisiones contra `stock_disponible` reservado por otras olas/pedidos."""
    items = list(descuentos or [])
    if not items:
        return []

    mapa_reservas: dict[str, int] = {}
    if product_store is not None and not isinstance(product_store, NonCallableMock):
        fn_mapa = getattr(product_store, "obtener_mapa_reservas_activas", None)
        if callable(fn_mapa):
            try:
                codigos = [
                    str(getattr(d, "codigo", "") or "").strip()
                    for d in items
                    if str(getattr(d, "codigo", "") or "").strip()
                ]
                cand = fn_mapa(codigos) if codigos else {}
                if isinstance(cand, dict):
                    mapa_reservas = cand
            except Exception:
                mapa_reservas = {}

    conflictos: list[dict[str, Any]] = []
    for d in items:
        cod = str(getattr(d, "codigo", "") or "").strip()
        nom = str(getattr(d, "nombre_producto", cod) or cod)
        stock_ant = int(getattr(d, "stock_anterior", getattr(d, "stock_original", 0)) or 0)
        cant = int(getattr(d, "cantidad_descontada", 0) or 0)
        stock_nuevo = int(getattr(d, "stock_nuevo", stock_ant - cant) or 0)
        reservado = max(0, int(mapa_reservas.get(cod, 0) or 0))
        disponible = max(0, stock_ant - reservado)

        if stock_nuevo <= 0:
            conflictos.append(
                {
                    "item": d,
                    "codigo": cod,
                    "nombre_producto": nom,
                    "stock_anterior": stock_ant,
                    "cantidad_descontada": cant,
                    "stock_nuevo": stock_nuevo,
                    "stock_reservado": reservado,
                    "stock_disponible": disponible,
                    "tipo": "QUIEBRE_FISICO",
                }
            )
        elif cant > disponible and reservado > 0:
            conflictos.append(
                {
                    "item": d,
                    "codigo": cod,
                    "nombre_producto": nom,
                    "stock_anterior": stock_ant,
                    "cantidad_descontada": cant,
                    "stock_nuevo": stock_nuevo,
                    "stock_reservado": reservado,
                    "stock_disponible": disponible,
                    "tipo": "CONFLICTO_RESERVA",
                }
            )
    return conflictos


def ejecutar_reserva_y_registro_atomico(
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
    seleccion_cantidades: Mapping[str, int] | None = None,
    resumen_seleccion: ResumenSeleccionRemito | None = None,
    rol: str = "operador",
) -> tuple[bool, Any, Any, Any, dict[str, Any]] | None:
    """Registra un pedido individual bloqueando stock en reserva (`referencia_tipo='pedido'`) sin descontar físico."""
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
        raise ValueError(f"La nota de pedido '{remito}' ya fue registrada previamente.")

    tx_registrada = False
    reg_tx_fn = getattr(order_store, "registrar_transaccion_idempotente", None)
    if callable(reg_tx_fn) and tx_id:
        if not reg_tx_fn(tx_id, "RESERVAR_PEDIDO", remito):
            return None
        tx_registrada = True

    reservado = False
    product_store = None
    try:
        stock_mgr, reporte_raw = stock_mgr_factory()
        reporte = (
            filtrar_reporte_descuento_por_seleccion(reporte_raw, seleccion_cantidades)
            if seleccion_cantidades is not None
            else reporte_raw
        )
        product_store = getattr(stock_mgr, "product_store", None)
        if product_store is None or isinstance(product_store, NonCallableMock) or not hasattr(product_store, "reservar_stock"):
            raise ValueError("El almacén de productos no soporta reservas activas.")

        descuentos_aplicados = list(getattr(reporte.reporte_stock, "descuentos_aplicados", []) or [])
        pares = [
            (str(d.codigo).strip(), int(d.cantidad_descontada))
            for d in descuentos_aplicados
            if str(getattr(d, "codigo", "")).strip() and int(getattr(d, "cantidad_descontada", 0)) > 0
        ]
        res_reserva = product_store.reservar_stock(
            pares,
            referencia_id=remito.strip(),
            referencia_tipo="pedido",
            usuario=armador_nom,
            nota=f"Pedido #{remito.strip()} ({cli.strip()})",
            asignar_fefo=True,
            permitir_parcial=False,
        )
        reservado = True

        total_reservado = sum(cant for _, cant in pares)
        resumen_items = construir_resumen_items_pedido(
            len(pares),
            total_reservado,
            resumen_seleccion,
            solo_reserva=True,
        )
        items_pedido = [
            (d.codigo, d.nombre_producto, int(d.cantidad_descontada))
            for d in descuentos_aplicados
            if int(getattr(d, "cantidad_descontada", 0)) > 0
        ]
        sin_coincidencia_doc = []
        for doc in getattr(reporte, "documentos_verificados", None) or []:
            sin_coincidencia_doc.extend(getattr(doc, "descripciones_sin_coincidencia", []) or [])

        kwargs_extra: dict[str, Any] = {}
        detalle_parcial = formatear_detalle_auditoria_seleccion(remito, resumen_seleccion)
        if detalle_parcial:
            kwargs_extra["detalle_seleccion_parcial"] = detalle_parcial
            kwargs_extra["rol"] = rol

        pedido_creado = order_store.registrar_pedido(
            nota_pedido=remito,
            numero_pedido=num_ped,
            cliente=cli,
            bultos=bultos_val,
            logistica=log,
            armador=armador_nom,
            tipo_archivo=tipo_archivo,
            nombre_archivo=nombre_archivo,
            agregado=es_agregado,
            articulos_descontados=total_reservado,
            resumen_items=resumen_items,
            fecha_retiro=f_retiro,
            archivo_descuento="",
            items=items_pedido,
            archivo_hash=hash_comprobante,
            items_sin_coincidencia=sin_coincidencia_doc,
            estado_ciclo="reservado",
            **kwargs_extra,
        )
        return True, stock_mgr, reporte, pedido_creado, res_reserva
    except Exception:
        if reservado and product_store is not None:
            try:
                product_store.liberar_reserva(
                    referencia_id=remito.strip(),
                    referencia_tipo="pedido",
                    motivo=f"Rollback tras error registrando pedido #{remito}",
                )
            except Exception as err_lib:
                logger.error("Error al liberar reserva en rollback (%s): %s", remito, err_lib)
        if tx_registrada:
            liberar_fn = getattr(order_store, "liberar_transaccion_idempotente", None)
            if callable(liberar_fn):
                try:
                    liberar_fn(tx_id)
                except Exception as err_tx:
                    logger.warning("Error al liberar transacción idempotente '%s' en rollback: %s", tx_id, err_tx)
        raise


def tiene_reserva_activa_pedido(product_store: Any, nota_pedido: str) -> bool:
    """Indica si existe una reserva activa asociada a `referencia_tipo='pedido'`."""
    nota = str(nota_pedido or "").strip()
    if not nota:
        return False
    return bool(
        _obtener_reservas_activas_seguro(
            product_store, referencia_tipo="pedido", referencia_id=nota
        )
    )


def liberar_reserva_pedido_si_existe(
    product_store: Any,
    nota_pedido: str,
    motivo: str = "",
) -> dict[str, Any] | None:
    """Libera reservas activas del pedido (`referencia_tipo='pedido'`), retornando el resumen o None."""
    nota = str(nota_pedido or "").strip()
    if not nota:
        return None
    reservas = _obtener_reservas_activas_seguro(
        product_store, referencia_tipo="pedido", referencia_id=nota
    )
    if not reservas:
        return None
    return product_store.liberar_reserva(
        referencia_id=nota,
        referencia_tipo="pedido",
        motivo=motivo or f"Liberación por baja/anulación de pedido {nota}",
    )


def consolidar_reserva_pedido_si_existe(
    product_store: Any,
    nota_pedido: str,
    usuario: str = "sistema",
    detalle: str = "",
    *,
    order_store: Any = None,
    pedido_id: int | None = None,
) -> dict[str, Any] | None:
    """Consolida y descuenta stock físico/FEFO si el pedido tenía reserva activa sin descontar."""
    nota = str(nota_pedido or "").strip()
    if not nota:
        return None
    reservas = _obtener_reservas_activas_seguro(
        product_store, referencia_tipo="pedido", referencia_id=nota
    )
    if not reservas:
        return None
    res = product_store.consolidar_reserva(
        referencia_id=nota,
        referencia_tipo="pedido",
        descontar_stock=True,
        usuario=usuario,
        detalle=detalle or f"Consolidación despacho pedido #{nota}",
    )
    if order_store is not None and not isinstance(order_store, NonCallableMock):
        consolidar_fn = getattr(order_store, "consolidar_estado_pedido_reservado", None)
        pid = pedido_id
        if pid is None and callable(getattr(order_store, "buscar_pedido_por_nota", None)):
            ped_found = order_store.buscar_pedido_por_nota(nota)
            pid = getattr(ped_found, "id", None) if ped_found is not None else None
        if pid is not None and callable(consolidar_fn):
            try:
                consolidar_fn(pid, usuario=usuario, motivo=detalle or f"Reserva consolidada pedido #{nota}")
            except Exception as exc_est:
                logger.debug("Pedido #%s ya no estaba en estado 'reservado' al consolidar: %s", nota, exc_est)
    return res

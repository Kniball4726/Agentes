"""Servicio de dominio para detección, alta en posición y reactivación de productos desde remitos."""

from __future__ import annotations

from dataclasses import dataclass, field
import logging
import re
from typing import Any, Literal, Sequence

from ..core.exceptions import InvalidRoleError
from ..core.sanitize_utils import sanitizar_celda_excel
from ..parsers.remito_parser import normalizar_codigo

logger = logging.getLogger("stockagent.inventory.remito_onboarding")

ROLES_AUTORIZADOS_ALTA_REMITO = frozenset({"operador", "administrador"})
_RE_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]+")


@dataclass(frozen=True)
class ProductoDetectadoRemito:
    """Producto leído de un remito que no está activo en el catálogo actual."""

    codigo: str
    descripcion_remito: str
    cantidad_remito: int
    estado: Literal["nuevo", "inactivo"]
    nombre_actual: str = ""
    stock_actual: int = 0


@dataclass(frozen=True)
class SolicitudProductoRemito:
    """Decisión confirmada por el operario para dar de alta o reactivar un producto."""

    codigo: str
    nombre: str
    stock_inicial: int
    estado: Literal["nuevo", "inactivo"]
    codigo_referencia: str = ""


@dataclass
class ResultadoAltaRemito:
    """Resumen auditable de productos creados, reactivados u omitidos desde un remito."""

    creados: list[str] = field(default_factory=list)
    reactivados: list[str] = field(default_factory=list)
    ya_existentes: list[str] = field(default_factory=list)
    errores: list[str] = field(default_factory=list)

    @property
    def total_aplicados(self) -> int:
        return len(self.creados) + len(self.reactivados)


def sanitizar_nombre_producto_remito(valor: str) -> str:
    """Limpia espacios, caracteres de control y prefijos peligrosos de fórmula Excel."""
    limpio = _RE_CONTROL_CHARS.sub(" ", str(valor or "")).strip()
    limpio = re.sub(r"\s{2,}", " ", limpio)
    if not limpio:
        return ""
    return sanitizar_celda_excel(limpio)


def validar_solicitud_producto_remito(
    solicitud: SolicitudProductoRemito,
    *,
    catalogo_vacio: bool = False,
) -> tuple[str, str, int, str]:
    """Valida y normaliza una solicitud de alta/reactivación, retornando `(codigo, nombre, stock, ref)`."""
    codigo = normalizar_codigo(solicitud.codigo)
    if not codigo:
        raise ValueError("El código del producto es obligatorio.")

    nombre = sanitizar_nombre_producto_remito(solicitud.nombre)
    if not nombre:
        raise ValueError(f"La descripción del producto '{codigo}' es obligatoria.")

    if isinstance(solicitud.stock_inicial, bool) or not isinstance(solicitud.stock_inicial, int):
        raise ValueError(f"El stock inicial del producto '{codigo}' debe ser un número entero.")
    if solicitud.stock_inicial < 0:
        raise ValueError(f"El stock inicial del producto '{codigo}' no puede ser negativo.")

    referencia = normalizar_codigo(solicitud.codigo_referencia) if solicitud.codigo_referencia else ""
    if solicitud.estado == "nuevo" and not catalogo_vacio and not referencia:
        raise ValueError(
            f"Debes seleccionar el producto de referencia después del cual insertar '{codigo}'."
        )
    return codigo, nombre, solicitud.stock_inicial, referencia


def detectar_productos_no_catalogados(
    datos_doc: Any,
    product_store: Any,
) -> list[ProductoDetectadoRemito]:
    """Identifica y consolida los códigos de un comprobante que no existen o están inactivos."""
    items = getattr(datos_doc, "items", None) or []
    if not items or product_store is None:
        return []

    consolidados: dict[str, tuple[str, int]] = {}
    orden_codigos: list[str] = []
    for item in items:
        cod = normalizar_codigo(getattr(item, "codigo", "") or "")
        if not cod:
            continue
        desc = sanitizar_nombre_producto_remito(getattr(item, "descripcion", "") or "")
        try:
            cant = max(0, int(getattr(item, "cantidad", 0) or 0))
        except (TypeError, ValueError):
            cant = 0
        if cod not in consolidados:
            consolidados[cod] = (desc, cant)
            orden_codigos.append(cod)
        else:
            desc_prev, cant_prev = consolidados[cod]
            consolidados[cod] = (desc_prev or desc, cant_prev + cant)

    detectados: list[ProductoDetectadoRemito] = []
    for cod in orden_codigos:
        desc_remito, cant_total = consolidados[cod]
        existente = product_store.get_product(cod)
        if existente is None:
            detectados.append(
                ProductoDetectadoRemito(
                    codigo=cod,
                    descripcion_remito=desc_remito or f"Producto {cod}",
                    cantidad_remito=cant_total,
                    estado="nuevo",
                )
            )
            continue

        activo = int(existente["active"]) if "active" in existente.keys() else 1
        if activo == 0:
            nombre_db = str(existente["name"] or "").strip()
            stock_db = int(existente["stock"] or 0)
            detectados.append(
                ProductoDetectadoRemito(
                    codigo=cod,
                    descripcion_remito=desc_remito or nombre_db or f"Producto {cod}",
                    cantidad_remito=cant_total,
                    estado="inactivo",
                    nombre_actual=nombre_db,
                    stock_actual=stock_db,
                )
            )
    return detectados


def _registrar_auditoria_segura(order_store: Any, usuario: str, accion: str, detalle: str) -> None:
    if order_store is None:
        return
    fn = getattr(order_store, "registrar_auditoria", None)
    if callable(fn):
        try:
            fn(usuario, accion, detalle)
        except Exception as exc:
            logger.warning("No se pudo registrar auditoría %s para '%s': %s", accion, usuario, exc)


def _sincronizar_excel_exportacion(stock_manager: Any) -> None:
    """Vuelca el catálogo actualizado desde SQLite hacia Productos.xlsx sin desactivar nuevos códigos."""
    export_fn = getattr(stock_manager, "exportar_catalogo_a_excel", None)
    ruta_excel = getattr(stock_manager, "ruta_excel_base", None)
    if not callable(export_fn) or not ruta_excel:
        return
    try:
        export_fn()
    except (PermissionError, OSError) as exc:
        logger.warning("Productos.xlsx bloqueado/inaccesible al exportar tras alta desde remito: %s", exc)
    except Exception as exc:
        logger.warning("Error exportando catálogo a Excel tras alta desde remito: %s", exc)


def _insertar_nuevo_producto(
    stock_manager: Any,
    product_store: Any,
    *,
    codigo: str,
    nombre: str,
    stock_inicial: int,
    referencia: str,
    catalogo_vacio: bool,
) -> tuple[bool, str]:
    """Inserta en la posición elegida en SQLite y devuelve `(necesita_exportar_excel, desc_posicion)`."""
    if catalogo_vacio or not referencia:
        orden = product_store.add_product_at_end(code=codigo, name=nombre, stock=stock_inicial)
        stock_manager._cargar_catalogo(forzar_excel=False)
        return True, f"posición inicial #{orden}"

    # 1. Si Productos.xlsx existe y tiene la fila de referencia, insertar atómicamente en ambos.
    ok_pos, msg_pos, _ = stock_manager.agregar_producto_en_posicion(
        codigo_nuevo=codigo,
        nombre_nuevo=nombre,
        codigo_arriba=referencia,
        stock_inicial=stock_inicial,
    )
    if ok_pos:
        return False, f"debajo de [{referencia}]"

    # 2. Si el Excel estaba vacío/rezagado o bloqueado y no contenía la referencia, persistir
    # SQLite-first en la posición exacta y marcar exportación completa a Excel.
    if product_store.get_product(codigo) is None and product_store.get_product(referencia) is not None:
        _, nom_ref = product_store.add_product_after(
            code=codigo,
            name=nombre,
            reference_code=referencia,
            stock=stock_inicial,
        )
        stock_manager._cargar_catalogo(forzar_excel=False)
        return True, f"debajo de [{referencia}] {nom_ref}"

    raise ValueError(msg_pos or f"No se pudo insertar el producto '{codigo}' debajo de '{referencia}'.")


def _reactivar_producto_inactivo(
    stock_manager: Any,
    product_store: Any,
    *,
    codigo: str,
    nombre: str,
    stock_inicial: int,
    existente: Any,
    usuario: str,
    remito_origen: str,
) -> tuple[int, int]:
    """Reactiva un producto inactivo y actualiza nombre/stock si fueron modificados."""
    stock_previo = int(existente["stock"] or 0)
    nombre_previo = str(existente["name"] or "").strip()

    product_store.set_product_active(codigo, True)
    if nombre != nombre_previo or stock_inicial != stock_previo:
        product_store.update_product(
            old_code=codigo,
            new_code=codigo,
            name=nombre,
            stock=stock_inicial,
        )
    if stock_inicial != stock_previo:
        delta = stock_inicial - stock_previo
        tipo_mov = "ingreso_fabrica" if delta > 0 else "ajuste_manual"
        product_store.register_movements(
            [(codigo, nombre, delta, tipo_mov)],
            usuario=usuario,
            detalle=f"Reactivación desde remito {remito_origen} ({stock_previo} -> {stock_inicial})",
        )
    stock_manager._cargar_catalogo(forzar_excel=False)
    return stock_previo, stock_inicial


def procesar_alta_productos_desde_remito(
    *,
    solicitudes: Sequence[SolicitudProductoRemito],
    rol_usuario: str,
    usuario: str,
    remito_origen: str,
    stock_manager: Any,
    order_store: Any = None,
) -> ResultadoAltaRemito:
    """Ejecuta el alta en posición o reactivación guiada con control SoD, auditoría y aviso al admin."""
    rol_norm = str(rol_usuario or "").strip().lower()
    if rol_norm not in ROLES_AUTORIZADOS_ALTA_REMITO:
        raise InvalidRoleError(
            f"El rol '{rol_usuario}' no está autorizado para dar de alta o reactivar productos desde remito.",
            codigo="ROL_NO_AUTORIZADO_ALTA_REMITO",
            detalles={"rol": rol_usuario},
        )

    resultado = ResultadoAltaRemito()
    if not solicitudes:
        return resultado

    product_store = stock_manager.product_store
    usuario_limpio = str(usuario or "Operario").strip() or "Operario"
    remito_limpio = str(remito_origen or "Sin número").strip() or "Sin número"

    necesita_exportar_excel = False
    resumen_notif: list[str] = []

    for solicitud in solicitudes:
        catalogo_vacio = len(product_store.list_catalog_rows(include_inactive=False)) == 0
        codigo, nombre, stock_inicial, referencia = validar_solicitud_producto_remito(
            solicitud,
            catalogo_vacio=catalogo_vacio,
        )

        existente = product_store.get_product(codigo)
        if existente is not None:
            activo = int(existente["active"]) if "active" in existente.keys() else 1
            if activo == 1:
                resultado.ya_existentes.append(codigo)
                continue

            stock_prev, stock_nvo = _reactivar_producto_inactivo(
                stock_manager,
                product_store,
                codigo=codigo,
                nombre=nombre,
                stock_inicial=stock_inicial,
                existente=existente,
                usuario=usuario_limpio,
                remito_origen=remito_limpio,
            )
            necesita_exportar_excel = True
            resultado.reactivados.append(codigo)
            detalle_aud = (
                f"Producto [{codigo}] '{nombre}' reactivado desde remito '{remito_limpio}' "
                f"(stock: {stock_prev} -> {stock_nvo})"
            )
            _registrar_auditoria_segura(order_store, usuario_limpio, "REACTIVACION_PRODUCTO_REMITO", detalle_aud)
            resumen_notif.append(f"♻️ [{codigo}] {nombre} (reactivado, stock {stock_prev}→{stock_nvo})")
            continue

        export_req, desc_pos = _insertar_nuevo_producto(
            stock_manager,
            product_store,
            codigo=codigo,
            nombre=nombre,
            stock_inicial=stock_inicial,
            referencia=referencia,
            catalogo_vacio=catalogo_vacio,
        )
        if export_req:
            necesita_exportar_excel = True
        if stock_inicial > 0:
            product_store.register_movements(
                [(codigo, nombre, stock_inicial, "ingreso_fabrica")],
                usuario=usuario_limpio,
                detalle=f"Stock inicial en alta desde remito {remito_limpio}",
            )
        resultado.creados.append(codigo)
        detalle_aud = (
            f"Producto nuevo [{codigo}] '{nombre}' creado desde remito '{remito_limpio}' "
            f"({desc_pos}, stock inicial={stock_inicial})"
        )
        _registrar_auditoria_segura(order_store, usuario_limpio, "ALTA_PRODUCTO_REMITO", detalle_aud)
        resumen_notif.append(f"➕ [{codigo}] {nombre} ({desc_pos}, stock={stock_inicial})")

    if necesita_exportar_excel:
        _sincronizar_excel_exportacion(stock_manager)

    if resultado.total_aplicados > 0:
        try:
            product_store.create_admin_notification(
                title=f"Alta/reactivación desde remito '{remito_limpio}' por '{usuario_limpio}'",
                message=(
                    f"El operario '{usuario_limpio}' procesó {resultado.total_aplicados} producto(s) "
                    f"al cargar el comprobante '{remito_limpio}' "
                    f"({len(resultado.creados)} nuevo(s), {len(resultado.reactivados)} reactivado(s)). "
                    "Revisar parámetros de catálogo (stock mínimo/máximo y código de barras)."
                ),
                operator_username=usuario_limpio,
                notification_type="alta_producto_remito",
                details=" | ".join(resumen_notif)[:900],
            )
        except Exception as exc_notif:
            logger.warning("No se pudo crear notificación admin por alta desde remito: %s", exc_notif)

    return resultado

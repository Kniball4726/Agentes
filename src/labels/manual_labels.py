"""Servicio de dominio para etiquetas manuales A4 y térmicas con contenido por caja y QR grande."""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
from datetime import date, datetime
import json
import logging
from pathlib import Path
import re
from typing import Any, Literal

from ..core.exceptions import InvalidRoleError
from ..core.security_utils import resolver_ruta_confinada, sanitizar_componente_archivo
from .manual_labels_render import (
    ETIQUETAS_MANUALES_POR_HOJA_A4,
    QR_TAMANO_A4_CM,
    QR_TAMANO_TERMICO_CM,
    compilar_a4_manual,
    compilar_termica_manual,
)

logger = logging.getLogger("stockagent.labels.manual")

ROLES_AUTORIZADOS_ETIQUETAS_MANUALES = frozenset({"administrador", "operador"})
MAX_BULTOS_ETIQUETA_MANUAL = 100
MAX_CHARS_CONTENIDO_VISIBLE = 380
MAX_CHARS_CONTENIDO_QR = 70
MAX_BYTES_PAYLOAD_QR_MANUAL = 512

_RE_CONTROL_NO_NL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]+")

__all__ = [
    "ETIQUETAS_MANUALES_POR_HOJA_A4",
    "AsignacionProductoCaja",
    "MAX_BULTOS_ETIQUETA_MANUAL",
    "MAX_BYTES_PAYLOAD_QR_MANUAL",
    "ProductoRemitoEtiquetable",
    "QR_TAMANO_A4_CM",
    "QR_TAMANO_TERMICO_CM",
    "ROLES_AUTORIZADOS_ETIQUETAS_MANUALES",
    "SolicitudEtiquetaManual",
    "construir_payload_qr_manual",
    "generar_etiquetas_manuales_pdf",
    "validar_solicitud_etiqueta_manual",
]


@dataclass(frozen=True)
class ProductoRemitoEtiquetable:
    """Línea de producto extraída del comprobante que limita la asignación total."""

    linea_id: int
    codigo: str
    nombre: str
    cantidad: int


@dataclass(frozen=True)
class AsignacionProductoCaja:
    """Cantidad de una línea del remito asignada a una caja y a un lote concreto."""

    linea_id: int
    cantidad: int
    lote: str
    fecha_vencimiento: date


@dataclass(frozen=True)
class SolicitudEtiquetaManual:
    """Datos validados para emitir etiquetas manuales con detalle por caja y QR grande."""

    cliente: str
    numero_remito: str
    cantidad_bultos: int = 1
    contenidos_por_caja: tuple[str, ...] = field(default_factory=tuple)
    direccion: str = ""
    logistica: str = ""
    fecha_retiro: str = ""
    formato: Literal["a4", "termica"] = "a4"
    numero_envio: int | None = None
    productos_remito: tuple[ProductoRemitoEtiquetable, ...] = field(default_factory=tuple)
    asignaciones_por_caja: tuple[tuple[AsignacionProductoCaja, ...], ...] = field(default_factory=tuple)


def _limpiar_linea(texto: str, max_len: int = 120) -> str:
    limpio = _RE_CONTROL_NO_NL.sub(" ", str(texto or "")).replace("\r", " ").replace("\n", " ")
    limpio = re.sub(r"\s{2,}", " ", limpio).strip()
    return limpio[:max_len]


def _limpiar_multilinea(texto: str, max_len: int = MAX_CHARS_CONTENIDO_VISIBLE) -> str:
    limpio = _RE_CONTROL_NO_NL.sub(" ", str(texto or "")).replace("\r\n", "\n").replace("\r", "\n")
    lineas = [re.sub(r"[ \t]{2,}", " ", ln).strip() for ln in limpio.split("\n")]
    unido = "\n".join(ln for ln in lineas if ln).strip()
    if len(unido) > max_len:
        return unido[: max_len - 1].rstrip() + "…"
    return unido


def validar_solicitud_etiqueta_manual(solicitud: SolicitudEtiquetaManual) -> SolicitudEtiquetaManual:
    """Valida campos obligatorios, límites anti-DoS y normaliza contenidos por cada bulto."""
    cliente = _limpiar_linea(solicitud.cliente, max_len=100)
    if not cliente:
        raise ValueError("Debes ingresar el nombre del cliente.")

    remito = _limpiar_linea(solicitud.numero_remito, max_len=60)
    if not remito:
        raise ValueError("Debes ingresar el número de remito o referencia.")

    if isinstance(solicitud.cantidad_bultos, bool) or not isinstance(solicitud.cantidad_bultos, int):
        raise ValueError("La cantidad de bultos debe ser un número entero.")
    if solicitud.cantidad_bultos < 1 or solicitud.cantidad_bultos > MAX_BULTOS_ETIQUETA_MANUAL:
        raise ValueError(
            f"La cantidad de bultos debe estar entre 1 y {MAX_BULTOS_ETIQUETA_MANUAL}."
        )

    formato = str(solicitud.formato or "a4").strip().lower()
    if formato not in ("a4", "termica"):
        raise ValueError("El formato de etiqueta debe ser 'a4' o 'termica'.")

    numero_envio: int | None = solicitud.numero_envio
    if numero_envio is not None:
        if isinstance(numero_envio, bool) or not isinstance(numero_envio, int) or numero_envio < 1:
            raise ValueError("El número de envío parcial debe ser un entero positivo.")

    contenidos_raw = list(solicitud.contenidos_por_caja or ())
    contenidos_norm: list[str] = []
    for idx in range(solicitud.cantidad_bultos):
        texto_caja = contenidos_raw[idx] if idx < len(contenidos_raw) else (contenidos_raw[-1] if contenidos_raw else "")
        contenidos_norm.append(_limpiar_multilinea(texto_caja))

    productos_remito, asignaciones_por_caja = _validar_trazabilidad_por_caja(
        solicitud.productos_remito,
        solicitud.asignaciones_por_caja,
        solicitud.cantidad_bultos,
    )

    return SolicitudEtiquetaManual(
        cliente=cliente,
        numero_remito=remito,
        cantidad_bultos=solicitud.cantidad_bultos,
        contenidos_por_caja=tuple(contenidos_norm),
        direccion=_limpiar_linea(solicitud.direccion, max_len=140),
        logistica=_limpiar_linea(solicitud.logistica, max_len=60),
        fecha_retiro=_limpiar_linea(solicitud.fecha_retiro, max_len=30),
        formato=formato,  # type: ignore[arg-type]
        numero_envio=numero_envio,
        productos_remito=productos_remito,
        asignaciones_por_caja=asignaciones_por_caja,
    )


def _validar_trazabilidad_por_caja(
    productos_remito: tuple[ProductoRemitoEtiquetable, ...],
    asignaciones_por_caja: tuple[tuple[AsignacionProductoCaja, ...], ...],
    cantidad_bultos: int,
) -> tuple[tuple[ProductoRemitoEtiquetable, ...], tuple[tuple[AsignacionProductoCaja, ...], ...]]:
    productos = tuple(productos_remito or ())
    asignaciones = tuple(tuple(caja) for caja in (asignaciones_por_caja or ()))
    if not productos and not asignaciones:
        return (), ()
    if not productos:
        raise ValueError("No hay líneas de productos del remito para validar las asignaciones.")
    if len(asignaciones) != cantidad_bultos:
        raise ValueError("Debe existir una lista de asignaciones para cada caja.")

    productos_norm: list[ProductoRemitoEtiquetable] = []
    cantidades_por_linea: dict[int, int] = {}
    for producto in productos:
        if isinstance(producto.linea_id, bool) or not isinstance(producto.linea_id, int) or producto.linea_id < 0:
            raise ValueError("Cada producto del remito debe tener un identificador de línea válido.")
        if producto.linea_id in cantidades_por_linea:
            raise ValueError(f"El identificador de línea {producto.linea_id} está repetido.")
        if isinstance(producto.cantidad, bool) or not isinstance(producto.cantidad, int) or producto.cantidad < 1:
            raise ValueError(f"La cantidad del producto '{producto.nombre}' debe ser un entero positivo.")
        codigo = _limpiar_linea(producto.codigo, max_len=60)
        nombre = _limpiar_linea(producto.nombre, max_len=120)
        if not codigo and not nombre:
            raise ValueError("Cada producto del remito debe tener código o descripción.")
        productos_norm.append(
            ProductoRemitoEtiquetable(
                linea_id=producto.linea_id,
                codigo=codigo,
                nombre=nombre or codigo,
                cantidad=producto.cantidad,
            )
        )
        cantidades_por_linea[producto.linea_id] = 0

    asignaciones_norm: list[tuple[AsignacionProductoCaja, ...]] = []
    productos_por_id = {producto.linea_id: producto for producto in productos_norm}
    for indice_caja, asignaciones_caja in enumerate(asignaciones, start=1):
        caja_norm: list[AsignacionProductoCaja] = []
        for asignacion in asignaciones_caja:
            producto = productos_por_id.get(asignacion.linea_id)
            if producto is None:
                raise ValueError(
                    f"La asignación de la caja {indice_caja} referencia un producto inexistente del remito."
                )
            if (
                isinstance(asignacion.cantidad, bool)
                or not isinstance(asignacion.cantidad, int)
                or asignacion.cantidad < 1
            ):
                raise ValueError(f"La cantidad asignada en la caja {indice_caja} debe ser un entero positivo.")
            lote = _limpiar_linea(asignacion.lote, max_len=80)
            if not lote:
                raise ValueError(f"Debes ingresar el lote del producto '{producto.nombre}' en la caja {indice_caja}.")
            vencimiento = asignacion.fecha_vencimiento
            if not isinstance(vencimiento, date) or isinstance(vencimiento, datetime):
                raise ValueError(
                    f"Debes ingresar una fecha de vencimiento válida para '{producto.nombre}' en la caja {indice_caja}."
                )
            cantidades_por_linea[producto.linea_id] += asignacion.cantidad
            caja_norm.append(
                AsignacionProductoCaja(
                    linea_id=asignacion.linea_id,
                    cantidad=asignacion.cantidad,
                    lote=lote,
                    fecha_vencimiento=vencimiento,
                )
            )
        asignaciones_norm.append(tuple(caja_norm))

    for producto in productos_norm:
        cantidad_asignada = cantidades_por_linea[producto.linea_id]
        if cantidad_asignada > producto.cantidad:
            raise ValueError(
                f"El producto '{producto.nombre}' supera la cantidad del remito "
                f"({cantidad_asignada} asignadas de {producto.cantidad})."
            )

    return tuple(productos_norm), tuple(asignaciones_norm)


def construir_payload_qr_manual(solicitud: SolicitudEtiquetaManual, bulto_idx: int) -> str:
    """Construye payload QR compacto y compatible con `extraer_datos_qr_despacho`."""
    remito_qr = solicitud.numero_remito.replace("|", "/")
    cliente_qr = solicitud.cliente.replace("|", "/")[:45]
    partes = [f"REMITO:{remito_qr}"]
    if solicitud.numero_envio is not None and solicitud.numero_envio >= 1:
        partes.append(f"ENVIO:{solicitud.numero_envio}")
    partes.extend(
        [
            f"CLIENTE:{cliente_qr}",
            f"BULTO:{bulto_idx}/{solicitud.cantidad_bultos}",
        ]
    )
    if solicitud.logistica:
        partes.append(f"LOGISTICA:{solicitud.logistica.replace('|', '/')[:35]}")
    contenido_caja = (
        solicitud.contenidos_por_caja[bulto_idx - 1]
        if 0 < bulto_idx <= len(solicitud.contenidos_por_caja)
        else ""
    )
    if contenido_caja:
        resumen = contenido_caja.replace("\n", "; ").replace("|", "/")
        if len(resumen) > MAX_CHARS_CONTENIDO_QR:
            resumen = resumen[: MAX_CHARS_CONTENIDO_QR - 1].rstrip() + "…"
        partes.append(f"CONTENIDO:{resumen}")
    if solicitud.asignaciones_por_caja and 0 < bulto_idx <= len(solicitud.asignaciones_por_caja):
        productos_por_id = {producto.linea_id: producto for producto in solicitud.productos_remito}
        trazabilidad = [
            {
                "c": productos_por_id[asignacion.linea_id].codigo,
                "p": productos_por_id[asignacion.linea_id].nombre,
                "q": asignacion.cantidad,
                "l": asignacion.lote,
                "v": asignacion.fecha_vencimiento.isoformat(),
            }
            for asignacion in solicitud.asignaciones_por_caja[bulto_idx - 1]
        ]
        if trazabilidad:
            raw = json.dumps(trazabilidad, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            encoded = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
            partes.append(f"TRAZA1:{encoded}")
    payload = "|".join(partes)
    if len(payload.encode("utf-8")) > MAX_BYTES_PAYLOAD_QR_MANUAL:
        raise ValueError(
            "El contenido de esta caja excede el límite legible del QR. "
            "Reduce la cantidad de líneas o el largo de sus datos."
        )
    return payload


def generar_etiquetas_manuales_pdf(
    solicitud: SolicitudEtiquetaManual,
    *,
    rol_usuario: str,
    usuario: str,
    carpeta_destino: Path,
    order_store: Any = None,
    fecha_hora: datetime | None = None,
) -> Path:
    """Valida SoD y genera PDF A4 o térmico con contenido por caja y código QR grande."""
    rol_norm = str(rol_usuario or "").strip().lower()
    if rol_norm not in ROLES_AUTORIZADOS_ETIQUETAS_MANUALES:
        raise InvalidRoleError(
            f"El rol '{rol_usuario}' no está autorizado para emitir etiquetas manuales.",
            codigo="ROL_NO_AUTORIZADO_ETIQUETA_MANUAL",
            detalles={"rol": rol_usuario},
        )

    sol_valida = validar_solicitud_etiqueta_manual(solicitud)
    carpeta_destino = Path(carpeta_destino)
    carpeta_destino.mkdir(parents=True, exist_ok=True)

    dt = fecha_hora or datetime.now()
    ts = dt.strftime("%Y%m%d_%H%M%S")
    remito_seguro = sanitizar_componente_archivo(sol_valida.numero_remito, fallback="remito")
    nombre_archivo = f"Etiqueta_Manual_{remito_seguro}_{sol_valida.formato}_{ts}.pdf"
    ruta_pdf = resolver_ruta_confinada(carpeta_destino, nombre_archivo)

    if sol_valida.formato == "termica":
        compilar_termica_manual(sol_valida, ruta_pdf, construir_payload_qr_manual)
    else:
        compilar_a4_manual(sol_valida, ruta_pdf, construir_payload_qr_manual)

    if order_store is not None:
        reg_aud = getattr(order_store, "registrar_auditoria", None)
        if callable(reg_aud):
            try:
                detalle = (
                    f"Etiqueta manual ({sol_valida.formato.upper()}) | Cliente: {sol_valida.cliente} | "
                    f"Remito: {sol_valida.numero_remito} | Bultos: {sol_valida.cantidad_bultos} | "
                    f"Archivo: {ruta_pdf.name}"
                )
                reg_aud(str(usuario or "Usuario").strip() or "Usuario", "CREAR_ETIQUETA_MANUAL", detalle)
            except Exception as exc_aud:
                logger.warning("No se pudo registrar auditoría CREAR_ETIQUETA_MANUAL: %s", exc_aud)

    return ruta_pdf

"""Reglas puras de selección de productos y ajuste de cantidades al cargar un remito.

Módulo sin dependencias de UI (Flet) ni SQLite para validar permisos SoD (`operador`),
consolidar líneas seleccionables, verificar rangos (`1..cantidad_remito`), filtrar y
recalcular reportes de descuento y formatear el detalle de auditoría forense.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, is_dataclass, replace
import logging
import re
from types import SimpleNamespace
from typing import Any, Literal
from unittest.mock import NonCallableMock

from .exceptions import OrderValidationError
from .sanitize_utils import sanitizar_celda_excel

logger = logging.getLogger("stockagent.core.remito_seleccion")

ROLES_SELECCION_DESCUENTO_REMITO: frozenset[str] = frozenset({"operador"})
MAX_OBSERVACION_SELECCION_CHARS = 240
MAX_AJUSTES_EN_DETALLE_AUDITORIA = 15

_RE_CONTROL_Y_ESPACIOS = re.compile(r"[\x00-\x1f\x7f\s]+")


@dataclass(frozen=True)
class LineaRemitoSeleccionable:
    """Representa un SKU consolidado extraído del comprobante listo para revisión del operador."""

    codigo: str
    nombre_producto: str
    cantidad_remito: int
    stock_actual: int
    stock_reservado: int
    stock_disponible: int
    en_catalogo: bool = True
    motivo_no_catalogado: str = ""


@dataclass(frozen=True)
class DecisionLineaRemito:
    """Decisión individual del operador sobre un producto del comprobante."""

    codigo: str
    seleccionado: bool
    cantidad_descontar: int


@dataclass(frozen=True)
class AjusteLineaRemito:
    """Diferencia trazable entre la cantidad del remito y la cantidad finalmente descontada."""

    codigo: str
    nombre_producto: str
    cantidad_remito: int
    cantidad_descontar: int
    tipo: Literal["omitido", "reducido"]


@dataclass(frozen=True)
class ResumenSeleccionRemito:
    """Resumen consolidado e inmutable de la selección confirmada por el operador."""

    total_lineas_catalogadas: int
    lineas_seleccionadas: int
    total_unidades_remito: int
    total_unidades_descontar: int
    tiene_ajustes: bool
    ajustes: tuple[AjusteLineaRemito, ...]
    observacion: str = ""


def normalizar_codigo_remito(codigo_raw: Any) -> str:
    """Normaliza un código de producto removiendo espacios y sufijo decimal `.0`."""
    cod = str(codigo_raw or "").strip()
    if cod.endswith(".0"):
        cod = cod[:-2]
    return cod


def validar_rol_seleccion_descuento_remito(rol: str) -> None:
    """Verifica segregación de funciones (SoD): solo el rol `operador` puede operar esta carga."""
    rol_norm = str(rol or "").strip().lower()
    if rol_norm not in ROLES_SELECCION_DESCUENTO_REMITO:
        raise OrderValidationError(
            "La selección de productos y carga de pedidos en tiempo real es exclusiva del rol operador.",
            campo="rol",
        )


def sanitizar_observacion_seleccion(observacion: str) -> str:
    """Limpia caracteres de control, acota longitud y neutraliza inyección de fórmulas Excel/CSV."""
    limpio = _RE_CONTROL_Y_ESPACIOS.sub(" ", str(observacion or "")).strip()
    if not limpio:
        return ""
    acotado = limpio[:MAX_OBSERVACION_SELECCION_CHARS].strip()
    return str(sanitizar_celda_excel(acotado))


def _consultar_mapa_reservas_seguro(stock_manager: Any, codigos: Sequence[str]) -> dict[str, int]:
    """Obtiene el mapa `{codigo: reservado}` desde `product_store` tolerando dobles de prueba."""
    if not codigos:
        return {}
    product_store = getattr(stock_manager, "product_store", None)
    if product_store is None or isinstance(product_store, NonCallableMock):
        return {}
    fn_mapa = getattr(product_store, "obtener_mapa_reservas_activas", None)
    if not callable(fn_mapa):
        return {}
    try:
        resultado = fn_mapa(list(codigos))
        return dict(resultado) if isinstance(resultado, Mapping) else {}
    except Exception as exc:
        logger.debug("No se pudo consultar reservas activas para vista previa de remito: %s", exc)
        return {}


def construir_lineas_seleccionables_remito(
    datos_doc: Any,
    stock_manager: Any,
) -> tuple[list[LineaRemitoSeleccionable], list[LineaRemitoSeleccionable]]:
    """Consolida los ítems del comprobante y separa líneas catalogadas vs. no catalogadas."""
    items_raw = list(getattr(datos_doc, "items", None) or [])
    consolidados: dict[str, dict[str, Any]] = {}
    orden_codigos: list[str] = []

    for item in items_raw:
        cod = normalizar_codigo_remito(getattr(item, "codigo", ""))
        cant_raw = getattr(item, "cantidad", 0)
        try:
            cant = int(cant_raw)
        except (TypeError, ValueError):
            cant = 0
        if not cod or cant <= 0:
            continue
        desc = str(getattr(item, "descripcion", "") or cod).strip()
        if cod not in consolidados:
            consolidados[cod] = {"descripcion": desc, "cantidad": cant}
            orden_codigos.append(cod)
        else:
            consolidados[cod]["cantidad"] += cant

    catalogo = getattr(stock_manager, "catalogo", None)
    if not isinstance(catalogo, Mapping):
        catalogo = {}

    codigos_en_catalogo = [c for c in orden_codigos if c in catalogo]
    mapa_reservas = _consultar_mapa_reservas_seguro(stock_manager, codigos_en_catalogo)

    lineas_catalogadas: list[LineaRemitoSeleccionable] = []
    lineas_no_catalogadas: list[LineaRemitoSeleccionable] = []

    for cod in orden_codigos:
        info = consolidados[cod]
        cant_remito = int(info["cantidad"])
        if cod in catalogo:
            entrada = catalogo[cod]
            nombre_cat = str(entrada[1] if len(entrada) > 1 else info["descripcion"]).strip() or info["descripcion"]
            stock_fisico = int(entrada[2] if len(entrada) > 2 else 0)
            stock_res = max(0, int(mapa_reservas.get(cod, 0) or 0))
            stock_disp = max(0, stock_fisico - stock_res)
            lineas_catalogadas.append(
                LineaRemitoSeleccionable(
                    codigo=cod,
                    nombre_producto=nombre_cat,
                    cantidad_remito=cant_remito,
                    stock_actual=stock_fisico,
                    stock_reservado=stock_res,
                    stock_disponible=stock_disp,
                    en_catalogo=True,
                )
            )
        else:
            lineas_no_catalogadas.append(
                LineaRemitoSeleccionable(
                    codigo=cod,
                    nombre_producto=str(info["descripcion"]),
                    cantidad_remito=cant_remito,
                    stock_actual=0,
                    stock_reservado=0,
                    stock_disponible=0,
                    en_catalogo=False,
                    motivo_no_catalogado="No encontrado en el catálogo activo",
                )
            )

    for desc_sin, motivo_sin in list(getattr(datos_doc, "descripciones_sin_coincidencia", None) or []):
        desc_txt = str(desc_sin or "").strip()
        if not desc_txt:
            continue
        lineas_no_catalogadas.append(
            LineaRemitoSeleccionable(
                codigo="",
                nombre_producto=desc_txt,
                cantidad_remito=0,
                stock_actual=0,
                stock_reservado=0,
                stock_disponible=0,
                en_catalogo=False,
                motivo_no_catalogado=str(motivo_sin or "Sin coincidencia en catálogo").strip(),
            )
        )

    return lineas_catalogadas, lineas_no_catalogadas


def _validar_entero_cantidad(valor: Any, *, codigo: str, maximo: int) -> int:
    """Valida que una cantidad sea entero puro en el rango `[0, maximo]`."""
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise OrderValidationError(
            f"La cantidad para [{codigo}] debe ser un número entero válido.",
            campo="cantidad",
        )
    if valor < 0:
        raise OrderValidationError(
            f"La cantidad para [{codigo}] no puede ser negativa.",
            campo="cantidad",
        )
    if valor > maximo:
        raise OrderValidationError(
            f"La cantidad para [{codigo}] ({valor}) no puede superar lo declarado en el remito ({maximo}).",
            campo="cantidad",
        )
    return valor


def validar_y_aplicar_seleccion_remito(
    lineas_catalogadas: Sequence[LineaRemitoSeleccionable],
    decisiones: Sequence[DecisionLineaRemito] | None,
    *,
    observacion: str = "",
) -> tuple[dict[str, int], ResumenSeleccionRemito]:
    """Valida las decisiones del operador y devuelve `{codigo: cantidad_descontar}` y el resumen."""
    lineas = [ln for ln in lineas_catalogadas if ln.en_catalogo and ln.cantidad_remito > 0]
    if not lineas:
        raise OrderValidationError(
            "El comprobante no contiene productos catalogados para descontar.",
            campo="seleccion",
        )

    obs_limpia = sanitizar_observacion_seleccion(observacion)
    mapa_lineas = {normalizar_codigo_remito(ln.codigo): ln for ln in lineas}

    if decisiones is None:
        seleccion_full = {normalizar_codigo_remito(ln.codigo): int(ln.cantidad_remito) for ln in lineas}
        total_u = sum(seleccion_full.values())
        return seleccion_full, ResumenSeleccionRemito(
            total_lineas_catalogadas=len(lineas),
            lineas_seleccionadas=len(lineas),
            total_unidades_remito=total_u,
            total_unidades_descontar=total_u,
            tiene_ajustes=False,
            ajustes=(),
            observacion="",
        )

    decisiones_por_codigo: dict[str, DecisionLineaRemito] = {}
    for dec in decisiones:
        cod = normalizar_codigo_remito(dec.codigo)
        if cod not in mapa_lineas:
            raise OrderValidationError(
                f"El código '{dec.codigo}' no pertenece a los productos catalogados del remito.",
                campo="codigo",
            )
        if cod in decisiones_por_codigo:
            raise OrderValidationError(
                f"Se recibió una decisión duplicada para el código [{cod}].",
                campo="codigo",
            )
        decisiones_por_codigo[cod] = dec

    seleccion_cantidades: dict[str, int] = {}
    ajustes: list[AjusteLineaRemito] = []
    total_remito = 0
    total_descontar = 0

    for ln in lineas:
        cod = normalizar_codigo_remito(ln.codigo)
        cant_remito = int(ln.cantidad_remito)
        total_remito += cant_remito
        dec = decisiones_por_codigo.get(cod)

        if dec is None or not bool(dec.seleccionado):
            ajustes.append(
                AjusteLineaRemito(
                    codigo=cod,
                    nombre_producto=ln.nombre_producto,
                    cantidad_remito=cant_remito,
                    cantidad_descontar=0,
                    tipo="omitido",
                )
            )
            continue

        cant_elegida = _validar_entero_cantidad(dec.cantidad_descontar, codigo=cod, maximo=cant_remito)
        if cant_elegida == 0:
            ajustes.append(
                AjusteLineaRemito(
                    codigo=cod,
                    nombre_producto=ln.nombre_producto,
                    cantidad_remito=cant_remito,
                    cantidad_descontar=0,
                    tipo="omitido",
                )
            )
            continue

        seleccion_cantidades[cod] = cant_elegida
        total_descontar += cant_elegida
        if cant_elegida < cant_remito:
            ajustes.append(
                AjusteLineaRemito(
                    codigo=cod,
                    nombre_producto=ln.nombre_producto,
                    cantidad_remito=cant_remito,
                    cantidad_descontar=cant_elegida,
                    tipo="reducido",
                )
            )

    if not seleccion_cantidades or total_descontar <= 0:
        raise OrderValidationError(
            "Debes seleccionar al menos un producto con cantidad mayor a cero para descontar.",
            campo="seleccion",
        )

    tiene_ajustes = bool(ajustes)
    resumen = ResumenSeleccionRemito(
        total_lineas_catalogadas=len(lineas),
        lineas_seleccionadas=len(seleccion_cantidades),
        total_unidades_remito=total_remito,
        total_unidades_descontar=total_descontar,
        tiene_ajustes=tiene_ajustes,
        ajustes=tuple(ajustes),
        observacion=obs_limpia if tiene_ajustes else "",
    )
    return seleccion_cantidades, resumen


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
) -> Any:
    """Filtra y recalcula los descuentos del reporte según `{codigo: cantidad}` sin mutar el original."""
    if seleccion_cantidades is None:
        return reporte

    cantidades_norm: dict[str, int] = {}
    for cod_raw, cant_raw in seleccion_cantidades.items():
        cod = normalizar_codigo_remito(cod_raw)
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
        normalizar_codigo_remito(getattr(d, "codigo", "")): d for d in descuentos_orig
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
        cod = normalizar_codigo_remito(getattr(d, "codigo", ""))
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
    resumen_seleccion: ResumenSeleccionRemito | None = None,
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
    resumen: ResumenSeleccionRemito | None,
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


__all__ = [
    "AjusteLineaRemito",
    "DecisionLineaRemito",
    "LineaRemitoSeleccionable",
    "MAX_OBSERVACION_SELECCION_CHARS",
    "ROLES_SELECCION_DESCUENTO_REMITO",
    "ResumenSeleccionRemito",
    "construir_lineas_seleccionables_remito",
    "construir_resumen_items_pedido",
    "filtrar_reporte_descuento_por_seleccion",
    "formatear_detalle_auditoria_seleccion",
    "normalizar_codigo_remito",
    "sanitizar_observacion_seleccion",
    "validar_rol_seleccion_descuento_remito",
    "validar_y_aplicar_seleccion_remito",
]

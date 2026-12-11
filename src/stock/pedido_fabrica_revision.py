"""Revisión del pedido a fábrica: líneas, totales, diferencias y validación.

Módulo **puro**: no importa Flet, SQLite ni la capa de UI. Recibe el análisis de
reposición enriquecido con backorders y devuelve una revisión verificable.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ..core.exceptions import PedidoFabricaError

# Límites operativos por defecto. La UI y el servicio pueden sobrescribirlos.
MAX_CANTIDAD_LINEA = 100_000
MAX_TOTAL_UNIDADES = 2_000_000

_CAMPOS_HUELLA = (
    "code",
    "stock",
    "stock_minimo",
    "stock_maximo",
    "cantidad_sugerida_pedir",
    "estado_inventario",
    "unidades_backorder",
)


def _entero(item: Mapping[str, Any], clave: str) -> int:
    try:
        return int(item.get(clave, 0) or 0)
    except (TypeError, ValueError):
        return 0


@dataclass(frozen=True)
class LineaRevision:
    """Una línea del pedido a fábrica tal como se revisa antes de generar."""

    codigo: str
    nombre: str
    stock: int
    minimo: int
    maximo: int
    sugerida: int
    estado: str
    backorder: int
    confirmada: int

    @property
    def excluida(self) -> bool:
        """True si el administrador dejó el producto fuera del pedido."""
        return self.confirmada == 0

    @property
    def ajustada(self) -> bool:
        """True si la cantidad confirmada difiere de la sugerida."""
        return self.confirmada != self.sugerida

    @property
    def diferencia(self) -> int:
        return self.confirmada - self.sugerida


@dataclass(frozen=True)
class RevisionPedidoFabrica:
    """Revisión completa del pedido a fábrica con su huella de origen."""

    lineas: tuple[LineaRevision, ...]
    total_sugerido: int
    total_confirmado: int
    huella: str

    @property
    def hay_ajustes(self) -> bool:
        return any(linea.ajustada for linea in self.lineas)

    @property
    def productos(self) -> int:
        """Cantidad de líneas que efectivamente se van a pedir."""
        return sum(1 for linea in self.lineas if not linea.excluida)

    @property
    def diferencia(self) -> int:
        return self.total_confirmado - self.total_sugerido

    @property
    def lineas_ajustadas(self) -> tuple[LineaRevision, ...]:
        return tuple(linea for linea in self.lineas if linea.ajustada)

    @property
    def vacia(self) -> bool:
        return not self.lineas


def calcular_huella(items: Sequence[Mapping[str, Any]]) -> str:
    """Huella estable del análisis: cambia si cambia cualquier dato relevante.

    Independiente del orden de las filas, para detectar stock desactualizado
    entre la apertura de la vista previa y la confirmación.
    """
    filas = []
    for item in items:
        fila = tuple(str(item.get(clave, "") or "") for clave in _CAMPOS_HUELLA)
        filas.append(fila)
    resumen = "\n".join("|".join(fila) for fila in sorted(filas))
    return hashlib.sha256(resumen.encode("utf-8")).hexdigest()


def _linea_desde_item(item: Mapping[str, Any], confirmada: int) -> LineaRevision:
    return LineaRevision(
        codigo=str(item.get("code", "") or "").strip(),
        nombre=str(item.get("name", "") or "").strip(),
        stock=_entero(item, "stock"),
        minimo=_entero(item, "stock_minimo"),
        maximo=_entero(item, "stock_maximo"),
        sugerida=_entero(item, "cantidad_sugerida_pedir"),
        estado=str(item.get("estado_inventario", "") or "").strip(),
        backorder=_entero(item, "unidades_backorder"),
        confirmada=confirmada,
    )


def _a_entero_estricto(codigo: str, valor: Any) -> int:
    """Convierte una cantidad ingresada, rechazando valores no enteros."""
    if isinstance(valor, bool):
        raise PedidoFabricaError(
            f"'{codigo}': la cantidad debe ser un número entero.",
            detalles={"codigo": codigo},
        )
    if isinstance(valor, int):
        return valor
    if isinstance(valor, float) and valor.is_integer():
        return int(valor)
    raise PedidoFabricaError(
        f"'{codigo}': la cantidad debe ser un número entero.",
        detalles={"codigo": codigo},
    )


def construir_revision(
    items: Sequence[Mapping[str, Any]],
    cantidades: Mapping[str, int] | None = None,
) -> RevisionPedidoFabrica:
    """Construye la revisión a partir del análisis de reposición.

    Sin ``cantidades`` la cantidad confirmada iguala la sugerida. Solo se incluyen
    líneas con sugerencia mayor que cero, igual que la planilla actual.
    """
    codigos_validos = {str(item.get("code", "") or "").strip() for item in items}
    desconocidos = sorted(set(cantidades or {}) - codigos_validos)
    if desconocidos:
        raise PedidoFabricaError(
            "Hay cantidades para productos que no están en la sugerencia actual.",
            detalles={"codigos": desconocidos},
        )

    normalizadas = {
        str(codigo): _a_entero_estricto(str(codigo), valor)
        for codigo, valor in (cantidades or {}).items()
    }

    lineas: list[LineaRevision] = []
    for item in items:
        sugerida = _entero(item, "cantidad_sugerida_pedir")
        if sugerida <= 0:
            continue
        codigo = str(item.get("code", "") or "").strip()
        confirmada = normalizadas.get(codigo, sugerida)
        lineas.append(_linea_desde_item(item, confirmada))

    return RevisionPedidoFabrica(
        lineas=tuple(lineas),
        total_sugerido=sum(linea.sugerida for linea in lineas),
        total_confirmado=sum(linea.confirmada for linea in lineas),
        huella=calcular_huella(items),
    )


def validar_cantidades(
    revision: RevisionPedidoFabrica,
    *,
    max_linea: int = MAX_CANTIDAD_LINEA,
    max_total: int = MAX_TOTAL_UNIDADES,
) -> list[str]:
    """Devuelve los errores legibles de la revisión (lista vacía = válida)."""
    errores: list[str] = []
    if revision.vacia:
        return ["No hay productos que requieran reposición."]

    for linea in revision.lineas:
        etiqueta = linea.codigo or linea.nombre
        if linea.confirmada < 0:
            errores.append(f"'{etiqueta}': la cantidad no puede ser negativa.")
        elif linea.confirmada != int(linea.confirmada):
            errores.append(f"'{etiqueta}': la cantidad debe ser un número entero.")
        elif linea.confirmada > max_linea:
            errores.append(f"'{etiqueta}': la cantidad supera el máximo de {max_linea} unidades.")

    total = revision.total_confirmado
    if total < 0:
        errores.append("El total del pedido no puede ser negativo.")
    elif total > max_total:
        errores.append(f"El total supera el máximo de {max_total} unidades.")
    elif revision.productos == 0:
        errores.append("El pedido no tiene productos: asigná cantidad a al menos uno.")

    return errores

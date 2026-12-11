"""Generación confirmada del pedido a fábrica: recálculo, auditoría y escritura atómica.

Este módulo **no** contiene UI ni reglas de presentación. Recibe las dependencias
inyectadas (``stock_manager`` y ``order_store``) y garantiza que la planilla Excel
y su registro de auditoría se materialicen juntos o no se materialicen.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..core.exceptions import PedidoFabricaDesactualizadoError, PedidoFabricaError
from .pedido_fabrica_revision import (
    RevisionPedidoFabrica,
    calcular_huella,
    construir_revision,
    validar_cantidades,
)
from .replenishment import ruta_pedido_fabrica_por_defecto

logger = logging.getLogger(__name__)

ACCION_AUDITORIA = "PEDIDO_FABRICA_GENERADO"
MAX_OBSERVACION = 500


def _agregar_items_pedido_fabrica(
    stock_manager: Any,
    solo_criticos: bool = True,
) -> list[dict[str, Any]]:
    """Obtiene el análisis de reposición desde la fachada de inventario.

    Usa ``obtener_items_pedido_fabrica`` cuando existe (misma fuente que la planilla)
    y cae a ``obtener_analisis_reposicion`` para fachadas o dobles de prueba antiguos.
    """
    obtener = getattr(stock_manager, "obtener_items_pedido_fabrica", None)
    if callable(obtener):
        items = obtener(solo_criticos=solo_criticos)
    else:
        items = stock_manager.obtener_analisis_reposicion(solo_criticos=solo_criticos)
    return [dict(item) for item in items]


def recolectar_items_pedido_fabrica(
    stock_manager: Any,
    *,
    solo_criticos: bool = True,
) -> tuple[list[dict[str, Any]], str]:
    """Devuelve ``(items, huella)`` del análisis vigente en el momento de invocar."""
    items = _agregar_items_pedido_fabrica(stock_manager, solo_criticos=solo_criticos)
    return items, calcular_huella(items)


def _normalizar_cantidades(
    cantidades: Mapping[str, int],
    revision: RevisionPedidoFabrica,
) -> dict[str, int]:
    """Ajusta el mapa de cantidades a las líneas con sugerencia vigente."""
    codigos = {linea.codigo for linea in revision.lineas}
    return {
        codigo: int(valor)
        for codigo, valor in cantidades.items()
        if codigo in codigos
    }


def _detalle_auditoria(
    revision: RevisionPedidoFabrica,
    observacion: str,
    nombre_archivo: str,
) -> str:
    ajustadas = ",".join(
        f"{linea.codigo}:{linea.sugerida}->{linea.confirmada}"
        for linea in revision.lineas_ajustadas
    )
    return (
        f"productos={revision.productos} | "
        f"sugerido={revision.total_sugerido} | "
        f"confirmado={revision.total_confirmado} | "
        f"ajustes={len(revision.lineas_ajustadas)} | "
        f"observacion={observacion or '-'} | "
        f"archivo={nombre_archivo} | "
        f"lineas={ajustadas or '-'}"
    )


def generar_pedido_fabrica_confirmado(
    *,
    stock_manager: Any,
    order_store: Any,
    usuario: str,
    cantidades: Mapping[str, int],
    observacion: str,
    huella_esperada: str,
    ruta_salida: Path | str | None = None,
    solo_criticos: bool = True,
) -> Path:
    """Genera la planilla definitiva con las cantidades confirmadas por el administrador.

    Pasos: recalcular el análisis, verificar que no cambió desde la vista previa,
    validar cantidades y observación, escribir el Excel en un archivo temporal,
    registrar la auditoría y recién entonces renombrar al nombre definitivo.
    """
    nombre_usuario = (usuario or "").strip()
    if not nombre_usuario:
        raise PedidoFabricaError(
            "No se puede generar el pedido a fábrica sin un usuario responsable.",
            detalles={"campo": "usuario"},
        )

    items, huella_actual = recolectar_items_pedido_fabrica(
        stock_manager,
        solo_criticos=solo_criticos,
    )
    if huella_esperada and huella_actual != huella_esperada:
        raise PedidoFabricaDesactualizadoError()

    cantidades_norm = _normalizar_cantidades(cantidades, construir_revision(items))
    revision = construir_revision(items, cantidades_norm)

    errores = validar_cantidades(revision)
    if errores:
        raise PedidoFabricaError(
            errores[0],
            detalles={"errores": errores},
        )

    observacion_limpia = " ".join((observacion or "").split())[:MAX_OBSERVACION]
    if revision.hay_ajustes and not observacion_limpia:
        raise PedidoFabricaError(
            "Indicá una observación que explique los cambios de cantidad.",
            detalles={"campo": "observacion"},
        )

    if ruta_salida is None:
        base = getattr(stock_manager, "ruta_excel_base", None)
        if base is None:
            raise PedidoFabricaError(
                "No se pudo resolver la ruta de salida de la planilla.",
                detalles={"campo": "ruta_salida"},
            )
        ruta_final = ruta_pedido_fabrica_por_defecto(Path(base))
    else:
        ruta_final = Path(ruta_salida)
        ruta_final.parent.mkdir(parents=True, exist_ok=True)

    ruta_temporal = ruta_final.with_name(f"{ruta_final.stem}_tmp_{os.getpid()}{ruta_final.suffix}")

    try:
        stock_manager.generar_pedido_sugerido_fabrica(
            ruta_salida=ruta_temporal,
            solo_criticos=solo_criticos,
            cantidades_confirmadas=cantidades_norm,
        )
    except Exception:
        ruta_temporal.unlink(missing_ok=True)
        raise

    try:
        order_store.registrar_auditoria(
            nombre_usuario,
            ACCION_AUDITORIA,
            _detalle_auditoria(revision, observacion_limpia, ruta_final.name),
        )
        os.replace(ruta_temporal, ruta_final)
    except Exception:
        ruta_temporal.unlink(missing_ok=True)
        raise

    logger.info(
        "Pedido a fábrica generado por %s: %s (%s unidades)",
        nombre_usuario,
        ruta_final.name,
        revision.total_confirmado,
    )
    return ruta_final

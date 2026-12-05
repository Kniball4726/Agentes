"""Servicio de exportación filtrada de auditoría forense (CSV/JSON) exclusivo Master."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from ..core.environment import get_data_dir, get_environment
from ..core.exceptions import OrderValidationError
from .audit_formatters import (
    COLUMNAS_CSV_AUDITORIA,
    calcular_sha256_eventos,
    renderizar_csv_auditoria,
    renderizar_json_auditoria,
    serializar_eventos_canonicos,
)
from .models import RegistroAuditoria

FORMATOS_EXPORTACION_AUDITORIA = ("csv", "json")
LIMITE_DEFECTO_EXPORTACION = 1000
LIMITE_MAXIMO_EXPORTACION = 10_000
SUBDIR_EXPORTACION_AUDITORIA = "auditoria_exports"


class AuditExportStoreProtocol(Protocol):
    """Contrato estructural mínimo requerido para exportar y auditar la bitácora."""

    def listar_auditoria(
        self,
        limit: int = 150,
        filtro_usuario: str = "",
        filtro_accion: str = "",
        filtro_texto: str = "",
        filtro: str = "",
        fecha_desde: str | None = None,
        fecha_hasta: str | None = None,
    ) -> list[RegistroAuditoria]: ...

    def registrar_auditoria(self, usuario: str, accion: str, detalle: str) -> None: ...


@dataclass(frozen=True)
class FiltroAuditoria:
    """Filtros validados para una exportación de auditoría forense."""

    fecha_desde: str | None = None
    fecha_hasta: str | None = None
    usuario: str = ""
    accion: str = ""
    texto: str = ""
    limite: int = LIMITE_DEFECTO_EXPORTACION

    def to_dict(self) -> dict[str, Any]:
        return {
            "fecha_desde": self.fecha_desde or "",
            "fecha_hasta": self.fecha_hasta or "",
            "usuario": self.usuario,
            "accion": self.accion,
            "texto": self.texto,
            "limite": self.limite,
        }

    def resumen_texto(self) -> str:
        partes: list[str] = []
        if self.fecha_desde:
            partes.append(f"desde={self.fecha_desde}")
        if self.fecha_hasta:
            partes.append(f"hasta={self.fecha_hasta}")
        if self.usuario:
            partes.append(f"usuario={self.usuario}")
        if self.accion:
            partes.append(f"accion={self.accion}")
        if self.texto:
            partes.append(f"texto={self.texto}")
        partes.append(f"limite={self.limite}")
        return ", ".join(partes)


@dataclass(frozen=True)
class ResultadoExportacionAuditoria:
    """Resultado binario y metadatos verificables de una exportación forense."""

    contenido: bytes
    formato: str
    nombre_archivo: str
    media_type: str
    total_registros: int
    truncado: bool
    sha256_eventos: str


def _validar_fecha_iso(valor: str | None, campo: str) -> str | None:
    if valor is None:
        return None
    limpio = str(valor).strip()
    if not limpio:
        return None
    if len(limpio) != 10:
        raise OrderValidationError(
            f"Formato de {campo} inválido: '{limpio}'. Debe utilizar AAAA-MM-DD.",
            campo=campo,
        )
    try:
        datetime.strptime(limpio, "%Y-%m-%d")
    except ValueError as exc:
        raise OrderValidationError(
            f"Fecha inválida en {campo}: '{limpio}'. Debe utilizar AAAA-MM-DD.",
            campo=campo,
        ) from exc
    return limpio


def validar_filtros_auditoria(
    *,
    formato: str = "csv",
    fecha_desde: str | None = None,
    fecha_hasta: str | None = None,
    usuario: str = "",
    accion: str = "",
    texto: str = "",
    limite: int = LIMITE_DEFECTO_EXPORTACION,
) -> tuple[str, FiltroAuditoria]:
    """Valida y normaliza formato y filtros para exportación de auditoría forense."""
    formato_norm = (formato or "").strip().lower()
    if formato_norm not in FORMATOS_EXPORTACION_AUDITORIA:
        raise OrderValidationError(
            f"Formato de exportación no soportado: '{formato}'. Use 'csv' o 'json'.",
            campo="formato",
        )

    if isinstance(limite, bool) or not isinstance(limite, int):
        raise OrderValidationError("El límite debe ser un número entero.", campo="limite")
    if limite < 1 or limite > LIMITE_MAXIMO_EXPORTACION:
        raise OrderValidationError(
            f"El límite debe estar entre 1 y {LIMITE_MAXIMO_EXPORTACION}.",
            campo="limite",
        )

    desde_norm = _validar_fecha_iso(fecha_desde, "fecha_desde")
    hasta_norm = _validar_fecha_iso(fecha_hasta, "fecha_hasta")
    if desde_norm and hasta_norm and desde_norm > hasta_norm:
        raise OrderValidationError(
            "Rango de fechas inválido: fecha_desde no puede ser posterior a fecha_hasta.",
            campo="fecha_desde",
        )

    filtros = FiltroAuditoria(
        fecha_desde=desde_norm,
        fecha_hasta=hasta_norm,
        usuario=(usuario or "").strip(),
        accion=(accion or "").strip(),
        texto=(texto or "").strip(),
        limite=limite,
    )
    return formato_norm, filtros


def exportar_auditoria_forense(
    order_store: AuditExportStoreProtocol,
    *,
    exportado_por: str,
    formato: str = "csv",
    fecha_desde: str | None = None,
    fecha_hasta: str | None = None,
    usuario: str = "",
    accion: str = "",
    texto: str = "",
    limite: int = LIMITE_DEFECTO_EXPORTACION,
    registrar_evento: bool = True,
    ahora: datetime | None = None,
) -> ResultadoExportacionAuditoria:
    """Genera una exportación forense CSV/JSON y registra el evento de auditoría posterior."""
    formato_norm, filtros = validar_filtros_auditoria(
        formato=formato,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        usuario=usuario,
        accion=accion,
        texto=texto,
        limite=limite,
    )
    actor = (exportado_por or "Auditoria").strip() or "Auditoria"
    instante = ahora or datetime.now()

    registros_crudos = order_store.listar_auditoria(
        limit=filtros.limite + 1,
        filtro_usuario=filtros.usuario,
        filtro_accion=filtros.accion,
        filtro_texto=filtros.texto,
        fecha_desde=filtros.fecha_desde,
        fecha_hasta=filtros.fecha_hasta,
    )
    truncado = len(registros_crudos) > filtros.limite
    registros = registros_crudos[: filtros.limite]

    eventos = serializar_eventos_canonicos(registros)
    sha256_eventos = calcular_sha256_eventos(eventos)
    nombre_archivo = f"auditoria_forense_{instante.strftime('%Y%m%d_%H%M%S')}.{formato_norm}"

    if formato_norm == "csv":
        contenido = renderizar_csv_auditoria(eventos)
        media_type = "text/csv; charset=utf-8"
    else:
        contenido = renderizar_json_auditoria(
            eventos,
            filtros_dict=filtros.to_dict(),
            exportado_por=actor,
            ambiente=get_environment(),
            truncado=truncado,
            sha256_eventos=sha256_eventos,
            generado_en=instante.isoformat(timespec="seconds"),
        )
        media_type = "application/json; charset=utf-8"

    if registrar_evento:
        detalle_log = (
            f"Exportación forense {formato_norm.upper()} "
            f"({len(eventos)} registros, truncado={'si' if truncado else 'no'}, "
            f"filtros: {filtros.resumen_texto()})"
        )
        order_store.registrar_auditoria(actor, "EXPORTAR_AUDITORIA", detalle_log)

    return ResultadoExportacionAuditoria(
        contenido=contenido,
        formato=formato_norm,
        nombre_archivo=nombre_archivo,
        media_type=media_type,
        total_registros=len(eventos),
        truncado=truncado,
        sha256_eventos=sha256_eventos,
    )


def guardar_exportacion_auditoria_local(
    resultado: ResultadoExportacionAuditoria,
    data_dir: Path | None = None,
) -> Path:
    """Persiste la exportación en un subdirectorio privado de auditoría (fuera de data/informes)."""
    base_dir = Path(data_dir) if data_dir is not None else get_data_dir()
    carpeta_destino = (base_dir / SUBDIR_EXPORTACION_AUDITORIA).resolve()
    carpeta_destino.mkdir(parents=True, exist_ok=True)
    nombre_seguro = Path(resultado.nombre_archivo).name
    ruta_final = (carpeta_destino / nombre_seguro).resolve()
    if ruta_final.parent != carpeta_destino:
        raise OrderValidationError("Nombre de archivo de exportación inválido.", campo="nombre_archivo")
    ruta_final.write_bytes(resultado.contenido)
    return ruta_final


__all__ = [
    "AuditExportStoreProtocol",
    "COLUMNAS_CSV_AUDITORIA",
    "FORMATOS_EXPORTACION_AUDITORIA",
    "FiltroAuditoria",
    "LIMITE_DEFECTO_EXPORTACION",
    "LIMITE_MAXIMO_EXPORTACION",
    "ResultadoExportacionAuditoria",
    "SUBDIR_EXPORTACION_AUDITORIA",
    "exportar_auditoria_forense",
    "guardar_exportacion_auditoria_local",
    "validar_filtros_auditoria",
]

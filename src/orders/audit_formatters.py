"""Formateadores puros CSV/JSON y huella SHA-256 para exportación de auditoría forense."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from typing import Any, Mapping, Sequence

from ..core.sanitize_utils import sanitizar_fila_excel
from .models import RegistroAuditoria

COLUMNAS_CSV_AUDITORIA = ("id", "fecha_hora", "usuario", "accion", "detalle")


def serializar_eventos_canonicos(registros: Sequence[RegistroAuditoria]) -> list[dict[str, Any]]:
    """Convierte registros de auditoría en diccionarios planos ordenados para exportación."""
    return [
        {
            "id": int(reg.id),
            "fecha_hora": str(reg.created_at or ""),
            "usuario": str(reg.usuario or ""),
            "accion": str(reg.accion or ""),
            "detalle": str(reg.detalle or ""),
        }
        for reg in registros
    ]


def calcular_sha256_eventos(eventos: list[dict[str, Any]]) -> str:
    """Calcula huella criptográfica SHA-256 determinista sobre el JSON canónico de eventos."""
    payload_canonico = json.dumps(
        eventos,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload_canonico).hexdigest()


def renderizar_csv_auditoria(eventos: list[dict[str, Any]]) -> bytes:
    """Renderiza CSV UTF-8 con BOM y sanitización anti-inyección de fórmulas Excel/CSV."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(COLUMNAS_CSV_AUDITORIA)
    for ev in eventos:
        fila_sanitizada = sanitizar_fila_excel(
            [ev["id"], ev["fecha_hora"], ev["usuario"], ev["accion"], ev["detalle"]]
        )
        writer.writerow(fila_sanitizada)
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def renderizar_json_auditoria(
    eventos: list[dict[str, Any]],
    *,
    filtros_dict: Mapping[str, Any],
    exportado_por: str,
    ambiente: str,
    truncado: bool,
    sha256_eventos: str,
    generado_en: str,
) -> bytes:
    """Renderiza documento JSON UTF-8 con metadatos verificables y lista de eventos."""
    documento = {
        "metadata": {
            "generado_en": generado_en,
            "exportado_por": exportado_por,
            "ambiente": ambiente,
            "filtros": dict(filtros_dict),
            "total_registros": len(eventos),
            "truncado": truncado,
            "sha256_eventos": sha256_eventos,
        },
        "eventos": eventos,
    }
    return json.dumps(documento, ensure_ascii=False, indent=2).encode("utf-8")

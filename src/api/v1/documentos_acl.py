"""Política granular de control de acceso por rol (SoD) y ambiente para documentos."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Mapping, Protocol

from fastapi import HTTPException

logger = logging.getLogger("stockagent.api.documentos_acl")

ACCION_ACCESO_DOCUMENTO_DENEGADO = "ACCESO_DOCUMENTO_DENEGADO"


class AuditRecorderProtocol(Protocol):
    """Contrato estructural mínimo para persistir denegaciones en la bitácora forense."""

    def registrar_auditoria(self, usuario: str, accion: str, detalle: str) -> None: ...

ROLES_OFICIALES = frozenset(
    {"master", "administrador", "logistica", "operador", "picker", "despachador", "cadete", "consulta"}
)

PARTES_SIEMPRE_PROHIBIDAS = frozenset(
    {
        ".git",
        ".env",
        ".venv",
        "__pycache__",
        ".vscode",
        "usuarios.sqlite3",
        "usuarios.db",
        "secretos.py",
        "certs",
        "backups",
        "logs",
        ".clave_secretos",
        "auditoria_exports",
    }
)

MANUALES_POR_ROL: dict[str, str] = {
    "manual_master.pdf": "master",
    "manual_administrador.pdf": "administrador",
    "manual_logistica.pdf": "logistica",
    "manual_operador.pdf": "operador",
    "manual_picker.pdf": "picker",
    "manual_despachador.pdf": "despachador",
    "manual_cadete.pdf": "cadete",
    "manual_consulta.pdf": "consulta",
}

PREFIJOS_COMERCIALES = ("propuesta_corporativa",)

POLITICA_ROLES_DOCUMENTOS: dict[str, frozenset[str]] = {
    "manual_master": frozenset({"master"}),
    "manual_general": ROLES_OFICIALES,
    "documentacion_comercial": frozenset({"master", "administrador"}),
    "pedidos_archivos": frozenset({"administrador", "logistica", "operador", "despachador", "consulta"}),
    "informes_operativos": frozenset({"administrador", "operador", "picker", "despachador", "consulta"}),
    "rotulos_despacho": frozenset({"administrador", "logistica", "operador", "picker", "despachador"}),
    "catalogo_maestro_excel": frozenset({"administrador"}),
    "fabrica": frozenset({"administrador", "operador", "picker", "consulta"}),
    "stock_fisico": frozenset({"administrador", "operador", "picker"}),
    "restringido": frozenset(),
}


def directorios_documentos_por_ambiente(app_root: Path, es_qa: bool) -> list[Path]:
    """Devuelve exclusivamente las carpetas documentales válidas para el ambiente activo."""
    root = Path(app_root).resolve()
    data_dir = root / ("data_qa" if es_qa else "data")
    desc_dir = root / ("Descuentos_QA" if es_qa else "Descuentos")
    return [
        (data_dir / "pedidos_archivos").resolve(),
        (data_dir / "informes").resolve(),
        desc_dir.resolve(),
        (root / "Documentacion").resolve(),
        (root / "Fabrica").resolve(),
        (root / "StockFisico").resolve(),
    ]


def _clasificar_documentacion(nombre_lower: str) -> str:
    if nombre_lower == "manual_master.pdf":
        return "manual_master"
    if nombre_lower in MANUALES_POR_ROL:
        return f"manual_rol:{MANUALES_POR_ROL[nombre_lower]}"
    if any(nombre_lower.startswith(prefijo) for prefijo in PREFIJOS_COMERCIALES):
        return "documentacion_comercial"
    return "manual_general"


def _clasificar_descuentos(sub_partes: tuple[str, ...], archivo: Path) -> str:
    if "rotulos" in sub_partes:
        return "rotulos_despacho"
    if "fabrica" in sub_partes:
        return "fabrica"
    if "stockfisico" in sub_partes:
        return "stock_fisico"
    nombre_lower = archivo.name.lower()
    if (
        len(sub_partes) == 0
        and nombre_lower.startswith("productos")
        and archivo.suffix.lower() in (".xlsx", ".xls", ".xlsm")
    ):
        return "catalogo_maestro_excel"
    return "informes_operativos"


def clasificar_documento(archivo: Path, app_root: Path, *, es_qa: bool) -> str:
    """Clasifica un archivo resuelto en su categoría documental respetando ambiente Prod vs. QA."""
    archivo_res = Path(archivo).resolve()
    root_res = Path(app_root).resolve()
    if not archivo_res.is_relative_to(root_res):
        return "restringido"

    partes_lower = tuple(p.lower() for p in archivo_res.relative_to(root_res).parts)
    if not partes_lower or PARTES_SIEMPRE_PROHIBIDAS.intersection(partes_lower):
        return "restringido"

    raiz = partes_lower[0]
    if es_qa and raiz in ("data", "descuentos"):
        return "restringido"
    if not es_qa and raiz in ("data_qa", "descuentos_qa"):
        return "restringido"

    if raiz == "documentacion":
        return _clasificar_documentacion(archivo_res.name.lower())
    if raiz in ("data", "data_qa"):
        if len(partes_lower) < 2:
            return "restringido"
        if partes_lower[1] == "pedidos_archivos":
            return "pedidos_archivos"
        if partes_lower[1] == "informes":
            return "informes_operativos"
        return "restringido"
    if raiz == "fabrica":
        return "fabrica"
    if raiz == "stockfisico":
        return "stock_fisico"
    if raiz in ("descuentos", "descuentos_qa"):
        return _clasificar_descuentos(partes_lower[1:-1], archivo_res)
    return "restringido"


def rol_autorizado_para_documento(
    role: str,
    archivo: Path,
    app_root: Path,
    *,
    es_qa: bool,
) -> tuple[bool, str]:
    """Evalúa autorización fail-closed para `(role, archivo)` devolviendo `(permitido, categoria)`."""
    rol_norm = (role or "").strip().lower()
    categoria = clasificar_documento(archivo, app_root, es_qa=es_qa)
    if rol_norm not in ROLES_OFICIALES or categoria == "restringido":
        return False, categoria

    if categoria.startswith("manual_rol:"):
        rol_manual = categoria.split(":", maxsplit=1)[1]
        permitido = rol_norm in ("master", "administrador", rol_manual)
        return permitido, categoria

    roles_permitidos = POLITICA_ROLES_DOCUMENTOS.get(categoria, frozenset())
    return rol_norm in roles_permitidos, categoria


def _registrar_denegacion_auditoria(
    order_store: AuditRecorderProtocol | None,
    *,
    usuario: str,
    rol: str,
    categoria: str,
    nombre_archivo: str,
    es_qa: bool,
) -> None:
    if order_store is None:
        return
    ambiente = "qa" if es_qa else "production"
    detalle = (
        f"Denegado acceso documental SoD/ambiente: rol={rol or 'desconocido'}, "
        f"categoria={categoria}, archivo={Path(nombre_archivo).name}, ambiente={ambiente}"
    )
    try:
        order_store.registrar_auditoria(usuario, ACCION_ACCESO_DOCUMENTO_DENEGADO, detalle)
    except Exception as exc:
        logger.warning(
            "No se pudo persistir ACCESO_DOCUMENTO_DENEGADO en logs_auditoria para %s: %s",
            usuario,
            exc,
        )


def exigir_acceso_documento_por_rol(
    user: Mapping[str, Any],
    archivo: Path,
    app_root: Path,
    *,
    es_qa: bool,
    order_store: AuditRecorderProtocol | None = None,
) -> str:
    """Exige permiso SoD para servir `archivo` al usuario autenticado o lanza HTTP 403."""
    rol = str(user.get("role", "") or "").strip().lower()
    usuario = str(user.get("username", "") or "desconocido")
    permitido, categoria = rol_autorizado_para_documento(rol, archivo, app_root, es_qa=es_qa)
    if not permitido:
        logger.warning(
            "Acceso documental denegado por SoD/ambiente: usuario=%s rol=%s categoria=%s archivo=%s qa=%s",
            usuario,
            rol or "(sin_rol)",
            categoria,
            archivo.name,
            es_qa,
        )
        _registrar_denegacion_auditoria(
            order_store,
            usuario=usuario,
            rol=rol,
            categoria=categoria,
            nombre_archivo=archivo.name,
            es_qa=es_qa,
        )
        raise HTTPException(
            status_code=403,
            detail=(
                f"Acceso denegado: tu rol '{rol or 'desconocido'}' no tiene permiso "
                f"para acceder a documentos de categoría '{categoria}'."
            ),
        )
    return categoria


__all__ = [
    "ACCION_ACCESO_DOCUMENTO_DENEGADO",
    "AuditRecorderProtocol",
    "MANUALES_POR_ROL",
    "PARTES_SIEMPRE_PROHIBIDAS",
    "POLITICA_ROLES_DOCUMENTOS",
    "PREFIJOS_COMERCIALES",
    "ROLES_OFICIALES",
    "clasificar_documento",
    "directorios_documentos_por_ambiente",
    "exigir_acceso_documento_por_rol",
    "rol_autorizado_para_documento",
]

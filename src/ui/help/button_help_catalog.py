"""Consultas SoD, normalización, alias y tooltips del catálogo de ayuda por botón."""

from __future__ import annotations

import unicodedata
from typing import Any, Callable

from ..commands.command_registry import obtener_comandos_rol, obtener_comandos_sistema
from .catalog_entries import (
    ALIAS_BOTONES,
    FICHAS_AYUDA_BOTONES,
    TODOS_LOS_ROLES,
    FichaAyudaBoton,
)


def normalizar_nombre_boton(nombre: str) -> str:
    """Normaliza tildes, mayúsculas, prefijos de contador y espacios para búsqueda estable."""
    limpio = (nombre or "").strip()
    if limpio.lower().startswith("cierre de jornada ("):
        limpio = "Cierre de Jornada"
    sin_tildes = "".join(
        ch for ch in unicodedata.normalize("NFD", limpio) if unicodedata.category(ch) != "Mn"
    )
    return " ".join(sin_tildes.lower().split())


_INDICE_FICHAS: dict[str, FichaAyudaBoton] = {
    normalizar_nombre_boton(ficha.nombre): ficha for ficha in FICHAS_AYUDA_BOTONES
}


def _resolver_clave_canonica(nombre: str) -> str:
    norm = normalizar_nombre_boton(nombre)
    return ALIAS_BOTONES.get(norm, norm)


def obtener_ficha_boton(nombre: str, rol: str) -> FichaAyudaBoton | None:
    """Devuelve la ficha interactiva si existe y el rol está autorizado (fail-closed SoD)."""
    rol_norm = (rol or "").strip().lower()
    if rol_norm not in TODOS_LOS_ROLES:
        return None
    clave = _resolver_clave_canonica(nombre)
    ficha = _INDICE_FICHAS.get(clave)
    if ficha is None or rol_norm not in ficha.roles_permitidos:
        return None
    return ficha


def listar_fichas_por_rol(rol: str, filtro_texto: str = "") -> list[FichaAyudaBoton]:
    """Lista únicamente las fichas autorizadas para `rol`, filtrables por texto libre."""
    rol_norm = (rol or "").strip().lower()
    if rol_norm not in TODOS_LOS_ROLES:
        return []

    fichas_rol = [f for f in FICHAS_AYUDA_BOTONES if rol_norm in f.roles_permitidos]
    q = normalizar_nombre_boton(filtro_texto)
    if not q:
        return fichas_rol

    resultado: list[FichaAyudaBoton] = []
    for ficha in fichas_rol:
        texto_buscable = normalizar_nombre_boton(
            f"{ficha.nombre} {ficha.seccion} {ficha.resumen} {ficha.proposito} {' '.join(ficha.pasos)}"
        )
        if q in texto_buscable:
            resultado.append(ficha)
    return resultado


def obtener_tooltip_boton(nombre: str, rol: str, fallback: str = "") -> str:
    """Construye tooltip conciso (resumen + atajo) acorde al rol o devuelve `fallback`."""
    ficha = obtener_ficha_boton(nombre, rol)
    if ficha is None:
        return fallback
    if ficha.atajo:
        return f"{ficha.resumen} ({ficha.atajo})"
    return ficha.resumen


def resolver_accion_boton(interfaz: Any, nombre_boton: str, rol: str) -> Callable[..., Any] | None:
    """Busca el callback ejecutable correspondiente a un botón en el registro de comandos del rol."""
    clave_objetivo = _resolver_clave_canonica(nombre_boton)
    try:
        candidatos = [*obtener_comandos_rol(rol, interfaz), *obtener_comandos_sistema(interfaz)]
    except Exception:
        return None
    for titulo, _desc, _ico, _col, accion in candidatos:
        if _resolver_clave_canonica(titulo) == clave_objetivo and callable(accion):
            return accion
    return None


__all__ = [
    "ALIAS_BOTONES",
    "FICHAS_AYUDA_BOTONES",
    "FichaAyudaBoton",
    "TODOS_LOS_ROLES",
    "listar_fichas_por_rol",
    "normalizar_nombre_boton",
    "obtener_ficha_boton",
    "obtener_tooltip_boton",
    "resolver_accion_boton",
]

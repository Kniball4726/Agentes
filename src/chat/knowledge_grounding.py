"""Puente de grounding al Centro de Ayuda oficial (`FICHAS_AYUDA_BOTONES`) filtrado por SoD."""

from __future__ import annotations

from dataclasses import dataclass

from ..ui.help.button_help_catalog import (
    FichaAyudaBoton,
    listar_fichas_por_rol,
    normalizar_nombre_boton,
)

_STOPWORDS_AYUDA = frozenset({
    "como",
    "donde",
    "para",
    "que",
    "sirve",
    "hace",
    "hago",
    "hacer",
    "puedo",
    "funciona",
    "pasos",
    "guia",
    "usar",
    "uso",
    "el",
    "la",
    "los",
    "las",
    "un",
    "una",
    "unos",
    "unas",
    "de",
    "del",
    "en",
    "con",
    "por",
    "se",
    "al",
    "mi",
    "mis",
    "me",
    "boton",
    "pantalla",
    "menu",
    "explicame",
    "quiero",
    "necesito",
})

# Sinónimos frecuentes en el depósito -> palabras clave presentes en FICHAS_AYUDA_BOTONES
_SINONIMOS_DEPOSITO: dict[str, tuple[str, ...]] = {
    "anulo": ("anular", "baja", "desarmar", "eliminar", "pedido"),
    "anular": ("anular", "baja", "desarmar", "eliminar", "pedido"),
    "desarmar": ("desarmar", "baja", "restituir", "pedido"),
    "desarmo": ("desarmar", "baja", "pedido"),
    "elimino": ("eliminar", "baja", "pedido"),
    "eliminar": ("eliminar", "baja", "pedido"),
    "qr": ("qr", "despacho", "etiqueta", "rotulo", "escaneo"),
    "escaneo": ("escaneo", "qr", "pistola", "despacho", "picking"),
    "escanear": ("escaneo", "qr", "pistola", "despacho", "picking"),
    "simular": ("simular", "simulacion", "prueba"),
    "simulacion": ("simular", "simulacion", "prueba"),
    "etiquetas": ("etiqueta", "etiquetas", "rotulo", "imprimir"),
    "etiqueta": ("etiqueta", "etiquetas", "rotulo", "imprimir"),
    "respaldo": ("backup", "respaldo", "copia"),
    "cierre": ("cierre", "jornada", "descuentos"),
    "auditoria": ("auditoria", "forense", "logs", "exportar"),
    "exportar": ("exportar", "excel", "csv", "pdf", "auditoria"),
    "full": ("full", "mercado", "preparar"),
    "fabrica": ("fabrica", "ingreso", "remito"),
    "ml": ("mercado", "libre", "docx"),
}


@dataclass(frozen=True, slots=True)
class GroundingMatch:
    """Resultado fundamentado en una ficha oficial autorizada para el rol."""

    ficha: FichaAyudaBoton
    score: float
    respuesta: str
    nombre_boton: str


def _tokens_relevantes(consulta: str) -> list[str]:
    norm = normalizar_nombre_boton(consulta)
    tokens: list[str] = []
    for tok in norm.split():
        if len(tok) < 2 or tok in _STOPWORDS_AYUDA:
            continue
        tokens.append(tok)
    return tokens


def _expandir_tokens(tokens: list[str]) -> set[str]:
    expandidos = set(tokens)
    for tok in tokens:
        for sin in _SINONIMOS_DEPOSITO.get(tok, ()):
            expandidos.add(sin)
    return expandidos


def buscar_fichas_grounding(
    consulta: str,
    rol: str,
    *,
    limite: int = 2,
) -> list[GroundingMatch]:
    """Busca fichas del Centro de Ayuda autorizadas para `rol` por relevancia semántica léxica."""
    fichas_rol = listar_fichas_por_rol(rol)
    if not fichas_rol:
        return []

    tokens_base = _tokens_relevantes(consulta)
    if not tokens_base:
        return []
    tokens_exp = _expandir_tokens(tokens_base)

    candidatos: list[tuple[float, FichaAyudaBoton]] = []
    for ficha in fichas_rol:
        nombre_norm = normalizar_nombre_boton(ficha.nombre)
        seccion_norm = normalizar_nombre_boton(ficha.seccion)
        resumen_norm = normalizar_nombre_boton(ficha.resumen)
        proposito_norm = normalizar_nombre_boton(ficha.proposito)
        pasos_norm = normalizar_nombre_boton(" ".join(ficha.pasos))
        todo_norm = f"{nombre_norm} {seccion_norm} {resumen_norm} {proposito_norm} {pasos_norm}"

        puntos = 0.0
        for tok in tokens_base:
            if tok in nombre_norm:
                puntos += 3.0
            elif tok in resumen_norm:
                puntos += 2.0
            elif tok in proposito_norm or tok in pasos_norm:
                puntos += 1.2
            elif tok in seccion_norm:
                puntos += 0.8

        for sin in tokens_exp - set(tokens_base):
            if sin in nombre_norm:
                puntos += 1.6
            elif sin in todo_norm:
                puntos += 0.7

        if puntos >= 2.0:
            conf = min(0.96, round(0.45 + (puntos / max(4.0, len(tokens_base) * 3.0)) * 0.5, 3))
            candidatos.append((conf, ficha))

    candidatos.sort(key=lambda x: x[0], reverse=True)
    return [
        GroundingMatch(
            ficha=f,
            score=sc,
            respuesta=formatear_respuesta_grounding(f),
            nombre_boton=f.nombre,
        )
        for sc, f in candidatos[:limite]
    ]


def formatear_respuesta_grounding(ficha: FichaAyudaBoton) -> str:
    """Redacta una respuesta fundamentada con pasos resumidos y citación oficial."""
    lineas = [
        f"📘 **{ficha.nombre}** ({ficha.seccion})",
        f"{ficha.proposito}",
        "",
        "Pasos principales:",
    ]
    for idx, paso in enumerate(ficha.pasos[:4], start=1):
        lineas.append(f"{idx}. {paso}")
    if len(ficha.pasos) > 4:
        lineas.append(f"... y {len(ficha.pasos) - 4} paso(s) más en la ficha completa.")
    if ficha.advertencias:
        lineas.append(f"\n⚠️ {ficha.advertencias[0]}")
    lineas.append(f"\n📚 Fuente: Centro de Ayuda · {ficha.seccion} > {ficha.nombre}")
    return "\n".join(lineas)


__all__ = [
    "GroundingMatch",
    "buscar_fichas_grounding",
    "formatear_respuesta_grounding",
]

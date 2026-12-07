"""Motor determinista de clasificación de intenciones por puntuación y extracción de entidades."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from .intent_registry import SLASH_TO_INTENT
from .intent_rules import (
    CONFIRMACION_NO,
    CONFIRMACION_SI,
    MARCADORES_PROCEDIMIENTO,
    ORDEN_SELECCION,
    PALABRAS_LIMPIAR,
    REGLAS_PONDERADAS,
    SALUDOS,
    TRIGGERS_ESCALAMIENTO_HUMANO,
    TRIGGERS_FRUSTRACION,
    TRIGGERS_SENSIBLES,
)
from .protocols import IntentMatch


def normalizar_texto(texto: str) -> str:
    """Normaliza quitando acentos y convirtiendo a minúsculas limpias."""
    t = unicodedata.normalize("NFD", (texto or "").casefold())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"[a-z0-9]+", t))


def normalizar_codigo_o_termino(texto: str) -> str:
    """Preserva guiones y barras en códigos SKU (ej. `FIL-101`) limpiando signos finales."""
    limpio = re.sub(r"[?¿!¡.,;:]+", " ", (texto or "").strip())
    return " ".join(limpio.split())


def extraer_confirmacion(mensaje: str) -> bool | None:
    """Interpreta respuestas cortas de confirmación (`True`), cancelación (`False`) o `None`."""
    norm = normalizar_texto(mensaje)
    if norm in CONFIRMACION_SI:
        return True
    if norm in CONFIRMACION_NO:
        return False
    return None


def extraer_indice_seleccion(mensaje: str) -> int | None:
    """Devuelve índice base-0 si el usuario refiere a un resultado previo (`'1'`, `'el segundo'`)."""
    return ORDEN_SELECCION.get(normalizar_texto(mensaje))


def extraer_entidades_basicas(mensaje: str) -> dict[str, Any]:
    """Extrae menciones `@usuario` y referencias `#nota_pedido` presentes en el texto."""
    entidades: dict[str, Any] = {}
    notas = re.findall(r"#([A-Za-z0-9_-]{2,40})", mensaje or "")
    if notas:
        entidades["notas_pedido"] = tuple(dict.fromkeys(notas))
    menciones = re.findall(r"@([A-Za-z0-9_.-]{2,32})", mensaje or "")
    if menciones:
        entidades["menciones"] = tuple(dict.fromkeys(menciones))
    return entidades


def extraer_termino_busqueda(mensaje: str) -> str:
    """Extrae el código o descripción a buscar preservando guiones de SKU (ej. `FIL-101`)."""
    limpio = (mensaje or "").strip()
    match_cmd = re.match(r"^/(?:stock|buscar)\s+(.*)$", limpio, re.IGNORECASE)
    if match_cmd:
        return normalizar_codigo_o_termino(match_cmd.group(1))

    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", limpio) if unicodedata.category(c) != "Mn"
    )
    patrones = (
        r"(?i)(?:cuanto\s+stock\s+(?:queda\s+)?(?:hay\s+)?(?:del|de)\b\s*)(.+)",
        r"(?i)(?:hay\s+stock\s+(?:del|de)\b\s*)(.+)",
        r"(?i)(?:ubicacion\s+(?:en\s+estanteria\s+)?(?:del|de)\b\s*)(.+)",
        r"(?i)(?:estanteria\s+(?:(?:del|de)\b\s*)?)(.+)",
        r"(?i)(?:donde\s+esta\s+(?:el\s+|la\s+)?(?:producto\s+|codigo\s+)?)(.+)",
        r"(?i)(?:buscar\s+(?:el\s+)?producto\s+)(.+)",
        r"(?i)(?:consultar\s+stock\s+(?:(?:del|de)\b\s*)?)(.+)",
        r"(?i)(?:stock\s+(?:(?:del|de)\b\s*)?)(.+)",
        r"(?i)(?:buscar\s+)(.+)",
    )
    for pat in patrones:
        m = re.search(pat, sin_tildes)
        if m:
            termino = normalizar_codigo_o_termino(m.group(1))
            if termino:
                return termino

    palabras_a_quitar = {
        "stock",
        "buscar",
        "producto",
        "codigo",
        "cuanto",
        "queda",
        "hay",
        "de",
        "del",
        "el",
        "la",
        "ayuda",
        "con",
        "necesito",
        "ubicacion",
        "estanteria",
    }
    norm = normalizar_texto(limpio)
    return " ".join(t for t in norm.split() if t not in palabras_a_quitar)


def _detectar_escalamiento(normalizado: str) -> str:
    for frase, motivo in (
        *TRIGGERS_ESCALAMIENTO_HUMANO,
        *TRIGGERS_SENSIBLES,
        *TRIGGERS_FRUSTRACION,
    ):
        if frase in normalizado:
            return motivo
    return ""


def _es_consulta_procedimiento(normalizado: str) -> bool:
    if any(m in normalizado for m in MARCADORES_PROCEDIMIENTO):
        return True
    return normalizado.startswith(("como ", "donde ")) and "stock" not in normalizado


def _puntuar_stock(mensaje_limpio: str, normalizado: str, palabras: list[str]) -> float:
    low = mensaje_limpio.casefold()
    if low.startswith(("stock ", "buscar ")):
        return 0.94
    frases_stock = (
        "cuanto stock",
        "stock de",
        "stock del",
        "hay stock",
        "buscar producto",
        "consultar stock",
        "ubicacion de",
        "ubicacion del",
        "estanteria de",
        "estanteria del",
    )
    if any(f in normalizado for f in frases_stock):
        return 0.92
    if len(palabras) >= 2 and palabras[0] in ("stock", "buscar", "ubicacion"):
        return 0.90
    if "stock" in palabras and any(any(ch.isdigit() for ch in p) for p in palabras):
        return 0.88
    return 0.0


class LocalIntentClassifier:
    """Clasificador local 100% determinista con scoring ponderado y extracción de entidades."""

    def classify(self, mensaje: str, rol: str = "") -> IntentMatch:
        _ = rol
        limpio = (mensaje or "").strip()
        normalizado = normalizar_texto(limpio)
        entidades = extraer_entidades_basicas(limpio)

        if not normalizado and not limpio.startswith("/"):
            return IntentMatch(intent="desconocido", confidence=0.0, entities=entidades)

        if limpio.startswith("/"):
            primer_token = limpio.split(maxsplit=1)[0].casefold()
            intencion_cmd = SLASH_TO_INTENT.get(primer_token)
            if intencion_cmd:
                if intencion_cmd == "buscar_stock":
                    termino = extraer_termino_busqueda(limpio)
                    if termino:
                        entidades["termino_stock"] = termino
                elif intencion_cmd == "ayuda_procedimiento":
                    resto = limpio.split(maxsplit=1)[1].strip() if " " in limpio else ""
                    entidades["query_ayuda"] = resto
                return IntentMatch(
                    intent=intencion_cmd,
                    confidence=1.0,
                    entities=entidades,
                    candidates=((intencion_cmd, 1.0),),
                    via_command=True,
                )
            return IntentMatch(intent="desconocido", confidence=0.0, entities=entidades)

        if normalizado in PALABRAS_LIMPIAR:
            return IntentMatch(intent="limpiar", confidence=0.98, entities=entidades)

        low = limpio.casefold()
        if (
            low.startswith(("msg ", "mensaje ", "@"))
            or normalizado in ("mensajes", "chat equipo", "mensajes equipo", "mensajeria", "equipo")
            or any(f in normalizado for f in ("mensaje a", "aviso a", "escribir a", "chat de equipo"))
        ):
            return IntentMatch(intent="chat_equipo", confidence=0.95, entities=entidades)

        motivo_esc = _detectar_escalamiento(normalizado)
        if motivo_esc:
            return IntentMatch(
                intent="escalar_humano",
                confidence=0.94,
                entities=entidades,
                candidates=(("escalar_humano", 0.94),),
                escalation_reason=motivo_esc,
            )

        if normalizado in SALUDOS:
            return IntentMatch(intent="saludo", confidence=0.98, entities=entidades)

        if _es_consulta_procedimiento(normalizado):
            entidades["query_ayuda"] = limpio
            return IntentMatch(
                intent="ayuda_procedimiento",
                confidence=0.89,
                entities=entidades,
                candidates=(("ayuda_procedimiento", 0.89),),
            )

        palabras = normalizado.split()
        palabras_set = set(palabras)
        puntajes: dict[str, float] = {}

        score_stock = _puntuar_stock(limpio, normalizado, palabras)
        if score_stock > 0:
            puntajes["buscar_stock"] = score_stock

        for regla in REGLAS_PONDERADAS:
            score = 0.0
            if normalizado in regla.exactos:
                score = max(score, regla.peso_exacto)
            if any(f in normalizado for f in regla.frases_fuertes):
                score = max(score, regla.peso_frase)
            coincidencias_kw = sum(1 for kw in regla.palabras_clave if kw in palabras_set)
            if coincidencias_kw > 0:
                bonus = min(0.15, (coincidencias_kw - 1) * 0.08)
                score = max(score, regla.peso_palabra + bonus)
            if score > 0:
                puntajes[regla.intent] = max(puntajes.get(regla.intent, 0.0), round(score, 3))

        if "criticos" in puntajes and puntajes["criticos"] >= 0.88 and "buscar_stock" in puntajes:
            if not any(any(ch.isdigit() for ch in p) for p in palabras):
                puntajes["buscar_stock"] = min(puntajes["buscar_stock"], 0.55)

        if not puntajes:
            return IntentMatch(intent="desconocido", confidence=0.0, entities=entidades)

        ordenados = sorted(puntajes.items(), key=lambda kv: kv[1], reverse=True)
        mejor_intent, mejor_score = ordenados[0]

        if mejor_intent == "buscar_stock":
            termino = extraer_termino_busqueda(limpio)
            if termino:
                entidades["termino_stock"] = termino

        if mejor_score < 0.40:
            return IntentMatch(
                intent="desconocido",
                confidence=mejor_score,
                entities=entidades,
                candidates=tuple(ordenados[:3]),
            )

        return IntentMatch(
            intent=mejor_intent,
            confidence=mejor_score,
            entities=entidades,
            candidates=tuple(ordenados[:3]),
        )


DEFAULT_CLASSIFIER = LocalIntentClassifier()


def clasificar_mensaje(mensaje: str, rol: str = "") -> IntentMatch:
    """Atajo funcional sobre el clasificador determinista por defecto."""
    return DEFAULT_CLASSIFIER.classify(mensaje, rol=rol)


__all__ = [
    "DEFAULT_CLASSIFIER",
    "LocalIntentClassifier",
    "clasificar_mensaje",
    "extraer_confirmacion",
    "extraer_entidades_basicas",
    "extraer_indice_seleccion",
    "extraer_termino_busqueda",
    "normalizar_codigo_o_termino",
    "normalizar_texto",
]

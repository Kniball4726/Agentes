"""Repositorio SQLite de analítica conversacional y feedback del chatbot interno."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

from ..core.sanitize_utils import sanitizar_celda_excel
from .protocols import OrderConnectFn

_FEEDBACK_VALIDOS = frozenset({"util", "no_util"})
_MAX_MUESTRA_CHARS = 180

_PATRONES_SECRETOS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\b(bearer\s+[A-Za-z0-9._\-]{8,})"),
    re.compile(r"(?i)\b(sk_[A-Za-z0-9_\-]{8,}|sa_[A-Za-z0-9_\-]{8,})"),
    re.compile(r"(?i)\b(token|password|passwd|clave|secret|api[_-]?key)\s*[:=]\s*\S+"),
)


def sanitizar_muestra_consulta(texto: str) -> str:
    """Sanitiza, redacta posibles secretos y trunca muestras de consultas fallback."""
    limpio = " ".join((texto or "").strip().split())
    if not limpio:
        return ""
    for patron in _PATRONES_SECRETOS:
        limpio = patron.sub("[REDACTADO]", limpio)
    limpio = str(sanitizar_celda_excel(limpio))
    if len(limpio) > _MAX_MUESTRA_CHARS:
        limpio = limpio[: _MAX_MUESTRA_CHARS - 3].rstrip() + "..."
    return limpio


class ChatAnalyticsRepository:
    """Persiste eventos conversacionales del asistente bot y calcula métricas agregadas."""

    def __init__(self, connect_fn: OrderConnectFn) -> None:
        self._connect = connect_fn

    def registrar_evento_chatbot(
        self,
        usuario: str,
        rol: str,
        intencion: str,
        confianza: float,
        resultado: str,
        turnos: int = 1,
        latencia_ms: int = 0,
        consulta_muestra: str = "",
    ) -> int:
        """Registra una interacción del chatbot y devuelve el ID del evento."""
        guardar_muestra = resultado.startswith("fallback_") or resultado == "escalado"
        muestra_limpia = sanitizar_muestra_consulta(consulta_muestra) if guardar_muestra else ""
        conf_val = max(0.0, min(1.0, float(confianza)))
        turnos_val = max(1, int(turnos))
        lat_val = max(0, int(latencia_ms))

        with self._connect() as connection, connection:
            cursor = connection.execute(
                """
                INSERT INTO chat_bot_eventos (
                    usuario, rol, intencion, confianza, resultado,
                    turnos, latencia_ms, feedback, consulta_muestra
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, '', ?)
                """,
                (
                    (usuario or "").strip(),
                    (rol or "desconocido").strip().casefold(),
                    (intencion or "desconocido").strip().casefold(),
                    round(conf_val, 3),
                    (resultado or "resuelto").strip().casefold(),
                    turnos_val,
                    lat_val,
                    muestra_limpia,
                ),
            )
            return int(cursor.lastrowid)

    def actualizar_feedback_chatbot(self, evento_id: int, feedback: str) -> bool:
        """Actualiza la valoración (`util` o `no_util`) de un evento registrado."""
        fb_norm = (feedback or "").strip().casefold()
        if fb_norm not in _FEEDBACK_VALIDOS:
            raise ValueError(f"Valoración de chatbot inválida: {feedback!r}")
        with self._connect() as connection, connection:
            cursor = connection.execute(
                "UPDATE chat_bot_eventos SET feedback = ? WHERE id = ?",
                (fb_norm, int(evento_id)),
            )
            return cursor.rowcount > 0

    def obtener_metricas_chatbot(self, dias: int = 30) -> dict[str, Any]:
        """Calcula indicadores de rendimiento conversacional en la ventana solicitada."""
        dias_val = max(1, int(dias))
        desde_str = (datetime.now() - timedelta(days=dias_val)).strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as connection:
            tot = connection.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN resultado IN ('resuelto', 'grounding_ayuda', 'confirmado', 'confirmacion_pendiente', 'slot_pendiente') THEN 1 ELSE 0 END) AS reconocidos,
                    SUM(CASE WHEN resultado LIKE 'fallback_%' THEN 1 ELSE 0 END) AS fallbacks,
                    SUM(CASE WHEN resultado = 'escalado' THEN 1 ELSE 0 END) AS escalados,
                    SUM(CASE WHEN resultado = 'denegado_sod' THEN 1 ELSE 0 END) AS denegados_sod,
                    SUM(CASE WHEN feedback = 'util' THEN 1 ELSE 0 END) AS fb_util,
                    SUM(CASE WHEN feedback = 'no_util' THEN 1 ELSE 0 END) AS fb_no_util,
                    AVG(latencia_ms) AS latencia_prom
                FROM chat_bot_eventos
                WHERE created_at >= ?
                """,
                (desde_str,),
            ).fetchone()

            filas_rol = connection.execute(
                """
                SELECT
                    rol,
                    COUNT(*) AS total,
                    SUM(CASE WHEN resultado LIKE 'fallback_%' THEN 1 ELSE 0 END) AS fallbacks,
                    SUM(CASE WHEN resultado = 'escalado' THEN 1 ELSE 0 END) AS escalados
                FROM chat_bot_eventos
                WHERE created_at >= ?
                GROUP BY rol
                ORDER BY total DESC
                """,
                (desde_str,),
            ).fetchall()

            filas_intencion = connection.execute(
                """
                SELECT
                    intencion,
                    COUNT(*) AS total,
                    SUM(CASE WHEN resultado = 'escalado' THEN 1 ELSE 0 END) AS escalados
                FROM chat_bot_eventos
                WHERE created_at >= ?
                GROUP BY intencion
                ORDER BY total DESC
                LIMIT 10
                """,
                (desde_str,),
            ).fetchall()

            filas_sin_cobertura = connection.execute(
                """
                SELECT consulta_muestra, COUNT(*) AS veces
                FROM chat_bot_eventos
                WHERE created_at >= ?
                  AND resultado LIKE 'fallback_%'
                  AND consulta_muestra != ''
                GROUP BY consulta_muestra
                ORDER BY veces DESC, MAX(id) DESC
                LIMIT 6
                """,
                (desde_str,),
            ).fetchall()

        total = int(tot["total"] or 0) if tot else 0
        reconocidos = int(tot["reconocidos"] or 0) if tot else 0
        fallbacks = int(tot["fallbacks"] or 0) if tot else 0
        escalados = int(tot["escalados"] or 0) if tot else 0
        denegados = int(tot["denegados_sod"] or 0) if tot else 0
        fb_util = int(tot["fb_util"] or 0) if tot else 0
        fb_no_util = int(tot["fb_no_util"] or 0) if tot else 0
        total_fb = fb_util + fb_no_util

        return {
            "dias": dias_val,
            "total_interacciones": total,
            "reconocidos": reconocidos,
            "fallbacks": fallbacks,
            "escalados": escalados,
            "denegados_sod": denegados,
            "tasa_reconocimiento": round((reconocidos / total) * 100.0, 1) if total else 0.0,
            "tasa_fallback": round((fallbacks / total) * 100.0, 1) if total else 0.0,
            "tasa_escalamiento": round((escalados / total) * 100.0, 1) if total else 0.0,
            "total_feedback": total_fb,
            "feedback_util": fb_util,
            "feedback_no_util": fb_no_util,
            "tasa_utilidad": round((fb_util / total_fb) * 100.0, 1) if total_fb else 0.0,
            "latencia_promedio_ms": round(float(tot["latencia_prom"] or 0.0), 1) if tot else 0.0,
            "fallback_por_rol": [
                {
                    "rol": str(r["rol"]),
                    "total": int(r["total"]),
                    "fallbacks": int(r["fallbacks"] or 0),
                    "escalados": int(r["escalados"] or 0),
                    "tasa_fallback": round((int(r["fallbacks"] or 0) / int(r["total"])) * 100.0, 1)
                    if int(r["total"])
                    else 0.0,
                }
                for r in filas_rol
            ],
            "escalamiento_por_intencion": [
                {
                    "intencion": str(r["intencion"]),
                    "total": int(r["total"]),
                    "escalados": int(r["escalados"] or 0),
                    "tasa_escalamiento": round((int(r["escalados"] or 0) / int(r["total"])) * 100.0, 1)
                    if int(r["total"])
                    else 0.0,
                }
                for r in filas_intencion
            ],
            "top_sin_cobertura": [
                (str(r["consulta_muestra"]), int(r["veces"])) for r in filas_sin_cobertura
            ],
        }


__all__ = ["ChatAnalyticsRepository", "sanitizar_muestra_consulta"]

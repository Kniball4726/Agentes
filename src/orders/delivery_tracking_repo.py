"""Repositorio cohesivo de seguimiento GPS en vivo y carga operativa de cadetes (Feature 028)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from ..core.exceptions import OrderValidationError
from .delivery_helpers import (
    FMT_TS,
    UMBRAL_GPS_DESACTUALIZADO_SEG,
    ahora_dt,
    contar_en_reparto_en_tx,
    normalizar_timestamp_cliente,
)
from .protocols import OrderConnectFn


class DeliveryTrackingRepository:
    """Gestiona la última ubicación GPS conocida y el resumen de carga por cadete."""

    def __init__(self, connect_fn: OrderConnectFn) -> None:
        self._connect = connect_fn

    def actualizar_ubicacion_cadete(
        self,
        *,
        cadete_username: str,
        lat: float,
        lng: float,
        accuracy_m: float | None = None,
        reported_at: str | None = None,
    ) -> dict[str, Any]:
        """Actualiza la última posición GPS del cadete solo si tiene entregas activas."""
        cadete = (cadete_username or "").strip()
        if not (-90.0 <= float(lat) <= 90.0) or not (-180.0 <= float(lng) <= 180.0):
            raise OrderValidationError("Coordenadas GPS fuera de rango válido.")
        ahora = ahora_dt()
        ahora_str = ahora.strftime(FMT_TS)
        ts_reportado, _ = normalizar_timestamp_cliente(reported_at, ahora)

        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            en_reparto = contar_en_reparto_en_tx(connection, cadete)
            if en_reparto <= 0:
                connection.execute(
                    "UPDATE cadete_ubicaciones SET activo = 0, pedidos_en_reparto = 0, updated_at = ? "
                    "WHERE LOWER(username) = LOWER(?)",
                    (ahora_str, cadete),
                )
                return {
                    "ok": True,
                    "activo": False,
                    "motivo": "sin_repartos_activos",
                    "pedidos_en_reparto": 0,
                    "reported_at": ts_reportado,
                }
            connection.execute(
                """
                INSERT INTO cadete_ubicaciones
                    (username, lat, lng, accuracy_m, reported_at, pedidos_en_reparto, activo, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                ON CONFLICT(username) DO UPDATE SET
                    lat = excluded.lat,
                    lng = excluded.lng,
                    accuracy_m = excluded.accuracy_m,
                    reported_at = excluded.reported_at,
                    pedidos_en_reparto = excluded.pedidos_en_reparto,
                    activo = 1,
                    updated_at = excluded.updated_at
                """,
                (cadete, float(lat), float(lng), accuracy_m, ts_reportado, en_reparto, ahora_str),
            )
        return {
            "ok": True,
            "activo": True,
            "motivo": "",
            "pedidos_en_reparto": en_reparto,
            "reported_at": ts_reportado,
        }

    def detener_ubicacion_cadete(self, cadete_username: str) -> dict[str, Any]:
        """Marca como inactivo el seguimiento GPS del cadete (pausa o logout)."""
        ahora_str = ahora_dt().strftime(FMT_TS)
        with self._connect() as connection, connection:
            connection.execute(
                "UPDATE cadete_ubicaciones SET activo = 0, updated_at = ? WHERE LOWER(username) = LOWER(?)",
                (ahora_str, (cadete_username or "").strip()),
            )
        return {"ok": True, "activo": False}

    def obtener_estado_gps_cadete(self, cadete_username: str) -> dict[str, Any]:
        """Devuelve si el cadete tiene seguimiento GPS activo y su última marca temporal."""
        with self._connect() as connection:
            row = connection.execute(
                "SELECT activo, reported_at FROM cadete_ubicaciones WHERE LOWER(username) = LOWER(?)",
                ((cadete_username or "").strip(),),
            ).fetchone()
        if row is None:
            return {"activo": False, "reported_at": ""}
        return {"activo": bool(row["activo"]), "reported_at": str(row["reported_at"] or "")}

    def listar_ubicaciones_cadetes_activos(
        self,
        umbral_desactualizado_seg: int = UMBRAL_GPS_DESACTUALIZADO_SEG,
    ) -> list[dict[str, Any]]:
        """Devuelve únicamente cadetes con seguimiento activo y reparto en curso."""
        ahora = ahora_dt()
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT u.username, u.lat, u.lng, u.accuracy_m, u.reported_at,
                       (
                           SELECT COUNT(*) FROM pedido_asignaciones_reparto a
                           WHERE LOWER(a.cadete_username) = LOWER(u.username)
                             AND a.estado_asignacion = 'aceptado'
                       ) AS pedidos_en_reparto
                FROM cadete_ubicaciones u
                WHERE u.activo = 1
                ORDER BY u.updated_at DESC
                """
            ).fetchall()

        resultado: list[dict[str, Any]] = []
        for r in rows:
            en_rep = int(r["pedidos_en_reparto"] or 0)
            if en_rep <= 0:
                continue
            rep_at = str(r["reported_at"] or "")
            frescura = "desactualizada"
            try:
                dt = datetime.strptime(rep_at, FMT_TS)
                if (ahora - dt).total_seconds() <= umbral_desactualizado_seg:
                    frescura = "en_vivo"
            except ValueError:
                frescura = "desactualizada"
            resultado.append(
                {
                    "username": str(r["username"]),
                    "lat": float(r["lat"]),
                    "lng": float(r["lng"]),
                    "accuracy_m": float(r["accuracy_m"]) if r["accuracy_m"] is not None else None,
                    "reported_at": rep_at,
                    "pedidos_en_reparto": en_rep,
                    "frescura": frescura,
                }
            )
        return resultado

    def obtener_resumen_carga_cadetes(self) -> dict[str, dict[str, Any]]:
        """Agrupa conteos de asignaciones y estado GPS por cadete (clave en minúsculas)."""
        hoy_prefijo = ahora_dt().strftime("%Y-%m-%d")
        resumen: dict[str, dict[str, Any]] = {}
        with self._connect() as connection:
            rows_asig = connection.execute(
                """
                SELECT LOWER(cadete_username) AS cad_key,
                       SUM(CASE WHEN estado_asignacion = 'pendiente_aceptacion' THEN 1 ELSE 0 END) AS pendientes,
                       SUM(CASE WHEN estado_asignacion = 'aceptado' THEN 1 ELSE 0 END) AS en_reparto,
                       SUM(CASE WHEN estado_asignacion = 'entregado' AND entregado_at LIKE ? THEN 1 ELSE 0 END) AS entregados_hoy
                FROM pedido_asignaciones_reparto
                GROUP BY LOWER(cadete_username)
                """,
                (f"{hoy_prefijo}%",),
            ).fetchall()
            for r in rows_asig:
                resumen[str(r["cad_key"])] = {
                    "pendientes_aceptacion": int(r["pendientes"] or 0),
                    "en_reparto": int(r["en_reparto"] or 0),
                    "entregados_hoy": int(r["entregados_hoy"] or 0),
                    "gps_activo": False,
                    "ultima_ubicacion_at": "",
                }
            rows_gps = connection.execute(
                "SELECT LOWER(username) AS cad_key, activo, reported_at FROM cadete_ubicaciones"
            ).fetchall()
            for r in rows_gps:
                key = str(r["cad_key"])
                entry = resumen.setdefault(
                    key,
                    {
                        "pendientes_aceptacion": 0,
                        "en_reparto": 0,
                        "entregados_hoy": 0,
                        "gps_activo": False,
                        "ultima_ubicacion_at": "",
                    },
                )
                entry["gps_activo"] = bool(r["activo"]) and entry["en_reparto"] > 0
                entry["ultima_ubicacion_at"] = str(r["reported_at"] or "")
        return resumen

"""Repositorio y validadores de geolocalización y mapa de clientes (SQLite v12)."""

from __future__ import annotations

from datetime import UTC, datetime
import math
import sqlite3

from .models import Cliente
from .protocols import AuditLogFn, OrderConnectFn

COLS_CLIENTE = (
    "id, nombre, activo, created_at, codigo, direccion, "
    "lat, lng, direccion_normalizada, geocode_estado, geocode_fuente, geocoded_at"
)
SQL_RESET_GEO = (
    "lat = NULL, lng = NULL, direccion_normalizada = '', "
    "geocode_estado = 'pendiente', geocode_fuente = '', geocoded_at = ''"
)

ESTADOS_GEOCODE_VALIDOS = frozenset({"pendiente", "ok", "sin_resultados", "error", "manual"})
FILTROS_MAPA_VALIDOS = frozenset({"todos", "turno", "despacho"})


def validar_coordenadas_geograficas(lat: float, lng: float) -> tuple[float, float]:
    """Valida que (lat, lng) sean finitas, estén en rango geográfico y no sean (0, 0)."""
    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (TypeError, ValueError) as exc:
        raise ValueError("Las coordenadas deben ser valores numéricos válidos.") from exc

    if not (math.isfinite(lat_f) and math.isfinite(lng_f)):
        raise ValueError("Las coordenadas no pueden ser NaN ni infinitas.")
    if not (-90.0 <= lat_f <= 90.0):
        raise ValueError("La latitud debe estar entre -90 y 90 grados.")
    if not (-180.0 <= lng_f <= 180.0):
        raise ValueError("La longitud debe estar entre -180 y 180 grados.")
    if abs(lat_f) < 1e-6 and abs(lng_f) < 1e-6:
        raise ValueError("Las coordenadas (0, 0) no corresponden a una dirección válida.")
    return (round(lat_f, 7), round(lng_f, 7))


def escapar_like(texto: str) -> str:
    """Escapa comodines SQL LIKE usando barra invertida."""
    return texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def map_cliente(row: sqlite3.Row) -> Cliente:
    """Mapea una fila SQLite de `clientes` al dataclass inmutable `Cliente`."""
    keys = row.keys()
    lat_val = row["lat"] if "lat" in keys else None
    lng_val = row["lng"] if "lng" in keys else None
    return Cliente(
        id=row["id"],
        nombre=row["nombre"],
        activo=bool(row["activo"]),
        created_at=row["created_at"],
        codigo=row["codigo"] or "",
        direccion=row["direccion"] or "",
        lat=float(lat_val) if lat_val is not None else None,
        lng=float(lng_val) if lng_val is not None else None,
        direccion_normalizada=(row["direccion_normalizada"] or "") if "direccion_normalizada" in keys else "",
        geocode_estado=(row["geocode_estado"] or "pendiente") if "geocode_estado" in keys else "pendiente",
        geocode_fuente=(row["geocode_fuente"] or "") if "geocode_fuente" in keys else "",
        geocoded_at=(row["geocoded_at"] or "") if "geocoded_at" in keys else "",
    )


def ahora_utc_iso() -> str:
    """Retorna marca temporal UTC compacta ISO-8601."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class ClientGeoRepository:
    """Repositorio especializado en caché de coordenadas y consultas del Mapa de Clientes."""

    def __init__(self, connect_fn: OrderConnectFn, audit_fn: AuditLogFn) -> None:
        self._connect = connect_fn
        self._audit = audit_fn

    def actualizar_geolocalizacion_cliente(
        self,
        cliente_id: int,
        *,
        lat: float | None,
        lng: float | None,
        direccion_normalizada: str = "",
        geocode_estado: str = "ok",
        geocode_fuente: str = "nominatim",
        geocoded_at: str = "",
    ) -> Cliente:
        """Persiste el resultado de geocodificación en caché SQLite para un cliente."""
        if geocode_estado not in ESTADOS_GEOCODE_VALIDOS:
            raise ValueError(f"Estado de geocodificación inválido: '{geocode_estado}'.")

        lat_val: float | None = None
        lng_val: float | None = None
        if lat is not None or lng is not None:
            if lat is None or lng is None:
                raise ValueError("Debe proporcionar tanto latitud como longitud.")
            lat_val, lng_val = validar_coordenadas_geograficas(lat, lng)

        ts = (geocoded_at or "").strip() or ahora_utc_iso()
        dir_norm = (direccion_normalizada or "").strip()[:300]
        fuente = (geocode_fuente or "").strip()[:60]

        with self._connect() as connection:
            actual = connection.execute(
                "SELECT id FROM clientes WHERE id = ?",
                (cliente_id,),
            ).fetchone()
            if not actual:
                raise ValueError(f"No se encontró el cliente con ID {cliente_id}.")
            with connection:
                connection.execute(
                    """
                    UPDATE clientes
                    SET lat = ?,
                        lng = ?,
                        direccion_normalizada = ?,
                        geocode_estado = ?,
                        geocode_fuente = ?,
                        geocoded_at = ?
                    WHERE id = ?
                    """,
                    (lat_val, lng_val, dir_norm, geocode_estado, fuente, ts, cliente_id),
                )
            row = connection.execute(
                f"SELECT {COLS_CLIENTE} FROM clientes WHERE id = ?",
                (cliente_id,),
            ).fetchone()
        return map_cliente(row)

    def fijar_coordenadas_manuales_cliente(
        self,
        cliente_id: int,
        lat: float,
        lng: float,
        *,
        usuario: str = "Sistema",
        direccion_normalizada: str = "",
    ) -> Cliente:
        """Establece coordenadas manuales validadas y registra auditoría `CLIENTE_UBICACION_MANUAL`."""
        lat_ok, lng_ok = validar_coordenadas_geograficas(lat, lng)
        cliente = self.actualizar_geolocalizacion_cliente(
            cliente_id,
            lat=lat_ok,
            lng=lng_ok,
            direccion_normalizada=direccion_normalizada,
            geocode_estado="manual",
            geocode_fuente="manual",
        )
        self._audit(
            usuario,
            "CLIENTE_UBICACION_MANUAL",
            f"Cliente ID {cliente_id} ('{cliente.nombre}') ubicado manualmente en ({lat_ok:.6f}, {lng_ok:.6f})",
        )
        return cliente

    def listar_clientes_pendientes_geocodificacion(
        self,
        limite: int = 25,
        *,
        incluir_errores: bool = False,
    ) -> list[Cliente]:
        """Retorna clientes activos con dirección cargada pendientes de geocodificación."""
        limite_seguro = max(1, min(int(limite), 25))
        estados = ("pendiente", "error") if incluir_errores else ("pendiente",)
        placeholders = ", ".join("?" for _ in estados)
        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT {COLS_CLIENTE}
                FROM clientes
                WHERE activo = 1
                  AND TRIM(COALESCE(direccion, '')) != ''
                  AND geocode_estado IN ({placeholders})
                ORDER BY id ASC
                LIMIT ?
                """,
                (*estados, limite_seguro),
            ).fetchall()
        return [map_cliente(r) for r in rows]

    def contar_estados_geocodificacion_clientes(self) -> dict[str, int]:
        """Retorna resumen de estados de geolocalización sobre clientes activos."""
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN lat IS NOT NULL AND lng IS NOT NULL AND geocode_estado IN ('ok', 'manual') THEN 1 ELSE 0 END) AS ubicados,
                    SUM(CASE WHEN TRIM(COALESCE(direccion, '')) = '' THEN 1 ELSE 0 END) AS sin_direccion,
                    SUM(CASE WHEN TRIM(COALESCE(direccion, '')) != '' AND geocode_estado = 'pendiente' THEN 1 ELSE 0 END) AS pendientes,
                    SUM(CASE WHEN TRIM(COALESCE(direccion, '')) != '' AND geocode_estado = 'sin_resultados' THEN 1 ELSE 0 END) AS sin_resultados,
                    SUM(CASE WHEN TRIM(COALESCE(direccion, '')) != '' AND geocode_estado = 'error' THEN 1 ELSE 0 END) AS error,
                    SUM(CASE WHEN lat IS NOT NULL AND lng IS NOT NULL AND geocode_estado = 'manual' THEN 1 ELSE 0 END) AS manual
                FROM clientes
                WHERE activo = 1
                """
            ).fetchone()
        return {
            "total": int(row["total"] or 0),
            "ubicados": int(row["ubicados"] or 0),
            "sin_direccion": int(row["sin_direccion"] or 0),
            "pendientes": int(row["pendientes"] or 0),
            "sin_resultados": int(row["sin_resultados"] or 0),
            "error": int(row["error"] or 0),
            "manual": int(row["manual"] or 0),
        }

    def listar_clientes_para_mapa(
        self,
        filtro: str = "todos",
        busqueda: str = "",
    ) -> list[dict[str, object]]:
        """Retorna clientes activos enriquecidos con conteo de pedidos del turno y listos para despacho."""
        filtro_norm = (filtro or "todos").strip().lower()
        if filtro_norm not in FILTROS_MAPA_VALIDOS:
            raise ValueError(f"Filtro de mapa inválido: '{filtro}'. Use todos, turno o despacho.")

        q = (busqueda or "").strip()
        condiciones = ["c.activo = 1"]
        params: list[object] = []

        if q:
            patron = f"%{escapar_like(q)}%"
            condiciones.append(
                "("
                "c.nombre LIKE ? ESCAPE '\\' COLLATE NOCASE "
                "OR c.codigo LIKE ? ESCAPE '\\' "
                "OR c.direccion LIKE ? ESCAPE '\\' COLLATE NOCASE "
                "OR c.direccion_normalizada LIKE ? ESCAPE '\\' COLLATE NOCASE"
                ")"
            )
            params.extend([patron, patron, patron, patron])

        having_clause = ""
        if filtro_norm == "turno":
            having_clause = "HAVING pedidos_turno > 0"
        elif filtro_norm == "despacho":
            having_clause = "HAVING pedidos_listos_despacho > 0"

        where_sql = " AND ".join(condiciones)
        sql = f"""
            SELECT
                c.id,
                c.nombre,
                c.codigo,
                c.direccion,
                c.direccion_normalizada,
                c.lat,
                c.lng,
                c.geocode_estado,
                c.geocode_fuente,
                c.geocoded_at,
                COALESCE(SUM(CASE WHEN p.estado = 'descontado' AND p.cierre_id IS NULL THEN 1 ELSE 0 END), 0) AS pedidos_turno,
                COALESCE(SUM(CASE WHEN p.estado = 'descontado' AND p.estado_despacho = 'armado' THEN 1 ELSE 0 END), 0) AS pedidos_listos_despacho
            FROM clientes c
            LEFT JOIN pedidos p ON p.cliente = c.nombre COLLATE NOCASE
            WHERE {where_sql}
            GROUP BY c.id
            {having_clause}
            ORDER BY pedidos_listos_despacho DESC, pedidos_turno DESC, c.nombre COLLATE NOCASE ASC
        """
        with self._connect() as connection:
            rows = connection.execute(sql, tuple(params)).fetchall()

        return [
            {
                "id": int(r["id"]),
                "nombre": r["nombre"],
                "codigo": r["codigo"] or "",
                "direccion": r["direccion"] or "",
                "direccion_normalizada": r["direccion_normalizada"] or "",
                "lat": float(r["lat"]) if r["lat"] is not None else None,
                "lng": float(r["lng"]) if r["lng"] is not None else None,
                "geocode_estado": r["geocode_estado"] or "pendiente",
                "geocode_fuente": r["geocode_fuente"] or "",
                "geocoded_at": r["geocoded_at"] or "",
                "pedidos_turno": int(r["pedidos_turno"] or 0),
                "pedidos_listos_despacho": int(r["pedidos_listos_despacho"] or 0),
            }
            for r in rows
        ]

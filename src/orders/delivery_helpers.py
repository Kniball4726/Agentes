"""Helpers puros y utilidades transaccionales compartidas para reparto con cadete (Feature 028)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from ..integrations.osm_routing_service import haversine_km

ESTADOS_ASIGNACION_REPARTO: tuple[str, ...] = (
    "pendiente_aceptacion",
    "aceptado",
    "entregado",
)
UMBRAL_GPS_DESACTUALIZADO_SEG = 180
MAX_ADELANTO_RELOJ_SEG = 300
UMBRAL_SYNC_TARDIA_SEG = 300
FMT_TS = "%Y-%m-%d %H:%M:%S"


def ahora_dt() -> datetime:
    """Devuelve la fecha/hora local truncada a segundos."""
    return datetime.now().replace(microsecond=0)


def normalizar_timestamp_cliente(
    valor_raw: str | None,
    ahora: datetime,
) -> tuple[str, bool]:
    """Valida marca temporal del móvil y detecta sincronización tardía (> 5 min).

    Si falta, es inválida, supera +5 min en el futuro o es >30 días antigua, usa `ahora`.
    """
    limpio = (valor_raw or "").strip()
    if not limpio:
        return ahora.strftime(FMT_TS), False
    normalizado = limpio.replace("T", " ").rstrip("Z")
    if "." in normalizado:
        normalizado = normalizado.split(".", 1)[0]
    if "+" in normalizado[10:]:
        normalizado = normalizado.split("+", 1)[0].strip()
    try:
        dt = datetime.strptime(normalizado, FMT_TS)
    except ValueError:
        return ahora.strftime(FMT_TS), False
    if dt > ahora + timedelta(seconds=MAX_ADELANTO_RELOJ_SEG):
        return ahora.strftime(FMT_TS), False
    if dt < ahora - timedelta(days=30):
        return ahora.strftime(FMT_TS), False
    es_tardia = (ahora - dt).total_seconds() > UMBRAL_SYNC_TARDIA_SEG
    return dt.strftime(FMT_TS), es_tardia


def calcular_distancia_opcional(
    deposito_coords: tuple[float, float] | None,
    lat: Any,
    lng: Any,
) -> float | None:
    if deposito_coords is None or lat is None or lng is None:
        return None
    try:
        return round(haversine_km(deposito_coords[0], deposito_coords[1], float(lat), float(lng)), 2)
    except (TypeError, ValueError):
        return None


def row_a_item_asignacion(
    row: Any,
    deposito_coords: tuple[float, float] | None = None,
) -> dict[str, Any]:
    claves = set(row.keys()) if hasattr(row, "keys") else set()
    lat_val = row["lat"]
    lng_val = row["lng"]
    tiene_coords = lat_val is not None and lng_val is not None
    dist_entrega = row["entrega_distancia_m"] if "entrega_distancia_m" in claves else None
    return {
        "pedido_id": int(row["pedido_id"]),
        "nota_pedido": str(row["nota_pedido"] or ""),
        "cliente": str(row["cliente"] or ""),
        "direccion": str(row["direccion"] or ""),
        "logistica": str(row["logistica"] or "") if "logistica" in claves else "",
        "bultos": int(row["bultos"] or 1),
        "cadete_username": str(row["cadete_username"] or ""),
        "asignado_por": str(row["asignado_por"] or ""),
        "nota": str(row["nota"] or ""),
        "estado_asignacion": str(row["estado_asignacion"] or "pendiente_aceptacion"),
        "estado_despacho": str(row["estado_despacho"] or "armado"),
        "lat": float(lat_val) if tiene_coords else None,
        "lng": float(lng_val) if tiene_coords else None,
        "tiene_coordenadas": tiene_coords,
        "distancia_km": calcular_distancia_opcional(deposito_coords, lat_val, lng_val),
        "asignado_at": str(row["asignado_at"] or ""),
        "aceptado_at": str(row["aceptado_at"] or ""),
        "entregado_at": str(row["entregado_at"] or ""),
        "entrega_distancia_m": float(dist_entrega) if dist_entrega is not None else None,
        "entrega_geofence_estado": (
            str(row["entrega_geofence_estado"] or "") if "entrega_geofence_estado" in claves else ""
        ),
        "entrega_excepcion_motivo": (
            str(row["entrega_excepcion_motivo"] or "") if "entrega_excepcion_motivo" in claves else ""
        ),
    }


def existe_tx_procesada(connection: Any, tx_id: str) -> bool:
    return (
        connection.execute(
            "SELECT 1 FROM transacciones_procesadas WHERE tx_id = ? LIMIT 1",
            (tx_id,),
        ).fetchone()
        is not None
    )


def registrar_tx_procesada(connection: Any, tx_id: str, accion: str, detalle: str) -> None:
    connection.execute(
        "INSERT OR IGNORE INTO transacciones_procesadas (tx_id, accion, detalle) VALUES (?, ?, ?)",
        (tx_id, accion, detalle[:300]),
    )


def contar_en_reparto_en_tx(connection: Any, cadete_username: str) -> int:
    row = connection.execute(
        """
        SELECT COUNT(*) FROM pedido_asignaciones_reparto
        WHERE LOWER(cadete_username) = LOWER(?) AND estado_asignacion = 'aceptado'
        """,
        (cadete_username,),
    ).fetchone()
    return int(row[0]) if row else 0


def sincronizar_conteo_gps_en_tx(connection: Any, cadete_username: str, ahora_str: str) -> None:
    restantes = contar_en_reparto_en_tx(connection, cadete_username)
    connection.execute(
        """
        UPDATE cadete_ubicaciones
        SET pedidos_en_reparto = ?,
            activo = CASE WHEN ? <= 0 THEN 0 ELSE activo END,
            updated_at = ?
        WHERE LOWER(username) = LOWER(?)
        """,
        (restantes, restantes, ahora_str, cadete_username),
    )

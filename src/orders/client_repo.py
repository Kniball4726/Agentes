"""Repositorio y operaciones de gestión y geolocalización de clientes comerciales."""

from __future__ import annotations

from datetime import UTC, datetime
import math
import sqlite3

from .models import Cliente
from .protocols import AuditLogFn, OrderConnectFn

_COLS_CLIENTE = (
    "id, nombre, activo, created_at, codigo, direccion, "
    "lat, lng, direccion_normalizada, geocode_estado, geocode_fuente, geocoded_at"
)
_SQL_RESET_GEO = (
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


def _normalizar_direccion_comparacion(direccion: str) -> str:
    """Normaliza espacios y mayúsculas para detectar cambios reales de dirección."""
    return " ".join((direccion or "").strip().lower().split())


def _escapar_like(texto: str) -> str:
    """Escapa comodines SQL LIKE usando barra invertida."""
    return texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _map_cliente(row: sqlite3.Row) -> Cliente:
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


def _ahora_utc_iso() -> str:
    """Retorna marca temporal UTC compacta ISO-8601."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class ClientRepository:
    """Repositorio que proporciona operaciones CRUD y geolocalización para Cliente."""

    def __init__(self, connect_fn: OrderConnectFn, audit_fn: AuditLogFn) -> None:
        self._connect = connect_fn
        self._audit = audit_fn

    def listar_clientes(self) -> list[Cliente]:
        """Retorna todos los clientes activos ordenados alfabéticamente."""
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT {_COLS_CLIENTE} FROM clientes WHERE activo = 1 ORDER BY nombre COLLATE NOCASE"
            ).fetchall()
        return [_map_cliente(r) for r in rows]

    def listar_nombres_clientes(self) -> list[str]:
        """Retorna los nombres de todos los clientes activos."""
        return [c.nombre for c in self.listar_clientes()]

    def obtener_cliente_por_id(self, cliente_id: int) -> Cliente | None:
        """Retorna un cliente por su ID o None si no existe."""
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT {_COLS_CLIENTE} FROM clientes WHERE id = ?",
                (cliente_id,),
            ).fetchone()
        return _map_cliente(row) if row else None

    def buscar_clientes(self, query: str = "") -> list[Cliente]:
        """Busca clientes activos filtrando por nombre, código o dirección."""
        q = (query or "").strip()
        if not q:
            return self.listar_clientes()
        patron = f"%{_escapar_like(q)}%"
        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT {_COLS_CLIENTE}
                FROM clientes
                WHERE activo = 1 AND (
                    nombre LIKE ? ESCAPE '\\' COLLATE NOCASE
                    OR codigo LIKE ? ESCAPE '\\'
                    OR direccion LIKE ? ESCAPE '\\' COLLATE NOCASE
                )
                ORDER BY nombre COLLATE NOCASE
                """,
                (patron, patron, patron),
            ).fetchall()
        return [_map_cliente(r) for r in rows]

    def crear_cliente(
        self,
        nombre: str,
        usuario: str = "Sistema",
        codigo: str = "",
        direccion: str = "",
    ) -> Cliente:
        """Crea un nuevo cliente o reactiva uno inactivo existente."""
        nombre = nombre.strip()
        codigo = codigo.strip()
        direccion = direccion.strip()
        if not nombre:
            raise ValueError("El nombre del cliente no puede estar vacío.")
        if len(nombre) > 120:
            raise ValueError("El nombre del cliente no puede superar los 120 caracteres.")

        with self._connect() as connection:
            existente = connection.execute(
                f"SELECT {_COLS_CLIENTE} FROM clientes WHERE nombre = ? COLLATE NOCASE",
                (nombre,),
            ).fetchone()

        if existente:
            if existente["activo"] == 1:
                raise ValueError(f"El cliente '{nombre}' ya existe.")
            dir_nueva = direccion or (existente["direccion"] or "")
            cambio_dir = _normalizar_direccion_comparacion(dir_nueva) != _normalizar_direccion_comparacion(
                existente["direccion"] or ""
            )
            with self._connect() as connection, connection:
                set_geo = f", {_SQL_RESET_GEO}" if cambio_dir else ""
                connection.execute(
                    f"UPDATE clientes SET activo = 1, nombre = ?, codigo = COALESCE(NULLIF(?, ''), codigo), direccion = ?{set_geo} WHERE id = ?",
                    (nombre, codigo, dir_nueva, existente["id"]),
                )
                row = connection.execute(
                    f"SELECT {_COLS_CLIENTE} FROM clientes WHERE id = ?",
                    (existente["id"],),
                ).fetchone()
            self._audit(usuario, "REACTIVAR_CLIENTE", f"Reactivación de cliente '{nombre}'")
            return _map_cliente(row)

        try:
            with self._connect() as connection, connection:
                cursor = connection.execute(
                    "INSERT INTO clientes (nombre, activo, codigo, direccion) VALUES (?, 1, ?, ?)",
                    (nombre, codigo, direccion),
                )
                row = connection.execute(
                    f"SELECT {_COLS_CLIENTE} FROM clientes WHERE id = ?",
                    (cursor.lastrowid,),
                ).fetchone()
        except sqlite3.IntegrityError as error:
            raise ValueError(f"El cliente '{nombre}' ya existe.") from error
        cliente_nuevo = _map_cliente(row)
        self._audit(usuario, "CREAR_CLIENTE", f"Alta de cliente '{nombre}' (código: '{codigo}')")
        return cliente_nuevo

    def registrar_cliente(
        self,
        nombre: str,
        usuario: str = "Sistema",
        codigo: str = "",
        direccion: str = "",
    ) -> Cliente:
        """Alias compatible para crear o asegurar la existencia de un cliente."""
        return self.crear_cliente(nombre, usuario=usuario, codigo=codigo, direccion=direccion)

    def obtener_o_crear_cliente(
        self,
        nombre: str,
        codigo: str = "",
        direccion: str = "",
        usuario: str = "Sistema",
    ) -> Cliente:
        """Busca un cliente por nombre; si no existe, lo crea. Si existe y faltan código o dirección, los completa."""
        nombre = nombre.strip()
        codigo = codigo.strip()
        direccion = direccion.strip()
        if not nombre:
            raise ValueError("El nombre del cliente no puede estar vacío.")

        with self._connect() as connection:
            existente = connection.execute(
                f"SELECT {_COLS_CLIENTE} FROM clientes WHERE nombre = ? COLLATE NOCASE",
                (nombre,),
            ).fetchone()
            if not existente and codigo:
                existente = connection.execute(
                    f"SELECT {_COLS_CLIENTE} FROM clientes WHERE codigo = ? AND codigo != ''",
                    (codigo,),
                ).fetchone()

        if existente:
            c_id = existente["id"]
            c_activo = bool(existente["activo"])
            c_cod = existente["codigo"] or ""
            c_dir = existente["direccion"] or ""
            update_needed = False
            cambio_dir = False
            if not c_activo:
                update_needed = True
            if codigo and not c_cod:
                c_cod = codigo
                update_needed = True
            if direccion and not c_dir:
                c_dir = direccion
                update_needed = True
                cambio_dir = True

            if update_needed:
                set_geo = f", {_SQL_RESET_GEO}" if cambio_dir else ""
                with self._connect() as connection, connection:
                    connection.execute(
                        f"UPDATE clientes SET activo = 1, codigo = ?, direccion = ?{set_geo} WHERE id = ?",
                        (c_cod, c_dir, c_id),
                    )
                    row = connection.execute(
                        f"SELECT {_COLS_CLIENTE} FROM clientes WHERE id = ?",
                        (c_id,),
                    ).fetchone()
                return _map_cliente(row)
            return _map_cliente(existente)

        return self.crear_cliente(nombre, usuario=usuario, codigo=codigo, direccion=direccion)

    def actualizar_cliente(
        self,
        cliente_id: int,
        nuevo_nombre: str,
        actualizar_pedidos: bool = True,
        usuario: str = "Sistema",
        codigo: str | None = None,
        direccion: str | None = None,
    ) -> Cliente:
        """Actualiza nombre, código y dirección; invalida coordenadas en caché si cambia la dirección."""
        nuevo_nombre = nuevo_nombre.strip()
        if not nuevo_nombre:
            raise ValueError("El nombre del cliente no puede estar vacío.")
        if len(nuevo_nombre) > 120:
            raise ValueError("El nombre del cliente no puede superar los 120 caracteres.")

        with self._connect() as connection:
            actual = connection.execute(
                f"SELECT {_COLS_CLIENTE} FROM clientes WHERE id = ?",
                (cliente_id,),
            ).fetchone()
            if not actual:
                raise ValueError(f"No se encontró el cliente con ID {cliente_id}.")

            nombre_anterior = actual["nombre"]
            if nombre_anterior.strip().lower() != nuevo_nombre.lower():
                existente = connection.execute(
                    "SELECT id FROM clientes WHERE nombre = ? COLLATE NOCASE AND id != ?",
                    (nuevo_nombre, cliente_id),
                ).fetchone()
                if existente:
                    raise ValueError(f"Ya existe otro cliente con el nombre '{nuevo_nombre}'.")

            nuevo_codigo = actual["codigo"] if codigo is None else codigo.strip()
            nueva_direccion = actual["direccion"] if direccion is None else direccion.strip()
            cambio_direccion = _normalizar_direccion_comparacion(
                actual["direccion"] or ""
            ) != _normalizar_direccion_comparacion(nueva_direccion)

            with connection:
                set_geo = f", {_SQL_RESET_GEO}" if cambio_direccion else ""
                connection.execute(
                    f"UPDATE clientes SET nombre = ?, codigo = ?, direccion = ?{set_geo} WHERE id = ?",
                    (nuevo_nombre, nuevo_codigo, nueva_direccion, cliente_id),
                )
                if actualizar_pedidos and nombre_anterior != nuevo_nombre:
                    connection.execute(
                        "UPDATE pedidos SET cliente = ? WHERE cliente = ? COLLATE NOCASE",
                        (nuevo_nombre, nombre_anterior),
                    )
            row = connection.execute(
                f"SELECT {_COLS_CLIENTE} FROM clientes WHERE id = ?",
                (cliente_id,),
            ).fetchone()

        self._audit(
            usuario,
            "ACTUALIZAR_CLIENTE",
            f"Cliente ID {cliente_id} actualizado ('{nombre_anterior}' -> '{nuevo_nombre}', cod: '{nuevo_codigo}')",
        )
        return _map_cliente(row)

    def eliminar_cliente(self, cliente_id: int, usuario: str = "Sistema") -> None:
        """Da de baja lógica a un cliente desactivándolo."""
        with self._connect() as connection:
            actual = connection.execute(
                "SELECT id, nombre FROM clientes WHERE id = ?",
                (cliente_id,),
            ).fetchone()
            if not actual:
                raise ValueError(f"No se encontró el cliente con ID {cliente_id}.")

            with connection:
                connection.execute(
                    "UPDATE clientes SET activo = 0 WHERE id = ?",
                    (cliente_id,),
                )

        self._audit(
            usuario,
            "ELIMINAR_CLIENTE",
            f"Cliente ID {cliente_id} ('{actual['nombre']}') desactivado",
        )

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

        ts = (geocoded_at or "").strip() or _ahora_utc_iso()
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
                f"SELECT {_COLS_CLIENTE} FROM clientes WHERE id = ?",
                (cliente_id,),
            ).fetchone()
        return _map_cliente(row)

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
                SELECT {_COLS_CLIENTE}
                FROM clientes
                WHERE activo = 1
                  AND TRIM(COALESCE(direccion, '')) != ''
                  AND geocode_estado IN ({placeholders})
                ORDER BY id ASC
                LIMIT ?
                """,
                (*estados, limite_seguro),
            ).fetchall()
        return [_map_cliente(r) for r in rows]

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
            patron = f"%{_escapar_like(q)}%"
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

        resultado: list[dict[str, object]] = []
        for r in rows:
            resultado.append(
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
            )
        return resultado

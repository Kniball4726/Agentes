"""Repositorio CRUD de clientes comerciales (delegando geolocalización en ClientGeoRepository)."""

from __future__ import annotations

import sqlite3

from .client_geo_repo import (
    COLS_CLIENTE,
    ESTADOS_GEOCODE_VALIDOS,
    FILTROS_MAPA_VALIDOS,
    SQL_RESET_GEO,
    ClientGeoRepository,
    escapar_like,
    map_cliente,
    validar_coordenadas_geograficas,
)
from .models import Cliente
from .protocols import AuditLogFn, OrderConnectFn


def _normalizar_direccion_comparacion(direccion: str) -> str:
    """Normaliza espacios y mayúsculas para detectar cambios reales de dirección."""
    return " ".join((direccion or "").strip().lower().split())


class ClientRepository:
    """Repositorio CRUD para la entidad Cliente con invalidación automática de caché geo."""

    def __init__(self, connect_fn: OrderConnectFn, audit_fn: AuditLogFn) -> None:
        self._connect = connect_fn
        self._audit = audit_fn
        self._geo = ClientGeoRepository(connect_fn, audit_fn)

    def listar_clientes(self) -> list[Cliente]:
        """Retorna todos los clientes activos ordenados alfabéticamente."""
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT {COLS_CLIENTE} FROM clientes WHERE activo = 1 ORDER BY nombre COLLATE NOCASE"
            ).fetchall()
        return [map_cliente(r) for r in rows]

    def listar_nombres_clientes(self) -> list[str]:
        """Retorna los nombres de todos los clientes activos."""
        return [c.nombre for c in self.listar_clientes()]

    def obtener_cliente_por_id(self, cliente_id: int) -> Cliente | None:
        """Retorna un cliente por su ID o None si no existe."""
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT {COLS_CLIENTE} FROM clientes WHERE id = ?",
                (cliente_id,),
            ).fetchone()
        return map_cliente(row) if row else None

    def buscar_clientes(self, query: str = "") -> list[Cliente]:
        """Busca clientes activos filtrando por nombre, código o dirección."""
        q = (query or "").strip()
        if not q:
            return self.listar_clientes()
        patron = f"%{escapar_like(q)}%"
        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT {COLS_CLIENTE}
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
        return [map_cliente(r) for r in rows]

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
                f"SELECT {COLS_CLIENTE} FROM clientes WHERE nombre = ? COLLATE NOCASE",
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
                set_geo = f", {SQL_RESET_GEO}" if cambio_dir else ""
                connection.execute(
                    f"UPDATE clientes SET activo = 1, nombre = ?, codigo = COALESCE(NULLIF(?, ''), codigo), direccion = ?{set_geo} WHERE id = ?",
                    (nombre, codigo, dir_nueva, existente["id"]),
                )
                row = connection.execute(
                    f"SELECT {COLS_CLIENTE} FROM clientes WHERE id = ?",
                    (existente["id"],),
                ).fetchone()
            self._audit(usuario, "REACTIVAR_CLIENTE", f"Reactivación de cliente '{nombre}'")
            return map_cliente(row)

        try:
            with self._connect() as connection, connection:
                cursor = connection.execute(
                    "INSERT INTO clientes (nombre, activo, codigo, direccion) VALUES (?, 1, ?, ?)",
                    (nombre, codigo, direccion),
                )
                row = connection.execute(
                    f"SELECT {COLS_CLIENTE} FROM clientes WHERE id = ?",
                    (cursor.lastrowid,),
                ).fetchone()
        except sqlite3.IntegrityError as error:
            raise ValueError(f"El cliente '{nombre}' ya existe.") from error
        cliente_nuevo = map_cliente(row)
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
        """Busca un cliente por nombre; si no existe, lo crea. Si faltan código o dirección, los completa."""
        nombre = nombre.strip()
        codigo = codigo.strip()
        direccion = direccion.strip()
        if not nombre:
            raise ValueError("El nombre del cliente no puede estar vacío.")

        with self._connect() as connection:
            existente = connection.execute(
                f"SELECT {COLS_CLIENTE} FROM clientes WHERE nombre = ? COLLATE NOCASE",
                (nombre,),
            ).fetchone()
            if not existente and codigo:
                existente = connection.execute(
                    f"SELECT {COLS_CLIENTE} FROM clientes WHERE codigo = ? AND codigo != ''",
                    (codigo,),
                ).fetchone()

        if existente:
            c_id = existente["id"]
            c_activo = bool(existente["activo"])
            c_cod = existente["codigo"] or ""
            c_dir = existente["direccion"] or ""
            update_needed = not c_activo
            cambio_dir = False
            if codigo and not c_cod:
                c_cod = codigo
                update_needed = True
            if direccion and not c_dir:
                c_dir = direccion
                update_needed = True
                cambio_dir = True

            if update_needed:
                set_geo = f", {SQL_RESET_GEO}" if cambio_dir else ""
                with self._connect() as connection, connection:
                    connection.execute(
                        f"UPDATE clientes SET activo = 1, codigo = ?, direccion = ?{set_geo} WHERE id = ?",
                        (c_cod, c_dir, c_id),
                    )
                    row = connection.execute(
                        f"SELECT {COLS_CLIENTE} FROM clientes WHERE id = ?",
                        (c_id,),
                    ).fetchone()
                return map_cliente(row)
            return map_cliente(existente)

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
                f"SELECT {COLS_CLIENTE} FROM clientes WHERE id = ?",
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
                set_geo = f", {SQL_RESET_GEO}" if cambio_direccion else ""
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
                f"SELECT {COLS_CLIENTE} FROM clientes WHERE id = ?",
                (cliente_id,),
            ).fetchone()

        self._audit(
            usuario,
            "ACTUALIZAR_CLIENTE",
            f"Cliente ID {cliente_id} actualizado ('{nombre_anterior}' -> '{nuevo_nombre}', cod: '{nuevo_codigo}')",
        )
        return map_cliente(row)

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

    # --- Delegación retrocompatible a ClientGeoRepository ---

    def actualizar_geolocalizacion_cliente(self, cliente_id: int, **kwargs) -> Cliente:
        return self._geo.actualizar_geolocalizacion_cliente(cliente_id, **kwargs)

    def fijar_coordenadas_manuales_cliente(self, cliente_id: int, lat: float, lng: float, **kwargs) -> Cliente:
        return self._geo.fijar_coordenadas_manuales_cliente(cliente_id, lat, lng, **kwargs)

    def listar_clientes_pendientes_geocodificacion(self, limite: int = 25, **kwargs) -> list[Cliente]:
        return self._geo.listar_clientes_pendientes_geocodificacion(limite=limite, **kwargs)

    def contar_estados_geocodificacion_clientes(self) -> dict[str, int]:
        return self._geo.contar_estados_geocodificacion_clientes()

    def listar_clientes_para_mapa(self, filtro: str = "todos", busqueda: str = "") -> list[dict[str, object]]:
        return self._geo.listar_clientes_para_mapa(filtro=filtro, busqueda=busqueda)


__all__ = [
    "ESTADOS_GEOCODE_VALIDOS",
    "FILTROS_MAPA_VALIDOS",
    "ClientGeoRepository",
    "ClientRepository",
    "validar_coordenadas_geograficas",
]

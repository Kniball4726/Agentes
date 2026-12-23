"""Regresión: primer arranque tras actualizar con varias aperturas simultáneas del mismo SQLite."""

from __future__ import annotations

from pathlib import Path
import sqlite3
import threading

from src.core.sqlite_migrations import MigrationStep, aplicar_migraciones_sqlite
from src.core.sqlite_utils import sqlite_connection
from src.orders import OrderStore
from src.orders.schema import ORDERS_SCHEMA_VERSION, inicializar_esquema_pedidos


def _crear_bd_v11(db_path: Path) -> None:
    with sqlite_connection(db_path) as conn, conn:
        inicializar_esquema_pedidos(conn, db_path)
        conn.execute("DROP TABLE clientes")
        conn.execute(
            """
            CREATE TABLE clientes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL COLLATE NOCASE UNIQUE,
                activo INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                codigo TEXT NOT NULL DEFAULT '',
                direccion TEXT NOT NULL DEFAULT ''
            )
            """
        )
        conn.execute("INSERT INTO clientes (nombre, direccion) VALUES ('Cliente Previo', 'Av. Mitre 1')")
        conn.execute("UPDATE schema_migrations SET version = 11 WHERE domain = 'orders'")
        conn.execute("PRAGMA user_version = 11")


def test_order_store_concurrente_sobre_bd_v11_no_falla_por_columnas_duplicadas(tmp_path: Path) -> None:
    db_path = tmp_path / "pedidos.sqlite3"
    _crear_bd_v11(db_path)
    OrderStore._initialized_dbs.clear()

    errores: list[str] = []
    barrera = threading.Barrier(6)

    def _abrir() -> None:
        try:
            barrera.wait(timeout=10)
            assert len(OrderStore(db_path).listar_clientes()) == 1
        except Exception as exc:  # noqa: BLE001 - se agrega al reporte del test
            errores.append(f"{type(exc).__name__}: {exc}")

    hilos = [threading.Thread(target=_abrir) for _ in range(6)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(timeout=30)

    assert errores == []
    with sqlite_connection(db_path) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == ORDERS_SCHEMA_VERSION
        cols = {r[1] for r in conn.execute("PRAGMA table_info(clientes)").fetchall()}
    assert {"lat", "lng", "geocode_estado"} <= cols


def test_paso_migracion_reintenta_si_otro_proceso_agrego_la_columna(tmp_path: Path) -> None:
    db_path = tmp_path / "demo.sqlite3"
    llamadas = {"n": 0}

    def _paso(conn: sqlite3.Connection) -> None:
        llamadas["n"] += 1
        if llamadas["n"] == 1:
            raise sqlite3.OperationalError("duplicate column name: x")
        conn.execute("CREATE TABLE IF NOT EXISTS t (id INTEGER)")

    with sqlite_connection(db_path) as conn, conn:
        version = aplicar_migraciones_sqlite(conn, db_path, (MigrationStep(1, "demo", _paso),), domain="demo")

    assert version == 1
    assert llamadas["n"] == 2

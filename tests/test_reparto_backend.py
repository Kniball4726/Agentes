"""Pruebas unitarias de dominio y migración SQLite v13 para Reparto con Cadete (Feature 028)."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from src.core.exceptions import OrderStoreError
from src.core.sqlite_utils import sqlite_connection
from src.orders import OrderStore
from src.orders.schema import ORDERS_SCHEMA_VERSION, inicializar_esquema_pedidos


def _crear_pedido(
    store: OrderStore,
    nota: str,
    cliente: str,
    *,
    bultos: int = 1,
    lat: float | None = -34.6037,
    lng: float | None = -58.3816,
) -> int:
    cli = store.registrar_cliente(cliente)
    if lat is not None and lng is not None:
        store.actualizar_geolocalizacion_cliente(
            cli.id,
            lat=lat,
            lng=lng,
            direccion_normalizada=f"{cliente} Dir",
            geocode_estado="ok",
            geocode_fuente="test",
        )
    ped = store.registrar_pedido(
        nota_pedido=nota,
        numero_pedido=nota,
        cliente=cliente,
        bultos=bultos,
        logistica="Domicilio",
        armador="operador1",
        tipo_archivo="pdf",
        nombre_archivo=f"{nota}.pdf",
        agregado=False,
        articulos_descontados=1,
        resumen_items="1 item",
    )
    return int(ped.id)


def test_migracion_v13_crea_tablas_idempotentes(tmp_path: Path) -> None:
    db_path = tmp_path / "pedidos.sqlite3"
    OrderStore(db_path)
    with sqlite_connection(db_path) as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        tablas = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        inicializar_esquema_pedidos(conn, db_path)
    assert version == ORDERS_SCHEMA_VERSION == 14
    assert "pedido_asignaciones_reparto" in tablas
    assert "cadete_ubicaciones" in tablas


def test_asignacion_multiple_aceptacion_parcial_y_sin_coordenadas(tmp_path: Path) -> None:
    store = OrderStore(tmp_path / "pedidos.sqlite3")
    p1 = _crear_pedido(store, "R-101", "Cliente Uno", lat=-34.6037, lng=-58.3816)
    p2 = _crear_pedido(store, "R-102", "Cliente Dos", lat=-34.6100, lng=-58.3900)
    p3 = _crear_pedido(store, "R-103", "Cliente Tres", lat=None, lng=None)

    res_asig = store.asignar_pedidos_a_cadete(
        pedido_ids=[p1, p2, p3],
        cadete_username="cadete_01",
        asignado_por="admin1",
        nota="Turno tarde",
    )
    assert sorted(res_asig["asignados"]) == sorted([p1, p2, p3])
    assert res_asig["reasignados"] == []
    assert res_asig["rechazados"] == []

    # Acepta p1 y p3 (sin coords) vía QR/remito; p2 queda pendiente
    res_lote = store.aceptar_lote_reparto(
        cadete_username="cadete_01",
        codigos_o_remitos=[
            "REMITO:R-101|CLIENTE:Cliente Uno|BULTOS:1/1",
            "R-103",
            "R-101",  # duplicado en el mismo lote
            "R-999",  # inexistente
        ],
        client_tx_id="tx-lote-001",
    )
    assert res_lote["aceptados"] == [p1, p3]
    assert len(res_lote["rechazados"]) == 2
    assert res_lote["total_en_reparto"] == 2

    # Idempotencia ante reintento del mismo client_tx_id
    res_dup = store.aceptar_lote_reparto(
        cadete_username="cadete_01",
        codigos_o_remitos=["R-102"],
        client_tx_id="tx-lote-001",
    )
    assert res_dup["duplicado_idempotente"] is True

    # p2 permanece asignado como pendiente al mismo cadete
    pendientes = store.listar_asignaciones_reparto(
        cadete_username="cadete_01",
        estado="pendiente_aceptacion",
    )
    assert [a["pedido_id"] for a in pendientes] == [p2]

    # p1 tiene coords y distancia calculada; p3 no tiene coords pero sigue visible
    en_rep = store.listar_asignaciones_reparto(
        cadete_username="cadete_01",
        estado="aceptado",
        deposito_coords=(-34.60069, -58.40195),
    )
    mapa_rep = {a["pedido_id"]: a for a in en_rep}
    assert mapa_rep[p1]["tiene_coordenadas"] is True
    assert mapa_rep[p1]["distancia_km"] is not None
    assert mapa_rep[p3]["tiene_coordenadas"] is False


def test_reasignacion_entrega_idempotente_y_corte_gps_automatico(tmp_path: Path) -> None:
    store = OrderStore(tmp_path / "pedidos.sqlite3")
    p1 = _crear_pedido(store, "R-201", "Cliente Alpha")
    p2 = _crear_pedido(store, "R-202", "Cliente Beta")

    store.asignar_pedidos_a_cadete(
        pedido_ids=[p1, p2],
        cadete_username="cadete_01",
        asignado_por="admin1",
    )
    store.aceptar_lote_reparto(
        cadete_username="cadete_01",
        pedido_ids=[p1, p2],
        client_tx_id="tx-acc-201",
    )

    # Reasignar p2 a cadete_02 antes de la entrega
    res_reasig = store.asignar_pedidos_a_cadete(
        pedido_ids=[p2],
        cadete_username="cadete_02",
        asignado_por="admin1",
    )
    assert res_reasig["reasignados"] == [p2]

    # cadete_01 no puede cerrar p2 ya reasignado
    with pytest.raises(PermissionError):
        store.cerrar_entrega_reparto(
            pedido_id=p2,
            cadete_username="cadete_01",
            client_tx_id="tx-bad-001",
        )

    # cadete_01 comparte ubicación GPS mientras le queda p1
    gps_on = store.actualizar_ubicacion_cadete(
        cadete_username="cadete_01",
        lat=-34.602,
        lng=-58.395,
        accuracy_m=15.0,
    )
    assert gps_on["activo"] is True
    assert gps_on["pedidos_en_reparto"] == 1
    assert len(store.listar_ubicaciones_cadetes_activos()) == 1

    # Cierra p1 (último pedido activo) en destino con timestamp offline de hace 10 min
    ts_viejo = (datetime.now() - timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
    res_ent = store.cerrar_entrega_reparto(
        pedido_id=p1,
        cadete_username="cadete_01",
        client_tx_id="tx-ent-201",
        delivered_at=ts_viejo,
        lat=-34.6037,
        lng=-58.3816,
        accuracy_m=12.0,
    )
    assert res_ent["ok"] is True
    assert res_ent["entregado_at"] == ts_viejo
    assert res_ent["sincronizacion_tardia"] is True
    assert res_ent["gps_detenido_auto"] is True

    # El GPS se detuvo automáticamente y ya no aparece como activo
    assert store.obtener_estado_gps_cadete("cadete_01")["activo"] is False
    assert store.listar_ubicaciones_cadetes_activos() == []

    # Reintento del mismo client_tx_id es idempotente
    res_rep = store.cerrar_entrega_reparto(
        pedido_id=p1,
        cadete_username="cadete_01",
        client_tx_id="tx-ent-201",
        delivered_at=ts_viejo,
    )
    assert res_rep["duplicado_idempotente"] is True

    # No se puede desasignar un pedido ya entregado
    with pytest.raises(OrderStoreError):
        store.desasignar_pedido_reparto(p1, usuario="admin1")

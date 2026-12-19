"""Pruebas integrales Feature 029: rol Cadete separado de Despachador y Geofencing Auditado."""

from __future__ import annotations

from pathlib import Path
import sqlite3

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from src.api.deps import (
    crear_sesion,
    crear_token_documento,
    get_order_store,
    get_product_store,
    get_user_store,
)
from src.api.v1.clientes_mapa import (
    get_maps_config_store,
    router as clientes_mapa_router,
)
from src.api.v1.despacho import router as despacho_router
from src.api.v1.documentos_acl import rol_autorizado_para_documento
from src.api.v1.reparto import (
    get_reparto_maps_config_store,
    router as reparto_router,
)
from src.auth.schema import AUTH_SCHEMA_VERSION, inicializar_esquema
from src.auth.store import UserStore
from src.integrations.maps_config_store import MapsConfigStore
from src.orders import LOGISTICAS_CADETE, LOGISTICAS_LOCAL_DESPACHADOR, OrderStore
from src.orders.delivery_geofence import (
    GEOFENCE_DENTRO_RADIO,
    GEOFENCE_FUERA_DE_RADIO,
    GEOFENCE_SIN_COORDENADAS,
    GEOFENCE_SIN_GPS,
)
from src.orders.schema import ORDERS_SCHEMA_VERSION
from src.products import ProductStore


def _crear_entorno_029(tmp_path: Path):
    user_store = UserStore(tmp_path / "usuarios.sqlite3")
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    product_store = ProductStore(tmp_path / "productos.sqlite3")
    cfg_store = MapsConfigStore(tmp_path / "maps_config.json")

    admin = user_store.create_user("admin01", "AdminClaveSegura123!", "administrador")
    log1 = user_store.create_user("log_01", "LogisticaClaveSegura123!", "logistica", creator_role="administrador")
    cadete1 = user_store.create_user("cadete_01", "CadeteClaveSegura123!", "cadete", creator_role="administrador")
    cadete2 = user_store.create_user("cadete_02", "CadeteClaveSegura456!", "cadete", creator_role="administrador")
    desp1 = user_store.create_user("desp_01", "DespClaveSegura123!", "despachador", creator_role="administrador")

    app = FastAPI()
    app.include_router(reparto_router, prefix="/api/v1")
    app.include_router(despacho_router, prefix="/api/v1")
    app.include_router(clientes_mapa_router, prefix="/api/v1")

    app.dependency_overrides[get_user_store] = lambda: user_store
    app.dependency_overrides[get_order_store] = lambda: order_store
    app.dependency_overrides[get_product_store] = lambda: product_store
    app.dependency_overrides[get_reparto_maps_config_store] = lambda: cfg_store
    app.dependency_overrides[get_maps_config_store] = lambda: cfg_store

    tok_admin = crear_sesion(admin, user_store)
    tok_log = crear_sesion(log1, user_store)
    tok_c1 = crear_sesion(cadete1, user_store)
    tok_c2 = crear_sesion(cadete2, user_store)
    tok_desp = crear_sesion(desp1, user_store)

    return {
        "client": TestClient(app),
        "user_store": user_store,
        "order_store": order_store,
        "product_store": product_store,
        "cfg_store": cfg_store,
        "users": {"admin": admin, "log": log1, "c1": cadete1, "c2": cadete2, "desp": desp1},
        "headers": {
            "admin": {"Authorization": f"Bearer {tok_admin}"},
            "log": {"Authorization": f"Bearer {tok_log}"},
            "c1": {"Authorization": f"Bearer {tok_c1}"},
            "c2": {"Authorization": f"Bearer {tok_c2}"},
            "desp": {"Authorization": f"Bearer {tok_desp}"},
        },
    }


def _crear_pedido(
    order_store: OrderStore,
    nota: str,
    cliente: str,
    logistica: str,
    *,
    lat: float | None = None,
    lng: float | None = None,
):
    cli = order_store.obtener_o_crear_cliente(cliente, direccion="Av. Corrientes 1234, CABA")
    if lat is not None and lng is not None:
        order_store.fijar_coordenadas_manuales_cliente(cli.id, lat, lng, usuario="admin01")
    return order_store.registrar_pedido(
        nota_pedido=nota,
        numero_pedido=nota,
        cliente=cliente,
        bultos=1,
        logistica=logistica,
        armador="op01",
        tipo_archivo="pdf",
        nombre_archivo=f"{nota}.pdf",
        agregado=False,
        articulos_descontados=2,
        resumen_items="SKU-1 x2",
        items=[("SKU-1", "Producto 1", 2)],
    ), cli


def test_migracion_auth_v3_a_v4_habilita_rol_cadete_sin_perder_cuentas(tmp_path: Path):
    db_path = tmp_path / "legacy_auth.sqlite3"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL COLLATE NOCASE UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK (
                role IN ('master', 'administrador', 'operador', 'consulta', 'picker', 'despachador')
            ),
            active INTEGER NOT NULL DEFAULT 1,
            must_change_password INTEGER NOT NULL DEFAULT 0,
            nombre TEXT NOT NULL DEFAULT '',
            email TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute("INSERT INTO users (username, password_hash, role) VALUES ('op_legacy', 'hash', 'operador')")
    conn.execute("PRAGMA user_version = 3")
    conn.commit()
    inicializar_esquema(conn, db_path)
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    assert version == AUTH_SCHEMA_VERSION == 5
    conn.close()

    store = UserStore(db_path)
    assert store.get_user_by_username("op_legacy") is not None
    cad = store.create_user("cadete_migrado", "ClaveSegura1234!", "cadete", creator_role="administrador")
    assert cad.role == "cadete"


def test_escenario_1_separacion_logistica_cadete_vs_despachador(tmp_path: Path):
    env = _crear_entorno_029(tmp_path)
    os_store: OrderStore = env["order_store"]
    client: TestClient = env["client"]

    assert LOGISTICAS_CADETE == ("Domicilio", "Transporte")
    assert "Comisionista" in LOGISTICAS_LOCAL_DESPACHADOR

    p_dom, _ = _crear_pedido(os_store, "R-DOM", "Cliente Dom", "Domicilio", lat=-34.6037, lng=-58.3816)
    p_tra, _ = _crear_pedido(os_store, "R-TRA", "Cliente Tra", "Transporte", lat=-34.6050, lng=-58.3820)
    p_com, _ = _crear_pedido(os_store, "R-COM", "Cliente Com", "Comisionista")

    # Logística asigna Domicilio y Transporte a cadete_01 -> OK; Comisionista -> rechazado por logística
    resp_asig = client.post(
        "/api/v1/reparto/asignaciones",
        headers=env["headers"]["log"],
        json={"cadete_username": "cadete_01", "pedido_ids": [p_dom.id, p_tra.id, p_com.id]},
    )
    assert resp_asig.status_code == 200
    body = resp_asig.json()
    assert set(body["asignados"]) == {p_dom.id, p_tra.id}
    assert len(body["rechazados"]) == 1
    assert body["rechazados"][0]["pedido_id"] == p_com.id
    assert "Domicilio" in body["rechazados"][0]["motivo"]

    # Logística intenta asignar a desp_01 -> 422 (debe tener rol cadete)
    resp_desp_asig = client.post(
        "/api/v1/reparto/asignaciones",
        headers=env["headers"]["log"],
        json={"cadete_username": "desp_01", "pedido_ids": [p_dom.id]},
    )
    assert resp_desp_asig.status_code == 422

    # Despachador en /api/v1/despacho/pedidos solo ve locales (p_com), nunca Domicilio/Transporte
    resp_list = client.get("/api/v1/despacho/pedidos", headers=env["headers"]["desp"])
    assert resp_list.status_code == 200
    notas_desp = [p["nota_pedido"] for p in resp_list.json()["pedidos"]]
    assert "R-COM" in notas_desp
    assert "R-DOM" not in notas_desp
    assert "R-TRA" not in notas_desp

    # Despachador intenta escanear Domicilio o Transporte -> 403 + auditoría ACCESO_DESPACHO_DENEGADO
    resp_scan_dom = client.post(
        "/api/v1/despacho/escanear",
        headers=env["headers"]["desp"],
        json={"codigo": "R-DOM"},
    )
    assert resp_scan_dom.status_code == 403

    # Despachador SÍ puede escanear Comisionista
    resp_scan_com = client.post(
        "/api/v1/despacho/escanear",
        headers=env["headers"]["desp"],
        json={"codigo": "R-COM"},
    )
    assert resp_scan_com.status_code == 200
    assert resp_scan_com.json()["ok"] is True

    # Despachador bloqueado en endpoints de reparto externo -> 403
    resp_rep = client.get("/api/v1/reparto/mis-asignaciones", headers=env["headers"]["desp"])
    assert resp_rep.status_code == 403

    logs = os_store.listar_auditoria(limit=50)
    assert any(log_item.accion == "ACCESO_DESPACHO_DENEGADO" for log_item in logs)


def test_escenario_2_aislamiento_entre_cadetes_y_mapa_web_doc_token(tmp_path: Path):
    env = _crear_entorno_029(tmp_path)
    os_store: OrderStore = env["order_store"]
    client: TestClient = env["client"]

    p1, c1 = _crear_pedido(os_store, "R-C1", "Cliente Uno", "Domicilio", lat=-34.6037, lng=-58.3816)
    p2, c2 = _crear_pedido(os_store, "R-C2", "Cliente Dos", "Transporte", lat=-34.6150, lng=-58.3900)

    client.post(
        "/api/v1/reparto/asignaciones",
        headers=env["headers"]["log"],
        json={"cadete_username": "cadete_01", "pedido_ids": [p1.id]},
    )
    client.post(
        "/api/v1/reparto/asignaciones",
        headers=env["headers"]["log"],
        json={"cadete_username": "cadete_02", "pedido_ids": [p2.id]},
    )

    # cadete_01 usando X-Doc-Token del mapa web ve únicamente Cliente Uno y radio 200 m
    dt_c1 = crear_token_documento(env["users"]["c1"], recurso="mapa-clientes")
    resp_mapa = client.get("/api/v1/clientes/mapa", headers={"X-Doc-Token": dt_c1})
    assert resp_mapa.status_code == 200
    data_mapa = resp_mapa.json()
    assert data_mapa["es_cadete"] is True
    assert data_mapa["radio_entrega_metros"] == 200
    assert [c["nombre"] for c in data_mapa["clientes"]] == ["Cliente Uno"]
    assert data_mapa["resumen"]["total"] == 1

    # cadete_01 intentando ruta del cliente de cadete_02 -> 403
    resp_ruta_ajena = client.get(f"/api/v1/clientes/{c2.id}/ruta", headers={"X-Doc-Token": dt_c1})
    assert resp_ruta_ajena.status_code == 403

    # cadete_01 intentando entregar pedido de cadete_02 -> 403
    resp_ent_ajena = client.post(
        f"/api/v1/reparto/pedidos/{p2.id}/entregar",
        headers=env["headers"]["c1"],
        json={"client_tx_id": "tx-ajeno-001", "lat": -34.6150, "lng": -58.3900},
    )
    assert resp_ent_ajena.status_code == 403
    assert c1.id != c2.id


def test_escenarios_3_4_5_geofence_dentro_fuera_excepcion_e_idempotencia(tmp_path: Path):
    env = _crear_entorno_029(tmp_path)
    os_store: OrderStore = env["order_store"]
    p_store: ProductStore = env["product_store"]
    client: TestClient = env["client"]

    # Verificar versión SQLite v14
    with sqlite3.connect(os_store.database_path) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == ORDERS_SCHEMA_VERSION == 14

    # Configurar radio 200 m vía API admin (y rechazar fuera de rango 50..1000)
    bad_cfg = client.put(
        "/api/v1/clientes/mapa/config",
        headers=env["headers"]["admin"],
        json={"habilitado": True, "region_defecto": "Buenos Aires, Argentina", "radio_entrega_metros": 10},
    )
    assert bad_cfg.status_code == 422

    ok_cfg = client.put(
        "/api/v1/clientes/mapa/config",
        headers=env["headers"]["admin"],
        json={"habilitado": True, "region_defecto": "Buenos Aires, Argentina", "radio_entrega_metros": 200},
    )
    assert ok_cfg.status_code == 200
    assert ok_cfg.json()["radio_entrega_metros"] == 200

    p_ok, _ = _crear_pedido(os_store, "R-GEO-OK", "Cliente Geo OK", "Domicilio", lat=-34.6037, lng=-58.3816)
    p_exc, _ = _crear_pedido(os_store, "R-GEO-EXC", "Cliente Geo Exc", "Domicilio", lat=-34.6037, lng=-58.3816)
    p_sin, _ = _crear_pedido(os_store, "R-SIN-CRD", "Cliente Sin Coord", "Transporte")

    client.post(
        "/api/v1/reparto/asignaciones",
        headers=env["headers"]["log"],
        json={"cadete_username": "cadete_01", "pedido_ids": [p_ok.id, p_exc.id, p_sin.id]},
    )
    client.post(
        "/api/v1/reparto/aceptar-lote",
        headers=env["headers"]["c1"],
        json={"client_tx_id": "tx-acep-geo-1", "pedido_ids": [p_ok.id, p_exc.id, p_sin.id]},
    )

    # Escenario 3A: a ~650 m sin excepción -> rechazado 422
    r_lejos = client.post(
        f"/api/v1/reparto/pedidos/{p_ok.id}/entregar",
        headers=env["headers"]["c1"],
        json={"client_tx_id": "tx-lejos-1", "lat": -34.6095, "lng": -58.3816, "accuracy_m": 15},
    )
    assert r_lejos.status_code == 422
    assert "radio permitido: 200 m" in r_lejos.json()["detail"]

    # Escenario 3B: a ~85 m (dentro del radio) -> OK verificado GPS + notificación admin
    r_cerca = client.post(
        f"/api/v1/reparto/pedidos/{p_ok.id}/entregar",
        headers=env["headers"]["c1"],
        json={
            "client_tx_id": "tx-cerca-1",
            "delivered_at": "2026-12-18 15:10:00",
            "lat": -34.60446,
            "lng": -58.3816,
            "accuracy_m": 10.5,
        },
    )
    assert r_cerca.status_code == 200
    d_cerca = r_cerca.json()
    assert d_cerca["geofence_estado"] == GEOFENCE_DENTRO_RADIO
    assert d_cerca["es_excepcion"] is False
    assert d_cerca["distancia_m"] is not None and d_cerca["distancia_m"] <= 200
    assert d_cerca["notificaciones_admin"]["campanita"] is True

    # Escenario 5: replay idempotente con mismo client_tx_id no duplica notificación
    r_replay = client.post(
        f"/api/v1/reparto/pedidos/{p_ok.id}/entregar",
        headers=env["headers"]["c1"],
        json={
            "client_tx_id": "tx-cerca-1",
            "delivered_at": "2026-12-18 15:10:00",
            "lat": -34.60446,
            "lng": -58.3816,
        },
    )
    assert r_replay.status_code == 200
    assert r_replay.json()["duplicado_idempotente"] is True

    # Escenario 4A: excepción con motivo corto -> 422
    r_exc_corto = client.post(
        f"/api/v1/reparto/pedidos/{p_exc.id}/entregar",
        headers=env["headers"]["c1"],
        json={
            "client_tx_id": "tx-exc-corto",
            "lat": -34.6075,
            "lng": -58.3816,
            "forzar_excepcion": True,
            "motivo_excepcion": "abc",
        },
    )
    assert r_exc_corto.status_code == 422

    # Escenario 4B: excepción válida fuera de radio (~420 m) -> OK + alerta destacada al admin
    r_exc_ok = client.post(
        f"/api/v1/reparto/pedidos/{p_exc.id}/entregar",
        headers=env["headers"]["c1"],
        json={
            "client_tx_id": "tx-exc-ok-1",
            "lat": -34.6075,
            "lng": -58.3816,
            "accuracy_m": 25,
            "forzar_excepcion": True,
            "motivo_excepcion": "GPS impreciso dentro de galería comercial",
        },
    )
    assert r_exc_ok.status_code == 200
    d_exc = r_exc_ok.json()
    assert d_exc["geofence_estado"] == GEOFENCE_FUERA_DE_RADIO
    assert d_exc["es_excepcion"] is True
    assert d_exc["distancia_m"] > 200
    assert "galería comercial" in d_exc["motivo_excepcion"]

    notifs = p_store.list_admin_notifications(limit=10)
    assert any(n["notification_type"] == "entrega_reparto_excepcion" for n in notifs)
    chat_msgs = os_store.listar_mensajes_chat(usuario="admin01", limite=10)
    assert any("EXCEPCIÓN" in m.mensaje or "excepción" in m.mensaje.lower() for m in chat_msgs)

    # Escenario 4C: cliente sin coordenadas con excepción -> sin_coordenadas_cliente
    r_sin_ok = client.post(
        f"/api/v1/reparto/pedidos/{p_sin.id}/entregar",
        headers=env["headers"]["c1"],
        json={
            "client_tx_id": "tx-sin-coord-1",
            "forzar_excepcion": True,
            "motivo_excepcion": "Cliente sin coordenadas geolocalizadas",
        },
    )
    assert r_sin_ok.status_code == 200
    assert r_sin_ok.json()["geofence_estado"] == GEOFENCE_SIN_COORDENADAS
    assert r_sin_ok.json()["es_excepcion"] is True


def test_geofence_sin_gps_exige_excepcion():
    from src.orders.delivery_geofence import evaluar_geofence_entrega
    from src.core.exceptions import OrderValidationError

    with pytest.raises(OrderValidationError):
        evaluar_geofence_entrega(
            cliente_lat=-34.6037,
            cliente_lng=-58.3816,
            entrega_lat=None,
            entrega_lng=None,
            forzar_excepcion=False,
        )
    res = evaluar_geofence_entrega(
        cliente_lat=-34.6037,
        cliente_lng=-58.3816,
        entrega_lat=None,
        entrega_lng=None,
        forzar_excepcion=True,
        motivo_excepcion="Teléfono sin señal GPS en subsuelo",
    )
    assert res.estado == GEOFENCE_SIN_GPS
    assert res.es_excepcion is True


def test_escenario_6_acl_manual_cadete_y_limite_modular_dialogo(tmp_path: Path):
    root = tmp_path
    manual_cad = root / "Documentacion" / "Manual_Cadete.pdf"
    informe = root / "data" / "informes" / "reporte.pdf"

    assert rol_autorizado_para_documento("cadete", manual_cad, root, es_qa=False)[0] is True
    assert rol_autorizado_para_documento("administrador", manual_cad, root, es_qa=False)[0] is True
    assert rol_autorizado_para_documento("master", manual_cad, root, es_qa=False)[0] is True
    for rol_ajeno in ("operador", "picker", "despachador", "consulta"):
        assert rol_autorizado_para_documento(rol_ajeno, manual_cad, root, es_qa=False)[0] is False

    # Cadete sin acceso a informes operativos ni documentos de producción desde QA
    assert rol_autorizado_para_documento("cadete", informe, root, es_qa=False)[0] is False
    assert rol_autorizado_para_documento("cadete", informe, root, es_qa=True)[0] is False

    # Límite modular < 300 líneas del diálogo de cadete y de asignación reparto
    for rel in (
        "src/ui/dialogs/dlg_mis_entregas_cadete.py",
        "src/ui/dialogs/dlg_asignacion_reparto.py",
    ):
        lineas = len(Path(rel).read_text(encoding="utf-8").splitlines())
        assert lineas < 300, f"{rel} tiene {lineas} líneas (>= 300)"

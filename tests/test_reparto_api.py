"""Pruebas de integración API v1, SoD, notificaciones, offline y aislamiento QA para Reparto (Feature 028)."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.deps import (
    crear_sesion,
    crear_token_documento,
    get_order_store,
    get_product_store,
    get_user_store,
)
from src.api.v1.reparto import get_reparto_maps_config_store
from src.api.v1.router import api_v1_router
from src.auth import UserStore
from src.integrations.osm_geocoder_service import MapsConfigStore
from src.orders import OrderStore
from src.products import ProductStore


def _crear_entorno_api(tmp_path: Path):
    user_store = UserStore(tmp_path / "usuarios.sqlite3")
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    product_store = ProductStore(tmp_path / "productos.sqlite3")
    cfg_store = MapsConfigStore(tmp_path / "maps_config.json")

    admin = user_store.create_user("admin_rep", "AdminSeguro123!", "administrador", creator_role="master")
    logistica = user_store.create_user("log_rep", "LogisticaSeguro123!", "logistica", creator_role="administrador")
    operador = user_store.create_user("oper_rep", "OperSeguro123!", "operador", creator_role="master")
    picker = user_store.create_user("pick_rep", "PickSeguro123!", "picker", creator_role="master")
    consulta = user_store.create_user("cons_rep", "ConsSeguro123!", "consulta", creator_role="master")
    cadete1 = user_store.create_user("cadete_01", "CadeteUno123!", "cadete", creator_role="administrador")
    cadete2 = user_store.create_user("cadete_02", "CadeteDos123!", "cadete", creator_role="administrador")

    master = next(u for u in user_store.list_users(include_master=True) if u.role == "master")

    app = FastAPI()
    app.include_router(api_v1_router)
    app.dependency_overrides[get_user_store] = lambda: user_store
    app.dependency_overrides[get_order_store] = lambda: order_store
    app.dependency_overrides[get_product_store] = lambda: product_store
    app.dependency_overrides[get_reparto_maps_config_store] = lambda: cfg_store

    tokens = {
        "admin": crear_sesion(admin, user_store),
        "logistica": crear_sesion(logistica, user_store),
        "operador": crear_sesion(operador, user_store),
        "picker": crear_sesion(picker, user_store),
        "consulta": crear_sesion(consulta, user_store),
        "cadete1": crear_sesion(cadete1, user_store),
        "cadete2": crear_sesion(cadete2, user_store),
        "master": crear_sesion(master, user_store),
    }
    client = TestClient(app)
    return client, tokens, order_store, product_store, user_store, admin


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _seed_pedido(order_store: OrderStore, nota: str, cliente: str) -> int:
    cli = order_store.registrar_cliente(cliente)
    order_store.actualizar_geolocalizacion_cliente(
        cli.id,
        lat=-34.605,
        lng=-58.385,
        direccion_normalizada=f"{cliente} 123",
        geocode_estado="ok",
        geocode_fuente="test",
    )
    ped = order_store.registrar_pedido(
        nota_pedido=nota,
        numero_pedido=nota,
        cliente=cliente,
        bultos=2,
        logistica="Domicilio",
        armador="oper_rep",
        tipo_archivo="pdf",
        nombre_archivo=f"{nota}.pdf",
        agregado=False,
        articulos_descontados=1,
        resumen_items="1 prod",
    )
    return int(ped.id)


def test_flujo_completo_asignacion_qr_gps_y_notificaciones_admin(tmp_path: Path) -> None:
    client, tokens, order_store, product_store, _, admin_user = _crear_entorno_api(tmp_path)
    p1 = _seed_pedido(order_store, "R-501", "Ferretería Central")
    p2 = _seed_pedido(order_store, "R-502", "Taller Sur")

    # 1. Logística lista cadetes y asigna ambos pedidos a cadete_01 (admin supervisa solo lectura)
    r_cad = client.get("/api/v1/reparto/cadetes", headers=_auth(tokens["logistica"]))
    assert r_cad.status_code == 200
    assert {c["username"] for c in r_cad.json()["cadetes"]} == {"cadete_01", "cadete_02"}

    r_asig = client.post(
        "/api/v1/reparto/asignaciones",
        headers=_auth(tokens["logistica"]),
        json={"cadete_username": "cadete_01", "pedido_ids": [p1, p2], "nota": "Centro"},
    )
    assert r_asig.status_code == 200
    assert sorted(r_asig.json()["asignados"]) == sorted([p1, p2])

    # 2. cadete_01 ve sus pendientes y acepta en lote
    r_mis = client.get("/api/v1/reparto/mis-asignaciones", headers=_auth(tokens["cadete1"]))
    assert r_mis.status_code == 200
    assert len(r_mis.json()["pendientes"]) == 2

    r_acep = client.post(
        "/api/v1/reparto/aceptar-lote",
        headers=_auth(tokens["cadete1"]),
        json={"client_tx_id": "tx-api-acep-1", "codigos_o_remitos": ["R-501", "R-502"]},
    )
    assert r_acep.status_code == 200
    assert sorted(r_acep.json()["aceptados"]) == sorted([p1, p2])

    # 3. cadete_01 reporta GPS y admin lo visualiza (incluso con X-Doc-Token de mapa-clientes)
    r_gps = client.post(
        "/api/v1/reparto/ubicacion",
        headers=_auth(tokens["cadete1"]),
        json={"lat": -34.604, "lng": -58.390, "accuracy_m": 12.0},
    )
    assert r_gps.status_code == 200
    assert r_gps.json()["activo"] is True

    dt_admin = crear_token_documento(admin_user, recurso="mapa-clientes")
    r_ubi = client.get("/api/v1/reparto/ubicaciones", headers={"X-Doc-Token": dt_admin})
    assert r_ubi.status_code == 200
    assert len(r_ubi.json()["cadetes"]) == 1
    assert r_ubi.json()["cadetes"][0]["username"] == "cadete_01"
    assert r_ubi.json()["cadetes"][0]["frescura"] == "en_vivo"

    # 4. cadete_01 entrega p1 en destino con sincronización tardía -> campanita + Chat Equipo admin
    hora_real = (datetime.now() - timedelta(minutes=12)).strftime("%Y-%m-%d %H:%M:%S")
    r_ent = client.post(
        f"/api/v1/reparto/pedidos/{p1}/entregar",
        headers=_auth(tokens["cadete1"]),
        json={
            "client_tx_id": "tx-api-ent-1",
            "delivered_at": hora_real,
            "lat": -34.605,
            "lng": -58.385,
            "accuracy_m": 10.0,
        },
    )
    assert r_ent.status_code == 200
    body = r_ent.json()
    assert body["entregado_at"] == hora_real
    assert body["sincronizacion_tardia"] is True
    assert body["notificaciones_admin"]["campanita"] is True
    assert body["notificaciones_admin"]["chat_equipo"] is True

    notifs = product_store.list_admin_notifications(unread_only=True)
    assert any(n["notification_type"] == "entrega_reparto" and "R-501" in n["title"] for n in notifs)
    msgs_admin = order_store.listar_mensajes_chat(usuario="admin_rep")
    assert any("R-501" in m.mensaje and "cadete_01" in m.mensaje for m in msgs_admin)
    # Operador no recibe el mensaje privado dirigido al administrador
    msgs_oper = order_store.listar_mensajes_chat(usuario="oper_rep")
    assert all("R-501" not in m.mensaje for m in msgs_oper)


def test_sod_estricto_y_aislamiento_entre_cadetes(tmp_path: Path) -> None:
    client, tokens, order_store, _, _, _ = _crear_entorno_api(tmp_path)
    p1 = _seed_pedido(order_store, "R-701", "Cliente Privado")

    # Solo logística puede asignar (SoD estricto Opción B: administrador también bloqueado 403)
    for rol_no in ("administrador", "operador", "picker", "consulta", "master", "cadete1"):
        clave_tok = "admin" if rol_no == "administrador" else rol_no
        r = client.post(
            "/api/v1/reparto/asignaciones",
            headers=_auth(tokens[clave_tok]),
            json={"cadete_username": "cadete_01", "pedido_ids": [p1]},
        )
        assert r.status_code == 403

    # Logística asigna a cadete_01
    r_ok = client.post(
        "/api/v1/reparto/asignaciones",
        headers=_auth(tokens["logistica"]),
        json={"cadete_username": "cadete_01", "pedido_ids": [p1]},
    )
    assert r_ok.status_code == 200

    # cadete_02 no ve p1 ni puede aceptarlo ni cerrarlo
    r_mis2 = client.get("/api/v1/reparto/mis-asignaciones", headers=_auth(tokens["cadete2"]))
    assert r_mis2.status_code == 200
    assert r_mis2.json()["pendientes"] == []

    r_ent2 = client.post(
        f"/api/v1/reparto/pedidos/{p1}/entregar",
        headers=_auth(tokens["cadete2"]),
        json={"client_tx_id": "tx-steal-1"},
    )
    assert r_ent2.status_code == 403

    # Ningún rol distinto de administrador puede leer GPS en vivo
    for rol_no in ("operador", "picker", "consulta", "master", "cadete1", "cadete2"):
        r_u = client.get("/api/v1/reparto/ubicaciones", headers=_auth(tokens[rol_no]))
        assert r_u.status_code == 403

    # Se registraron auditorías de denegación SoD
    logs = order_store.listar_auditoria(limit=50, filtro_accion="REPARTO_ACCESO_DENEGADO")
    assert len(logs) >= 1


def test_aislamiento_prod_vs_qa_en_asignaciones(tmp_path: Path) -> None:
    _, _, store_prod, _, _, _ = _crear_entorno_api(tmp_path / "prod")
    client_qa, tokens_qa, store_qa, _, _, _ = _crear_entorno_api(tmp_path / "qa")

    p_qa = _seed_pedido(store_qa, "QA-001", "Cliente QA")
    r_asig = client_qa.post(
        "/api/v1/reparto/asignaciones",
        headers=_auth(tokens_qa["logistica"]),
        json={"cadete_username": "cadete_01", "pedido_ids": [p_qa]},
    )
    assert r_asig.status_code == 200
    assert len(store_qa.listar_asignaciones_reparto()) == 1
    assert store_prod.listar_asignaciones_reparto() == []

"""Pruebas integrales Feature 030: 8° rol Logística y delegación exclusiva SoD de asignación (Opción B)."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
import sqlite3
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.deps import (
    crear_sesion,
    crear_token_documento,
    get_order_store,
    get_product_store,
    get_user_store,
)
from src.api.v1.clientes_mapa import get_maps_config_store
from src.api.v1.documentos_acl import rol_autorizado_para_documento
from src.api.v1.reparto import get_reparto_maps_config_store
from src.api.v1.router import api_v1_router
from src.auth.schema import AUTH_SCHEMA_VERSION, inicializar_esquema
from src.auth.store import UserStore
from src.chat.intent_registry import es_intencion_autorizada
from src.integrations.maps_config_store import MapsConfigStore
from src.orders import OrderStore
from src.products import ProductStore
from src.ui.components.sidebar_sections import obtener_secciones_rol


def _crear_entorno_030(tmp_path: Path):
    user_store = UserStore(tmp_path / "usuarios.sqlite3")
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    product_store = ProductStore(tmp_path / "productos.sqlite3")
    cfg_store = MapsConfigStore(tmp_path / "maps_config.json")

    admin = user_store.create_user("admin_030", "AdminSeguro123!", "administrador", creator_role="master")
    log = user_store.create_user("log_01", "LogisticaSegura123!", "logistica", creator_role="administrador")
    cadete = user_store.create_user("cadete_01", "CadeteSeguro123!", "cadete", creator_role="administrador")
    oper = user_store.create_user("oper_01", "OperSeguro123!", "operador", creator_role="administrador")
    desp = user_store.create_user("desp_01", "DespSeguro123!", "despachador", creator_role="administrador")

    app = FastAPI()
    app.include_router(api_v1_router)
    app.dependency_overrides[get_user_store] = lambda: user_store
    app.dependency_overrides[get_order_store] = lambda: order_store
    app.dependency_overrides[get_product_store] = lambda: product_store
    app.dependency_overrides[get_reparto_maps_config_store] = lambda: cfg_store
    app.dependency_overrides[get_maps_config_store] = lambda: cfg_store

    headers = {
        "admin": {"Authorization": f"Bearer {crear_sesion(admin, user_store)}"},
        "log": {"Authorization": f"Bearer {crear_sesion(log, user_store)}"},
        "cadete": {"Authorization": f"Bearer {crear_sesion(cadete, user_store)}"},
        "oper": {"Authorization": f"Bearer {crear_sesion(oper, user_store)}"},
        "desp": {"Authorization": f"Bearer {crear_sesion(desp, user_store)}"},
    }
    return {
        "client": TestClient(app),
        "user_store": user_store,
        "order_store": order_store,
        "product_store": product_store,
        "users": {"admin": admin, "log": log, "cadete": cadete, "oper": oper, "desp": desp},
        "headers": headers,
    }


def _crear_pedido(order_store: OrderStore, nota: str, cliente: str, logistica: str, *, lat=-34.6037, lng=-58.3816):
    cli = order_store.obtener_o_crear_cliente(cliente, direccion="Av. Corrientes 1234, CABA")
    if lat is not None and lng is not None:
        order_store.fijar_coordenadas_manuales_cliente(cli.id, lat, lng, usuario="log_01")
    ped = order_store.registrar_pedido(
        nota_pedido=nota,
        numero_pedido=nota,
        cliente=cliente,
        bultos=1,
        logistica=logistica,
        armador="oper_01",
        tipo_archivo="pdf",
        nombre_archivo=f"{nota}.pdf",
        agregado=False,
        articulos_descontados=2,
        resumen_items="SKU-1 x2",
        items=[("SKU-1", "Prod 1", 2)],
    )
    return ped, cli


def test_escenario_1_migracion_auth_v4_a_v5_habilita_rol_logistica(tmp_path: Path):
    db_path = tmp_path / "legacy_v4_auth.sqlite3"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL COLLATE NOCASE UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK (
                role IN ('master', 'administrador', 'operador', 'consulta', 'picker', 'despachador', 'cadete')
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
    conn.execute("INSERT INTO users (username, password_hash, role) VALUES ('cad_old', 'h', 'cadete')")
    conn.execute("PRAGMA user_version = 4")
    conn.commit()
    inicializar_esquema(conn, db_path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == AUTH_SCHEMA_VERSION == 5
    conn.close()

    store = UserStore(db_path)
    assert store.get_user_by_username("cad_old") is not None
    u_log = store.create_user("log_migrado", "ClaveSegura1234!", "logistica", creator_role="administrador")
    assert u_log.role == "logistica"


def test_escenario_2_delegacion_exclusiva_sod_logistica_vs_admin_solo_lectura(tmp_path: Path):
    env = _crear_entorno_030(tmp_path)
    client: TestClient = env["client"]
    os_store: OrderStore = env["order_store"]

    p_dom, _ = _crear_pedido(os_store, "R-030-DOM", "Cliente Domicilio", "Domicilio")
    p_com, _ = _crear_pedido(os_store, "R-030-COM", "Cliente Local", "Comisionista")

    # Administrador bloqueado (403) al intentar asignar (Opción B SoD estricto)
    r_admin_asig = client.post(
        "/api/v1/reparto/asignaciones",
        headers=env["headers"]["admin"],
        json={"cadete_username": "cadete_01", "pedido_ids": [p_dom.id]},
    )
    assert r_admin_asig.status_code == 403

    # Logística asigna Domicilio OK y rechaza Comisionista
    r_log_asig = client.post(
        "/api/v1/reparto/asignaciones",
        headers=env["headers"]["log"],
        json={"cadete_username": "cadete_01", "pedido_ids": [p_dom.id, p_com.id], "nota": "Zona Norte"},
    )
    assert r_log_asig.status_code == 200
    assert r_log_asig.json()["asignados"] == [p_dom.id]
    assert len(r_log_asig.json()["rechazados"]) == 1

    # Administrador supervisa en solo lectura cadetes y asignaciones (200) pero no puede desasignar (403)
    assert client.get("/api/v1/reparto/cadetes", headers=env["headers"]["admin"]).status_code == 200
    assert len(client.get("/api/v1/reparto/asignaciones", headers=env["headers"]["admin"]).json()["asignaciones"]) == 1
    assert client.delete(f"/api/v1/reparto/asignaciones/{p_dom.id}", headers=env["headers"]["admin"]).status_code == 403

    # Logística sí puede desasignar
    assert client.delete(f"/api/v1/reparto/asignaciones/{p_dom.id}", headers=env["headers"]["log"]).status_code == 200

    logs = os_store.listar_auditoria(limit=50, filtro_accion="REPARTO_ACCESO_DENEGADO")
    assert len(logs) >= 2


def test_escenario_3_mapa_edicion_gps_y_notificaciones_duales(tmp_path: Path):
    env = _crear_entorno_030(tmp_path)
    client: TestClient = env["client"]
    os_store: OrderStore = env["order_store"]
    p_store: ProductStore = env["product_store"]

    p_dom, cli = _crear_pedido(os_store, "R-030-GPS", "Cliente Mapa Log", "Domicilio")

    # Logística ve GPS de cadetes y puede editar coordenadas manuales del cliente
    r_mapa_log = client.get("/api/v1/clientes/mapa", headers=env["headers"]["log"])
    assert r_mapa_log.status_code == 200
    assert r_mapa_log.json()["puede_editar"] is True
    assert r_mapa_log.json()["puede_ver_cadetes"] is True

    r_coords = client.put(
        f"/api/v1/clientes/{cli.id}/coordenadas",
        headers=env["headers"]["log"],
        json={"lat": -34.6037, "lng": -58.3816},
    )
    assert r_coords.status_code == 200

    # Flujo completo: logística asigna -> cadete acepta -> reporta GPS -> entrega con excepción
    client.post(
        "/api/v1/reparto/asignaciones",
        headers=env["headers"]["log"],
        json={"cadete_username": "cadete_01", "pedido_ids": [p_dom.id]},
    )
    client.post(
        "/api/v1/reparto/aceptar-lote",
        headers=env["headers"]["cadete"],
        json={"client_tx_id": "tx-030-acep", "pedido_ids": [p_dom.id]},
    )
    client.post(
        "/api/v1/reparto/ubicacion",
        headers=env["headers"]["cadete"],
        json={"lat": -34.604, "lng": -58.382, "accuracy_m": 10},
    )

    # Tanto logística (vía X-Doc-Token) como admin ven GPS en vivo
    dt_log = crear_token_documento(env["users"]["log"], recurso="mapa-clientes")
    r_gps_log = client.get("/api/v1/reparto/ubicaciones", headers={"X-Doc-Token": dt_log})
    assert r_gps_log.status_code == 200
    assert len(r_gps_log.json()["cadetes"]) == 1
    assert client.get("/api/v1/reparto/ubicaciones", headers=env["headers"]["admin"]).status_code == 200
    assert client.get("/api/v1/reparto/ubicaciones", headers=env["headers"]["oper"]).status_code == 403

    # Cadete entrega con excepción -> ambos (log_01 y admin_030) reciben alerta en Chat Equipo
    r_ent = client.post(
        f"/api/v1/reparto/pedidos/{p_dom.id}/entregar",
        headers=env["headers"]["cadete"],
        json={
            "client_tx_id": "tx-030-exc",
            "lat": -34.6100,
            "lng": -58.3816,
            "forzar_excepcion": True,
            "motivo_excepcion": "Cliente recibió en esquina por calle cortada",
        },
    )
    assert r_ent.status_code == 200
    assert any("R-030-GPS" in m.mensaje for m in os_store.listar_mensajes_chat(usuario="log_01"))
    assert any("R-030-GPS" in m.mensaje for m in os_store.listar_mensajes_chat(usuario="admin_030"))
    assert all("R-030-GPS" not in m.mensaje for m in os_store.listar_mensajes_chat(usuario="oper_01"))
    assert any(n["notification_type"] == "entrega_reparto_excepcion" for n in p_store.list_admin_notifications(limit=10))


def test_escenario_4_aislamiento_operativo_demora_y_chatbot_logistica(tmp_path: Path):
    env = _crear_entorno_030(tmp_path)
    client: TestClient = env["client"]
    os_store: OrderStore = env["order_store"]

    p_loc, _ = _crear_pedido(os_store, "R-030-LOC", "Cliente Local", "Comisionista")
    linea = os_store.obtener_lineas_pedido(p_loc.id)[0]
    env_p = os_store.crear_envio_parcial(
        p_loc.id, [(linea["id"], 1)], bultos=1, logistica="Comisionista", usuario="oper_01", rol="operador"
    )
    os_store.avanzar_estado_envio(env_p["id"], "despachado", usuario="desp_01", rol="despachador")

    # Logística SÍ puede consultar envíos sin entrega y registrar demora logística
    assert client.get("/api/v1/despacho/envios/sin-entrega", headers=env["headers"]["log"]).status_code == 200
    futura = (date.today() + timedelta(days=2)).isoformat()
    r_dem = client.post(
        f"/api/v1/despacho/envios/{env_p['id']}/demora",
        headers=env["headers"]["log"],
        json={"motivo": "Transporte reprogramado por lluvia", "fecha_estimada": futura},
    )
    assert r_dem.status_code == 200

    # Logística bloqueado (403) en despacho QR, escáner, configuración global mapa y rutas de cadete
    assert client.post("/api/v1/despacho/escanear", headers=env["headers"]["log"], json={"codigo": "R-030-LOC"}).status_code == 403
    assert client.get("/api/v1/reparto/mis-asignaciones", headers=env["headers"]["log"]).status_code == 403
    assert client.get("/api/v1/clientes/mapa/config", headers=env["headers"]["log"]).status_code == 403

    # Chatbot SoD
    assert es_intencion_autorizada("logistica", "pedidos") is True
    assert es_intencion_autorizada("logistica", "estancados") is True
    assert es_intencion_autorizada("logistica", "buscar_stock") is False
    assert es_intencion_autorizada("logistica", "auditoria") is False

    # Sidebar minimalista de logística
    fake_ui = SimpleNamespace(
        usuario_actual=env["users"]["log"],
        alternar_chat_flotante=lambda *_a: None,
        mostrar_manual_usuario=lambda *_a: None,
        mostrar_command_palette=lambda *_a: None,
    )
    secciones = obtener_secciones_rol(fake_ui)
    titulos = [s.titulo for s in secciones]
    assert titulos == ["LOGÍSTICA Y REPARTO", "HERRAMIENTAS"]


def test_escenario_5_acl_manual_logistica_y_limite_modular(tmp_path: Path):
    root = tmp_path
    manual_log = root / "Documentacion" / "Manual_Logistica.pdf"
    catalogo = root / "Descuentos" / "Productos.xlsx"

    assert rol_autorizado_para_documento("logistica", manual_log, root, es_qa=False)[0] is True
    assert rol_autorizado_para_documento("administrador", manual_log, root, es_qa=False)[0] is True
    assert rol_autorizado_para_documento("master", manual_log, root, es_qa=False)[0] is True
    for ajeno in ("operador", "picker", "despachador", "cadete", "consulta"):
        assert rol_autorizado_para_documento(ajeno, manual_log, root, es_qa=False)[0] is False

    assert rol_autorizado_para_documento("logistica", catalogo, root, es_qa=False)[0] is False
    assert len(Path("src/ui/dialogs/dlg_asignacion_reparto.py").read_text(encoding="utf-8").splitlines()) < 300

"""Suite integral de pruebas para Feature 025: Mapa Interactivo de Clientes (OSM / Leaflet)."""

from __future__ import annotations

import io
import json
import math
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import urllib.error

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from src.api.deps import crear_sesion, crear_token_documento, get_order_store, get_user_store
from src.api.v1.clientes_mapa import get_geocoder_service, get_maps_config_store
from src.api.v1.router import api_v1_router
from src.auth import UserStore
from src.core.sqlite_utils import sqlite_connection
from src.integrations.osm_geocoder_service import (
    DEFAULT_REGION_BIAS,
    MapsConfigStore,
    NominatimGeocoder,
    ResultadoGeocodificacion,
    construir_query_con_sesgo,
    geocodificar_cliente_individual,
    geocodificar_lote_clientes,
    validar_coordenadas_geograficas,
)
from src.orders import OrderStore
from src.orders.schema import ORDERS_SCHEMA_VERSION, inicializar_esquema_pedidos
from src.server_app.maps_routes import registrar_rutas_mapa_clientes
from src.server_app.middleware import configurar_middlewares_http
from src.server_app.static_routes import registrar_rutas_pwa
from src.ui.components.sidebar_sections import obtener_secciones_rol


class _FakeGeocoder:
    """Geocodificador determinístico para tests sin tráfico externo."""

    def __init__(self, respuestas: dict[str, ResultadoGeocodificacion] | None = None) -> None:
        self.respuestas = respuestas or {}
        self.llamadas: list[tuple[str, str, str]] = []

    def geocode(
        self,
        direccion: str,
        *,
        region_defecto: str = DEFAULT_REGION_BIAS,
        country_code: str = "ar",
    ) -> ResultadoGeocodificacion:
        self.llamadas.append((direccion, region_defecto, country_code))
        if direccion in self.respuestas:
            return self.respuestas[direccion]
        return ResultadoGeocodificacion(
            estado="ok",
            lat=-34.603722,
            lng=-58.381592,
            direccion_normalizada=f"{direccion}, Buenos Aires, Argentina",
            fuente="nominatim",
            mensaje="OK mock",
        )


def _crear_app_mapa_aislada(
    tmp_path: Path,
    geocoder: _FakeGeocoder | None = None,
) -> tuple[FastAPI, TestClient, UserStore, OrderStore, MapsConfigStore, _FakeGeocoder, dict[str, str]]:
    user_store = UserStore(tmp_path / "users.sqlite3")
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    cfg_store = MapsConfigStore(tmp_path / "maps_config.json")
    fake_geo = geocoder or _FakeGeocoder()

    app = FastAPI()
    configurar_middlewares_http(app, no_cdn=True)
    app.include_router(api_v1_router)
    registrar_rutas_mapa_clientes(app)
    registrar_rutas_pwa(app, Path(__file__).resolve().parents[1] / "assets")

    app.dependency_overrides[get_user_store] = lambda: user_store
    app.dependency_overrides[get_order_store] = lambda: order_store
    app.dependency_overrides[get_geocoder_service] = lambda: fake_geo
    app.dependency_overrides[get_maps_config_store] = lambda: cfg_store

    tokens: dict[str, str] = {}
    roles_usuarios = [
        ("usr_master", "master"),
        ("usr_admin", "administrador"),
        ("usr_oper", "operador"),
        ("usr_desp", "despachador"),
        ("usr_cons", "consulta"),
        ("usr_pick", "picker"),
    ]
    for username, role in roles_usuarios:
        u = user_store.create_user(username, "ClaveSegura123!", role=role, nombre=username)
        tokens[role] = crear_sesion(u)

    client = TestClient(app)
    return app, client, user_store, order_store, cfg_store, fake_geo, tokens


# ---------------------------------------------------------------------------
# 1. Migración v11 -> v12 idempotente y preservación de datos
# ---------------------------------------------------------------------------


def test_migracion_v11_a_v12_idempotente_y_preserva_clientes(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy_v11.sqlite3"
    # Simular base en v11 previa a columnas de geolocalización
    with sqlite_connection(db_path) as conn, conn:
        inicializar_esquema_pedidos(conn, db_path)
        conn.execute("DROP TABLE clientes")
        conn.execute(
            """
            CREATE TABLE clientes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL COLLATE NOCASE UNIQUE,
                activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                codigo TEXT NOT NULL DEFAULT '',
                direccion TEXT NOT NULL DEFAULT ''
            )
            """
        )
        conn.execute(
            "INSERT INTO clientes (nombre, activo, codigo, direccion) VALUES (?, 1, ?, ?)",
            ("Distribuidora Sur", "C-101", "Av. Mitre 1500, Avellaneda"),
        )
        conn.execute("UPDATE schema_migrations SET version = 11 WHERE domain = 'orders'")
        conn.execute("PRAGMA user_version = 11")

    store = OrderStore(db_path)
    with sqlite_connection(db_path) as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        idx = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name='idx_clientes_geocode_estado'"
        ).fetchone()
        # Re-ejecutar inicialización para garantizar idempotencia
        inicializar_esquema_pedidos(conn, db_path)

    assert version == ORDERS_SCHEMA_VERSION
    assert version >= 12
    assert idx is not None

    clientes = store.listar_clientes()
    assert len(clientes) == 1
    assert clientes[0].nombre == "Distribuidora Sur"
    assert clientes[0].direccion == "Av. Mitre 1500, Avellaneda"
    assert clientes[0].lat is None
    assert clientes[0].lng is None
    assert clientes[0].geocode_estado == "pendiente"


# ---------------------------------------------------------------------------
# 2. Sesgo geográfico, Nominatim mockeado, caché SQLite y lote con tope 25
# ---------------------------------------------------------------------------


def test_sesgo_geografico_y_nominatim_mockeado() -> None:
    assert construir_query_con_sesgo("Av. Corrientes 1234", DEFAULT_REGION_BIAS) == (
        "Av. Corrientes 1234, Buenos Aires, Argentina"
    )
    assert construir_query_con_sesgo(
        "Av. Corrientes 1234, Buenos Aires, Argentina", DEFAULT_REGION_BIAS
    ) == "Av. Corrientes 1234, Buenos Aires, Argentina"

    capturado: dict[str, str] = {}

    class _FakeResp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    class _FakeOpener:
        def open(self, req, timeout=8.0):
            capturado["url"] = req.full_url
            capturado["ua"] = req.get_header("User-agent") or ""
            payload = json.dumps(
                [
                    {
                        "lat": "-34.603722",
                        "lon": "-58.381592",
                        "display_name": "Av. Corrientes 1234, CABA, Buenos Aires, Argentina",
                    }
                ]
            ).encode("utf-8")
            return _FakeResp(payload)

    geocoder = NominatimGeocoder(timeout_seg=5.0)
    with patch("urllib.request.build_opener", return_value=_FakeOpener()):
        res = geocoder.geocode("Av. Corrientes 1234")

    assert res.estado == "ok"
    assert res.lat == pytest.approx(-34.603722, abs=1e-6)
    assert res.lng == pytest.approx(-58.381592, abs=1e-6)
    assert capturado["url"].startswith("https://nominatim.openstreetmap.org/search?")
    assert "countrycodes=ar" in capturado["url"]
    assert "Buenos+Aires" in capturado["url"]
    assert "StockAgent" in capturado["ua"]


def test_cache_sqlite_evita_rellamadas_y_lote_respeta_tope_25(tmp_path: Path) -> None:
    store = OrderStore(tmp_path / "pedidos.sqlite3")
    cfg_store = MapsConfigStore(tmp_path / "maps_config.json")
    fake_geo = _FakeGeocoder()

    cliente = store.crear_cliente("Ferretería Norte", codigo="FN1", direccion="Av. Cabildo 2100")

    res1 = geocodificar_cliente_individual(
        store, cliente.id, geocoder=fake_geo, config_store=cfg_store, usuario="oper1"
    )
    assert res1["geocode_estado"] == "ok"
    assert res1["desde_cache"] is False
    assert len(fake_geo.llamadas) == 1

    # Segunda consulta usa caché SQLite (0 llamadas externas adicionales)
    res2 = geocodificar_cliente_individual(
        store, cliente.id, geocoder=fake_geo, config_store=cfg_store, usuario="oper1"
    )
    assert res2["desde_cache"] is True
    assert len(fake_geo.llamadas) == 1

    # Crear 28 clientes adicionales pendientes y verificar tope máximo 25 en lote
    for i in range(28):
        store.crear_cliente(f"Cliente Lote {i:02d}", direccion=f"Calle Falsa {100 + i}")

    fake_geo.llamadas.clear()
    lote = geocodificar_lote_clientes(
        store,
        limite=50,  # Debe recortarse a 25
        pausa_seg=0.0,
        geocoder=fake_geo,
        config_store=cfg_store,
        usuario="oper1",
    )
    assert lote["procesados"] == 25
    assert lote["ubicados"] == 25
    assert len(fake_geo.llamadas) == 25

    auditoria = store.listar_auditoria(limit=10)
    assert any(a.accion == "CLIENTES_GEOCODIFICADOS" for a in auditoria)


# ---------------------------------------------------------------------------
# 3. Invalidación automática al modificar la dirección
# ---------------------------------------------------------------------------


def test_invalidacion_cache_solo_al_cambiar_direccion(tmp_path: Path) -> None:
    store = OrderStore(tmp_path / "pedidos.sqlite3")
    cfg_store = MapsConfigStore(tmp_path / "maps_config.json")
    fake_geo = _FakeGeocoder()

    cli = store.crear_cliente("Casa Gómez", direccion="Av. Rivadavia 5000")
    geocodificar_cliente_individual(store, cli.id, geocoder=fake_geo, config_store=cfg_store)

    # Cambiar solo el nombre NO debe invalidar coordenadas
    mismo_dir = store.actualizar_cliente(cli.id, "Casa Gómez SRL", actualizar_pedidos=False)
    assert mismo_dir.geocode_estado == "ok"
    assert mismo_dir.lat is not None

    # Cambiar dirección SÍ invalida caché y pasa a 'pendiente'
    nueva_dir = store.actualizar_cliente(
        cli.id, "Casa Gómez SRL", actualizar_pedidos=False, direccion="Av. Belgrano 1200"
    )
    assert nueva_dir.geocode_estado == "pendiente"
    assert nueva_dir.lat is None
    assert nueva_dir.lng is None
    assert nueva_dir.direccion_normalizada == ""


# ---------------------------------------------------------------------------
# 4. Sin resultados, error de red/timeout y ajuste manual validado
# ---------------------------------------------------------------------------


def test_sin_resultados_error_red_y_coordenadas_manuales(tmp_path: Path) -> None:
    store = OrderStore(tmp_path / "pedidos.sqlite3")
    cfg_store = MapsConfigStore(tmp_path / "maps_config.json")

    c1 = store.crear_cliente("Cliente Inexistente", direccion="Calle Inventada 99999")
    c2 = store.crear_cliente("Cliente Timeout", direccion="Av. 9 de Julio 100")

    fake_geo = _FakeGeocoder(
        respuestas={
            "Calle Inventada 99999": ResultadoGeocodificacion(
                estado="sin_resultados", mensaje="Sin coincidencias"
            ),
            "Av. 9 de Julio 100": ResultadoGeocodificacion(estado="error", mensaje="Timeout"),
        }
    )

    r1 = geocodificar_cliente_individual(store, c1.id, geocoder=fake_geo, config_store=cfg_store)
    r2 = geocodificar_cliente_individual(store, c2.id, geocoder=fake_geo, config_store=cfg_store)
    assert r1["geocode_estado"] == "sin_resultados"
    assert r1["lat"] is None
    assert r2["geocode_estado"] == "error"
    assert r2["lat"] is None

    # Verificar manejo de URLError en NominatimGeocoder real sin caer en excepción
    class _BrokenOpener:
        def open(self, req, timeout=8.0):
            raise urllib.error.URLError("sin red")

    with patch("urllib.request.build_opener", return_value=_BrokenOpener()):
        res_net = NominatimGeocoder().geocode("Av. 9 de Julio 100")
    assert res_net.estado == "error"

    # Validaciones estrictas de coordenadas manuales
    for bad_lat, bad_lng in [(0.0, 0.0), (95.0, -58.0), (-34.6, 200.0), (math.nan, -58.0), (math.inf, 10.0)]:
        with pytest.raises(ValueError):
            validar_coordenadas_geograficas(bad_lat, bad_lng)

    actualizado = store.fijar_coordenadas_manuales_cliente(
        c1.id, -34.6158, -58.4333, usuario="admin_test"
    )
    assert actualizado.geocode_estado == "manual"
    assert actualizado.geocode_fuente == "manual"
    assert actualizado.lat == pytest.approx(-34.6158, abs=1e-6)
    assert any(a.accion == "CLIENTE_UBICACION_MANUAL" for a in store.listar_auditoria(limit=5))


# ---------------------------------------------------------------------------
# 5. Filtros operativos (todos / turno / despacho) + búsqueda
# ---------------------------------------------------------------------------


def test_filtros_operativos_mapa_y_busqueda(tmp_path: Path) -> None:
    store = OrderStore(tmp_path / "pedidos.sqlite3")
    c_armado = store.crear_cliente("Logística Alfa", codigo="ALF1", direccion="Av. San Martín 400")
    c_cerrado = store.crear_cliente("Comercial Beta", codigo="BET2", direccion="Av. Córdoba 800")
    store.crear_cliente("Sin Pedidos Gamma", codigo="GAM3", direccion="Calle 50 100")

    # Pedido activo del turno y listo para despacho ('armado', cierre_id=NULL)
    store.registrar_pedido(
        nota_pedido="NP-MAP-001",
        numero_pedido="0001",
        cliente=c_armado.nombre,
        bultos=2,
        logistica="Transporte",
        armador="Oper",
        tipo_archivo="pdf",
        nombre_archivo="p1.pdf",
        agregado=False,
        articulos_descontados=5,
        resumen_items="SKU1 x5",
    )
    # Pedido despachado y cerrado
    p2 = store.registrar_pedido(
        nota_pedido="NP-MAP-002",
        numero_pedido="0002",
        cliente=c_cerrado.nombre,
        bultos=1,
        logistica="Domicilio",
        armador="Oper",
        tipo_archivo="pdf",
        nombre_archivo="p2.pdf",
        agregado=False,
        articulos_descontados=3,
        resumen_items="SKU1 x3",
    )
    with sqlite_connection(store.database_path) as conn, conn:
        conn.execute("UPDATE pedidos SET cierre_id = 99, estado_despacho = 'despachado' WHERE id = ?", (p2.id,))

    todos = store.listar_clientes_para_mapa("todos")
    turno = store.listar_clientes_para_mapa("turno")
    despacho = store.listar_clientes_para_mapa("despacho")
    buscados = store.listar_clientes_para_mapa("todos", busqueda="San Martín")

    assert len(todos) == 3
    assert [c["nombre"] for c in turno] == ["Logística Alfa"]
    assert turno[0]["pedidos_turno"] == 1
    assert [c["nombre"] for c in despacho] == ["Logística Alfa"]
    assert despacho[0]["pedidos_listos_despacho"] == 1
    assert [c["nombre"] for c in buscados] == ["Logística Alfa"]


# ---------------------------------------------------------------------------
# 6. Matriz SoD completa (6 roles), 401, /mapa-clientes, CSP y anti-XSS
# ---------------------------------------------------------------------------


def test_api_sod_seis_roles_y_ruta_protegida_csp(tmp_path: Path) -> None:
    _app, client, user_store, order_store, _cfg_store, _fake_geo, tokens = _crear_app_mapa_aislada(tmp_path)
    cli = order_store.crear_cliente("Cliente API", codigo="API1", direccion="Av. Callao 500")

    # Sin autenticación -> 401
    assert client.get("/api/v1/clientes/mapa").status_code == 401
    assert client.post("/api/v1/clientes/geocodificar-lote", json={}).status_code == 401
    assert client.get("/mapa-clientes").status_code == 401

    # Lectura GET /api/v1/clientes/mapa y flag puede_editar por SoD
    for rol_ok in ("administrador", "operador", "despachador", "consulta"):
        r = client.get("/api/v1/clientes/mapa", headers={"Authorization": f"Bearer {tokens[rol_ok]}"})
        assert r.status_code == 200, f"Rol {rol_ok} debería poder leer mapa"
        data_mapa = r.json()
        assert data_mapa["resumen"]["total"] == 1
        assert data_mapa["puede_editar"] is (rol_ok in ("administrador", "operador"))
    for rol_no in ("picker", "master"):
        r = client.get("/api/v1/clientes/mapa", headers={"Authorization": f"Bearer {tokens[rol_no]}"})
        assert r.status_code == 403, f"Rol {rol_no} debe ser bloqueado por SoD"

    # Escritura / Geocodificación / Coordenadas manuales
    for rol_ok in ("administrador", "operador"):
        r_geo = client.post(
            f"/api/v1/clientes/{cli.id}/geocodificar",
            json={"forzar": True},
            headers={"Authorization": f"Bearer {tokens[rol_ok]}"},
        )
        assert r_geo.status_code == 200
        r_man = client.put(
            f"/api/v1/clientes/{cli.id}/coordenadas",
            json={"lat": -34.60, "lng": -58.39},
            headers={"Authorization": f"Bearer {tokens[rol_ok]}"},
        )
        assert r_man.status_code == 200
    for rol_no in ("despachador", "consulta", "picker", "master"):
        assert (
            client.post(
                f"/api/v1/clientes/{cli.id}/geocodificar",
                json={},
                headers={"Authorization": f"Bearer {tokens[rol_no]}"},
            ).status_code
            == 403
        )
        assert (
            client.put(
                f"/api/v1/clientes/{cli.id}/coordenadas",
                json={"lat": -34.60, "lng": -58.39},
                headers={"Authorization": f"Bearer {tokens[rol_no]}"},
            ).status_code
            == 403
        )

    # Coordenadas (0, 0) rechazadas con 400
    r_zero = client.put(
        f"/api/v1/clientes/{cli.id}/coordenadas",
        json={"lat": 0.0, "lng": 0.0},
        headers={"Authorization": f"Bearer {tokens['operador']}"},
    )
    assert r_zero.status_code == 400

    # Configuración global: solo administrador y master
    for rol_ok in ("administrador", "master"):
        r_cfg = client.put(
            "/api/v1/clientes/mapa/config",
            json={"habilitado": True, "region_defecto": "Córdoba, Argentina", "country_code": "ar"},
            headers={"Authorization": f"Bearer {tokens[rol_ok]}"},
        )
        assert r_cfg.status_code == 200
        assert r_cfg.json()["region_defecto"] == "Córdoba, Argentina"
    for rol_no in ("operador", "despachador", "consulta", "picker"):
        assert (
            client.get(
                "/api/v1/clientes/mapa/config",
                headers={"Authorization": f"Bearer {tokens[rol_no]}"},
            ).status_code
            == 403
        )

    # Ruta /mapa-clientes protegida por ?dt= y CSP confinada
    u_oper = user_store.get_user_by_username("usr_oper")
    u_desp = user_store.get_user_by_username("usr_desp")
    u_pick = user_store.get_user_by_username("usr_pick")
    u_master = user_store.get_user_by_username("usr_master")
    dt_oper = crear_token_documento(u_oper, recurso="mapa-clientes")
    dt_desp = crear_token_documento(u_desp, recurso="mapa-clientes")
    dt_pick = crear_token_documento(u_pick, recurso="mapa-clientes")
    dt_master = crear_token_documento(u_master, recurso="mapa-clientes")

    r_html = client.get(f"/mapa-clientes?dt={dt_desp}")
    assert r_html.status_code == 200
    assert r_html.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert '<meta name="referrer" content="strict-origin-when-cross-origin" />' in r_html.text
    csp_mapa = r_html.headers.get("content-security-policy", "")
    assert "script-src 'self'" in csp_mapa
    assert "tile.openstreetmap.org" in csp_mapa
    assert "/vendor/leaflet/leaflet.js" in r_html.text
    assert "/js/clientes_mapa.js" in r_html.text
    assert 'id="btn-geocode-pending"' in r_html.text
    assert 'id="addr-modal"' in r_html.text
    assert "https://unpkg.com" not in r_html.text
    assert "https://cdn." not in r_html.text

    # El mismo ?dt= de despachador autoriza GET lectura pero NO escritura/geocodificación (SoD)
    r_api_dt = client.get(f"/api/v1/clientes/mapa?dt={dt_desp}")
    assert r_api_dt.status_code == 200
    assert r_api_dt.headers.get("referrer-policy") == "no-referrer"
    assert r_api_dt.json()["puede_editar"] is False
    csp_api = r_api_dt.headers.get("content-security-policy", "")
    assert "openstreetmap.org" not in csp_api
    assert client.post(f"/api/v1/clientes/{cli.id}/geocodificar?dt={dt_desp}", json={}).status_code == 403
    assert (
        client.put(
            f"/api/v1/clientes/{cli.id}/direccion?dt={dt_desp}",
            json={"direccion": "Av. Santa Fe 1500", "geocodificar": True},
        ).status_code
        == 403
    )

    # ?dt= de operador SÍ permite actualizar dirección + geocodificar en vivo desde el mapa
    r_dir_dt = client.put(
        f"/api/v1/clientes/{cli.id}/direccion?dt={dt_oper}",
        json={"direccion": "Av. Santa Fe 1500", "geocodificar": True},
    )
    assert r_dir_dt.status_code == 200
    data_dir = r_dir_dt.json()
    assert data_dir["direccion"] == "Av. Santa Fe 1500"
    assert data_dir["geocode_estado"] == "ok"
    assert data_dir["lat"] == pytest.approx(-34.603722, abs=1e-5)

    r_geo_dt = client.post(f"/api/v1/clientes/{cli.id}/geocodificar?dt={dt_oper}", json={"forzar": True})
    assert r_geo_dt.status_code == 200

    # Picker y Master bloqueados en /mapa-clientes y en PUT /direccion
    assert client.get(f"/mapa-clientes?dt={dt_pick}").status_code == 403
    assert client.get(f"/mapa-clientes?dt={dt_master}").status_code == 403
    assert client.get("/mapa-clientes?dt=token-invalido").status_code == 401
    for rol_no in ("despachador", "consulta", "picker", "master"):
        assert (
            client.put(
                f"/api/v1/clientes/{cli.id}/direccion",
                json={"direccion": "Av. Mitre 100", "geocodificar": True},
                headers={"Authorization": f"Bearer {tokens[rol_no]}"},
            ).status_code
            == 403
        )


def test_anti_xss_js_qa_sandbox_y_kill_switch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    js_lines = (repo_root / "assets" / "js" / "clientes_mapa.js").read_text(encoding="utf-8").splitlines()
    js_code = "\n".join(line for line in js_lines if not line.lstrip().startswith(("//", "*")))
    assert "innerHTML" not in js_code
    assert "outerHTML" not in js_code
    assert "insertAdjacentHTML" not in js_code
    assert "document.write" not in js_code
    assert (repo_root / "assets" / "vendor" / "leaflet" / "leaflet.js").is_file()
    assert (repo_root / "assets" / "vendor" / "leaflet" / "leaflet.css").is_file()

    # Aislamiento QA Sandbox en MapsConfigStore
    monkeypatch.setenv("STOCKAGENT_ENV", "qa")
    qa_store = MapsConfigStore()
    assert qa_store.path.parent.name == "data_qa"

    # Kill switch desactiva entrada en sidebar y devuelve 503 en /mapa-clientes
    dummy_ui = SimpleNamespace(
        usuario_actual=SimpleNamespace(role="operador"),
        alternar_chat_flotante=lambda _e=None: None,
        mostrar_manual_usuario=lambda _e=None: None,
        mostrar_command_palette=lambda _e=None: None,
        mostrar_crear_pedido=lambda _e=None: None,
        mostrar_dialogo_ola_picking=lambda _e=None: None,
        mostrar_historial_pedidos=lambda _e=None: None,
        mostrar_gestion_clientes=lambda _e=None: None,
        mostrar_descuento_mercado_libre=lambda _e=None: None,
        mostrar_cierre_mercado=lambda _e=None: None,
        mostrar_ingreso_fabrica=lambda _e=None: None,
        mostrar_dialogo_inventario_vivo=lambda _e=None: None,
        mostrar_cierre_jornada=lambda _e=None: None,
        mostrar_centro_reportes=lambda _e=None: None,
        abrir_informe=lambda _e=None: None,
        compartir_correo=lambda _e=None: None,
        compartir_whatsapp=lambda _e=None: None,
    )
    monkeypatch.setenv("STOCKAGENT_UI_MAPA_CLIENTES", "1")
    titulos_on = [item[0] for sec in obtener_secciones_rol(dummy_ui) for item in sec.items]
    assert "Mapa de Clientes" in titulos_on

    monkeypatch.setenv("STOCKAGENT_UI_MAPA_CLIENTES", "0")
    titulos_off = [item[0] for sec in obtener_secciones_rol(dummy_ui) for item in sec.items]
    assert "Mapa de Clientes" not in titulos_off

    _app, client, user_store, _order_store, _cfg_store, _fake_geo, _tokens = _crear_app_mapa_aislada(tmp_path)
    dt_oper = crear_token_documento(user_store.get_user_by_username("usr_oper"), recurso="mapa-clientes")
    assert client.get(f"/mapa-clientes?dt={dt_oper}").status_code == 503


def test_boton_mapa_clientes_abre_mapa_interactivo_directamente(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.ui.dialogs import dlg_mapa_clientes

    monkeypatch.setenv("STOCKAGENT_UI_MAPA_CLIENTES", "1")
    notificaciones: list[str] = []
    dialogos: list[object] = []
    urls_lanzadas: list[str] = []

    class _FakePage:
        web = True

        def launch_url(self, url: str, web_window_name: str | None = None) -> None:
            urls_lanzadas.append(url)

        def show_dialog(self, dlg: object) -> None:
            dialogos.append(dlg)

    fake_ui = SimpleNamespace(
        order_store=object(),
        usuario_actual=SimpleNamespace(username="oper1", role="operador"),
        page=_FakePage(),
        notificar=notificaciones.append,
    )

    dlg_mapa_clientes.mostrar_mapa_clientes(fake_ui)

    assert len(urls_lanzadas) == 1
    assert urls_lanzadas[0].startswith("/mapa-clientes?dt=")
    assert dialogos == []
    assert any("Mapa Interactivo" in msg for msg in notificaciones)

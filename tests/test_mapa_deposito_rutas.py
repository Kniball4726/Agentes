"""Pruebas integrales de Feature 026: Punto del Depósito (Pasteur 731), Distancias y Rutas OSRM."""

from __future__ import annotations

import io
import json
from pathlib import Path
from unittest.mock import patch
import urllib.error

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from src.api.deps import crear_sesion, crear_token_documento, get_order_store, get_user_store
from src.api.v1.clientes_mapa import (
    get_geocoder_service,
    get_maps_config_store,
    get_route_service,
)
from src.api.v1.router import api_v1_router
from src.auth import UserStore
from src.integrations.maps_config_store import (
    DEFAULT_DEPOSITO_DIRECCION,
    DEFAULT_DEPOSITO_LAT,
    DEFAULT_DEPOSITO_LNG,
    DEFAULT_DEPOSITO_NOMBRE,
    MapsConfigStore,
    ResultadoGeocodificacion,
)
from src.integrations.osm_routing_service import (
    OsrmRouteService,
    ResultadoRutaMapa,
    calcular_ruta_deposito_a_cliente,
    haversine_km,
    limpiar_cache_rutas,
)
from src.orders import OrderStore
from src.server_app.maps_routes import registrar_rutas_mapa_clientes
from src.server_app.middleware import configurar_middlewares_http
from src.server_app.static_routes import registrar_rutas_pwa


class _FakeGeocoder:
    def __init__(self, lat: float = -34.5880, lng: float = -58.4105) -> None:
        self.lat = lat
        self.lng = lng
        self.llamadas: list[str] = []

    def geocode(self, direccion: str, *, region_defecto: str = "", country_code: str = "ar") -> ResultadoGeocodificacion:
        self.llamadas.append(direccion)
        if "INEXISTENTE" in direccion.upper():
            return ResultadoGeocodificacion(estado="sin_resultados", mensaje="Sin coincidencias")
        return ResultadoGeocodificacion(
            estado="ok",
            lat=self.lat,
            lng=self.lng,
            direccion_normalizada=f"{direccion}, Buenos Aires, Argentina",
            fuente="nominatim",
            mensaje="OK",
        )


class _FakeRouteProvider:
    def __init__(self, *, fallar: bool = False) -> None:
        self.fallar = fallar
        self.llamadas = 0

    def calcular_ruta(
        self,
        origen_lat: float,
        origen_lng: float,
        destino_lat: float,
        destino_lng: float,
    ) -> ResultadoRutaMapa:
        self.llamadas += 1
        if self.fallar:
            raise urllib.error.URLError("Sin red")
        recta = round(haversine_km(origen_lat, origen_lng, destino_lat, destino_lng), 2)
        return ResultadoRutaMapa(
            modo="calles",
            distancia_km=round(recta * 1.28, 2),
            distancia_linea_recta_km=recta,
            duracion_min=13.5,
            geometria=(
                (origen_lat, origen_lng),
                ((origen_lat + destino_lat) / 2.0, (origen_lng + destino_lng) / 2.0),
                (destino_lat, destino_lng),
            ),
            desde_cache=False,
            fuente="osrm",
            mensaje="Ruta vehicular mock.",
        )


def _crear_app_aislada(
    tmp_path: Path,
    *,
    route_provider: object | None = None,
    geocoder: _FakeGeocoder | None = None,
) -> tuple[TestClient, UserStore, OrderStore, MapsConfigStore, dict[str, str]]:
    user_store = UserStore(tmp_path / "users.sqlite3")
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    cfg_store = MapsConfigStore(tmp_path / "maps_config.json")
    geo = geocoder or _FakeGeocoder()
    prov = route_provider or _FakeRouteProvider()

    app = FastAPI()
    configurar_middlewares_http(app, no_cdn=True)
    app.include_router(api_v1_router)
    registrar_rutas_mapa_clientes(app)
    registrar_rutas_pwa(app, Path(__file__).resolve().parents[1] / "assets")

    app.dependency_overrides[get_user_store] = lambda: user_store
    app.dependency_overrides[get_order_store] = lambda: order_store
    app.dependency_overrides[get_geocoder_service] = lambda: geo
    app.dependency_overrides[get_maps_config_store] = lambda: cfg_store
    app.dependency_overrides[get_route_service] = lambda: prov

    tokens: dict[str, str] = {}
    for uname, rol in (
        ("u_master", "master"),
        ("u_admin", "administrador"),
        ("u_oper", "operador"),
        ("u_desp", "despachador"),
        ("u_cons", "consulta"),
        ("u_pick", "picker"),
    ):
        usr = user_store.create_user(
            uname,
            "ClaveSegura#2026",
            rol,
            creator_role="master",
            nombre=f"Nombre {rol}",
        )
        tokens[rol] = crear_sesion(usr, store=user_store)

    return TestClient(app), user_store, order_store, cfg_store, tokens


# ---------------------------------------------------------------------------
# 1. Dominio puro: MapsConfigStore retrocompatible, Haversine y OSRM caché/fallback
# ---------------------------------------------------------------------------

def test_maps_config_defaults_pasteur_731_y_retrocompatibilidad(tmp_path: Path) -> None:
    cfg_path = tmp_path / "maps_config.json"
    store = MapsConfigStore(cfg_path)

    # Escenario 1: defaults de Depósito Pasteur 731 sin archivo previo
    cfg_def = store.cargar()
    assert cfg_def.deposito_nombre == DEFAULT_DEPOSITO_NOMBRE
    assert cfg_def.deposito_direccion == DEFAULT_DEPOSITO_DIRECCION
    assert cfg_def.deposito_lat == pytest.approx(DEFAULT_DEPOSITO_LAT, abs=1e-5)
    assert cfg_def.deposito_lng == pytest.approx(DEFAULT_DEPOSITO_LNG, abs=1e-5)

    # Retrocompatibilidad: JSON legacy de Feature 025 sin claves deposito_*
    cfg_path.write_text(
        json.dumps({"habilitado": True, "region_defecto": "CABA, Argentina", "country_code": "ar"}),
        encoding="utf-8",
    )
    cfg_legacy = store.cargar()
    assert cfg_legacy.region_defecto == "CABA, Argentina"
    assert cfg_legacy.deposito_direccion == DEFAULT_DEPOSITO_DIRECCION

    # Validación de coordenadas inválidas del depósito
    with pytest.raises(ValueError):
        store.guardar(habilitado=True, region_defecto="CABA", deposito_lat=0.0, deposito_lng=0.0)
    with pytest.raises(ValueError):
        store.guardar(habilitado=True, region_defecto="CABA", deposito_lat=95.0, deposito_lng=-58.4)


def test_haversine_y_osrm_cache_y_fallback_offline() -> None:
    limpiar_cache_rutas()
    # Pasteur 731 -> Obelisco (~1.89 km en línea recta)
    dist = haversine_km(-34.60069, -58.40195, -34.60372, -58.38159)
    assert 1.7 <= dist <= 2.1
    assert haversine_km(-34.60069, -58.40195, -34.60069, -58.40195) == pytest.approx(0.0, abs=1e-6)

    # Escenario 4: OsrmRouteService parsea GeoJSON [lng, lat] -> (lat, lng) y cachea segunda llamada
    payload_osrm = json.dumps(
        {
            "code": "Ok",
            "routes": [
                {
                    "distance": 2650.0,
                    "duration": 540.0,
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [
                            [-58.40195, -34.60069],
                            [-58.39100, -34.60200],
                            [-58.38159, -34.60372],
                        ],
                    },
                }
            ],
        }
    ).encode("utf-8")

    class _FakeOpener:
        def __init__(self) -> None:
            self.calls = 0

        def open(self, _req, timeout=8.0):
            self.calls += 1
            return io.BytesIO(payload_osrm)

    opener = _FakeOpener()
    srv = OsrmRouteService(usar_cache=True)
    with patch("urllib.request.build_opener", return_value=opener):
        r1 = srv.calcular_ruta(-34.60069, -58.40195, -34.60372, -58.38159)
        r2 = srv.calcular_ruta(-34.60069, -58.40195, -34.60372, -58.38159)

    assert opener.calls == 1
    assert r1.modo == "calles"
    assert r1.distancia_km == pytest.approx(2.65, abs=0.01)
    assert r1.duracion_min == pytest.approx(9.0, abs=0.1)
    assert r1.desde_cache is False
    assert r1.geometria[0] == (-34.60069, -58.40195)
    assert r2.desde_cache is True

    # Invalidación de caché limpia rutas previas
    limpiar_cache_rutas()
    with patch("urllib.request.build_opener", return_value=opener):
        r3 = srv.calcular_ruta(-34.60069, -58.40195, -34.60372, -58.38159)
    assert opener.calls == 2
    assert r3.desde_cache is False

    # Escenario 5: degradación elegante ante fallo de red o modo deshabilitado
    r_err = calcular_ruta_deposito_a_cliente(
        -34.60069, -58.40195, -34.60372, -58.38159,
        habilitado=True,
        provider=_FakeRouteProvider(fallar=True),
    )
    assert r_err.modo == "linea_recta"
    assert r_err.duracion_min is None
    assert r_err.fuente == "haversine"
    assert len(r_err.geometria) == 2

    r_off = calcular_ruta_deposito_a_cliente(
        -34.60069, -58.40195, -34.60372, -58.38159,
        habilitado=False,
        provider=_FakeRouteProvider(),
    )
    assert r_off.modo == "linea_recta"
    assert r_off.duracion_min is None


# ---------------------------------------------------------------------------
# 2. Integración API v1: depósito, distancias, rutas, SoD, auditoría y QA/CSP
# ---------------------------------------------------------------------------

def test_api_deposito_distancias_rutas_y_sod(tmp_path: Path) -> None:
    limpiar_cache_rutas()
    fake_route = _FakeRouteProvider()
    fake_geo = _FakeGeocoder(lat=-34.5880, lng=-58.4105)
    client, user_store, order_store, _cfg, tokens = _crear_app_aislada(
        tmp_path,
        route_provider=fake_route,
        geocoder=fake_geo,
    )

    c_cerca = order_store.crear_cliente("Cliente Cerca", direccion="Av. Corrientes 2400")
    c_lejos = order_store.crear_cliente("Cliente Lejos", direccion="Av. Cabildo 2000")
    c_sin = order_store.crear_cliente("Cliente Sin Coords", direccion="")
    order_store.fijar_coordenadas_manuales_cliente(c_cerca.id, -34.6042, -58.4005, usuario="u_oper")
    order_store.fijar_coordenadas_manuales_cliente(c_lejos.id, -34.5618, -58.4565, usuario="u_oper")

    # Escenario 1 y 2: GET /api/v1/clientes/mapa devuelve depósito Pasteur 731 + distancia_deposito_km
    r_mapa = client.get(
        "/api/v1/clientes/mapa",
        headers={"Authorization": f"Bearer {tokens['despachador']}"},
    )
    assert r_mapa.status_code == 200
    body = r_mapa.json()
    assert body["deposito"]["nombre"] == DEFAULT_DEPOSITO_NOMBRE
    assert "Pasteur 731" in body["deposito"]["direccion"]
    por_id = {c["id"]: c for c in body["clientes"]}
    assert por_id[c_cerca.id]["distancia_deposito_km"] is not None
    assert por_id[c_lejos.id]["distancia_deposito_km"] > por_id[c_cerca.id]["distancia_deposito_km"]
    assert por_id[c_sin.id]["distancia_deposito_km"] is None

    # Escenario 4: GET /api/v1/clientes/{id}/ruta con sesión y con ?dt=
    u_desp = user_store.get_user_by_username("u_desp")
    dt_desp = crear_token_documento(u_desp, recurso="mapa-clientes")
    r_ruta = client.get(f"/api/v1/clientes/{c_cerca.id}/ruta?dt={dt_desp}")
    assert r_ruta.status_code == 200
    data_ruta = r_ruta.json()
    assert data_ruta["modo"] == "calles"
    assert data_ruta["distancia_km"] > 0
    assert data_ruta["duracion_min"] == pytest.approx(13.5, abs=0.1)
    assert len(data_ruta["geometria"]) == 3
    assert data_ruta["deposito"]["nombre"] == DEFAULT_DEPOSITO_NOMBRE

    # Escenario 7: SoD estricto en ruta (401 sin auth, 403 picker/master, 400 sin coords, 404 inexistente)
    assert client.get(f"/api/v1/clientes/{c_cerca.id}/ruta").status_code == 401
    for rol_ok in ("administrador", "operador", "despachador", "consulta"):
        assert (
            client.get(
                f"/api/v1/clientes/{c_cerca.id}/ruta",
                headers={"Authorization": f"Bearer {tokens[rol_ok]}"},
            ).status_code
            == 200
        )
    for rol_no in ("picker", "master"):
        assert (
            client.get(
                f"/api/v1/clientes/{c_cerca.id}/ruta",
                headers={"Authorization": f"Bearer {tokens[rol_no]}"},
            ).status_code
            == 403
        )
    assert (
        client.get(
            f"/api/v1/clientes/{c_sin.id}/ruta",
            headers={"Authorization": f"Bearer {tokens['operador']}"},
        ).status_code
        == 400
    )
    assert (
        client.get(
            "/api/v1/clientes/99999/ruta",
            headers={"Authorization": f"Bearer {tokens['operador']}"},
        ).status_code
        == 404
    )

    # Escenario 6: administrador actualiza dirección del depósito con geocodificación y auditoría
    r_put = client.put(
        "/api/v1/clientes/mapa/config",
        headers={"Authorization": f"Bearer {tokens['administrador']}"},
        json={
            "habilitado": True,
            "region_defecto": "Buenos Aires, Argentina",
            "country_code": "ar",
            "deposito_nombre": "Depósito Central Nuevo",
            "deposito_direccion": "Av. Santa Fe 3200",
            "geocodificar_deposito": True,
        },
    )
    assert r_put.status_code == 200
    cfg_resp = r_put.json()
    assert cfg_resp["deposito_nombre"] == "Depósito Central Nuevo"
    assert cfg_resp["deposito_lat"] == pytest.approx(-34.5880, abs=1e-4)
    assert fake_geo.llamadas == ["Av. Santa Fe 3200"]
    logs = order_store.listar_auditoria(limit=10)
    assert any(
        lg.accion == "MAPS_CONFIG_ACTUALIZADA" and "Depósito Central Nuevo" in lg.detalle
        for lg in logs
    )

    # Roles operativos no pueden cambiar la configuración del depósito
    for rol_no_cfg in ("operador", "despachador", "consulta", "picker"):
        assert (
            client.put(
                "/api/v1/clientes/mapa/config",
                headers={"Authorization": f"Bearer {tokens[rol_no_cfg]}"},
                json={"habilitado": True, "region_defecto": "Buenos Aires, Argentina"},
            ).status_code
            == 403
        )


def test_vista_html_js_csp_antixss_y_aislamiento_prod_qa(tmp_path: Path) -> None:
    client, user_store, _order_store, _cfg, _tokens = _crear_app_aislada(tmp_path)
    u_oper = user_store.get_user_by_username("u_oper")
    dt_oper = crear_token_documento(u_oper, recurso="mapa-clientes")

    # Escenario 1, 3 y 8: HTML sirve controles del depósito, ordenamiento, script geo y CSP connect-src 'self'
    r_html = client.get(f"/mapa-clientes?dt={dt_oper}")
    assert r_html.status_code == 200
    csp = r_html.headers.get("content-security-policy", "")
    assert "connect-src 'self'" in csp
    assert "router.project-osrm.org" not in csp
    assert 'id="sort-select"' in r_html.text
    assert 'id="btn-center-depot"' in r_html.text
    assert 'id="btn-clear-route"' in r_html.text
    assert "/js/clientes_mapa_geo.js" in r_html.text

    # Ruta estática del nuevo módulo JS responde 200
    r_js_geo = client.get("/js/clientes_mapa_geo.js")
    assert r_js_geo.status_code == 200
    assert "openstreetmap.org/directions" in r_js_geo.text

    # Anti-XSS estricto en ambos archivos JS del mapa
    repo_root = Path(__file__).resolve().parents[1]
    for nombre in ("clientes_mapa.js", "clientes_mapa_geo.js"):
        lineas = (repo_root / "assets" / "js" / nombre).read_text(encoding="utf-8").splitlines()
        codigo = "\n".join(ln for ln in lineas if not ln.lstrip().startswith(("//", "*")))
        assert "innerHTML" not in codigo
        assert "outerHTML" not in codigo

    # Escenario 8: aislamiento Prod vs. QA en MapsConfigStore
    store_prod = MapsConfigStore(tmp_path / "data" / "maps_config.json")
    store_qa = MapsConfigStore(tmp_path / "data_qa" / "maps_config.json")
    store_qa.guardar(
        habilitado=True,
        region_defecto="Buenos Aires, Argentina",
        deposito_nombre="Depósito QA",
        deposito_direccion="Calle QA 123",
        deposito_lat=-34.6100,
        deposito_lng=-58.4200,
    )
    assert store_prod.cargar().deposito_nombre == DEFAULT_DEPOSITO_NOMBRE
    assert store_qa.cargar().deposito_nombre == "Depósito QA"


def test_tema_sincronizado_dark_light_y_css_local(tmp_path: Path) -> None:
    from types import SimpleNamespace
    from src.ui.dialogs.mapa_clientes_views import construir_url_mapa_clientes

    client, user_store, _order_store, _cfg, _tokens = _crear_app_aislada(tmp_path)
    u_oper = user_store.get_user_by_username("u_oper")
    dt_oper = crear_token_documento(u_oper, recurso="mapa-clientes")

    r_dark = client.get(f"/mapa-clientes?dt={dt_oper}&theme=dark")
    assert r_dark.status_code == 200
    assert 'data-theme="dark"' in r_dark.text
    assert "/css/clientes_mapa.css" in r_dark.text
    assert 'id="btn-toggle-theme"' in r_dark.text

    r_light = client.get(f"/mapa-clientes?dt={dt_oper}&theme=light")
    assert r_light.status_code == 200
    assert 'data-theme="light"' in r_light.text

    r_css = client.get("/css/clientes_mapa.css")
    assert r_css.status_code == 200
    assert ".leaflet-tile-pane" in r_css.text

    url_dark = construir_url_mapa_clientes(
        SimpleNamespace(usuario_actual=u_oper, modo_oscuro=True, page=SimpleNamespace(web=True))
    )
    url_light = construir_url_mapa_clientes(
        SimpleNamespace(usuario_actual=u_oper, modo_oscuro=False, page=SimpleNamespace(web=True))
    )
    assert url_dark.startswith("/mapa-clientes?dt=") and url_dark.endswith("&theme=dark")
    assert url_light.startswith("/mapa-clientes?dt=") and url_light.endswith("&theme=light")


def test_sidebar_desplegable_minimalista_clientes_por_rol() -> None:
    from types import SimpleNamespace
    from src.ui.components.sidebar_sections import obtener_secciones_rol

    def _mock_itf(rol: str) -> SimpleNamespace:
        def noop(*_a, **_kw):
            return None
        return SimpleNamespace(
            usuario_actual=SimpleNamespace(username=f"u_{rol}", role=rol),
            mostrar_crear_pedido=noop,
            mostrar_dialogo_ola_picking=noop,
            mostrar_historial_pedidos=noop,
            mostrar_gestion_clientes=noop,
            mostrar_mapa_clientes=noop,
            mostrar_envios_sin_entrega=noop,
            mostrar_descuento_mercado_libre=noop,
            mostrar_cierre_mercado=noop,
            mostrar_ingreso_fabrica=noop,
            mostrar_dialogo_inventario_vivo=noop,
            mostrar_cierre_jornada=noop,
            mostrar_centro_reportes=noop,
            abrir_informe=noop,
            compartir_correo=noop,
            compartir_whatsapp=noop,
            alternar_chat_flotante=noop,
            mostrar_manual_usuario=noop,
            mostrar_command_palette=noop,
            mostrar_modulo_despacho=noop,
            mostrar_historial_cierres_admin=noop,
            mostrar_dialogo_anomalias=noop,
            mostrar_umbrales_sin_entrega=noop,
            mostrar_dashboard_metricas=noop,
            mostrar_estadisticas=noop,
            mostrar_dialogo_heatmap=noop,
            mostrar_gestion_usuarios=noop,
            mostrar_dialogo_backup=noop,
            mostrar_registro_auditoria=noop,
            mostrar_gestion_api_keys=noop,
            mostrar_estado_api=noop,
            mostrar_sesiones_api=noop,
            mostrar_gestion_ambientes=noop,
            confirmar_restaurar=noop,
            mostrar_dialogo_archivo_historico=noop,
            mostrar_configuracion_smtp=noop,
            mostrar_configuracion_telegram=noop,
            mostrar_sincronizacion_mercadolibre=noop,
            mostrar_configuracion_mapa=noop,
            mostrar_picking_guiado_full=noop,
            mostrar_descuento_mercado_full=noop,
            mostrar_control_ingreso_fabrica=noop,
            mostrar_dialogo_ingreso_rapido=noop,
            mostrar_dialogo_salida_rapida=noop,
        )

    for rol in ("operador", "administrador"):
        secciones = obtener_secciones_rol(_mock_itf(rol))
        por_titulo = {s.titulo: [it[0] for it in s.items] for s in secciones}
        assert "CLIENTES" in por_titulo
        assert por_titulo["CLIENTES"] == ["Gestión de Clientes", "Mapa de Clientes"]
        # Sin duplicados en otras secciones
        otros = [it for t, items in por_titulo.items() if t != "CLIENTES" for it in items]
        assert "Gestión de Clientes" not in otros
        assert "Mapa de Clientes" not in otros

    for rol_sin_desplegable in ("despachador", "consulta", "picker", "master"):
        titulos = [s.titulo for s in obtener_secciones_rol(_mock_itf(rol_sin_desplegable))]
        assert "CLIENTES" not in titulos

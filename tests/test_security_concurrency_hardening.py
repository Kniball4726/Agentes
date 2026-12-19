"""Pruebas de blindaje de seguridad, SoD estricto, concurrencia OMS, rate-limiting y paginación (Feature 027)."""

from __future__ import annotations

import inspect
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from src.api import deps
from src.api.rate_limit import SlidingWindowRateLimiter
from src.api.v1 import (
    auth as api_auth,
    clientes_mapa as api_clientes_mapa,
    despacho as api_despacho,
    documentos as api_documentos,
    escaner as api_escaner,
    escaner_planes as api_escaner_planes,
    inventario as api_inventario,
    productos as api_productos,
)
from src.api.v1.router import api_v1_router
from src.auth import USER_ROLES, UserStore
from src.core.exceptions import OrderValidationError
from src.integrations.maps_config_store import MapsConfigStore
from src.orders import OrderStore
from src.products import ProductStore
from src.server_app.middleware import _RegistroConexionesMiddleware


def _crear_pedido_base(order_store: OrderStore, nota: str = "REM-027-01", cantidad: int = 5):
    return order_store.registrar_pedido(
        nota_pedido=nota,
        numero_pedido="2701",
        cliente="Cliente Blindaje",
        bultos=2,
        logistica="Comisionista",
        armador="oper1",
        tipo_archivo="pdf",
        nombre_archivo=f"{nota}.pdf",
        articulos_descontados=cantidad,
        items=[("SKU-01", "Producto Alpha", cantidad)],
    )


def _crear_app_completa(tmp_path: Path):
    user_store = UserStore(tmp_path / "usuarios.sqlite3")
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    product_store = ProductStore(tmp_path / "productos.sqlite3")
    config_store = MapsConfigStore(tmp_path / "maps_config.json")

    product_store.import_template_once(
        [
            (3, "SKU-01", "Producto Alpha", 50),
            (4, "SKU-02", "Producto Beta", 30),
            (5, "SKU-03", "Producto Gamma", 20),
            (6, "SKU-04", "Producto Delta", 10),
        ]
    )

    tokens: dict[str, str] = {}
    users = {}
    for rol in USER_ROLES:
        uname = f"usr_{rol}"
        u = user_store.create_user(uname, "ClaveSegura123!", role=rol, creator_role="master", nombre=f"Nombre {rol}")
        user_store.reset_password(u.id, "ClaveSegura123!", updater_role="master", must_change=False)
        users[rol] = user_store.get_user_by_username(uname)
        tokens[rol] = deps.crear_sesion(users[rol], user_store)

    app = FastAPI()
    app.include_router(api_v1_router)
    app.dependency_overrides[deps.get_user_store] = lambda: user_store
    app.dependency_overrides[deps.get_order_store] = lambda: order_store
    app.dependency_overrides[deps.get_product_store] = lambda: product_store
    app.dependency_overrides[api_clientes_mapa.get_maps_config_store] = lambda: config_store

    mock_sm = MagicMock()
    mock_sm.comparar_stock_fisico.return_value = [
        {
            "codigo": "SKU-01",
            "nombre": "Producto Alpha",
            "stock_sistema": 50,
            "stock_fisico": 48,
            "diferencia": -2,
            "en_catalogo": True,
        }
    ]
    mock_sm.procesar_stock_fisico.side_effect = RuntimeError("detalle_interno_sql_secreto_12345")
    app.dependency_overrides[deps.get_stock_manager] = lambda: mock_sm

    api_auth._login_rate_limiter.clear()
    api_despacho._escanear_lote_limiter.clear()
    api_inventario._finalizar_inventario_limiter.clear()
    api_clientes_mapa._geocodificar_lote_limiter.clear()
    api_clientes_mapa._ruta_cliente_limiter.clear()

    return TestClient(app), user_store, order_store, product_store, config_store, users, tokens


# ---------------------------------------------------------------------------
# RF-01 · Integridad transaccional OMS y textos UTF-8 sin mojibake
# ---------------------------------------------------------------------------


def test_rf01_envio_parcial_consolida_duplicados_y_cancelacion_respeta_envios_abiertos(tmp_path: Path) -> None:
    order_store = OrderStore(tmp_path / "pedidos_rf01.sqlite3")
    ped = _crear_pedido_base(order_store, nota="REM-SPLIT-DUP", cantidad=5)
    item_id = order_store.obtener_lineas_pedido(ped.id)[0]["id"]

    # Duplicar pedido_item_id (3 + 3 = 6 > 5) debe rechazarse sin crear el envío
    with pytest.raises(OrderValidationError, match="Saldo insuficiente"):
        order_store.crear_envio_parcial(ped.id, [(item_id, 3), (item_id, 3)], usuario="op1", rol="operador")
    assert order_store.listar_envios_pedido(ped.id) == []

    # Duplicado válido (2 + 1 = 3 <= 5) consolida exactamente en 3 asignadas
    env = order_store.crear_envio_parcial(ped.id, [(item_id, 2), (item_id, 1)], usuario="op1", rol="operador")
    assert len(env["items"]) == 1
    assert env["items"][0]["cantidad"] == 3
    ln = order_store.obtener_lineas_pedido(ped.id)[0]
    assert ln["cantidad_asignada"] == 3

    # Con 3 unidades asignadas en envío abierto, solo 2 son libres cancelables (cancelar 4 falla)
    with pytest.raises(OrderValidationError, match="sin despachar"):
        order_store.cancelar_linea_pedido(ped.id, item_id, 4, motivo="Intento excesivo", usuario="op1", rol="operador")

    res_canc = order_store.cancelar_linea_pedido(ped.id, item_id, 2, motivo="Saldo libre", usuario="op1", rol="operador")
    assert res_canc["cantidad_cancelada"] == 2

    # Al despachar el envío abierto (3), despachada(3) + cancelada(2) == solicitada(5)
    order_store.avanzar_estado_envio(env["id"], "despachado", usuario="desp1", rol="despachador")
    ln_final = order_store.obtener_lineas_pedido(ped.id)[0]
    assert ln_final["cantidad_despachada"] + ln_final["cantidad_cancelada"] == ln_final["cantidad_solicitada"]


def test_rf01_actualizar_selectivo_eliminar_post_despacho_y_utf8_backorders(tmp_path: Path) -> None:
    order_store = OrderStore(tmp_path / "pedidos_rf01_core.sqlite3")
    ped = _crear_pedido_base(order_store, nota="REM-CORE-01", cantidad=4)
    item_id = order_store.obtener_lineas_pedido(ped.id)[0]["id"]

    # Actualización selectiva preserva cambios de otros campos
    p1 = order_store.actualizar_datos_pedido(ped.id, bultos=5, usuario="op1")
    p2 = order_store.actualizar_datos_pedido(ped.id, numero_guia="GUIA-777", usuario="op2")
    assert p1.bultos == 5
    assert p2.bultos == 5
    assert p2.numero_guia == "GUIA-777"

    # Backorders persisten UTF-8 limpio sin mojibake (Ã / Â / â†’)
    bo = order_store.registrar_backorder(ped.id, item_id, 2, prioridad="alta", usuario="op1", rol="operador")
    order_store.actualizar_backorder(bo["id"], prioridad="urgente", eta_estimada="2026-12-22", usuario="adm", rol="administrador")
    order_store.aplicar_asignacion_fifo_backorders("SKU-01", 2, usuario="adm", rol="administrador")
    audit_txt = "\n".join(lg.detalle for lg in order_store.listar_auditoria(limit=20))
    eventos_txt = "\n".join(str(ev.get("motivo", "")) for ev in order_store.listar_eventos_pedido(ped.id))
    for marcador in ("Ã", "Â·", "â†’"):
        assert marcador not in audit_txt
        assert marcador not in eventos_txt

    # Eliminar físicamente un pedido despachado queda bloqueado
    order_store.avanzar_estado_por_codigo("REM-CORE-01", usuario="desp1", nuevo_estado="despachado")
    with pytest.raises(OrderValidationError, match="eliminar físicamente"):
        order_store.eliminar_pedido(ped.id, motivo="No permitido", usuario="op1")


# ---------------------------------------------------------------------------
# RF-02 & RF-03 · Event loop libre, SoD estricto y saneamiento de errores
# ---------------------------------------------------------------------------


def test_rf02_endpoints_con_io_sincrono_no_son_corutinas_bloqueantes() -> None:
    handlers_sincronos = [
        deps.get_current_user,
        deps.require_document_access,
        api_auth.login,
        api_auth.crear_api_key,
        api_despacho.escanear_despacho,
        api_despacho.escanear_despacho_lote,
        api_despacho.listar_pedidos,
        api_despacho.obtener_pedido_por_remito,
        api_despacho.registrar_devolucion_pedido_api,
        api_productos.buscar_productos,
        api_productos.crear_reserva_stock,
        api_inventario.comparar_preliminar,
        api_inventario.finalizar_inventario,
        api_escaner.registrar_carga_productos_movil,
        api_escaner_planes.listar_planes_escaner,
        api_documentos.ver_documento,
    ]
    for fn in handlers_sincronos:
        assert not inspect.iscoroutinefunction(fn), f"{fn.__module__}.{fn.__name__} no debe bloquear el event loop"


def test_rf03_sod_estricto_bloquea_master_en_operaciones_y_sanea_errores(tmp_path: Path) -> None:
    client, _us, order_store, _ps, _cs, _users, tokens = _crear_app_completa(tmp_path)
    ped = _crear_pedido_base(order_store, nota="REM-SOD-01", cantidad=3)
    order_store.avanzar_estado_por_codigo("REM-SOD-01", usuario="desp", nuevo_estado="despachado")

    h_master = {"Authorization": f"Bearer {tokens['master']}"}
    h_picker = {"Authorization": f"Bearer {tokens['picker']}"}
    h_op = {"Authorization": f"Bearer {tokens['operador']}"}
    h_admin = {"Authorization": f"Bearer {tokens['administrador']}"}

    # Master bloqueado (403) en rutas operativas de despacho, productos e inventario
    assert client.get("/api/v1/despacho/pedidos", headers=h_master).status_code == 403
    assert client.get("/api/v1/despacho/pedidos/REM-SOD-01", headers=h_master).status_code == 403
    assert client.post("/api/v1/despacho/escanear", headers=h_master, json={"codigo": "REM-SOD-01"}).status_code == 403
    assert client.post(
        f"/api/v1/despacho/pedidos/{ped.id}/devolucion",
        headers=h_master,
        json={"motivo": "Intento master"},
    ).status_code == 403
    assert client.get("/api/v1/productos/buscar", headers=h_master).status_code == 403
    assert client.post(
        "/api/v1/inventario/comparar-preliminar",
        headers=h_master,
        json={"conteo": {"SKU-01": 10}},
    ).status_code == 403

    # Picker bloqueado en listado de pedidos de despacho
    assert client.get("/api/v1/despacho/pedidos", headers=h_picker).status_code == 403

    # Master conserva rutas administrativas
    assert client.get("/api/v1/auth/api-keys", headers=h_master).status_code == 200
    assert client.get("/api/v1/despacho/compensaciones", headers=h_master).status_code == 200
    assert client.get("/api/v1/clientes/mapa/config", headers=h_master).status_code == 200

    # HTTP 500 saneado en /inventario/finalizar (no expone excepción interna)
    resp_500 = client.post(
        "/api/v1/inventario/finalizar",
        headers=h_op,
        json={"conteo": {"SKU-01": 48}},
    )
    assert resp_500.status_code == 500
    assert "detalle_interno_sql_secreto_12345" not in resp_500.text

    # RuntimeError en geocodificador al actualizar config de mapa -> HTTP 503 controlado
    geocoder_falla = MagicMock()
    geocoder_falla.geocode.side_effect = RuntimeError("Nominatim fuera de servicio")
    client.app.dependency_overrides[api_clientes_mapa.get_geocoder_service] = lambda: geocoder_falla
    resp_503 = client.put(
        "/api/v1/clientes/mapa/config",
        headers=h_admin,
        json={
            "habilitado": True,
            "region_defecto": "Buenos Aires, Argentina",
            "country_code": "ar",
            "deposito_nombre": "Depósito Pasteur",
            "deposito_direccion": "Pasteur 731, Buenos Aires",
            "geocodificar_deposito": True,
        },
    )
    assert resp_503.status_code == 503


# ---------------------------------------------------------------------------
# RF-04 · Rate-limiting acotado y poda de memoria en middleware
# ---------------------------------------------------------------------------


def test_rf04_rate_limiter_acota_memoria_y_bloquea_429(tmp_path: Path) -> None:
    reloj = [1000.0]
    limiter = SlidingWindowRateLimiter(
        max_requests=2,
        window_seconds=60.0,
        max_keys=16,
        clock=lambda: reloj[0],
    )
    limiter.verificar("10.0.0.1")
    limiter.verificar("10.0.0.1")
    with pytest.raises(HTTPException) as exc_info:
        limiter.verificar("10.0.0.1")
    assert exc_info.value.status_code == 429

    # Avanza ventana -> expira y permite nuevamente
    reloj[0] += 61.0
    limiter.verificar("10.0.0.1")

    # Crecimiento acotado a max_keys (16)
    for idx in range(40):
        reloj[0] += 0.1
        limiter.verificar(f"10.0.1.{idx}")
    assert len(limiter.buckets) <= 16

    # Poda acotada en _RegistroConexionesMiddleware._ultimo_aviso
    _RegistroConexionesMiddleware._ultimo_aviso.clear()
    for idx in range(_RegistroConexionesMiddleware._MAX_CLIENTES_AVISO + 25):
        _RegistroConexionesMiddleware._ultimo_aviso[f"192.168.0.{idx}"] = 1.0 + idx * 0.01
    _RegistroConexionesMiddleware._podar_avisos_si_corresponde(ahora=10_000.0)
    assert len(_RegistroConexionesMiddleware._ultimo_aviso) < _RegistroConexionesMiddleware._MAX_CLIENTES_AVISO
    _RegistroConexionesMiddleware._ultimo_aviso.clear()


# ---------------------------------------------------------------------------
# RF-05 · Token efímero X-Doc-Token en Mapa de Clientes y limpieza de URL JS
# ---------------------------------------------------------------------------


def test_rf05_mapa_acepta_header_x_doc_token_y_js_limpia_url(tmp_path: Path) -> None:
    client, _us, order_store, _ps, _cs, users, _tokens = _crear_app_completa(tmp_path)
    cli = order_store.crear_cliente("Cliente Header Map", direccion="Av. Corrientes 1200, Buenos Aires")
    dt_op = deps.crear_token_documento(users["operador"], "mapa-clientes")

    # Lectura con cabecera X-Doc-Token (sin ?dt= en URL)
    r_get = client.get("/api/v1/clientes/mapa", headers={"X-Doc-Token": dt_op})
    assert r_get.status_code == 200
    assert r_get.json()["puede_editar"] is True

    # Escritura de coordenadas manuales también acepta X-Doc-Token para operador/admin
    r_put = client.put(
        f"/api/v1/clientes/{cli.id}/coordenadas",
        headers={"X-Doc-Token": dt_op},
        json={"lat": -34.6037, "lng": -58.3816},
    )
    assert r_put.status_code == 200
    assert r_put.json()["lat"] == pytest.approx(-34.6037)

    # Verificar que el script cliente limpia ?dt= vía history.replaceState y usa X-Doc-Token
    js_path = Path(__file__).resolve().parent.parent / "assets" / "js" / "clientes_mapa.js"
    js_txt = js_path.read_text(encoding="utf-8")
    assert "history.replaceState" in js_txt
    assert 'paramsUrl.delete("dt")' in js_txt
    assert 'headers["X-Doc-Token"] = docToken' in js_txt
    assert js_txt.count("async function apiObtenerRutaCliente(") == 1


# ---------------------------------------------------------------------------
# RF-06 · Paginación limit/offset y batching sin N+1
# ---------------------------------------------------------------------------


def test_rf06_paginacion_limit_offset_y_batch_en_escaner_lote(tmp_path: Path) -> None:
    client, _us, order_store, product_store, _cs, _users, tokens = _crear_app_completa(tmp_path)
    h_op = {"Authorization": f"Bearer {tokens['operador']}"}

    # Paginación SQL de productos
    r_p1 = client.get("/api/v1/productos/buscar?limit=2&offset=0", headers=h_op)
    r_p2 = client.get("/api/v1/productos/buscar?limit=2&offset=2", headers=h_op)
    assert r_p1.status_code == 200 and r_p2.status_code == 200
    cods_p1 = [p["code"] for p in r_p1.json()["productos"]]
    cods_p2 = [p["code"] for p in r_p2.json()["productos"]]
    assert len(cods_p1) == 2 and len(cods_p2) == 2
    assert set(cods_p1).isdisjoint(set(cods_p2))

    # Paginación en despacho/pedidos y batch-load en escanear-lote
    _crear_pedido_base(order_store, nota="REM-PAG-01", cantidad=1)
    _crear_pedido_base(order_store, nota="REM-PAG-02", cantidad=2)
    _crear_pedido_base(order_store, nota="REM-PAG-03", cantidad=3)
    r_d1 = client.get("/api/v1/despacho/pedidos?limit=2&offset=0", headers=h_op)
    r_d2 = client.get("/api/v1/despacho/pedidos?limit=2&offset=2", headers=h_op)
    assert r_d1.status_code == 200 and r_d2.status_code == 200
    assert r_d1.json()["total"] == 2
    assert r_d2.json()["total"] == 1

    # Paginación en clientes/mapa
    for idx in range(4):
        order_store.crear_cliente(f"Cliente Pag {idx}", direccion=f"Calle {idx} 100")
    r_m = client.get("/api/v1/clientes/mapa?limit=2&offset=1", headers=h_op)
    assert r_m.status_code == 200
    assert len(r_m.json()["clientes"]) == 2

    # Verificar que escanear-lote usa obtener_items_pedidos_lote sin N+1
    spy_lote = MagicMock(wraps=order_store.obtener_items_pedidos_lote)
    order_store.obtener_items_pedidos_lote = spy_lote  # type: ignore[method-assign]
    r_lote = client.post(
        "/api/v1/despacho/escanear-lote",
        headers=h_op,
        json={
            "items": [
                {"codigo": "REM-PAG-01", "nuevo_estado": "despachado"},
                {"codigo": "REM-PAG-02", "nuevo_estado": "despachado"},
            ]
        },
    )
    assert r_lote.status_code == 200
    assert r_lote.json()["exitosos"] == 2
    assert spy_lote.call_count == 1
    assert product_store.list_products(limit=2, offset=1)

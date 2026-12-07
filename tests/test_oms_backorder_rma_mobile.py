"""Pruebas herméticas de Feature 008: Backorder 1-Clic, Inspección RMA (Vendible/Cuarentena/Merma) y Contratos Móvil OMS."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import flet as ft
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from src.api.deps import get_current_user, get_order_store, get_product_store
from src.api.v1.despacho import router as despacho_router
from src.core.exceptions import OrderValidationError
from src.core.order_partial_tx import (
    ejecutar_armado_parcial_y_backorder_atomico,
    planificar_armado_parcial_y_backorder,
)
from src.core.sqlite_utils import sqlite_connection
from src.orders import OrderStore
from src.products import ProductStore
from src.ui.dialogs.dlg_rma_inspeccion import mostrar_inspeccion_rma
from src.ui.dialogs.pedidos_crear_modales import _mostrar_alerta_preventiva_quiebre


def _insertar_producto(db_path: Path, code: str, name: str, stock: int) -> None:
    with sqlite_connection(db_path) as conn, conn:
        conn.execute(
            "INSERT INTO products (code, name, stock, active, stock_minimo, stock_maximo) VALUES (?, ?, ?, 1, 5, 100)",
            (code, name, stock),
        )


def _crear_pedido_despachado(store: OrderStore, nota: str, items: list[tuple[str, str, int]]):
    ped = store.registrar_pedido(
        nota_pedido=nota,
        numero_pedido=f"NUM-{nota}",
        cliente="Cliente RMA SA",
        bultos=1,
        logistica="Transporte",
        armador="op1",
        tipo_archivo="pdf",
        nombre_archivo=f"{nota}.pdf",
        articulos_descontados=sum(c for _, _, c in items),
        items=items,
        estado_ciclo="armado",
    )
    return store.actualizar_estado_despacho(ped.id, "despachado", usuario="desp1", rol="despachador")


# --- Escenario 1: Armado parcial 1-clic + Backorder automático con rollback compensatorio (RF-01, RF-02) ---


def test_escenario_1_backorder_1clic_y_rollback_compensatorio(tmp_path: Path):
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    prod_db = tmp_path / "productos.sqlite3"
    product_store = ProductStore(prod_db)
    _insertar_producto(prod_db, "1001", "Filtro Aceite", 6)
    _insertar_producto(prod_db, "1002", "Filtro Aire", 0)

    descuentos_sim = [
        SimpleNamespace(codigo="1001", nombre_producto="Filtro Aceite", cantidad_descontada=10),
        SimpleNamespace(codigo="1002", nombre_producto="Filtro Aire", cantidad_descontada=4),
    ]
    plan = planificar_armado_parcial_y_backorder(descuentos_sim, product_store)
    assert plan["total_disponible"] == 6
    assert plan["total_faltante"] == 8
    assert plan["tiene_faltantes"] is True

    fake_report = SimpleNamespace(
        reporte_stock=SimpleNamespace(descuentos_aplicados=descuentos_sim),
    )
    fake_sm = SimpleNamespace(product_store=product_store)

    res = ejecutar_armado_parcial_y_backorder_atomico(
        order_store=order_store,
        stock_mgr_factory=lambda: (fake_sm, fake_report),
        tx_id="tx-parcial-3001",
        remito="NP-3001",
        num_ped="3001",
        cli="Cliente Mayorista",
        bultos_val=1,
        log="Transporte",
        f_retiro="",
        armador_nom="op1",
        es_agregado=False,
        tipo_archivo="pdf",
        nombre_archivo="np3001.pdf",
        hash_comprobante="h3001",
    )
    assert res is not None
    assert res["total_disponible"] == 6
    assert res["total_faltante"] == 8
    assert res["pedido"].estado_ciclo == "en_backorder"
    assert res["envio_1"] is not None
    assert res["envio_1"]["numero_envio"] == 1
    assert [(it["codigo"], it["cantidad"]) for it in res["envio_1"]["items"]] == [("1001", 6)]
    assert int(product_store.get_product("1001")["stock"]) == 0
    assert int(product_store.get_product("1002")["stock"]) == 0

    bos = order_store.listar_backorders(solo_activos=True)
    assert {(b["product_code"], b["cantidad_pendiente"]) for b in bos} == {("1001", 4), ("1002", 4)}

    # Idempotencia: reintento con mismo tx_id retorna None sin duplicar nada
    dup = ejecutar_armado_parcial_y_backorder_atomico(
        order_store=order_store,
        stock_mgr_factory=lambda: (fake_sm, fake_report),
        tx_id="tx-parcial-3001",
        remito="NP-3001-DUP",
        num_ped="3001",
        cli="Cliente Mayorista",
        bultos_val=1,
        log="Transporte",
        f_retiro="",
        armador_nom="op1",
        es_agregado=False,
        tipo_archivo="pdf",
        nombre_archivo="np3001.pdf",
        hash_comprobante="h3001",
    )
    assert dup is None

    # Rollback compensatorio si falla registrar_pedido tras descontar stock
    _insertar_producto(prod_db, "1003", "Bujía", 5)

    class _FailingOrderStore:
        def existe_nota_pedido(self, _nota):
            return False

        def registrar_transaccion_idempotente(self, *_a):
            return True

        def liberar_transaccion_idempotente(self, *_a):
            return None

        def registrar_pedido(self, **_kw):
            raise RuntimeError("Fallo simulado SQLite pedidos")

    rep_fallo = SimpleNamespace(
        reporte_stock=SimpleNamespace(
            descuentos_aplicados=[SimpleNamespace(codigo="1003", nombre_producto="Bujía", cantidad_descontada=8)]
        )
    )
    with pytest.raises(RuntimeError, match="Fallo simulado"):
        ejecutar_armado_parcial_y_backorder_atomico(
            order_store=_FailingOrderStore(),
            stock_mgr_factory=lambda: (fake_sm, rep_fallo),
            tx_id="tx-fallo-1003",
            remito="NP-FALLO",
            num_ped="999",
            cli="Cliente Test",
            bultos_val=1,
            log="Transporte",
            f_retiro="",
            armador_nom="op1",
            es_agregado=False,
            tipo_archivo="pdf",
            nombre_archivo="fallo.pdf",
            hash_comprobante="hf",
        )
    # Stock de 1003 revertido exactamente a 5
    assert int(product_store.get_product("1003")["stock"]) == 5


# --- Escenario 2: Inspección RMA por línea discriminando Vendible, Cuarentena y Merma (RF-03, RF-04) ---


def test_escenario_2_inspeccion_rma_vendible_cuarentena_y_merma(tmp_path: Path):
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    prod_db = tmp_path / "productos.sqlite3"
    product_store = ProductStore(prod_db)
    _insertar_producto(prod_db, "1001", "Filtro Aceite", 20)

    ped = _crear_pedido_despachado(order_store, "NP-3002", [("1001", "Filtro Aceite", 10)])
    item_id = order_store.obtener_lineas_pedido(ped.id)[0]["id"]

    # Operador no puede registrar inspección RMA
    with pytest.raises(OrderValidationError, match="administrador"):
        order_store.registrar_inspeccion_rma(
            ped.id,
            [{"pedido_item_id": item_id, "cantidad_vendible": 5, "cantidad_cuarentena": 0, "cantidad_merma": 0}],
            motivo="Prueba",
            usuario="op1",
            rol="operador",
            product_store=product_store,
        )

    # Exceso sobre cantidad retornable (11 > 10) rechazado
    with pytest.raises(OrderValidationError, match="excede el máximo retornable"):
        order_store.registrar_inspeccion_rma(
            ped.id,
            [{"pedido_item_id": item_id, "cantidad_vendible": 6, "cantidad_cuarentena": 3, "cantidad_merma": 2}],
            motivo="Caja golpeada",
            usuario="admin1",
            rol="administrador",
            product_store=product_store,
        )

    # Inspección válida: 5 vendibles, 3 cuarentena, 2 merma
    res = order_store.registrar_inspeccion_rma(
        ped.id,
        [{"pedido_item_id": item_id, "cantidad_vendible": 5, "cantidad_cuarentena": 3, "cantidad_merma": 2}],
        motivo="Caja golpeada en transporte",
        usuario="admin1",
        rol="administrador",
        product_store=product_store,
    )
    assert res["estado_ciclo"] == "devuelto"
    assert res["total_vendible"] == 5
    assert res["total_cuarentena"] == 3
    assert res["total_merma"] == 2
    assert res["cuarentena_ubicacion_actualizada"] == 3

    # Stock vendible subió exactamente +5 (20 -> 25), sin sumar cuarentena ni merma
    assert int(product_store.get_product("1001")["stock"]) == 25

    # Ubicación CUARENTENA registrada con 3 un.
    locs = product_store.listar_ubicaciones_producto("1001")
    cuar = [loc for loc in locs if loc["tipo_zona"] == "cuarentena" and loc["ubicacion"] == "CUARENTENA"]
    assert len(cuar) == 1 and cuar[0]["stock"] == 3

    # Pedido quedó en devuelto, con registro RMA y evento DEVOLUCION_RMA_INSPECCION
    ped_act = order_store.obtener_pedido_por_id(ped.id)
    assert ped_act is not None and ped_act.estado_ciclo == "devuelto"
    assert len(order_store.listar_inspecciones_rma(ped.id)) == 1
    assert any(e["tipo_evento"] == "DEVOLUCION_RMA_INSPECCION" for e in order_store.listar_eventos_pedido(ped.id))

    # Segundo intento sobre pedido ya devuelto rechazado
    with pytest.raises(OrderValidationError):
        order_store.registrar_inspeccion_rma(
            ped.id,
            [{"pedido_item_id": item_id, "cantidad_vendible": 1, "cantidad_cuarentena": 0, "cantidad_merma": 0}],
            motivo="Duplicado",
            usuario="admin1",
            rol="administrador",
            product_store=product_store,
        )


# --- Escenario 3: SoD estricto en API v1 y UI modular RMA + 1-Clic (RF-04, RF-05) ---


def test_escenario_3_api_rma_sod_y_dialogos_ui(tmp_path: Path):
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    prod_db = tmp_path / "productos.sqlite3"
    product_store = ProductStore(prod_db)
    _insertar_producto(prod_db, "1001", "Filtro Aceite", 10)

    ped = _crear_pedido_despachado(order_store, "NP-3003", [("1001", "Filtro Aceite", 6)])
    item_id = order_store.obtener_lineas_pedido(ped.id)[0]["id"]

    app = FastAPI()
    app.include_router(despacho_router, prefix="/api/v1")
    usuario_actual = {"username": "u1", "role": "operador", "nombre": "Op"}
    app.dependency_overrides[get_order_store] = lambda: order_store
    app.dependency_overrides[get_product_store] = lambda: product_store
    app.dependency_overrides[get_current_user] = lambda: usuario_actual
    client = TestClient(app)

    payload = {
        "motivo": "Rechazo cliente por embalaje",
        "ubicacion_cuarentena": "CUARENTENA",
        "items": [
            {"pedido_item_id": item_id, "cantidad_vendible": 4, "cantidad_cuarentena": 2, "cantidad_merma": 0}
        ],
    }

    # Operador, despachador y master bloqueados en POST /rma-inspeccion
    for rol_no in ("operador", "despachador", "master"):
        usuario_actual["role"] = rol_no
        assert client.post(f"/api/v1/despacho/pedidos/{ped.id}/rma-inspeccion", json=payload).status_code == 403

    # Administrador ejecuta inspección RMA correctamente
    usuario_actual["role"] = "administrador"
    r_post = client.post(f"/api/v1/despacho/pedidos/{ped.id}/rma-inspeccion", json=payload)
    assert r_post.status_code == 200
    body = r_post.json()
    assert body["estado_ciclo"] == "devuelto"
    assert body["total_vendible"] == 4
    assert body["total_cuarentena"] == 2

    # GET /rma-inspeccion permitido para administrador, master y consulta; bloqueado para operador/picker/despachador
    for rol_ok in ("administrador", "master", "consulta"):
        usuario_actual["role"] = rol_ok
        r_get = client.get(f"/api/v1/despacho/pedidos/{ped.id}/rma-inspeccion")
        assert r_get.status_code == 200
        assert r_get.json()["total"] == 1

    for rol_no in ("operador", "picker", "despachador"):
        usuario_actual["role"] = rol_no
        assert client.get(f"/api/v1/despacho/pedidos/{ped.id}/rma-inspeccion").status_code == 403

    # Smoke test UI Flet: diálogo inspección RMA y alerta preventiva con botón 1-clic
    abiertos: list[ft.Control] = []
    interfaz_ui = SimpleNamespace(
        order_store=order_store,
        product_store=product_store,
        usuario_actual=SimpleNamespace(username="admin1", role="administrador"),
        fondo=ft.Colors.BLACK,
        fondo_acento=ft.Colors.GREY_900,
        borde=ft.Colors.GREY_700,
        texto=ft.Colors.WHITE,
        secundario=ft.Colors.GREY_400,
        modo_oscuro=True,
        exigir_roles=lambda *roles: "administrador" in roles,
        boton_dialogo=lambda txt, cb: ft.TextButton(txt, on_click=cb),
        notificar=lambda *_a, **_kw: None,
        reproducir_sonido=lambda *_a, **_kw: None,
        page=SimpleNamespace(show_dialog=abiertos.append, pop_dialog=lambda: None, update=lambda: None),
    )
    mostrar_inspeccion_rma(interfaz_ui, ped)
    _mostrar_alerta_preventiva_quiebre(
        interfaz_ui,
        "NP-3004",
        "Cliente",
        [{"codigo": "1001", "nombre_producto": "Filtro", "stock_anterior": 2, "cantidad_descontada": 5, "stock_nuevo": -3}],
        lambda: None,
        ejecutar_armado_parcial=lambda: None,
    )
    assert len(abiertos) == 2
    dlg_prev = abiertos[1]
    assert any("Armar disponible + Backorder faltante" in str(getattr(a, "content", "")) for a in dlg_prev.actions)


# --- Escenario 4: Contrato 1:1 FastAPI <-> App Móvil Flutter (RF-06, RF-07, RF-08) ---


def test_escenario_4_contrato_api_v1_y_codigo_flutter_oms():
    root = Path(__file__).resolve().parents[1] / "stockagent_mobile" / "lib"
    oms_models = (root / "models" / "oms_models.dart").read_text(encoding="utf-8")
    api_oms = (root / "services" / "api_oms_extension.dart").read_text(encoding="utf-8")
    auth_user = (root / "models" / "auth_user.dart").read_text(encoding="utf-8")
    order_dispatch = (root / "models" / "order_dispatch.dart").read_text(encoding="utf-8")
    alerts_sheet = (root / "widgets" / "oms_alerts_sheet.dart").read_text(encoding="utf-8")
    detail_sec = (root / "widgets" / "oms_order_detail_section.dart").read_text(encoding="utf-8")

    # Rutas API v1 coinciden exactamente con src/api/v1/despacho.py
    for ruta in (
        "/api/v1/despacho/pedidos/$pedidoId/envios",
        "/api/v1/despacho/envios/$envioId/estado",
        "/api/v1/despacho/pedidos/$pedidoId/eventos",
        "/api/v1/despacho/estancados",
        "/api/v1/despacho/backorders",
        "/api/v1/despacho/pedidos/$pedidoId/rma-inspeccion",
    ):
        assert ruta in api_oms

    # Campos críticos JSON coinciden con Pydantic schemas
    for clave in (
        "'numero_envio'",
        "'estado_envio'",
        "'tipo_evento'",
        "'horas_espera'",
        "'cantidad_pendiente'",
        "'cantidad_vendible'",
        "'cantidad_cuarentena'",
        "'cantidad_merma'",
    ):
        assert clave in oms_models

    assert "'estado_ciclo'" in order_dispatch
    assert "canViewStaleOrders" in auth_user and "canViewBackorders" in auth_user
    assert "canViewStaleOrders" in alerts_sheet and "canViewBackorders" in alerts_sheet
    assert "canAdvancePartialShipment" in detail_sec

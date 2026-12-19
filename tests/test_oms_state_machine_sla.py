"""Pruebas herméticas de la Feature 006: Blindaje Transaccional OMS, Máquina de Estados y Alertas SLA."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import flet as ft
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from src.alertas_programadas import construir_resumen
from src.api.deps import get_current_user, get_order_store
from src.api.v1.despacho import router as despacho_router
from src.core.exceptions import OrderValidationError
from src.core.sqlite_utils import sqlite_connection
from src.core.stock_order_tx import (
    consolidar_reserva_pedido_si_existe,
    ejecutar_descuento_y_registro_atomico,
    ejecutar_reserva_y_registro_atomico,
)
from src.orders import OrderStore
from src.products import ProductStore
from src.ui.components.floating_chat_intents import procesar_mensaje_chat_agente
from src.ui.dialogs.historial_timeline_widget import construir_linea_tiempo_pedido


def _insertar_producto_test(db_path: Path, code: str, name: str, stock: int) -> None:
    with sqlite_connection(db_path) as conn, conn:
        conn.execute(
            "INSERT INTO products (code, name, stock, active, stock_minimo, stock_maximo) VALUES (?, ?, ?, 1, 5, 50)",
            (code, name, stock),
        )


def _crear_pedido_base(store: OrderStore, nota: str, *, estado_ciclo: str = "armado"):
    return store.registrar_pedido(
        nota_pedido=nota,
        numero_pedido=f"NUM-{nota}",
        cliente="Cliente Prueba",
        bultos=1,
        logistica="Comisionista",
        armador="op1",
        tipo_archivo="pdf",
        nombre_archivo=f"{nota}.pdf",
        articulos_descontados=3,
        items=[("1001", "Filtro A", 3)],
        estado_ciclo=estado_ciclo,
    )


# --- Escenario 1: Máquina de estados estricta, bloqueo post-despacho y RMA `devuelto` (RF-01) ---


def test_escenario_1_maquina_estados_y_bloqueo_anulacion_post_despacho(tmp_path: Path):
    store = OrderStore(tmp_path / "pedidos.sqlite3")
    ped = _crear_pedido_base(store, "REM-001")
    assert ped.estado_ciclo == "armado"

    # Salto inválido armado -> entregado rechazado
    with pytest.raises(OrderValidationError):
        store.actualizar_estado_despacho(ped.id, "entregado", usuario="desp1", rol="despachador")

    # Transición válida armado -> despachado
    ped_desp = store.actualizar_estado_despacho(ped.id, "despachado", usuario="desp1", rol="despachador")
    assert ped_desp.estado_ciclo == "despachado"

    # Bloqueo de anulación post-despacho para operador
    with pytest.raises(OrderValidationError, match="devolución formal"):
        store.anular_pedido(ped.id, motivo="Error", usuario="op1", rol="operador")

    # Devolución RMA bloqueada para operador y sin motivo
    with pytest.raises(OrderValidationError):
        store.registrar_devolucion_pedido(ped.id, motivo="Rechazo cliente", usuario="op1", rol="operador")
    with pytest.raises(OrderValidationError):
        store.registrar_devolucion_pedido(ped.id, motivo="   ", usuario="admin1", rol="administrador")

    # Devolución RMA válida para administrador con motivo obligatorio
    ped_dev = store.registrar_devolucion_pedido(
        ped.id,
        motivo="Cliente rechazó mercadería dañada",
        usuario="admin1",
        rol="administrador",
    )
    assert ped_dev.estado_ciclo == "devuelto"

    # Estado terminal `devuelto` no admite cambios posteriores
    with pytest.raises(OrderValidationError):
        store.anular_pedido(ped.id, motivo="Otro", usuario="admin1", rol="administrador")

    eventos = store.listar_eventos_pedido(ped.id)
    assert [e["estado_nuevo"] for e in eventos] == ["armado", "despachado", "devuelto"]
    assert eventos[-1]["tipo_evento"] == "DEVOLUCION_RMA"


# --- Escenario 2: Ciclo `reservado -> armado -> despachado -> entregado` y eventos atómicos (RF-01, RF-02) ---


def test_escenario_2_ciclo_reservado_consolidado_y_linea_tiempo_atomica(tmp_path: Path):
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    prod_db = tmp_path / "productos.sqlite3"
    product_store = ProductStore(prod_db)
    _insertar_producto_test(prod_db, "1001", "Filtro Aceite", 20)

    fake_report = SimpleNamespace(
        reporte_stock=SimpleNamespace(
            descuentos_aplicados=[
                SimpleNamespace(codigo="1001", nombre_producto="Filtro Aceite", cantidad_descontada=4)
            ],
            archivo_guardado="",
        ),
        documentos_verificados=[],
    )
    fake_sm = SimpleNamespace(product_store=product_store)

    res = ejecutar_reserva_y_registro_atomico(
        order_store=order_store,
        stock_mgr_factory=lambda: (fake_sm, fake_report),
        tx_id="tx-res-001",
        remito="REM-RES-1",
        num_ped="100",
        cli="Cliente Reserva",
        bultos_val=1,
        log="Comisionista",
        f_retiro="",
        armador_nom="op1",
        es_agregado=False,
        tipo_archivo="pdf",
        nombre_archivo="res1.pdf",
        hash_comprobante="h1",
    )
    assert res is not None
    _ok, _sm, _rep, ped_res, _res_info = res
    assert ped_res.estado_ciclo == "reservado"

    # Consolidar reserva transiciona reservado -> armado
    consolidar_reserva_pedido_si_existe(
        product_store,
        "REM-RES-1",
        usuario="desp1",
        order_store=order_store,
        pedido_id=ped_res.id,
    )
    ped_arm = order_store.obtener_pedido_por_id(ped_res.id)
    assert ped_arm is not None and ped_arm.estado_ciclo == "armado"

    order_store.actualizar_estado_despacho(ped_res.id, "despachado", usuario="desp1", rol="despachador")
    order_store.actualizar_estado_despacho(ped_res.id, "entregado", usuario="desp1", rol="despachador")

    eventos = order_store.listar_eventos_pedido(ped_res.id)
    assert [(e["estado_anterior"], e["estado_nuevo"]) for e in eventos] == [
        ("", "reservado"),
        ("reservado", "armado"),
        ("armado", "despachado"),
        ("despachado", "entregado"),
    ]

    # Widget de línea de tiempo se construye sin errores
    interfaz_ui = SimpleNamespace(
        order_store=order_store,
        fondo=ft.Colors.BLACK,
        borde=ft.Colors.GREY_700,
        texto=ft.Colors.WHITE,
        secundario=ft.Colors.GREY_400,
        modo_oscuro=True,
    )
    cont = construir_linea_tiempo_pedido(interfaz_ui, ped_res.id)
    assert isinstance(cont, ft.Container)


# --- Escenario 3: Idempotencia durable de 7 días para colas offline (RF-03) ---


def test_escenario_3_idempotencia_durable_7_dias(tmp_path: Path):
    db_path = tmp_path / "pedidos.sqlite3"
    store = OrderStore(db_path)

    # Insertar una transacción de hace 48 horas (dentro de la ventana de 7 días)
    hace_48h = (datetime.now() - timedelta(hours=48)).isoformat()
    hace_9d = (datetime.now() - timedelta(days=9)).isoformat()
    with sqlite_connection(db_path) as conn, conn:
        conn.execute(
            "INSERT INTO transacciones_procesadas (tx_id, accion, detalle, created_at) VALUES (?, ?, ?, ?)",
            ("tx-offline-48h", "CREAR_PEDIDO", "REM-48H", hace_48h),
        )
        conn.execute(
            "INSERT INTO transacciones_procesadas (tx_id, accion, detalle, created_at) VALUES (?, ?, ?, ?)",
            ("tx-expirada-9d", "CREAR_PEDIDO", "REM-9D", hace_9d),
        )

    # Reintento a las 48h debe ser detectado como duplicado (False)
    assert store.registrar_transaccion_idempotente("tx-offline-48h", "CREAR_PEDIDO", "REM-48H") is False
    # La de 9 días sí se purga y puede volver a registrarse (True)
    assert store.registrar_transaccion_idempotente("tx-expirada-9d", "CREAR_PEDIDO", "REM-9D") is True


# --- Escenario 4: Cola persistente de compensaciones cross-DB + reintento idempotente (RF-04) ---


def test_escenario_4_cola_compensaciones_cross_db_y_reintento_idempotente(tmp_path: Path):
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    ingresos_aplicados: list[dict[str, int]] = []

    class _FailingCompStockMgr:
        def actualizar_stock_base(self, **_kwargs):
            return None

        def registrar_ingreso_fabrica(self, devoluciones, sobrescribir=False):
            _ = (devoluciones, sobrescribir)
            raise RuntimeError("SQLite productos bloqueada durante compensación")

    class _FailingOrderStoreProxy:
        def __init__(self, real: OrderStore):
            self._real = real

        def existe_nota_pedido(self, remito: str) -> bool:
            return self._real.existe_nota_pedido(remito)

        def registrar_transaccion_idempotente(self, tx_id: str, accion: str, detalle: str = "") -> bool:
            return self._real.registrar_transaccion_idempotente(tx_id, accion, detalle)

        def liberar_transaccion_idempotente(self, tx_id: str) -> None:
            self._real.liberar_transaccion_idempotente(tx_id)

        def registrar_compensacion_pendiente(self, **kwargs) -> int:
            return self._real.registrar_compensacion_pendiente(**kwargs)

        def registrar_pedido(self, **_kwargs):
            raise RuntimeError("Fallo simulado al persistir pedido")

    fake_report = SimpleNamespace(
        reporte_stock=SimpleNamespace(
            descuentos_aplicados=[
                SimpleNamespace(codigo="1001", nombre_producto="Filtro A", cantidad_descontada=5)
            ],
            archivo_guardado="",
        ),
        documentos_verificados=[],
    )

    with pytest.raises(RuntimeError, match="Fallo simulado"):
        ejecutar_descuento_y_registro_atomico(
            order_store=_FailingOrderStoreProxy(order_store),
            stock_mgr_factory=lambda: (_FailingCompStockMgr(), fake_report),
            tx_id="tx-doble-fallo",
            remito="REM-FALLO-1",
            num_ped="500",
            cli="Cliente Test",
            bultos_val=1,
            log="Transporte",
            f_retiro="",
            armador_nom="op1",
            es_agregado=False,
            tipo_archivo="pdf",
            nombre_archivo="f.pdf",
            archivo_descuento="",
            hash_comprobante="",
        )

    pendientes = order_store.listar_compensaciones_pendientes(estado="pendiente")
    assert len(pendientes) == 1
    comp = pendientes[0]
    assert comp["nota_pedido"] == "REM-FALLO-1"
    assert comp["items"] == {"1001": 5}
    assert "bloqueada" in comp["error_detalle"]

    # Reintentar compensación con un StockManager sano
    class _HealthyStockMgr:
        def registrar_ingreso_fabrica(self, devoluciones, sobrescribir=False):
            _ = sobrescribir
            ingresos_aplicados.append(dict(devoluciones))

    resuelta = order_store.reintentar_compensacion_pendiente(comp["id"], _HealthyStockMgr(), usuario="admin1")
    assert resuelta["estado"] == "resuelta"
    assert ingresos_aplicados == [{"1001": 5}]

    # Reintento duplicado bloqueado (evita doble devolución de stock)
    with pytest.raises(OrderValidationError):
        order_store.reintentar_compensacion_pendiente(comp["id"], _HealthyStockMgr(), usuario="admin1")


# --- Escenario 5: Aislamiento QA en alertas + SLA 48h + /estancados y API SoD (RF-05, RF-06) ---


def test_escenario_5_alertas_qa_sla_48h_chatbot_y_api_sod(tmp_path: Path, monkeypatch):
    qa_dir = tmp_path / "data_qa"
    qa_dir.mkdir(parents=True)
    monkeypatch.setattr("src.alertas_programadas.get_data_dir", lambda: qa_dir)

    prod_db = qa_dir / "productos.sqlite3"
    ProductStore(prod_db)
    _insertar_producto_test(prod_db, "1001", "Filtro A", 50)

    orders_db = qa_dir / "pedidos.sqlite3"
    order_store = OrderStore(orders_db)
    p_estancado = _crear_pedido_base(order_store, "REM-OLD-54H")
    p_reciente = _crear_pedido_base(order_store, "REM-NEW-6H")
    p_despachado = _crear_pedido_base(order_store, "REM-DESP-72H")
    order_store.actualizar_estado_despacho(p_despachado.id, "despachado", usuario="desp1", rol="despachador")

    ts_54h = (datetime.now() - timedelta(hours=54)).strftime("%Y-%m-%d %H:%M:%S")
    ts_6h = (datetime.now() - timedelta(hours=6)).strftime("%Y-%m-%d %H:%M:%S")
    ts_72h = (datetime.now() - timedelta(hours=72)).strftime("%Y-%m-%d %H:%M:%S")
    with sqlite_connection(orders_db) as conn, conn:
        conn.execute("UPDATE pedidos SET created_at = ? WHERE id = ?", (ts_54h, p_estancado.id))
        conn.execute("UPDATE pedidos SET created_at = ? WHERE id = ?", (ts_6h, p_reciente.id))
        conn.execute("UPDATE pedidos SET created_at = ? WHERE id = ?", (ts_72h, p_despachado.id))

    asunto, cuerpo, total_alertas = construir_resumen(horas_sla_estancados=48)
    assert total_alertas == 1
    assert "estancados >48h" in asunto
    assert "REM-OLD-54H" in cuerpo
    assert "REM-NEW-6H" not in cuerpo
    assert "REM-DESP-72H" not in cuerpo

    # Chatbot /estancados permitido para admin/operador/despachador y denegado para master/picker/consulta
    for rol_ok in ("administrador", "operador", "despachador"):
        interfaz = SimpleNamespace(
            usuario_actual=SimpleNamespace(username="u1", role=rol_ok),
            order_store=order_store,
            page=SimpleNamespace(update=lambda: None),
            escribir_chat=lambda *_a, **_kw: None,
            sonido_chat_activo=False,
            chat_visible=True,
            modo_chat_activo="bot",
        )
        resp = asyncio.run(procesar_mensaje_chat_agente(interfaz, "/estancados"))
        assert resp.outcome == "resuelto"
        assert "REM-OLD-54H" in resp.text

    for rol_no in ("master", "picker", "consulta"):
        interfaz = SimpleNamespace(
            usuario_actual=SimpleNamespace(username="u2", role=rol_no),
            order_store=order_store,
            page=SimpleNamespace(update=lambda: None),
            escribir_chat=lambda *_a, **_kw: None,
            sonido_chat_activo=False,
            chat_visible=True,
            modo_chat_activo="bot",
        )
        resp = asyncio.run(procesar_mensaje_chat_agente(interfaz, "/estancados"))
        assert resp.outcome == "denegado_sod"

    # API REST v1: eventos, estancados, devolución RMA y compensaciones SoD
    app = FastAPI()
    app.include_router(despacho_router, prefix="/api/v1")
    usuario_actual = {"username": "admin1", "role": "administrador", "nombre": "Admin"}
    app.dependency_overrides[get_order_store] = lambda: order_store
    app.dependency_overrides[get_current_user] = lambda: usuario_actual
    client = TestClient(app)

    r_est = client.get("/api/v1/despacho/estancados?horas=48")
    assert r_est.status_code == 200
    assert r_est.json()["total"] == 1
    assert r_est.json()["pedidos"][0]["nota_pedido"] == "REM-OLD-54H"

    r_ev = client.get(f"/api/v1/despacho/pedidos/{p_despachado.id}/eventos")
    assert r_ev.status_code == 200
    assert r_ev.json()["total"] >= 2

    # Operador NO puede acceder a /compensaciones ni registrar devolución RMA
    usuario_actual["role"] = "operador"
    assert client.get("/api/v1/despacho/compensaciones").status_code == 403
    assert client.post(
        f"/api/v1/despacho/pedidos/{p_despachado.id}/devolucion",
        json={"motivo": "Prueba"},
    ).status_code == 403

    # Administrador sí puede registrar devolución RMA y consultar /compensaciones
    usuario_actual["role"] = "administrador"
    r_dev = client.post(
        f"/api/v1/despacho/pedidos/{p_despachado.id}/devolucion",
        json={"motivo": "Devolución autorizada por gerencia"},
    )
    assert r_dev.status_code == 200
    assert r_dev.json()["estado_ciclo"] == "devuelto"
    assert client.get("/api/v1/despacho/compensaciones").status_code == 200

    # Master sí puede consultar /compensaciones
    usuario_actual["role"] = "master"
    assert client.get("/api/v1/despacho/compensaciones").status_code == 200

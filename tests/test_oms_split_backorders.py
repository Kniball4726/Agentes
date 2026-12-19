"""Pruebas herméticas de la Feature 007: Split Shipments, Cancelación Parcial por Línea y Backorders FIFO."""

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
from src.api.deps import get_current_user, get_order_store, get_product_store
from src.api.v1.despacho import router as despacho_router
from src.core.backorder_allocator import asignar_backorders_fifo_por_ingreso
from src.core.exceptions import OrderValidationError
from src.core.sqlite_utils import sqlite_connection
from src.orders import OrderStore
from src.products import ProductStore
from src.ui.components.floating_chat_intents import procesar_mensaje_chat_agente
from src.ui.dialogs.dlg_backorders import mostrar_backorders_pendientes
from src.ui.dialogs.historial_envios_widget import construir_bloque_envios_y_lineas


def _insertar_producto(db_path: Path, code: str, name: str, stock: int) -> None:
    with sqlite_connection(db_path) as conn, conn:
        conn.execute(
            "INSERT INTO products (code, name, stock, active, stock_minimo, stock_maximo) VALUES (?, ?, ?, 1, 5, 100)",
            (code, name, stock),
        )


def _crear_pedido(
    store: OrderStore,
    nota: str,
    items: list[tuple[str, str, int]],
    *,
    estado_ciclo: str = "armado",
):
    return store.registrar_pedido(
        nota_pedido=nota,
        numero_pedido=f"NUM-{nota}",
        cliente="Cliente Mayorista SA",
        bultos=1,
        logistica="Comisionista",
        armador="op1",
        tipo_archivo="pdf",
        nombre_archivo=f"{nota}.pdf",
        articulos_descontados=sum(c for _, _, c in items),
        items=items,
        estado_ciclo=estado_ciclo,
    )


# --- Escenario 1: Split Shipment en 2 envíos parciales y recálculo automático del pedido (RF-01, RF-02) ---


def test_escenario_1_split_shipments_y_recalculo_automatico(tmp_path: Path):
    store = OrderStore(tmp_path / "pedidos.sqlite3")
    ped = _crear_pedido(
        store,
        "NP-2001",
        [("1001", "Filtro Aceite", 10), ("1002", "Filtro Aire", 5)],
        estado_ciclo="armado",
    )
    lineas = store.obtener_lineas_pedido(ped.id)
    assert len(lineas) == 2
    id_1001, id_1002 = lineas[0]["id"], lineas[1]["id"]

    # Envío #1: 6 un. de 1001 y 5 un. de 1002
    env1 = store.crear_envio_parcial(
        ped.id,
        [(id_1001, 6), (id_1002, 5)],
        bultos=2,
        logistica="Andreani",
        numero_guia="GUIA-001",
        usuario="op1",
        rol="operador",
    )
    assert env1["numero_envio"] == 1
    assert env1["estado_envio"] == "armado"

    # Sobre-asignación rechazada (quedan solo 4 un. de 1001)
    with pytest.raises(OrderValidationError, match="Saldo insuficiente"):
        store.crear_envio_parcial(ped.id, [(id_1001, 5)], usuario="op1", rol="operador")

    # Despachar Envío #1 -> pedido pasa automáticamente a parcialmente_despachado
    env1_desp = store.avanzar_estado_envio(env1["id"], "despachado", usuario="desp1", rol="despachador")
    assert env1_desp["estado_envio"] == "despachado"
    ped_mid = store.obtener_pedido_por_id(ped.id)
    assert ped_mid is not None and ped_mid.estado_ciclo == "parcialmente_despachado"

    # Envío #2 por las 4 un. restantes de 1001
    env2 = store.crear_envio_parcial(
        ped.id,
        [(id_1001, 4)],
        bultos=1,
        logistica="Andreani",
        numero_guia="GUIA-002",
        usuario="op1",
        rol="operador",
    )
    assert env2["numero_envio"] == 2
    store.avanzar_estado_envio(env2["id"], "despachado", usuario="desp1", rol="despachador")

    # Pedido pasa automáticamente a despachado y líneas quedan despachadas
    ped_fin = store.obtener_pedido_por_id(ped.id)
    assert ped_fin is not None and ped_fin.estado_ciclo == "despachado"
    lineas_fin = store.obtener_lineas_pedido(ped.id)
    assert all(ln["estado_linea"] == "despachado" for ln in lineas_fin)

    # Eventos atómicos reflejan toda la secuencia
    eventos = store.listar_eventos_pedido(ped.id)
    tipos = [e["tipo_evento"] for e in eventos]
    assert "ENVIO_PARCIAL_CREADO" in tipos
    estados_cambio = [e["estado_nuevo"] for e in eventos if e["tipo_evento"] == "CAMBIO_ESTADO_OMS"]
    assert "parcialmente_despachado" in estados_cambio
    assert "despachado" in estados_cambio


# --- Escenario 2: Cancelación parcial por línea con restitución exacta y bloqueo post-despacho (RF-03) ---


def test_escenario_2_cancelacion_parcial_restitucion_y_bloqueo_post_despacho(tmp_path: Path):
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    prod_db = tmp_path / "productos.sqlite3"
    product_store = ProductStore(prod_db)
    _insertar_producto(prod_db, "1001", "Filtro Aceite", 20)
    _insertar_producto(prod_db, "1002", "Filtro Aire", 15)

    ped = _crear_pedido(
        order_store,
        "NP-2002",
        [("1001", "Filtro Aceite", 10), ("1002", "Filtro Aire", 4)],
        estado_ciclo="armado",
    )
    lineas = order_store.obtener_lineas_pedido(ped.id)
    id_1001 = lineas[0]["id"]

    # Motivo vacío rechazado
    with pytest.raises(OrderValidationError, match="motivo obligatorio"):
        order_store.cancelar_linea_pedido(ped.id, id_1001, 4, motivo="  ", usuario="op1", rol="operador")

    # Cancelación parcial de 4 un. de SKU 1001 por operador -> restituye +4 al stock (20 -> 24)
    res = order_store.cancelar_linea_pedido(
        ped.id,
        id_1001,
        4,
        motivo="Cliente redujo cantidad",
        usuario="op1",
        rol="operador",
        product_store=product_store,
    )
    assert res["cantidad_cancelada"] == 4
    assert res["stock_restituido"] == 4
    assert res["pedido_estado_ciclo"] == "armado"
    assert int(product_store.get_product("1001")["stock"]) == 24

    ln_1001 = order_store.obtener_lineas_pedido(ped.id)[0]
    assert ln_1001["cantidad_solicitada"] == 10
    assert ln_1001["cantidad_cancelada"] == 4
    assert ln_1001["cantidad_disponible_envio"] == 6

    # Línea de tiempo y auditoría registran CANCELACION_PARCIAL / CANCELAR_LINEA_PEDIDO
    eventos = order_store.listar_eventos_pedido(ped.id)
    assert any(e["tipo_evento"] == "CANCELACION_PARCIAL" for e in eventos)
    logs = order_store.listar_auditoria(limit=20)
    assert any(lg.accion == "CANCELAR_LINEA_PEDIDO" for lg in logs)

    # Despachar las 6 un. activas de 1001 y luego intentar cancelar 2 ya despachadas -> rechazado
    env = order_store.crear_envio_parcial(ped.id, [(id_1001, 6)], usuario="op1", rol="operador")
    order_store.avanzar_estado_envio(env["id"], "despachado", usuario="desp1", rol="despachador")

    with pytest.raises(OrderValidationError, match="sin despachar"):
        order_store.cancelar_linea_pedido(
            ped.id,
            id_1001,
            2,
            motivo="Intento tardío",
            usuario="op1",
            rol="operador",
            product_store=product_store,
        )


# --- Escenario 3: Backorders y asignación automática FIFO al ingresar mercadería sin vencimiento (RF-04, RF-05) ---


def test_escenario_3_backorders_y_asignacion_fifo_automatica(tmp_path: Path):
    orders_db = tmp_path / "pedidos.sqlite3"
    order_store = OrderStore(orders_db)
    prod_db = tmp_path / "productos.sqlite3"
    product_store = ProductStore(prod_db)
    _insertar_producto(prod_db, "1001", "Filtro Aceite", 16)

    ped_a = _crear_pedido(order_store, "REM-A", [("1001", "Filtro Aceite", 10)], estado_ciclo="en_backorder")
    ped_b = _crear_pedido(order_store, "REM-B", [("1001", "Filtro Aceite", 10)], estado_ciclo="en_backorder")
    ped_c = _crear_pedido(order_store, "REM-C", [("1001", "Filtro Aceite", 4)], estado_ciclo="en_backorder")

    ln_a = order_store.obtener_lineas_pedido(ped_a.id)[0]["id"]
    ln_b = order_store.obtener_lineas_pedido(ped_b.id)[0]["id"]
    ln_c = order_store.obtener_lineas_pedido(ped_c.id)[0]["id"]

    bo_a = order_store.registrar_backorder(ped_a.id, ln_a, 10, prioridad="normal", usuario="op1")
    bo_b = order_store.registrar_backorder(ped_b.id, ln_b, 10, prioridad="normal", usuario="op1")
    bo_c = order_store.registrar_backorder(ped_c.id, ln_c, 4, prioridad="urgente", usuario="op1")

    # Ajustar timestamps: A lunes, B miércoles, C jueves (pero C es urgente)
    with sqlite_connection(orders_db) as conn, conn:
        conn.execute("UPDATE pedido_backorders SET created_at = '2026-11-30 09:00:00' WHERE id = ?", (bo_a["id"],))
        conn.execute("UPDATE pedido_backorders SET created_at = '2026-12-02 09:00:00' WHERE id = ?", (bo_b["id"],))
        conn.execute("UPDATE pedido_backorders SET created_at = '2026-12-03 09:00:00' WHERE id = ?", (bo_c["id"],))

    # Ingresan 16 unidades de SKU 1001 (sin ninguna fecha de vencimiento)
    res = asignar_backorders_fifo_por_ingreso(
        order_store=order_store,
        items_ingresados={"1001": 16},
        product_store=product_store,
        usuario="fabrica_op",
        rol="operador",
    )
    assert res["total_unidades_asignadas"] == 16
    assert res["envios_creados"] == 3
    asigs = res["asignaciones"]
    assert [(a["nota_pedido"], a["cantidad_asignada"], a["estado_backorder"]) for a in asigs] == [
        ("REM-C", 4, "asignado"),
        ("REM-A", 10, "asignado"),
        ("REM-B", 2, "parcialmente_asignado"),
    ]

    # Verificar que B conserva 8 pendientes y su created_at original
    activos = order_store.listar_backorders(product_code="1001", solo_activos=True)
    assert len(activos) == 1
    assert activos[0]["nota_pedido"] == "REM-B"
    assert activos[0]["cantidad_pendiente"] == 8
    assert activos[0]["created_at"] == "2026-12-02 09:00:00"

    # Verificar reservas activas creadas en ProductStore (total 16)
    resumen_disp = product_store.obtener_resumen_stock_disponible("1001")
    assert resumen_disp["stock_reservado"] == 16
    assert resumen_disp["stock_disponible"] == 0

    # Verificar envíos pendientes creados para picking
    assert len(order_store.listar_envios_pedido(ped_c.id)) == 1
    assert len(order_store.listar_envios_pedido(ped_a.id)) == 1
    assert len(order_store.listar_envios_pedido(ped_b.id)) == 1

    # Verificar aviso en Chat de Equipo mencionando los remitos
    mensajes = order_store.listar_mensajes_chat("op1", limite=10)
    assert any("REM-C" in m.mensaje and "REM-A" in m.mensaje and "REM-B" in m.mensaje for m in mensajes)


# --- Escenario 4: Alerta SLA >72h en QA y comando chatbot /backorders con SoD (RF-06, RF-08) ---


def test_escenario_4_alertas_sla_backorders_72h_y_chatbot_sod(tmp_path: Path, monkeypatch):
    qa_dir = tmp_path / "data_qa"
    qa_dir.mkdir(parents=True)
    monkeypatch.setattr("src.alertas_programadas.get_data_dir", lambda: qa_dir)

    prod_db = qa_dir / "productos.sqlite3"
    ProductStore(prod_db)
    _insertar_producto(prod_db, "1001", "Filtro Aceite", 50)

    orders_db = qa_dir / "pedidos.sqlite3"
    order_store = OrderStore(orders_db)
    p_old = _crear_pedido(order_store, "BO-OLD-96H", [("1001", "Filtro Aceite", 6)], estado_ciclo="en_backorder")
    p_new = _crear_pedido(order_store, "BO-NEW-10H", [("1001", "Filtro Aceite", 3)], estado_ciclo="en_backorder")

    ln_old = order_store.obtener_lineas_pedido(p_old.id)[0]["id"]
    ln_new = order_store.obtener_lineas_pedido(p_new.id)[0]["id"]
    bo_old = order_store.registrar_backorder(p_old.id, ln_old, 6, prioridad="alta")
    bo_new = order_store.registrar_backorder(p_new.id, ln_new, 3, prioridad="normal")

    ts_96h = (datetime.now() - timedelta(hours=96)).strftime("%Y-%m-%d %H:%M:%S")
    ts_10h = (datetime.now() - timedelta(hours=10)).strftime("%Y-%m-%d %H:%M:%S")
    with sqlite_connection(orders_db) as conn, conn:
        conn.execute("UPDATE pedido_backorders SET created_at = ? WHERE id = ?", (ts_96h, bo_old["id"]))
        conn.execute("UPDATE pedido_backorders SET created_at = ? WHERE id = ?", (ts_10h, bo_new["id"]))

    asunto, cuerpo, total_alertas = construir_resumen(horas_sla_estancados=48, horas_sla_backorders=72)
    assert total_alertas >= 1
    assert "backorders >72h" in asunto
    assert "BO-OLD-96H" in cuerpo
    assert "BO-NEW-10H" not in cuerpo

    # Chatbot /backorders: permitido para administrador, operador, picker, consulta; denegado para master, despachador
    for rol_ok in ("administrador", "operador", "picker", "consulta"):
        interfaz = SimpleNamespace(
            usuario_actual=SimpleNamespace(username="u1", role=rol_ok),
            order_store=order_store,
            page=SimpleNamespace(update=lambda: None),
            escribir_chat=lambda *_a, **_kw: None,
            sonido_chat_activo=False,
            chat_visible=True,
            modo_chat_activo="bot",
        )
        resp = asyncio.run(procesar_mensaje_chat_agente(interfaz, "/backorders"))
        assert resp.outcome == "resuelto"
        assert "BO-OLD-96H" in resp.text

    for rol_no in ("master", "despachador"):
        interfaz = SimpleNamespace(
            usuario_actual=SimpleNamespace(username="u2", role=rol_no),
            order_store=order_store,
            page=SimpleNamespace(update=lambda: None),
            escribir_chat=lambda *_a, **_kw: None,
            sonido_chat_activo=False,
            chat_visible=True,
            modo_chat_activo="bot",
        )
        resp = asyncio.run(procesar_mensaje_chat_agente(interfaz, "/backorders"))
        assert resp.outcome == "denegado_sod"


# --- Escenario 5: Control SoD en API REST v1, casos borde y UI modular (RF-07, RF-08, RF-09) ---


def test_escenario_5_api_sod_casos_borde_y_ui_modular(tmp_path: Path):
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    prod_db = tmp_path / "productos.sqlite3"
    product_store = ProductStore(prod_db)
    _insertar_producto(prod_db, "1001", "Filtro Aceite", 25)

    ped = _crear_pedido(order_store, "NP-API-1", [("1001", "Filtro Aceite", 8)], estado_ciclo="armado")
    item_id = order_store.obtener_lineas_pedido(ped.id)[0]["id"]
    order_store.registrar_backorder(ped.id, item_id, 2, prioridad="normal")

    app = FastAPI()
    app.include_router(despacho_router, prefix="/api/v1")
    usuario_actual = {"username": "desp1", "role": "despachador", "nombre": "Despachador"}
    app.dependency_overrides[get_order_store] = lambda: order_store
    app.dependency_overrides[get_product_store] = lambda: product_store
    app.dependency_overrides[get_current_user] = lambda: usuario_actual
    client = TestClient(app)

    # Despachador NO puede cancelar líneas ni disparar asignación FIFO manual ni listar backorders
    assert client.post(
        f"/api/v1/despacho/pedidos/{ped.id}/lineas/{item_id}/cancelar",
        json={"cantidad": 1, "motivo": "Prueba"},
    ).status_code == 403
    assert client.post(
        "/api/v1/despacho/backorders/asignar-fifo",
        json={"product_code": "1001", "cantidad": 2},
    ).status_code == 403
    assert client.get("/api/v1/despacho/backorders").status_code == 403

    # Master NO puede crear envíos parciales
    usuario_actual["role"] = "master"
    assert client.post(
        f"/api/v1/despacho/pedidos/{ped.id}/envios",
        json={"items": [{"pedido_item_id": item_id, "cantidad": 3}], "bultos": 1},
    ).status_code == 403

    # Administrador opera sobre /envios, /envios/{id}/estado, /lineas/{id}/cancelar y /backorders/asignar-fifo
    usuario_actual["role"] = "administrador"
    r_env = client.post(
        f"/api/v1/despacho/pedidos/{ped.id}/envios",
        json={"items": [{"pedido_item_id": item_id, "cantidad": 4}], "bultos": 1, "numero_guia": "G-9"},
    )
    assert r_env.status_code == 200
    envio_id = r_env.json()["id"]

    assert client.get(f"/api/v1/despacho/pedidos/{ped.id}/envios").json()["total"] == 1
    r_av = client.post(f"/api/v1/despacho/envios/{envio_id}/estado", json={"nuevo_estado": "despachado"})
    assert r_av.status_code == 200
    assert r_av.json()["estado_envio"] == "despachado"

    # Cancelar las 4 un. restantes del pedido ya con 4 despachadas -> pedido pasa a despachado automáticamente
    r_canc = client.post(
        f"/api/v1/despacho/pedidos/{ped.id}/lineas/{item_id}/cancelar",
        json={"cantidad": 4, "motivo": "Cliente cierra saldo pendiente"},
    )
    assert r_canc.status_code == 200
    assert r_canc.json()["pedido_estado_ciclo"] == "despachado"

    # Consulta de backorders y asignación FIFO manual responden 200
    assert client.get("/api/v1/despacho/backorders").status_code == 200
    assert client.post(
        "/api/v1/despacho/backorders/asignar-fifo",
        json={"product_code": "1001", "cantidad": 5},
    ).status_code == 200

    # Caso borde: anular un pedido sin despachos cancela sus envíos pendientes y backorders activos
    ped_anul = _crear_pedido(order_store, "NP-ANUL-1", [("1001", "Filtro Aceite", 5)], estado_ciclo="armado")
    it_anul = order_store.obtener_lineas_pedido(ped_anul.id)[0]["id"]
    order_store.crear_envio_parcial(ped_anul.id, [(it_anul, 3)], usuario="op1", rol="operador")
    order_store.registrar_backorder(ped_anul.id, it_anul, 2)
    order_store.anular_pedido(ped_anul.id, motivo="Pedido duplicado", usuario="op1", rol="operador")
    assert all(e["estado_envio"] == "cancelado" for e in order_store.listar_envios_pedido(ped_anul.id))
    assert order_store.listar_backorders(solo_activos=True, product_code="1001") == []

    # Smoke test de widgets UI modulares
    abiertos: list[ft.Control] = []
    interfaz_ui = SimpleNamespace(
        order_store=order_store,
        product_store=product_store,
        usuario_actual=SimpleNamespace(username="admin1", role="administrador"),
        fondo=ft.Colors.BLACK,
        borde=ft.Colors.GREY_700,
        texto=ft.Colors.WHITE,
        secundario=ft.Colors.GREY_400,
        acento=ft.Colors.BLUE,
        modo_oscuro=True,
        exigir_roles=lambda *roles: "administrador" in roles,
        boton_dialogo=lambda txt, cb: ft.TextButton(txt, on_click=cb),
        page=SimpleNamespace(show_dialog=abiertos.append, pop_dialog=lambda: None, update=lambda: None),
        mostrar_alerta=lambda *_a, **_kw: None,
    )
    bloque = construir_bloque_envios_y_lineas(interfaz_ui, ped)
    assert isinstance(bloque, ft.Container)
    mostrar_backorders_pendientes(interfaz_ui)
    assert len(abiertos) == 1

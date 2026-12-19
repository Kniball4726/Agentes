"""Pruebas integrales de la Feature 024: API REST `/api/v1/escaner/*` y Terminal Lector Móvil."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from src.api.deps import (
    crear_sesion,
    get_order_store,
    get_product_store,
    get_user_store,
)
from src.api.v1.router import api_v1_router
from src.auth import UserStore
from src.inventory.mobile_scanner_ops import (
    LOTES_RAPIDOS_CARGA,
    MotivoIngresoRapido,
    MotivoSalidaRapida,
)
from src.orders import OrderStore
from src.products import ProductStore


def _crear_app_aislada(tmp_path: Path) -> tuple[TestClient, UserStore, ProductStore, OrderStore, dict[str, dict[str, str]]]:
    user_store = UserStore(tmp_path / "usuarios.sqlite3")
    product_store = ProductStore(tmp_path / "productos.sqlite3")
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")

    product_store.add_product_at_end("A01", "Producto A", 10)
    product_store.set_product_barcode("A01", "7790001000011")
    product_store.add_product_at_end("B02", "Producto B", 5)

    headers_por_rol: dict[str, dict[str, str]] = {}
    for rol in ("master", "administrador", "operador", "picker", "despachador", "consulta"):
        user = user_store.create_user(
            username=f"usr_{rol}",
            password=f"ClaveSegura_{rol}_2026!",
            role=rol,
            nombre=f"Usuario {rol.title()}",
        )
        token = crear_sesion(user)
        headers_por_rol[rol] = {"Authorization": f"Bearer {token}"}

    app = FastAPI()
    app.include_router(api_v1_router)
    app.dependency_overrides[get_user_store] = lambda: user_store
    app.dependency_overrides[get_product_store] = lambda: product_store
    app.dependency_overrides[get_order_store] = lambda: order_store

    return TestClient(app), user_store, product_store, order_store, headers_por_rol


# =============================================================================
# ESCENARIO 1 Y 6 · Motivos canónicos y control estricto SoD
# =============================================================================


def test_motivos_y_sod_roles_autorizados_y_rechazados(tmp_path: Path) -> None:
    client, _, _, _, headers = _crear_app_aislada(tmp_path)

    for rol_ok in ("administrador", "operador", "picker"):
        resp = client.get("/api/v1/escaner/motivos", headers=headers[rol_ok])
        assert resp.status_code == 200
        body = resp.json()
        assert body["motivos_entrada"] == [m.value for m in MotivoIngresoRapido]
        assert body["motivos_salida"] == [m.value for m in MotivoSalidaRapida]
        assert body["lotes_rapidos"] == list(LOTES_RAPIDOS_CARGA)

    for rol_denegado in ("master", "despachador", "consulta"):
        assert client.get("/api/v1/escaner/motivos", headers=headers[rol_denegado]).status_code == 403
        assert (
            client.post(
                "/api/v1/escaner/entrada",
                headers=headers[rol_denegado],
                json={
                    "client_tx_id": f"tx_sod_{rol_denegado}_0001",
                    "codigo": "A01",
                    "cantidad": 2,
                    "motivo": MotivoIngresoRapido.DEVOLUCION_CLIENTE.value,
                },
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/escaner/carga-productos",
                headers=headers[rol_denegado],
                json={"client_tx_id": f"tx_sod_carga_{rol_denegado}", "items": [{"codigo": "A01", "cantidad": 5}]},
            ).status_code
            == 403
        )

    assert client.get("/api/v1/escaner/motivos").status_code == 401


# =============================================================================
# ESCENARIO 2 · Carga de Productos + FIFO Backorder + Asociación Barcode
# =============================================================================


def test_carga_productos_fifo_auditoria_y_asociacion_barcode(tmp_path: Path) -> None:
    client, _, product_store, order_store, headers = _crear_app_aislada(tmp_path)

    # Crear pedido con backorder pendiente sobre A01
    pedido = order_store.registrar_pedido(
        nota_pedido="REM-BO-01",
        numero_pedido="1",
        cliente="Cliente Backorder",
        bultos=1,
        logistica="Transporte",
        armador="Operador",
        tipo_archivo="pdf",
        nombre_archivo="rem.pdf",
        articulos_descontados=0,
        items=[("A01", "Producto A", 15)],
        estado_ciclo="en_backorder",
    )
    lineas = order_store.obtener_lineas_pedido(pedido.id)
    order_store.registrar_backorder(pedido.id, int(lineas[0]["id"]), 5, usuario="Operador", rol="operador")

    # Carga de productos escaneando A01 por código de barras y consolidando repetidos (+12 y +12 = +24)
    resp = client.post(
        "/api/v1/escaner/carga-productos",
        headers=headers["operador"],
        json={
            "client_tx_id": "tx_carga_fab_0001",
            "items": [
                {"codigo": "7790001000011", "cantidad": 12},
                {"codigo": "A01", "cantidad": 12},
            ],
            "observacion": "Recepción planta turno mañana",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["ya_procesado"] is False
    assert data["total_unidades"] == 24
    assert data["resultados"][0]["codigo"] == "A01"
    assert data["resultados"][0]["stock_anterior"] == 10
    assert data["resultados"][0]["stock_nuevo"] == 34
    assert data["backorders_asignados"] >= 1

    audits = order_store.listar_auditoria(filtro_accion="MOVIL_CARGA_PRODUCTOS")
    assert len(audits) == 1
    assert "A01(+24)" in audits[0].detalle

    # Asociación rápida de código de barras a B02 (operador OK, picker 403)
    assert (
        client.put(
            "/api/v1/productos/B02/codigo-barras",
            headers=headers["picker"],
            json={"cod_barras": "7790002000022"},
        ).status_code
        == 403
    )
    resp_bar = client.put(
        "/api/v1/productos/B02/codigo-barras",
        headers=headers["operador"],
        json={"cod_barras": "7790002000022"},
    )
    assert resp_bar.status_code == 200
    assert product_store.find_product_by_code_or_barcode("7790002000022")["code"] == "B02"


def test_carga_productos_fail_fast_si_sku_inexistente(tmp_path: Path) -> None:
    client, _, product_store, _, headers = _crear_app_aislada(tmp_path)
    resp = client.post(
        "/api/v1/escaner/carga-productos",
        headers=headers["operador"],
        json={
            "client_tx_id": "tx_carga_404_0001",
            "items": [
                {"codigo": "A01", "cantidad": 5},
                {"codigo": "NO_EXISTE_999", "cantidad": 2},
            ],
        },
    )
    assert resp.status_code == 404
    # A01 NO fue mutado gracias al fail-fast antes de escribir
    assert product_store.get_product("A01")["stock"] == 10


# =============================================================================
# ESCENARIO 3 · Mercado Libre y Mercado Full con advertencia no bloqueante <= 0
# =============================================================================


@pytest.mark.parametrize(
    ("endpoint", "accion_audit"),
    [
        ("/api/v1/escaner/mercado-libre", "MOVIL_MERCADO_LIBRE"),
        ("/api/v1/escaner/mercado-full", "MOVIL_MERCADO_FULL"),
    ],
)
def test_mercado_libre_y_full_descuentan_y_permiten_quiebre_con_alerta(
    tmp_path: Path,
    endpoint: str,
    accion_audit: str,
) -> None:
    client, _, product_store, order_store, headers = _crear_app_aislada(tmp_path)

    # B02 tiene stock 5 -> descontar 7 deja -2 (permitido por Decisión 4=A con alerta_quiebre)
    resp = client.post(
        endpoint,
        headers=headers["picker"],
        json={
            "client_tx_id": f"tx_{accion_audit.lower()}_001",
            "items": [
                {"codigo": "A01", "cantidad": 3},
                {"codigo": "B02", "cantidad": 7},
            ],
            "observacion": "Despacho turno tarde",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["total_unidades"] == 10
    assert len(data["alertas_quiebre"]) == 1
    assert data["alertas_quiebre"][0]["codigo"] == "B02"
    assert data["alertas_quiebre"][0]["stock_nuevo"] == -2

    assert product_store.get_product("A01")["stock"] == 7
    assert product_store.get_product("B02")["stock"] == -2
    assert len(order_store.listar_auditoria(filtro_accion=accion_audit)) == 1


# =============================================================================
# ESCENARIO 4 Y 7 · Entrada/Salida Rápida, motivo obligatorio, sanitización e idempotencia
# =============================================================================


def test_entrada_salida_motivo_obligatorio_sanitizacion_e_idempotencia(tmp_path: Path) -> None:
    client, _, product_store, order_store, headers = _crear_app_aislada(tmp_path)

    # Motivo inválido -> 422
    resp_inv = client.post(
        "/api/v1/escaner/salida",
        headers=headers["operador"],
        json={
            "client_tx_id": "tx_sal_invalida_01",
            "codigo": "A01",
            "cantidad": 2,
            "motivo": "Motivo inventado",
        },
    )
    assert resp_inv.status_code == 422
    assert product_store.get_product("A01")["stock"] == 10

    # Salida válida con observación con fórmula Excel -> sanitizada
    payload_sal: dict[str, Any] = {
        "client_tx_id": "tx_sal_valida_0001",
        "codigo": "7790001000011",
        "cantidad": 10,
        "motivo": MotivoSalidaRapida.ROTURA_MERMA.value,
        "observacion": "=HYPERLINK('evil')",
    }
    resp_sal = client.post("/api/v1/escaner/salida", headers=headers["operador"], json=payload_sal)
    assert resp_sal.status_code == 200
    body_sal = resp_sal.json()
    assert body_sal["stock_anterior"] == 10
    assert body_sal["stock_nuevo"] == 0
    assert body_sal["quiebre"] is True
    assert body_sal["ya_procesado"] is False
    assert product_store.get_product("A01")["stock"] == 0

    audits_sal = order_store.listar_auditoria(filtro_accion="MOVIL_SALIDA_RAPIDA")
    assert len(audits_sal) == 1
    assert "'=HYPERLINK" in audits_sal[0].detalle

    # Reintento offline con el MISMO client_tx_id -> idempotente (no descuenta de nuevo)
    resp_retry = client.post("/api/v1/escaner/salida", headers=headers["operador"], json=payload_sal)
    assert resp_retry.status_code == 200
    assert resp_retry.json()["ya_procesado"] is True
    assert product_store.get_product("A01")["stock"] == 0

    # Entrada rápida idempotente
    payload_ent = {
        "client_tx_id": "tx_ent_valida_0001",
        "codigo": "A01",
        "cantidad": 5,
        "motivo": MotivoIngresoRapido.DEVOLUCION_CLIENTE.value,
        "observacion": "Devolución verificada",
    }
    r1 = client.post("/api/v1/escaner/entrada", headers=headers["administrador"], json=payload_ent)
    r2 = client.post("/api/v1/escaner/entrada", headers=headers["administrador"], json=payload_ent)
    assert r1.status_code == 200 and r1.json()["ya_procesado"] is False
    assert r2.status_code == 200 and r2.json()["ya_procesado"] is True
    assert product_store.get_product("A01")["stock"] == 5


# =============================================================================
# ESCENARIO 5 Y 6 · Despacho QR (despachador) y Ver Stock (consulta) reutilizados
# =============================================================================


def test_despacho_qr_y_ver_stock_solo_lectura(tmp_path: Path) -> None:
    client, _, _, order_store, headers = _crear_app_aislada(tmp_path)

    # Consulta puede usar Ver Stock (GET /api/v1/productos/{barcode}) sin poder escribir
    resp_ver = client.get("/api/v1/productos/7790001000011", headers=headers["consulta"])
    assert resp_ver.status_code == 200
    assert resp_ver.json()["code"] == "A01"
    assert resp_ver.json()["stock"] == 10

    # Despachador puede escanear QR de despacho local existente
    order_store.registrar_pedido(
        nota_pedido="REM-DESP-01",
        numero_pedido="99",
        cliente="Cliente Muelle",
        bultos=1,
        logistica="Comisionista",
        armador="Operario",
        tipo_archivo="pdf",
        nombre_archivo="d.pdf",
        articulos_descontados=1,
        items=[("A01", "Producto A", 1)],
    )
    resp_qr = client.post(
        "/api/v1/despacho/escanear",
        headers=headers["despachador"],
        json={"codigo": "REMITO:REM-DESP-01|BULTO:1/1"},
    )
    assert resp_qr.status_code == 200
    assert resp_qr.json()["ok"] is True


# =============================================================================
# RF-13 · Paridad Picker en Móvil: Control Guiado Mercado Full e Ingreso Fábrica
# =============================================================================


def test_control_guiado_mercado_full_escaneo_cierre_parcial_y_final(tmp_path: Path) -> None:
    client, _, product_store, order_store, headers = _crear_app_aislada(tmp_path)

    plan_id = order_store.crear_plan_mercado_full(
        nombre_envio="Envío Full #10",
        archivo_excel="full_10.xlsx",
        creado_por="Admin",
        items=[("A01", "Producto A", 4), ("B02", "Producto B", 2)],
    )

    # SoD: despachador, consulta y master reciben 403
    for rol_no in ("master", "despachador", "consulta"):
        assert client.get("/api/v1/escaner/planes/full", headers=headers[rol_no]).status_code == 403

    # Picker lista y abre el plan
    resp_list = client.get("/api/v1/escaner/planes/full", headers=headers["picker"])
    assert resp_list.status_code == 200
    assert resp_list.json()["total"] == 1
    assert resp_list.json()["planes"][0]["id"] == plan_id

    # Escaneo por código de barras de A01 (+2) -> resuelve SKU A01
    resp_scan = client.post(
        f"/api/v1/escaner/planes/full/{plan_id}/escanear",
        headers=headers["picker"],
        json={"codigo": "7790001000011", "cantidad": 2},
    )
    assert resp_scan.status_code == 200
    assert resp_scan.json()["ok"] is True
    assert resp_scan.json()["plan"]["unidades_hechas"] == 2

    # Cierre parcial descuenta solo 2 de A01 (10 -> 8) y mantiene plan en_proceso
    resp_par = client.post(
        f"/api/v1/escaner/planes/full/{plan_id}/cerrar",
        headers=headers["picker"],
        json={"tipo_cierre": "parcial"},
    )
    assert resp_par.status_code == 200
    assert resp_par.json()["ok"] is True
    assert resp_par.json()["unidades_aplicadas"] == 2
    assert product_store.get_product("A01")["stock"] == 8

    # Escaneo remanente: +2 de A01 y +2 de B02, y cierre final descuenta solo el delta (+4 u.)
    client.post(f"/api/v1/escaner/planes/full/{plan_id}/escanear", headers=headers["picker"], json={"codigo": "A01", "cantidad": 2})
    client.post(f"/api/v1/escaner/planes/full/{plan_id}/escanear", headers=headers["picker"], json={"codigo": "B02", "cantidad": 2})
    resp_fin = client.post(
        f"/api/v1/escaner/planes/full/{plan_id}/cerrar",
        headers=headers["picker"],
        json={"tipo_cierre": "final"},
    )
    assert resp_fin.status_code == 200
    assert resp_fin.json()["ok"] is True
    assert resp_fin.json()["unidades_aplicadas"] == 4
    assert resp_fin.json()["estado_plan"] == "completado"
    assert product_store.get_product("A01")["stock"] == 6
    assert product_store.get_product("B02")["stock"] == 3


def test_control_guiado_ingreso_fabrica_escaneo_ajuste_cierre_y_fifo(tmp_path: Path) -> None:
    client, _, product_store, order_store, headers = _crear_app_aislada(tmp_path)

    # Pedido con backorder pendiente sobre A01
    pedido = order_store.registrar_pedido(
        nota_pedido="REM-BO-FAB",
        numero_pedido="2",
        cliente="Cliente BO",
        bultos=1,
        logistica="Transporte",
        armador="Operador",
        tipo_archivo="pdf",
        nombre_archivo="bo.pdf",
        articulos_descontados=0,
        items=[("A01", "Producto A", 12)],
        estado_ciclo="en_backorder",
    )
    lineas = order_store.obtener_lineas_pedido(pedido.id)
    order_store.registrar_backorder(pedido.id, int(lineas[0]["id"]), 4, usuario="Operador", rol="operador")

    plan_id = order_store.crear_plan_ingreso_fabrica(
        nombre_remito="Remito Fábrica #77",
        archivo_remito="fab_77.pdf",
        creado_por="Admin",
        items=[("A01", "Producto A", 10), ("B02", "Producto B", 6)],
    )

    resp_scan = client.post(
        f"/api/v1/escaner/planes/fabrica/{plan_id}/escanear",
        headers=headers["picker"],
        json={"codigo": "7790001000011", "cantidad": 6},
    )
    assert resp_scan.status_code == 200
    assert resp_scan.json()["ok"] is True

    # Ajuste manual de A01 a 8 u.
    resp_adj = client.put(
        f"/api/v1/escaner/planes/fabrica/{plan_id}/items/A01",
        headers=headers["picker"],
        json={"nueva_cantidad": 8},
    )
    assert resp_adj.status_code == 200
    assert resp_adj.json()["plan"]["unidades_hechas"] == 8

    # Cierre final acredita +8 u. a A01 (10 -> 18) y asigna backorder FIFO
    resp_fin = client.post(
        f"/api/v1/escaner/planes/fabrica/{plan_id}/cerrar",
        headers=headers["picker"],
        json={"tipo_cierre": "final"},
    )
    assert resp_fin.status_code == 200
    assert resp_fin.json()["ok"] is True
    assert resp_fin.json()["unidades_aplicadas"] == 8
    assert resp_fin.json()["backorders_asignados"] >= 1
    assert product_store.get_product("A01")["stock"] == 18

"""Pruebas herméticas para la feature 003: Auditoría Forense de Denegaciones Documentales."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

from src.api.deps import (
    _doc_tokens,
    _sesiones_activas,
    crear_sesion,
    get_order_store,
    get_user_store,
)
from src.api.v1.documentos_acl import ACCION_ACCESO_DOCUMENTO_DENEGADO
from src.api.v1.router import api_v1_router
from src.auth import UserStore
from src.orders import OrderStore
from src.server_app.protected_docs_routes import registrar_rutas_documentos_e_informes


def _crear_archivo(raiz: Path, rel: str) -> Path:
    destino = raiz / rel
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(b"%PDF-1.4 test")
    return destino


@pytest.fixture
def entorno_e2e(tmp_path: Path, monkeypatch):
    """Monta API v1 + rutas protegidas con UserStore y OrderStore aislados en tmp_path."""
    monkeypatch.setenv("STOCKAGENT_ENV", "production")
    monkeypatch.setattr("src.api.v1.documentos.application_root", lambda: tmp_path)
    monkeypatch.setattr("src.server_app.protected_docs_routes.application_root", lambda: tmp_path)
    monkeypatch.setattr("src.core.environment.application_root", lambda: tmp_path)

    user_store = UserStore(tmp_path / "usuarios.sqlite3")
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")

    master = user_store.get_user_by_username("Auditoria")
    assert master is not None
    admin = user_store.create_user("admin_aud", "PasswordSegura123!", "administrador")
    operador = user_store.create_user("op_aud", "PasswordSegura123!", "operador")

    for rel in (
        "Documentacion/Manual_Master.pdf",
        "Descuentos/Productos.xlsx",
        "Descuentos/descuentos/Cierre_Turno.pdf",
        "data/pedidos_archivos/Remito_001.pdf",
    ):
        _crear_archivo(tmp_path, rel)

    app = FastAPI()
    app.include_router(api_v1_router)
    registrar_rutas_documentos_e_informes(app)
    app.dependency_overrides[get_user_store] = lambda: user_store
    app.dependency_overrides[get_order_store] = lambda: order_store

    tokens = {
        "master": crear_sesion(master, user_store),
        "administrador": crear_sesion(admin, user_store),
        "operador": crear_sesion(operador, user_store),
    }
    client = TestClient(app)

    yield {
        "root": tmp_path,
        "app": app,
        "order_store": order_store,
        "tokens": tokens,
        "client": client,
    }

    _sesiones_activas.clear()
    _doc_tokens.clear()


def test_escenario_1_denegaciones_persistidas_y_exportables_via_feature_001(entorno_e2e):
    """RF-01, RF-02, RF-05: 403 en /documentacion y /api/v1/documentos se exportan vía /api/v1/auditoria/exportar."""
    client: TestClient = entorno_e2e["client"]
    hdr_op = {"Authorization": f"Bearer {entorno_e2e['tokens']['operador']}"}
    hdr_master = {"Authorization": f"Bearer {entorno_e2e['tokens']['master']}"}

    assert client.get("/documentacion/Manual_Master.pdf", headers=hdr_op).status_code == 403
    assert (
        client.get(
            "/api/v1/documentos/ver",
            params={"p": "Descuentos/Productos.xlsx"},
            headers=hdr_op,
        ).status_code
        == 403
    )

    resp_export = client.get(
        "/api/v1/auditoria/exportar",
        params={"formato": "json", "accion": ACCION_ACCESO_DOCUMENTO_DENEGADO},
        headers=hdr_master,
    )
    assert resp_export.status_code == 200
    data = resp_export.json()
    eventos = data["eventos"]
    assert data["metadata"]["total_registros"] == 2
    assert all(ev["usuario"] == "op_aud" for ev in eventos)
    assert all(ev["accion"] == ACCION_ACCESO_DOCUMENTO_DENEGADO for ev in eventos)

    detalles = [ev["detalle"] for ev in eventos]
    assert any("categoria=manual_master" in d and "archivo=Manual_Master.pdf" in d for d in detalles)
    assert any("categoria=catalogo_maestro_excel" in d and "archivo=Productos.xlsx" in d for d in detalles)
    # Sin rutas absolutas del disco
    root_str = str(entorno_e2e["root"])
    assert all(root_str not in d for d in detalles)


def test_escenario_2_denegacion_master_en_operativos_y_descargas_se_audita(entorno_e2e):
    """RF-01, RF-02: Bloqueo SoD a master en pedidos y /descargas/informes queda auditado."""
    client: TestClient = entorno_e2e["client"]
    order_store: OrderStore = entorno_e2e["order_store"]
    hdr_master = {"Authorization": f"Bearer {entorno_e2e['tokens']['master']}"}

    assert (
        client.get(
            "/api/v1/documentos/ver",
            params={"p": "data/pedidos_archivos/Remito_001.pdf"},
            headers=hdr_master,
        ).status_code
        == 403
    )
    assert client.get("/descargas/informes/Cierre_Turno.pdf", headers=hdr_master).status_code == 403

    logs = order_store.listar_auditoria(limit=10, filtro_accion=ACCION_ACCESO_DOCUMENTO_DENEGADO)
    assert len(logs) == 2
    assert all(reg.usuario == "Auditoria" and "rol=master" in reg.detalle for reg in logs)


def test_escenario_3_resiliencia_fail_closed_si_falla_auditoria(entorno_e2e):
    """RF-03: Si registrar_auditoria falla, el endpoint sigue devolviendo 403 Forbidden (nunca 500 ni 200)."""
    app: FastAPI = entorno_e2e["app"]
    client: TestClient = entorno_e2e["client"]
    hdr_op = {"Authorization": f"Bearer {entorno_e2e['tokens']['operador']}"}

    store_roto = MagicMock()
    store_roto.registrar_auditoria.side_effect = RuntimeError("SQLite bloqueado")
    app.dependency_overrides[get_order_store] = lambda: store_roto

    resp = client.get("/documentacion/Manual_Master.pdf", headers=hdr_op)
    assert resp.status_code == 403
    store_roto.registrar_auditoria.assert_called_once()


def test_escenario_4_accesos_permitidos_no_generan_evento_denegado(entorno_e2e):
    """RF-01: Un 200 OK autorizado no ensucia logs_auditoria con ACCESO_DOCUMENTO_DENEGADO."""
    client: TestClient = entorno_e2e["client"]
    order_store: OrderStore = entorno_e2e["order_store"]
    hdr_admin = {"Authorization": f"Bearer {entorno_e2e['tokens']['administrador']}"}

    res = client.get(
        "/api/v1/documentos/ver",
        params={"p": "Descuentos/Productos.xlsx"},
        headers=hdr_admin,
    )
    assert res.status_code == 200
    assert order_store.listar_auditoria(limit=10, filtro_accion=ACCION_ACCESO_DOCUMENTO_DENEGADO) == []

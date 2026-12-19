"""Pruebas de UI Flet, kill switch, modularidad y bandera `puede_ver_cadetes` (Feature 028)."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.deps import crear_sesion, get_order_store, get_user_store
from src.api.v1.clientes_mapa import get_maps_config_store
from src.api.v1.router import api_v1_router
from src.auth import UserStore
from src.integrations.osm_geocoder_service import MapsConfigStore
from src.orders import OrderStore
from src.ui.dialogs.dlg_asignacion_reparto import reparto_cadete_habilitado


def test_dlg_asignacion_reparto_respeta_limite_modular() -> None:
    ruta = Path(__file__).resolve().parents[1] / "src" / "ui" / "dialogs" / "dlg_asignacion_reparto.py"
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    assert len(lineas) < 300


def test_kill_switch_reparto_cadete(monkeypatch) -> None:
    monkeypatch.setenv("STOCKAGENT_UI_REPARTO_CADETE", "0")
    assert reparto_cadete_habilitado() is False
    monkeypatch.setenv("STOCKAGENT_UI_REPARTO_CADETE", "1")
    assert reparto_cadete_habilitado() is True


def test_puede_ver_cadetes_solo_para_administrador(tmp_path: Path) -> None:
    user_store = UserStore(tmp_path / "usuarios.sqlite3")
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    cfg_store = MapsConfigStore(tmp_path / "maps_config.json")

    admin = user_store.create_user("adm_m", "AdminMapa123!", "administrador", creator_role="master")
    log_u = user_store.create_user("log_m", "LogMapa123!", "logistica", creator_role="administrador")
    oper = user_store.create_user("ope_m", "OperMapa123!", "operador", creator_role="master")
    desp = user_store.create_user("desp_m", "DespMapa123!", "despachador", creator_role="administrador")

    app = FastAPI()
    app.include_router(api_v1_router)
    app.dependency_overrides[get_user_store] = lambda: user_store
    app.dependency_overrides[get_order_store] = lambda: order_store
    app.dependency_overrides[get_maps_config_store] = lambda: cfg_store
    client = TestClient(app)

    tok_admin = crear_sesion(admin, user_store)
    tok_log = crear_sesion(log_u, user_store)
    tok_oper = crear_sesion(oper, user_store)
    tok_desp = crear_sesion(desp, user_store)

    assert client.get("/api/v1/clientes/mapa", headers={"Authorization": f"Bearer {tok_admin}"}).json()["puede_ver_cadetes"] is True
    assert client.get("/api/v1/clientes/mapa", headers={"Authorization": f"Bearer {tok_log}"}).json()["puede_ver_cadetes"] is True
    assert client.get("/api/v1/clientes/mapa", headers={"Authorization": f"Bearer {tok_oper}"}).json()["puede_ver_cadetes"] is False
    assert client.get("/api/v1/clientes/mapa", headers={"Authorization": f"Bearer {tok_desp}"}).json()["puede_ver_cadetes"] is False

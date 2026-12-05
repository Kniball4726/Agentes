"""Pruebas herméticas para la feature 001: Exportación Filtrada de Auditoría Forense."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

from src.api.deps import (
    _sesiones_activas,
    crear_sesion,
    get_order_store,
    get_user_store,
)
from src.api.v1.documentos import _directorios_documentos_permitidos
from src.api.v1.router import api_v1_router
from src.auth import UserStore
from src.core.exceptions import OrderValidationError
from src.orders import (
    OrderStore,
    exportar_auditoria_forense,
    guardar_exportacion_auditoria_local,
    validar_filtros_auditoria,
)
from src.ui.dialogs.auditoria_export_actions import (
    construir_barra_filtros_auditoria,
    construir_botones_exportacion_auditoria,
    ejecutar_exportacion_auditoria_ui,
)


def _insertar_evento_con_fecha(
    order_store: OrderStore,
    *,
    usuario: str,
    accion: str,
    detalle: str,
    created_at_utc: str,
) -> None:
    """Inserta un registro de auditoría con timestamp explícito para pruebas de rango de fechas."""
    with order_store._connect() as conn, conn:
        conn.execute(
            "INSERT INTO logs_auditoria (usuario, accion, detalle, created_at) VALUES (?, ?, ?, ?)",
            (usuario, accion, detalle, created_at_utc),
        )


@pytest.fixture
def entorno_auditoria(tmp_path: Path):
    """Prepara stores SQLite aislados en tmp_path, usuarios de los 6 roles y cliente FastAPI."""
    user_store = UserStore(tmp_path / "usuarios.sqlite3")
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")

    usuarios = {}
    for rol in ("master", "administrador", "operador", "picker", "despachador", "consulta"):
        if rol == "master":
            usr = user_store.get_user_by_username("Auditoria")
            assert usr is not None
        else:
            usr = user_store.create_user(
                username=f"usr_{rol}",
                password="PasswordSegura123!",
                role=rol,
                nombre=f"Usuario {rol}",
                email=f"{rol}@test.local",
            )
        usuarios[rol] = usr

    app = FastAPI()
    app.include_router(api_v1_router)
    app.dependency_overrides[get_user_store] = lambda: user_store
    app.dependency_overrides[get_order_store] = lambda: order_store

    client = TestClient(app)
    tokens = {rol: crear_sesion(usr) for rol, usr in usuarios.items()}

    yield {
        "tmp_path": tmp_path,
        "user_store": user_store,
        "order_store": order_store,
        "usuarios": usuarios,
        "tokens": tokens,
        "client": client,
    }

    _sesiones_activas.clear()


def test_escenario_1_exportacion_csv_filtrada_antiformulas_y_auditoria(entorno_auditoria):
    """RF-01, RF-03, RF-05, RF-06: CSV filtrado UTF-8 BOM, sanitización anti-fórmulas y log posterior."""
    order_store: OrderStore = entorno_auditoria["order_store"]
    client: TestClient = entorno_auditoria["client"]
    headers_master = {"Authorization": f"Bearer {entorno_auditoria['tokens']['master']}"}

    _insertar_evento_con_fecha(
        order_store,
        usuario="operario_a",
        accion="AJUSTE_STOCK",
        detalle="=CMD|' /C calc'!A0",
        created_at_utc="2026-12-02 15:00:00",
    )
    _insertar_evento_con_fecha(
        order_store,
        usuario="operario_a",
        accion="NOTA_LIBRE",
        detalle="-",
        created_at_utc="2026-12-03 15:00:00",
    )
    _insertar_evento_con_fecha(
        order_store,
        usuario="operario_a",
        accion="OTRO",
        detalle='Texto con, "comillas" y\nsalto',
        created_at_utc="2026-12-03 16:00:00",
    )
    _insertar_evento_con_fecha(
        order_store,
        usuario="operario_b",
        accion="AJUSTE_STOCK",
        detalle="Fuera de filtro usuario",
        created_at_utc="2026-12-03 15:30:00",
    )
    _insertar_evento_con_fecha(
        order_store,
        usuario="operario_a",
        accion="AJUSTE_STOCK",
        detalle="Fuera de rango fecha",
        created_at_utc="2026-11-10 15:00:00",
    )

    resp = client.get(
        "/api/v1/auditoria/exportar",
        params={
            "formato": "csv",
            "fecha_desde": "2026-12-01",
            "fecha_hasta": "2026-12-04",
            "usuario": "operario_a",
        },
        headers=headers_master,
    )

    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    assert "attachment; filename=\"auditoria_forense_" in resp.headers["content-disposition"]
    assert resp.headers["content-disposition"].endswith('.csv"')
    assert resp.headers["cache-control"] == "no-store"
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-audit-total"] == "3"
    assert resp.headers["x-audit-truncated"] == "false"
    assert len(resp.headers["x-audit-sha256"]) == 64

    # Verificar UTF-8 BOM y parseo RFC 4180
    assert resp.content.startswith(b"\xef\xbb\xbf")
    texto_csv = resp.content.decode("utf-8-sig")
    filas = list(csv.reader(io.StringIO(texto_csv)))
    assert filas[0] == ["id", "fecha_hora", "usuario", "accion", "detalle"]
    assert len(filas) == 4  # cabecera + 3 eventos

    # Orden descendente (más reciente primero)
    detalles = [fila[4] for fila in filas[1:]]
    assert detalles[0] == 'Texto con, "comillas" y\nsalto'
    assert detalles[1] == "-"  # placeholder aislado intacto
    assert detalles[2] == "'=CMD|' /C calc'!A0"  # neutralizado contra formula injection

    # Evento EXPORTAR_AUDITORIA registrado después (no incluido en el CSV exportado)
    logs_export = order_store.listar_auditoria(limit=10, filtro_accion="EXPORTAR_AUDITORIA")
    assert len(logs_export) == 1
    assert logs_export[0].usuario == "Auditoria"
    assert "CSV" in logs_export[0].detalle
    assert "3 registros" in logs_export[0].detalle


def test_csv_neutraliza_todos_los_prefijos_peligrosos(tmp_path: Path):
    """RF-03: Verifica neutralización de =, +, -, @, tabulación y CR preservando '-' aislado."""
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    for payload in ("=1+1", "+SUM(A1)", "-100", "@HYPERLINK()", "\tTAB", "\rCR", "-"):
        _insertar_evento_con_fecha(
            order_store,
            usuario="user1",
            accion="TEST",
            detalle=payload,
            created_at_utc="2026-12-04 12:00:00",
        )

    res = exportar_auditoria_forense(order_store, exportado_por="Auditoria", formato="csv")
    filas = list(csv.reader(io.StringIO(res.contenido.decode("utf-8-sig"))))
    detalles = {fila[4] for fila in filas[1:]}
    assert "'=1+1" in detalles
    assert "'+SUM(A1)" in detalles
    assert "'-100" in detalles
    assert "'@HYPERLINK()" in detalles
    assert "'\tTAB" in detalles
    assert "'\rCR" in detalles
    assert "-" in detalles


def test_escenario_2_exportacion_json_metadatos_truncado_y_sha256(entorno_auditoria):
    """RF-01, RF-04, RF-06: JSON con metadatos, truncado=True, SHA-256 verificable y auditoría."""
    order_store: OrderStore = entorno_auditoria["order_store"]
    client: TestClient = entorno_auditoria["client"]
    headers_master = {"Authorization": f"Bearer {entorno_auditoria['tokens']['master']}"}

    for idx in range(3):
        order_store.registrar_auditoria(f"op_{idx}", "LOGIN", f"Ingreso #{idx}")

    resp = client.get(
        "/api/v1/auditoria/exportar",
        params={"formato": "json", "accion": "LOGIN", "limite": 2},
        headers=headers_master,
    )

    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/json")
    assert resp.headers["x-audit-total"] == "2"
    assert resp.headers["x-audit-truncated"] == "true"

    data = resp.json()
    meta = data["metadata"]
    eventos = data["eventos"]

    assert len(eventos) == 2
    assert meta["total_registros"] == 2
    assert meta["truncado"] is True
    assert meta["exportado_por"] == "Auditoria"
    assert meta["filtros"]["accion"] == "LOGIN"
    assert meta["filtros"]["limite"] == 2
    assert len(meta["sha256_eventos"]) == 64
    assert meta["sha256_eventos"] == resp.headers["x-audit-sha256"]

    # Recalcular SHA-256 canónico sobre eventos
    canonico = json.dumps(eventos, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    assert hashlib.sha256(canonico).hexdigest() == meta["sha256_eventos"]

    logs_export = order_store.listar_auditoria(limit=10, filtro_accion="EXPORTAR_AUDITORIA")
    assert len(logs_export) == 1
    assert "truncado=si" in logs_export[0].detalle


def test_escenario_3_bloqueo_estricto_sod_todos_los_roles(entorno_auditoria):
    """RF-05: 401 sin token, 403 para los 5 roles no-master (sesión y API Key), 200 para API Key master."""
    client: TestClient = entorno_auditoria["client"]
    user_store: UserStore = entorno_auditoria["user_store"]
    order_store: OrderStore = entorno_auditoria["order_store"]

    # Sin credenciales -> 401
    resp_anon = client.get("/api/v1/auditoria/exportar")
    assert resp_anon.status_code == 401

    # Todos los roles distintos de master -> 403
    for rol in ("administrador", "operador", "picker", "despachador", "consulta"):
        resp = client.get(
            "/api/v1/auditoria/exportar",
            headers={"Authorization": f"Bearer {entorno_auditoria['tokens'][rol]}"},
        )
        assert resp.status_code == 403, f"El rol {rol} debió recibir 403"

    # API Key de administrador -> 403
    key_admin, _ = user_store.create_api_key("cliente_admin", role="administrador")
    resp_key_admin = client.get("/api/v1/auditoria/exportar", headers={"X-API-Key": key_admin})
    assert resp_key_admin.status_code == 403

    # Ningún intento rechazado generó EXPORTAR_AUDITORIA
    assert order_store.listar_auditoria(limit=10, filtro_accion="EXPORTAR_AUDITORIA") == []

    # API Key de master -> 200 y audita cliente API
    key_master, _ = user_store.create_api_key("siem_corp", role="master")
    resp_key_master = client.get(
        "/api/v1/auditoria/exportar",
        params={"formato": "json"},
        headers={"X-API-Key": key_master},
    )
    assert resp_key_master.status_code == 200
    assert resp_key_master.json()["metadata"]["exportado_por"] == "api:siem_corp"


def test_escenario_4_validacion_filtros_invalidos(entorno_auditoria):
    """RF-02: Rechaza fechas inválidas, rango invertido, formato inválido y límites fuera de rango."""
    client: TestClient = entorno_auditoria["client"]
    order_store: OrderStore = entorno_auditoria["order_store"]
    headers_master = {"Authorization": f"Bearer {entorno_auditoria['tokens']['master']}"}

    casos_400 = [
        {"fecha_desde": "2026-12-10", "fecha_hasta": "2026-12-01"},
        {"fecha_desde": "10/12/2026"},
        {"fecha_hasta": "2026-02-30"},
        {"formato": "xml"},
    ]
    for params in casos_400:
        resp = client.get("/api/v1/auditoria/exportar", params=params, headers=headers_master)
        assert resp.status_code == 400, f"Falló validación para {params}"

    for limite_malo in (0, 50000):
        resp = client.get(
            "/api/v1/auditoria/exportar",
            params={"limite": limite_malo},
            headers=headers_master,
        )
        assert resp.status_code == 422

    # Validación directa de dominio también rechaza límite fuera de rango y booleanos
    with pytest.raises(OrderValidationError):
        validar_filtros_auditoria(limite=50000)
    with pytest.raises(OrderValidationError):
        validar_filtros_auditoria(limite=True)  # type: ignore[arg-type]

    # Ningún error de validación registró EXPORTAR_AUDITORIA
    assert order_store.listar_auditoria(limit=10, filtro_accion="EXPORTAR_AUDITORIA") == []


def test_escenario_5_exportacion_sin_coincidencias(entorno_auditoria):
    """RF-01, RF-03, RF-04, RF-06: Resultado vacío válido en CSV y JSON con registro de auditoría."""
    client: TestClient = entorno_auditoria["client"]
    order_store: OrderStore = entorno_auditoria["order_store"]
    headers_master = {"Authorization": f"Bearer {entorno_auditoria['tokens']['master']}"}

    resp_csv = client.get(
        "/api/v1/auditoria/exportar",
        params={"formato": "csv", "accion": "ACCION_INEXISTENTE_XYZ"},
        headers=headers_master,
    )
    assert resp_csv.status_code == 200
    filas = list(csv.reader(io.StringIO(resp_csv.content.decode("utf-8-sig"))))
    assert filas == [["id", "fecha_hora", "usuario", "accion", "detalle"]]

    resp_json = client.get(
        "/api/v1/auditoria/exportar",
        params={"formato": "json", "accion": "ACCION_INEXISTENTE_XYZ"},
        headers=headers_master,
    )
    assert resp_json.status_code == 200
    payload = resp_json.json()
    assert payload["eventos"] == []
    assert payload["metadata"]["total_registros"] == 0
    assert payload["metadata"]["truncado"] is False

    logs_export = order_store.listar_auditoria(limit=10, filtro_accion="EXPORTAR_AUDITORIA")
    assert len(logs_export) == 2
    assert all("0 registros" in reg.detalle for reg in logs_export)


def test_escenario_6_aislamiento_qa_exclusion_informes_y_ui_master(tmp_path: Path, monkeypatch):
    """RF-05, RF-07: Ambiente QA aislado, carpeta privada fuera de data/informes y controles UI Master."""
    monkeypatch.setenv("STOCKAGENT_ENV", "qa")
    qa_data_dir = tmp_path / "data_qa"
    order_store = OrderStore(qa_data_dir / "pedidos.sqlite3")
    order_store.registrar_auditoria("qa_user", "LOGIN", "Sesión QA")

    # 1. JSON refleja ambiente QA y guardado local va a auditoria_exports (fuera de data/informes)
    res = exportar_auditoria_forense(
        order_store,
        exportado_por="Auditoria",
        formato="json",
        ahora=datetime(2026, 12, 4, 19, 45, 0),
    )
    payload = json.loads(res.contenido.decode("utf-8"))
    assert payload["metadata"]["ambiente"] == "qa"

    ruta_guardada = guardar_exportacion_auditoria_local(res, data_dir=qa_data_dir)
    assert ruta_guardada.exists()
    assert ruta_guardada.parent == (qa_data_dir / "auditoria_exports").resolve()
    assert "informes" not in ruta_guardada.parts

    # Verificar que auditoria_exports NO está en la lista blanca de /api/v1/documentos
    permitidos = _directorios_documentos_permitidos(tmp_path)
    assert all(ruta_guardada.parent != p and p not in ruta_guardada.parents for p in permitidos)

    # 2. UI Master: rechaza si exigir_roles("master") es False
    interfaz_denegada = SimpleNamespace(
        exigir_roles=MagicMock(return_value=False),
        order_store=order_store,
        usuario_actual=SimpleNamespace(username="admin_x", role="administrador"),
        notificar=MagicMock(),
    )
    assert (
        ejecutar_exportacion_auditoria_ui(
            interfaz_denegada, formato="csv", data_dir=qa_data_dir
        )
        is None
    )
    interfaz_denegada.notificar.assert_not_called()

    # 3. UI Master: permite exportar, notifica éxito y maneja rango inválido sin explotar
    interfaz_master = SimpleNamespace(
        exigir_roles=MagicMock(return_value=True),
        order_store=order_store,
        usuario_actual=SimpleNamespace(username="Auditoria", role="master"),
        notificar=MagicMock(),
    )
    ruta_ui = ejecutar_exportacion_auditoria_ui(
        interfaz_master, formato="csv", data_dir=qa_data_dir
    )
    assert ruta_ui is not None and ruta_ui.exists()
    interfaz_master.notificar.assert_called_once()
    assert "CSV" in interfaz_master.notificar.call_args[0][0]

    interfaz_master.notificar.reset_mock()
    ruta_invalida = ejecutar_exportacion_auditoria_ui(
        interfaz_master,
        formato="csv",
        fecha_desde="2026-12-10",
        fecha_hasta="2026-12-01",
        data_dir=qa_data_dir,
    )
    assert ruta_invalida is None
    assert "inválido" in interfaz_master.notificar.call_args[0][0].lower()

    # 4. Constructores de controles Flet
    inp_q, inp_d, inp_h, fila = construir_barra_filtros_auditoria(lambda _e: None)
    assert len(fila.controls) == 3
    assert inp_d.label == "Desde" and inp_h.label == "Hasta" and inp_q.prefix_icon is not None

    botones = construir_botones_exportacion_auditoria(
        interfaz_master,
        obtener_filtros=lambda: ("", None, None),
    )
    assert len(botones) == 2

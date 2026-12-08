"""Pruebas herméticas para la feature 002: Control Granular de Acceso Documental (SoD) y Prod/QA."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

from src.api.deps import (
    _doc_tokens,
    _sesiones_activas,
    crear_sesion,
    crear_token_documento,
    get_user_store,
)
from src.api.v1.documentos_acl import (
    clasificar_documento,
    rol_autorizado_para_documento,
)
from src.api.v1.router import api_v1_router
from src.auth import UserStore
from src.server_app.protected_docs_routes import registrar_rutas_documentos_e_informes


def _crear_archivo(raiz: Path, rel: str, contenido: bytes = b"%PDF-1.4 test") -> Path:
    destino = raiz / rel
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(contenido)
    return destino


@pytest.fixture
def entorno_docs(tmp_path: Path, monkeypatch):
    """Prepara app FastAPI con rutas API + protegidas, los 6 roles y estructura documental completa."""
    monkeypatch.setenv("STOCKAGENT_ENV", "production")
    monkeypatch.setattr("src.api.v1.documentos.application_root", lambda: tmp_path)
    monkeypatch.setattr("src.server_app.protected_docs_routes.application_root", lambda: tmp_path)
    monkeypatch.setattr("src.core.environment.application_root", lambda: tmp_path)

    user_store = UserStore(tmp_path / "usuarios.sqlite3")
    usuarios = {}
    for rol in ("master", "administrador", "operador", "picker", "despachador", "consulta"):
        if rol == "master":
            usr = user_store.get_user_by_username("Auditoria")
            assert usr is not None
        else:
            usr = user_store.create_user(
                username=f"u_{rol}",
                password="PasswordSegura123!",
                role=rol,
                nombre=f"Usuario {rol}",
                email=f"{rol}@docs.local",
            )
        usuarios[rol] = usr

    # Estructura de archivos de prueba (Prod + QA + Documentación + Restringidos)
    archivos = [
        "Documentacion/Manual_Master.pdf",
        "Documentacion/Manual_Administrador.pdf",
        "Documentacion/Manual_Operador.pdf",
        "Documentacion/Manual_Picker.pdf",
        "Documentacion/Manual_Despachador.pdf",
        "Documentacion/Manual_Consulta.pdf",
        "Documentacion/Manual_General.pdf",
        "Documentacion/Propuesta_Corporativa_StockAgent_ARS.pdf",
        "data/pedidos_archivos/Remito_001.pdf",
        "data/informes/Informe_Turno.pdf",
        "data/auditoria_exports/auditoria_forense_20261204.csv",
        "data_qa/informes/Informe_QA.pdf",
        "Descuentos/Productos.xlsx",
        "Descuentos/Rotulos/Rotulo_001.pdf",
        "Descuentos/descuentos/Cierre_Turno.pdf",
        "Descuentos_QA/descuentos/Cierre_QA.pdf",
        "Fabrica/Pedidos_Sugeridos/Pedido_Fabrica.xlsx",
        "StockFisico/Comparativas/Comparativa_Fisico.xlsx",
    ]
    for rel in archivos:
        _crear_archivo(tmp_path, rel)

    app = FastAPI()
    app.include_router(api_v1_router)
    registrar_rutas_documentos_e_informes(app)
    app.dependency_overrides[get_user_store] = lambda: user_store

    tokens = {rol: crear_sesion(usr, user_store) for rol, usr in usuarios.items()}
    client = TestClient(app)

    yield {
        "root": tmp_path,
        "user_store": user_store,
        "usuarios": usuarios,
        "tokens": tokens,
        "client": client,
    }

    _sesiones_activas.clear()
    _doc_tokens.clear()


def test_escenario_1_segregacion_estricta_master_y_manual_master(entorno_docs):
    """RF-01..RF-04: master solo accede a Documentacion/; Manual_Master.pdf es exclusivo de master."""
    client: TestClient = entorno_docs["client"]
    tokens = entorno_docs["tokens"]

    # Master accede a Manual_Master.pdf (visor y /documentacion/) con nosniff
    res_vis = client.get(
        "/api/v1/documentos/ver",
        params={"p": "Documentacion/Manual_Master.pdf"},
        headers={"Authorization": f"Bearer {tokens['master']}"},
    )
    assert res_vis.status_code == 200
    assert res_vis.headers.get("x-content-type-options") == "nosniff"

    res_doc = client.get(
        "/documentacion/Manual_Master.pdf",
        headers={"Authorization": f"Bearer {tokens['master']}"},
    )
    assert res_doc.status_code == 200
    assert res_doc.headers.get("x-content-type-options") == "nosniff"

    # Master bloqueado en TODOS los documentos operativos (SoD estricto)
    for ruta_operativa in (
        "data/pedidos_archivos/Remito_001.pdf",
        "data/informes/Informe_Turno.pdf",
        "Descuentos/Productos.xlsx",
        "Descuentos/Rotulos/Rotulo_001.pdf",
        "Fabrica/Pedidos_Sugeridos/Pedido_Fabrica.xlsx",
        "StockFisico/Comparativas/Comparativa_Fisico.xlsx",
    ):
        res_m = client.get(
            "/api/v1/documentos/ver",
            params={"p": ruta_operativa},
            headers={"Authorization": f"Bearer {tokens['master']}"},
        )
        assert res_m.status_code == 403, f"Master no debió acceder a {ruta_operativa}"

    # Ningún otro rol puede abrir Manual_Master.pdf por ninguna ruta
    for rol in ("administrador", "operador", "picker", "despachador", "consulta"):
        hdr = {"Authorization": f"Bearer {tokens[rol]}"}
        assert (
            client.get("/api/v1/documentos/ver", params={"p": "Documentacion/Manual_Master.pdf"}, headers=hdr).status_code
            == 403
        )
        assert client.get("/documentacion/Manual_Master.pdf", headers=hdr).status_code == 403


def test_escenario_2_matriz_operativa_en_visor_y_descargas_informes(entorno_docs):
    """RF-01..RF-03: Segregación granular de Productos.xlsx, Rotulos, Fabrica, StockFisico y Pedidos."""
    client: TestClient = entorno_docs["client"]
    tokens = entorno_docs["tokens"]

    matriz_esperada = {
        "Descuentos/Productos.xlsx": {
            "administrador": 200,
            "operador": 403,
            "picker": 403,
            "despachador": 403,
            "consulta": 403,
        },
        "Descuentos/Rotulos/Rotulo_001.pdf": {
            "administrador": 200,
            "operador": 200,
            "picker": 200,
            "despachador": 200,
            "consulta": 403,
        },
        "Fabrica/Pedidos_Sugeridos/Pedido_Fabrica.xlsx": {
            "administrador": 200,
            "operador": 200,
            "picker": 200,
            "despachador": 403,
            "consulta": 200,
        },
        "StockFisico/Comparativas/Comparativa_Fisico.xlsx": {
            "administrador": 200,
            "operador": 200,
            "picker": 200,
            "despachador": 403,
            "consulta": 403,
        },
        "data/pedidos_archivos/Remito_001.pdf": {
            "administrador": 200,
            "operador": 200,
            "picker": 403,
            "despachador": 200,
            "consulta": 200,
        },
    }

    for ruta, esperados in matriz_esperada.items():
        for rol, status_esperado in esperados.items():
            res = client.get(
                "/api/v1/documentos/ver",
                params={"p": ruta},
                headers={"Authorization": f"Bearer {tokens[rol]}"},
            )
            assert res.status_code == status_esperado, f"{rol} en {ruta}: esperado {status_esperado}, obtuvo {res.status_code}"

    # Verificar también en /descargas/informes/{nombre_archivo}
    assert (
        client.get(
            "/descargas/informes/Productos.xlsx",
            headers={"Authorization": f"Bearer {tokens['administrador']}"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/descargas/informes/Productos.xlsx",
            headers={"Authorization": f"Bearer {tokens['operador']}"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/descargas/informes/Cierre_Turno.pdf",
            headers={"Authorization": f"Bearer {tokens['master']}"},
        ).status_code
        == 403
    )
    res_cierre = client.get(
        "/descargas/informes/Cierre_Turno.pdf",
        headers={"Authorization": f"Bearer {tokens['consulta']}"},
    )
    assert res_cierre.status_code == 200
    assert res_cierre.headers.get("x-content-type-options") == "nosniff"


def test_escenario_3_aislamiento_estricto_prod_vs_qa(entorno_docs, monkeypatch):
    """RF-05: En Prod bloquea data_qa/ y Descuentos_QA/; en QA bloquea data/ y Descuentos/."""
    client: TestClient = entorno_docs["client"]
    hdr_admin = {"Authorization": f"Bearer {entorno_docs['tokens']['administrador']}"}

    # Ambiente Producción
    monkeypatch.setenv("STOCKAGENT_ENV", "production")
    assert client.get("/api/v1/documentos/ver", params={"p": "data/informes/Informe_Turno.pdf"}, headers=hdr_admin).status_code == 200
    assert client.get("/api/v1/documentos/ver", params={"p": "data_qa/informes/Informe_QA.pdf"}, headers=hdr_admin).status_code == 403
    assert client.get("/api/v1/documentos/ver", params={"p": "Descuentos_QA/descuentos/Cierre_QA.pdf"}, headers=hdr_admin).status_code == 403

    # Ambiente QA Sandbox
    monkeypatch.setenv("STOCKAGENT_ENV", "qa")
    assert client.get("/api/v1/documentos/ver", params={"p": "data_qa/informes/Informe_QA.pdf"}, headers=hdr_admin).status_code == 200
    assert client.get("/api/v1/documentos/ver", params={"p": "Descuentos_QA/descuentos/Cierre_QA.pdf"}, headers=hdr_admin).status_code == 200
    assert client.get("/api/v1/documentos/ver", params={"p": "data/informes/Informe_Turno.pdf"}, headers=hdr_admin).status_code == 403
    assert client.get("/api/v1/documentos/ver", params={"p": "Descuentos/descuentos/Cierre_Turno.pdf"}, headers=hdr_admin).status_code == 403


def test_escenario_4_bloqueo_auditoria_exports_propuestas_y_manuales_ajenos(entorno_docs):
    """RF-04, RF-06: auditoria_exports bloqueado para todos; manuales ajenos y propuestas segregados."""
    client: TestClient = entorno_docs["client"]
    tokens = entorno_docs["tokens"]

    # auditoria_exports bloqueado incluso para master en /api/v1/documentos/ver
    for rol in ("master", "administrador", "operador"):
        res = client.get(
            "/api/v1/documentos/ver",
            params={"p": "data/auditoria_exports/auditoria_forense_20261204.csv"},
            headers={"Authorization": f"Bearer {tokens[rol]}"},
        )
        assert res.status_code == 403

    # Propuesta corporativa solo master y administrador
    assert (
        client.get(
            "/documentacion/Propuesta_Corporativa_StockAgent_ARS.pdf",
            headers={"Authorization": f"Bearer {tokens['administrador']}"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/documentacion/Propuesta_Corporativa_StockAgent_ARS.pdf",
            headers={"Authorization": f"Bearer {tokens['operador']}"},
        ).status_code
        == 403
    )

    # Manuales de rol: operador abre el suyo y Manual_General, pero NO Manual_Administrador ni Manual_Picker
    hdr_op = {"Authorization": f"Bearer {tokens['operador']}"}
    assert client.get("/documentacion/Manual_Operador.pdf", headers=hdr_op).status_code == 200
    assert client.get("/documentacion/Manual_General.pdf", headers=hdr_op).status_code == 200
    assert client.get("/documentacion/Manual_Administrador.pdf", headers=hdr_op).status_code == 403
    assert client.get("/documentacion/Manual_Picker.pdf", headers=hdr_op).status_code == 403

    # Administrador puede ver manuales operativos, pero no Manual_Master
    hdr_adm = {"Authorization": f"Bearer {tokens['administrador']}"}
    assert client.get("/documentacion/Manual_Operador.pdf", headers=hdr_adm).status_code == 200
    assert client.get("/documentacion/Manual_Master.pdf", headers=hdr_adm).status_code == 403


def test_escenario_5_degradacion_rol_inmediata_en_token_dt_y_fail_closed(entorno_docs):
    """RF-07: Token ?dt= refleja degradación inmediata de rol en SQLite; rol desconocido falla cerrado."""
    client: TestClient = entorno_docs["client"]
    user_store: UserStore = entorno_docs["user_store"]
    admin_user = entorno_docs["usuarios"]["administrador"]

    dt = crear_token_documento(admin_user, recurso="Descuentos/Productos.xlsx")

    # Con rol administrador funciona
    res_ok = client.get("/api/v1/documentos/ver", params={"p": "Descuentos/Productos.xlsx", "dt": dt})
    assert res_ok.status_code == 200

    # Degradar rol a consulta en SQLite (sin revocar manualmente la caché ?dt=) -> 403 inmediato
    with user_store._connect() as conn, conn:
        conn.execute("UPDATE users SET role = ? WHERE id = ?", ("consulta", admin_user.id))
    res_degradado = client.get("/api/v1/documentos/ver", params={"p": "Descuentos/Productos.xlsx", "dt": dt})
    assert res_degradado.status_code == 403

    # Fail-closed para roles desconocidos o vacíos
    root = entorno_docs["root"]
    permitido, cat = rol_autorizado_para_documento("rol_inventado", root / "Documentacion/Manual_General.pdf", root, es_qa=False)
    assert permitido is False
    assert cat == "manual_general"
    assert clasificar_documento(root / "otra_carpeta/archivo.pdf", root, es_qa=False) == "restringido"

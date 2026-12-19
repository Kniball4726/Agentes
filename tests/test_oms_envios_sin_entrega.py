"""Pruebas herméticas de la Feature 016: alertas y recordatorio de envíos despachados sin entrega."""

from __future__ import annotations

from datetime import date, datetime, timedelta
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
from src.orders import OrderStore
import src.ui.dialogs.dlg_envios_sin_entrega as dlg_module
from src.orders.customer_notifications import construir_mensaje_cliente_oms
from src.orders.envio_alertas import (
    UmbralesSinEntrega,
    clasificar_nivel,
    leer_umbrales_sin_entrega,
    validar_umbrales,
)

AHORA = datetime(2026, 12, 8, 12, 0, 0)


def _crear_pedido(store: OrderStore, nota: str, cantidad: int = 5):
    return store.registrar_pedido(
        nota_pedido=nota,
        numero_pedido=f"NUM-{nota}",
        cliente="Cliente Sin Entrega SA",
        bultos=1,
        logistica="Comisionista",
        armador="op1",
        tipo_archivo="pdf",
        nombre_archivo=f"{nota}.pdf",
        articulos_descontados=cantidad,
        items=[("1001", "Filtro Aceite", cantidad)],
        estado_ciclo="armado",
    )


def _envio_despachado(
    store: OrderStore,
    db_path: Path,
    nota: str,
    horas: float,
    *,
    cantidad: int = 2,
    con_envio_pendiente: bool = False,
):
    ped = _crear_pedido(store, nota, cantidad=cantidad if not con_envio_pendiente else cantidad + 2)
    linea = store.obtener_lineas_pedido(ped.id)[0]
    env = store.crear_envio_parcial(
        ped.id,
        [(linea["id"], cantidad)],
        bultos=1,
        logistica="Comisionista",
        numero_guia=f"G-{nota}",
        usuario="op1",
        rol="operador",
    )
    store.avanzar_estado_envio(env["id"], "despachado", usuario="desp1", rol="despachador")
    ts = (AHORA - timedelta(hours=horas)).strftime("%Y-%m-%d %H:%M:%S")
    with sqlite_connection(db_path) as conn, conn:
        conn.execute("UPDATE pedido_envios SET despachado_at = ? WHERE id = ?", (ts, env["id"]))
    if con_envio_pendiente:
        store.crear_envio_parcial(
            ped.id,
            [(linea["id"], 2)],
            estado_inicial="pendiente",
            usuario="op1",
            rol="operador",
        )
    return ped, env


# --- T-13 · Dominio y consulta de solo lectura ---


def test_dominio_clasificacion_y_validacion_de_umbrales() -> None:
    umbrales = UmbralesSinEntrega(alerta=72, critico=120)
    assert clasificar_nivel(80, umbrales) == "alerta"
    assert clasificar_nivel(120, umbrales) == "critico"
    assert clasificar_nivel(130, umbrales) == "critico"

    assert validar_umbrales(72, 120) == []
    assert validar_umbrales(0, 120)
    assert validar_umbrales(72, 72)
    assert validar_umbrales(72, 200000)

    assert leer_umbrales_sin_entrega({}) == UmbralesSinEntrega(72, 120)
    assert leer_umbrales_sin_entrega(
        {"horas_sla_sin_entrega": 10, "horas_sla_sin_entrega_critico": 20}
    ) == UmbralesSinEntrega(10, 20)
    # Config inválida cae a defaults sin lanzar.
    assert leer_umbrales_sin_entrega(
        {"horas_sla_sin_entrega": "x", "horas_sla_sin_entrega_critico": 5}
    ) == UmbralesSinEntrega()


def test_consulta_sin_entrega_niveles_exclusiones_y_envios_mixtos(tmp_path: Path) -> None:
    db = tmp_path / "pedidos.sqlite3"
    store = OrderStore(db)

    _, env_alerta = _envio_despachado(store, db, "NP-ALERTA", 80)
    _, env_critico = _envio_despachado(store, db, "NP-CRITICO", 130)
    _, env_mixto = _envio_despachado(store, db, "NP-MIXTO", 130, con_envio_pendiente=True)
    _, env_entregado = _envio_despachado(store, db, "NP-ENTREGADO", 130)
    _, env_demora_futura = _envio_despachado(store, db, "NP-DEMORA-FUTURA", 130)
    _, env_demora_vencida = _envio_despachado(store, db, "NP-DEMORA-VENCIDA", 130)
    _, env_anulado = _envio_despachado(store, db, "NP-ANULADO", 130)

    store.avanzar_estado_envio(
        env_entregado["id"], "entregado", usuario="desp1", rol="despachador"
    )
    manana = (AHORA.date() + timedelta(days=5)).isoformat()
    ayer = (AHORA.date() - timedelta(days=1)).isoformat()
    with sqlite_connection(db) as conn, conn:
        conn.execute(
            "UPDATE pedido_envios SET demora_motivo = 'paro', demora_estimada_at = ? WHERE id = ?",
            (manana, env_demora_futura["id"]),
        )
        conn.execute(
            "UPDATE pedido_envios SET demora_motivo = 'vieja', demora_estimada_at = ? WHERE id = ?",
            (ayer, env_demora_vencida["id"]),
        )
        conn.execute(
            "UPDATE pedidos SET estado = 'anulado', estado_ciclo = 'anulado' WHERE id = ?",
            (env_anulado["pedido_id"],),
        )

    filas = store.listar_envios_despachados_sin_entrega(
        horas_sla=72,
        horas_critico=120,
        ahora=AHORA,
        limit=50,
    )
    ids = [f["envio_id"] for f in filas]
    assert len(ids) == len(set(ids))
    assert env_alerta["id"] in ids
    assert env_critico["id"] in ids
    assert env_mixto["id"] in ids
    assert env_demora_vencida["id"] in ids
    assert env_entregado["id"] not in ids
    assert env_demora_futura["id"] not in ids
    assert env_anulado["id"] not in ids

    por_id = {f["envio_id"]: f for f in filas}
    assert por_id[env_alerta["id"]]["nivel"] == "alerta"
    assert por_id[env_critico["id"]]["nivel"] == "critico"
    assert por_id[env_mixto["id"]]["pedido_con_envios_activos"] is True
    assert por_id[env_critico["id"]]["pedido_con_envios_activos"] is False

    solo_criticos = store.listar_envios_despachados_sin_entrega(
        horas_sla=72, horas_critico=120, ahora=AHORA, nivel="critico", limit=50
    )
    assert solo_criticos
    assert all(f["nivel"] == "critico" for f in solo_criticos)
    assert env_alerta["id"] not in [f["envio_id"] for f in solo_criticos]


def test_resumen_diario_incluye_bloque_sin_entrega(tmp_path: Path, monkeypatch) -> None:
    import src.alertas_programadas as alertas

    monkeypatch.setattr(
        alertas,
        "obtener_config_email",
        lambda: {
            "alertas": {
                "horas_sla_sin_entrega": 72,
                "horas_sla_sin_entrega_critico": 120,
            }
        },
    )
    db_prod = tmp_path / "productos.sqlite3"
    db_ped = tmp_path / "pedidos.sqlite3"

    _, _ = _envio_despachado(OrderStore(db_ped), db_ped, "NP-RESUMEN", 100)
    _, cuerpo, total = construir_resumen(ruta_productos_db=db_prod, ruta_pedidos_db=db_ped)
    assert "ENVÍOS DESPACHADOS SIN ENTREGA" in cuerpo
    assert "NP-RESUMEN" in cuerpo
    assert "ALERTA TEMPRANA" in cuerpo or "CRÍTICO" in cuerpo
    assert total >= 1

    vacio_prod = tmp_path / "productos-vacio.sqlite3"
    vacio_ped = tmp_path / "pedidos-vacio.sqlite3"
    _, cuerpo_vacio, total_vacio = construir_resumen(
        ruta_productos_db=vacio_prod, ruta_pedidos_db=vacio_ped
    )
    assert "Sin envíos pendientes de confirmación de entrega." in cuerpo_vacio
    assert total_vacio == 0


# --- T-14 · Demora, auditoría y entrega ---


def test_demora_valida_excluye_alerta_y_audita(tmp_path: Path) -> None:
    db = tmp_path / "pedidos.sqlite3"
    store = OrderStore(db)
    ped, env = _envio_despachado(store, db, "NP-DEMORA", 130)

    futura = (date.today() + timedelta(days=4)).isoformat()
    actualizado = store.registrar_demora_logistica(
        env["id"],
        motivo="paro de transporte",
        fecha_estimada=futura,
        usuario="desp1",
        rol="despachador",
    )
    assert actualizado["demora_motivo"] == "paro de transporte"
    assert actualizado["demora_estimada_at"] == futura
    assert actualizado["demora_por"] == "desp1"

    tipos = [e["tipo_evento"] for e in store.listar_eventos_pedido(ped.id)]
    assert "DEMORA_LOGISTICA_INFORMADA" in tipos
    auditoria = store.listar_auditoria(limit=50)
    assert any(a.accion == "REGISTRAR_DEMORA_LOGISTICA" for a in auditoria)

    # Mientras la demora está vigente, el envío no aparece en la bandeja.
    filas = store.listar_envios_despachados_sin_entrega(horas_sla=72, limit=50)
    assert env["id"] not in [f["envio_id"] for f in filas]

    # Al vencer la fecha estimada vuelve a alertar.
    with sqlite_connection(db) as conn, conn:
        conn.execute(
            "UPDATE pedido_envios SET demora_estimada_at = ? WHERE id = ?",
            ((date.today() - timedelta(days=1)).isoformat(), env["id"]),
        )
    filas = store.listar_envios_despachados_sin_entrega(horas_sla=72, limit=50)
    assert env["id"] in [f["envio_id"] for f in filas]


@pytest.mark.parametrize(
    ("motivo", "fecha", "rol", "mensaje"),
    [
        ("", (date.today() + timedelta(days=2)).isoformat(), "despachador", "al menos 3"),
        ("ok", (date.today() + timedelta(days=2)).isoformat(), "despachador", "al menos 3"),
        ("motivo válido", date.today().isoformat(), "despachador", "posterior a hoy"),
        ("motivo válido", "no-es-fecha", "despachador", "inválida"),
        (
            "motivo válido",
            (date.today() + timedelta(days=2)).isoformat(),
            "operador",
            "Administrador, Logística o Despachador",
        ),
    ],
)
def test_demora_invalida_no_modifica_datos(tmp_path: Path, motivo, fecha, rol, mensaje) -> None:
    db = tmp_path / "pedidos.sqlite3"
    store = OrderStore(db)
    _, env = _envio_despachado(store, db, f"NP-INV-{rol}-{len(motivo)}", 130)
    with pytest.raises(OrderValidationError, match=mensaje):
        store.registrar_demora_logistica(
            env["id"], motivo=motivo, fecha_estimada=fecha, usuario="usr", rol=rol
        )
    fila = [e for e in store.listar_envios_pedido(env["pedido_id"]) if e["id"] == env["id"]][0]
    assert fila["demora_motivo"] == ""


def test_entrega_desde_bandeja_y_segunda_entrega_rechazada(tmp_path: Path) -> None:
    db = tmp_path / "pedidos.sqlite3"
    store = OrderStore(db)
    _, env = _envio_despachado(store, db, "NP-ENTREGA", 130)

    entregado = store.avanzar_estado_envio(
        env["id"], "entregado", usuario="desp1", rol="despachador"
    )
    assert entregado["estado_envio"] == "entregado"
    filas = store.listar_envios_despachados_sin_entrega(horas_sla=72, limit=50)
    assert env["id"] not in [f["envio_id"] for f in filas]

    with pytest.raises(OrderValidationError, match="Transición de envío inválida"):
        store.avanzar_estado_envio(env["id"], "entregado", usuario="desp1", rol="despachador")


def test_cambio_de_umbral_valido_audita_e_invalido_no_guarda(monkeypatch) -> None:
    import src.ui.dialogs.dlg_smtp as dlg_smtp
    import src.ui.dialogs.smtp_umbrales as smtp_umbrales

    guardados: list[dict] = []
    auditorias: list[tuple] = []
    cfg = {"alertas": {"horas_sla_sin_entrega": 72, "horas_sla_sin_entrega_critico": 120}}
    monkeypatch.setattr(smtp_umbrales, "obtener_config_email", lambda: dict(cfg))
    monkeypatch.setattr(smtp_umbrales, "guardar_config_email", lambda nueva: guardados.append(nueva))

    abiertos: list[ft.Control] = []
    store = SimpleNamespace(
        registrar_auditoria=lambda usuario, accion, detalle: auditorias.append(
            (usuario, accion, detalle)
        )
    )
    interfaz = SimpleNamespace(
        usuario_actual=SimpleNamespace(username="admin1", role="administrador"),
        order_store=store,
        secundario=ft.Colors.GREY_400,
        notificar=lambda *_a, **_k: None,
        ancho_adaptable=lambda ancho: ancho,
        boton_dialogo=lambda texto, cb: ft.TextButton(texto, on_click=cb),
        page=SimpleNamespace(
            show_dialog=abiertos.append, pop_dialog=lambda: None, update=lambda: None
        ),
    )

    dlg_smtp.mostrar_dialogo_umbrales_sin_entrega(interfaz)
    dialogo = abiertos[0]
    alerta_input, critico_input = dialogo.content.content.controls[1].controls
    alerta_input.value = "48"
    critico_input.value = "96"
    dialogo.actions[0].on_click(None)

    assert guardados and guardados[0]["alertas"]["horas_sla_sin_entrega"] == 48
    assert guardados[0]["alertas"]["horas_sla_sin_entrega_critico"] == 96
    assert auditorias and auditorias[0][1] == "UMBRALES_SIN_ENTREGA_ACTUALIZADOS"
    assert "72" in auditorias[0][2] and "48" in auditorias[0][2]

    # Crítico <= temprano: rechaza y conserva la configuración previa.
    abiertos.clear()
    dlg_smtp.mostrar_dialogo_umbrales_sin_entrega(interfaz)
    dialogo = abiertos[0]
    alerta_input, critico_input = dialogo.content.content.controls[1].controls
    alerta_input.value = "96"
    critico_input.value = "48"
    dialogo.actions[0].on_click(None)
    assert len(guardados) == 1
    assert dialogo.content.content.controls[2].value


def test_solo_administrador_edita_umbrales() -> None:
    import src.ui.dialogs.dlg_smtp as dlg_smtp

    avisos: list[str] = []
    abiertos: list[ft.Control] = []
    interfaz = SimpleNamespace(
        usuario_actual=SimpleNamespace(username="desp1", role="despachador"),
        notificar=avisos.append,
        page=SimpleNamespace(show_dialog=abiertos.append),
    )
    dlg_smtp.mostrar_dialogo_umbrales_sin_entrega(interfaz)
    assert abiertos == []
    assert avisos and "Administrador" in avisos[0]


# --- T-15 · API y SoD ---


def _cliente_api(store: OrderStore, usuario: dict) -> TestClient:
    app = FastAPI()
    app.include_router(despacho_router, prefix="/api/v1")
    app.dependency_overrides[get_order_store] = lambda: store
    app.dependency_overrides[get_current_user] = lambda: usuario
    return TestClient(app)


def test_api_bandeja_demora_entrega_y_roles(tmp_path: Path, monkeypatch) -> None:
    import src.api.v1.despacho as api_despacho

    monkeypatch.setattr(
        api_despacho,
        "obtener_config_email",
        lambda: {
            "alertas": {
                "horas_sla_sin_entrega": 72,
                "horas_sla_sin_entrega_critico": 120,
            }
        },
    )
    db = tmp_path / "pedidos.sqlite3"
    store = OrderStore(db)
    ped, env = _envio_despachado(store, db, "NP-API", 130)

    usuario = {"username": "cons1", "role": "consulta", "nombre": "Consulta"}
    client = _cliente_api(store, usuario)
    resp = client.get("/api/v1/despacho/envios/sin-entrega")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["por_nivel"]["critico"] == 1
    assert data["envios"][0]["nivel"] == "critico"
    assert data["envios"][0]["horas_espera"] >= 120

    # Consulta y picker no pueden declarar demora.
    body = {
        "motivo": "paro de transporte",
        "fecha_estimada": (date.today() + timedelta(days=3)).isoformat(),
    }
    assert client.post(f"/api/v1/despacho/envios/{env['id']}/demora", json=body).status_code == 403
    usuario["role"] = "picker"
    assert client.post(f"/api/v1/despacho/envios/{env['id']}/demora", json=body).status_code == 403

    # Despachador declara demora válida.
    usuario.update({"role": "despachador", "username": "desp1"})
    assert client.post(f"/api/v1/despacho/envios/{env['id']}/demora", json=body).status_code == 200
    assert client.get("/api/v1/despacho/envios/sin-entrega").json()["total"] == 0

    # Cuerpo inválido y envío inexistente.
    assert (
        client.post(
            f"/api/v1/despacho/envios/{env['id']}/demora",
            json={"motivo": "x", "fecha_estimada": body["fecha_estimada"]},
        ).status_code
        == 422
    )
    assert client.post("/api/v1/despacho/envios/99999/demora", json=body).status_code == 409

    # Operador registra la entrega reutilizando el endpoint vigente.
    usuario.update({"role": "operador", "username": "op1"})
    assert (
        client.post(
            f"/api/v1/despacho/envios/{env['id']}/estado", json={"nuevo_estado": "entregado"}
        ).status_code
        == 200
    )
    assert client.get("/api/v1/despacho/envios/sin-entrega").json()["total"] == 0
    assert ped.id == env["pedido_id"]


# --- T-16 · Recordatorio, UI y kill switch ---


def test_plantilla_recordatorio_entrega_incluye_datos_y_guia_pendiente() -> None:
    pedido = {
        "nota_pedido": "NP-REC",
        "cliente": "Cliente SA",
        "logistica": "Transporte",
        "bultos": 2,
    }
    envios = [
        {
            "numero_envio": 1,
            "estado_envio": "despachado",
            "logistica": "Transporte",
            "numero_guia": "",
            "bultos": 2,
            "horas_espera": 130,
        }
    ]
    msg = construir_mensaje_cliente_oms(pedido, tipo_aviso="recordatorio_entrega", envios=envios)
    assert msg["tipo_aviso"] == "recordatorio_entrega"
    assert "Recordatorio de entrega" in msg["asunto"]
    assert "Envío: #1" in msg["cuerpo"]
    assert "guía pendiente" in msg["cuerpo"]
    assert "Días transcurridos" in msg["cuerpo"]
    assert msg["whatsapp_url"].startswith("https://wa.me/")


def test_bandeja_ui_kill_switch_y_borrador_sin_envio(tmp_path: Path, monkeypatch) -> None:
    import src.ui.dialogs.dlg_envios_sin_entrega as dlg

    avisos: list[str] = []
    abiertos: list[ft.Control] = []
    interfaz = SimpleNamespace(
        usuario_actual=SimpleNamespace(username="admin1", role="administrador"),
        order_store=SimpleNamespace(),
        fondo=ft.Colors.BLACK,
        borde=ft.Colors.GREY_700,
        texto=ft.Colors.WHITE,
        secundario=ft.Colors.GREY_400,
        modo_oscuro=True,
        notificar=avisos.append,
        page=SimpleNamespace(
            show_dialog=abiertos.append, pop_dialog=lambda: None, update=lambda: None
        ),
    )

    monkeypatch.setenv(dlg.VARIABLE_KILL_SWITCH, "0")
    dlg.mostrar_envios_sin_entrega(interfaz)
    assert abiertos == []
    assert avisos and "deshabilitada" in avisos[0]

    monkeypatch.setenv(dlg.VARIABLE_KILL_SWITCH, "1")
    monkeypatch.setattr(dlg, "_umbrales_actuales", lambda: {"alerta": 72, "critico": 120})
    llamadas: list[tuple] = []

    class _StoreFalso:
        def listar_envios_despachados_sin_entrega(self, **kwargs):
            llamadas.append(kwargs)
            return [
                {
                    "envio_id": 7,
                    "pedido_id": 3,
                    "nota_pedido": "NP-UI",
                    "cliente": "Cliente UI",
                    "numero_envio": 1,
                    "bultos": 2,
                    "logistica": "Transporte",
                    "numero_guia": "",
                    "horas_espera": 130,
                    "nivel": "critico",
                    "pedido_con_envios_activos": False,
                }
            ]

    interfaz.order_store = _StoreFalso()
    dlg.mostrar_envios_sin_entrega(interfaz)
    assert abiertos and llamadas and llamadas[0]["horas_sla"] == 72
    dialogo = abiertos[0]
    filtro, resumen = dialogo.content.content.controls[0].controls
    assert filtro.value == ""
    assert "crítico >120 h" in resumen.value

    # El recordatorio abre el borrador del aviso sin enviar nada.
    enviados: list[tuple] = []
    monkeypatch.setattr(
        "src.ui.dialogs.dlg_aviso_cliente_oms.mostrar_aviso_cliente_oms",
        lambda itf, pedido, tipo_inicial=None: enviados.append((pedido, tipo_inicial)),
    )
    dlg._abrir_recordatorio(
        interfaz,
        {
            "pedido_id": 3,
            "nota_pedido": "NP-UI",
            "cliente": "Cliente UI",
            "logistica": "Transporte",
            "bultos": 2,
        },
    )
    assert enviados == [
        (
            {
                "id": 3,
                "nota_pedido": "NP-UI",
                "cliente": "Cliente UI",
                "logistica": "Transporte",
                "bultos": 2,
            },
            "recordatorio_entrega",
        )
    ]


def test_bandeja_ver_pedido_y_demora_resalta_campos(tmp_path: Path) -> None:
    """RF-05/RF-14: acceso 1-clic al pedido y validación visible del formulario de demora."""
    from src.ui.dialogs.envios_sin_entrega_views import construir_dialogo_demora

    fila = {
        "envio_id": 7,
        "pedido_id": 3,
        "nota_pedido": "NP-VER",
        "cliente": "Cliente Ver",
        "numero_envio": 1,
        "bultos": 2,
        "logistica": "Transporte",
        "numero_guia": "",
        "horas_espera": 130,
        "nivel": "critico",
        "pedido_con_envios_activos": False,
    }
    abiertos: list[ft.Control] = []
    pedidos_abiertos: list[object] = []
    demoras: list[tuple] = []
    store = SimpleNamespace(
        listar_envios_despachados_sin_entrega=lambda **_k: [dict(fila)],
        obtener_pedido_por_id=lambda pid: {"id": pid},
        registrar_demora_logistica=lambda *a, **k: demoras.append((a, k)),
    )
    interfaz = SimpleNamespace(
        usuario_actual=SimpleNamespace(username="admin1", role="administrador"),
        order_store=store,
        fondo=ft.Colors.BLACK,
        borde=ft.Colors.GREY_700,
        texto=ft.Colors.WHITE,
        secundario=ft.Colors.GREY_400,
        modo_oscuro=True,
        notificar=lambda *_a, **_k: None,
        mostrar_detalle_pedido_modal=pedidos_abiertos.append,
        page=SimpleNamespace(
            show_dialog=abiertos.append, pop_dialog=lambda: None, update=lambda: None
        ),
    )

    dlg_module.mostrar_envios_sin_entrega(interfaz)
    tarjeta = abiertos[0].content.content.controls[1].controls[0]
    acciones = tarjeta.content.controls[1].controls
    assert acciones[0].content == "Ver pedido"
    acciones[0].on_click(None)
    assert pedidos_abiertos == [{"id": 3}]

    dialogo_demora = construir_dialogo_demora(
        interfaz, fila, "admin1", "administrador", lambda: None
    )
    motivo, fecha = dialogo_demora.content.content.controls[1:3]
    dialogo_demora.actions[1].on_click(None)
    assert motivo.error_text and fecha.error_text
    assert demoras == []

    motivo.value = "paro de transporte"
    fecha.value = "no-es-fecha"
    dialogo_demora.actions[1].on_click(None)
    assert motivo.error_text == "" and "inválida" in fecha.error_text
    assert demoras == []

    motivo.value = "paro de transporte"
    fecha.value = (date.today() + timedelta(days=3)).isoformat()
    dialogo_demora.actions[1].on_click(None)
    assert demoras and demoras[0][0][0] == 7


def test_sidebar_respeta_kill_switch(monkeypatch) -> None:
    from src.ui.components.sidebar_sections import obtener_secciones_rol

    def _itf() -> SimpleNamespace:
        return SimpleNamespace(
            usuario_actual=SimpleNamespace(role="consulta"),
            mostrar_centro_reportes=lambda: None,
            mostrar_historial_pedidos=lambda: None,
            abrir_informe=lambda: None,
            compartir_correo=lambda: None,
            compartir_whatsapp=lambda: None,
            mostrar_envios_sin_entrega=lambda: None,
            alternar_chat_flotante=lambda: None,
            mostrar_manual_usuario=lambda: None,
            mostrar_command_palette=lambda: None,
        )

    monkeypatch.setenv("STOCKAGENT_UI_ENVIOS_SIN_ENTREGA", "1")
    titulos = [item[0] for sec in obtener_secciones_rol(_itf()) for item in sec.items]
    assert "Envíos sin entrega" in titulos

    monkeypatch.setenv("STOCKAGENT_UI_ENVIOS_SIN_ENTREGA", "0")
    titulos = [item[0] for sec in obtener_secciones_rol(_itf()) for item in sec.items]
    assert "Envíos sin entrega" not in titulos

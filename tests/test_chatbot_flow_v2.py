"""Pruebas herméticas de la Feature 005: Flujo Conversacional Estructurado del Chatbot Interno."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import flet as ft
import pytest

from src.chat import (
    IntentClassifierProtocol,
    IntentMatch,
    LocalIntentClassifier,
    buscar_fichas_grounding,
    clasificar_mensaje,
    es_intencion_autorizada,
    formatear_respuesta_stock,
    obtener_chips_configuracion,
    obtener_comandos_ayuda,
    validar_permiso_intencion,
)
from src.chat.intent_registry import SLASH_TO_INTENT, TODOS_LOS_ROLES
from src.orders import OrderStore
from src.orders.chat_analytics_repo import sanitizar_muestra_consulta
from src.ui.components.floating_chat import _ICONOS_CHAT
from src.ui.components.floating_chat_intents import procesar_mensaje_chat_agente
from src.ui.controllers.chat_controller import ChatAssistantController
from src.ui.dialogs.analytics_chatbot_card import construir_bloque_analitica_chatbot


class _FakePage:
    def __init__(self) -> None:
        self.updates = 0

    def update(self) -> None:
        self.updates += 1


class _FakeStockManager:
    def __init__(self, productos: list[dict]) -> None:
        self._productos = productos

    def __call__(self, _ruta: Path) -> _FakeStockManager:
        return self

    def listar_productos(self) -> list[dict]:
        return list(self._productos)

    def obtener_analisis_reposicion(self, solo_criticos: bool = True) -> list[dict]:
        _ = solo_criticos
        return [
            {
                "code": "1002",
                "name": "Bujía Premium",
                "stock": 1,
                "stock_minimo": 5,
                "stock_maximo": 20,
                "cantidad_sugerida_pedir": 19,
                "estado_inventario": "CRITICO",
            }
        ]


def _crear_interfaz_falsa(
    tmp_path: Path,
    *,
    role: str = "operador",
    username: str = "juan",
    productos: list[dict] | None = None,
    usuarios: list[tuple[str, str]] | None = None,
) -> tuple[SimpleNamespace, OrderStore]:
    data_dir = tmp_path / "data_qa"
    data_dir.mkdir(parents=True, exist_ok=True)
    order_store = OrderStore(data_dir / "pedidos.sqlite3")
    page = _FakePage()
    mensajes_emitidos: list[dict] = []
    simulaciones_ejecutadas: list[int] = []

    async def _fake_simular(_ev) -> None:
        simulaciones_ejecutadas.append(1)

    fake_users = [
        SimpleNamespace(username=u, role=r, nombre=u.capitalize(), active=True)
        for u, r in (usuarios or [("admin1", "administrador"), ("master1", "master")])
    ]

    interfaz = SimpleNamespace(
        usuario_actual=SimpleNamespace(username=username, role=role),
        order_store=order_store,
        user_store=SimpleNamespace(list_users=lambda include_master=True: fake_users),
        page=page,
        _deps=SimpleNamespace(
            data_dir=data_dir,
            stock_manager_factory=_FakeStockManager(
                productos
                or [
                    {"code": "1001", "name": "Filtro de Aceite A", "stock": 12, "active": 1, "ubicacion": "A-01-2"},
                    {"code": "1002", "name": "Filtro de Aceite B", "stock": 0, "active": 1, "ubicacion": "B-03-1"},
                    {"code": "1003", "name": "Filtro de Aire C", "stock": 8, "active": 1, "ubicacion": ""},
                ]
            ),
            app_root=tmp_path,
        ),
        menu=SimpleNamespace(
            ruta_excel_base=tmp_path / "Productos.xlsx",
            _obtener_pendientes=lambda: ([], [], []),
            _obtener_pendientes_fabrica=lambda: [],
            _obtener_pendientes_mercado_full=lambda: [],
        ),
        informes=[],
        ocupado=False,
        fuentes_seleccionadas=lambda: ["Mayoristas", "Mercado Libre"],
        simular=_fake_simular,
        resumen_estado=lambda: "Estado OK",
        resumen_informes=lambda: "Informes OK",
        limpiar_chat=lambda: None,
        sonido_chat_activo=False,
        chat_visible=True,
        modo_chat_activo="bot",
        _mensajes_bot_no_leidos=0,
        _simulaciones_ejecutadas=simulaciones_ejecutadas,
        _mensajes_emitidos=mensajes_emitidos,
    )

    def _escribir_chat(emisor: str, mensaje: str, *, actions=(), evento_id=None) -> None:
        mensajes_emitidos.append(
            {"emisor": emisor, "mensaje": mensaje, "actions": tuple(actions), "evento_id": evento_id}
        )

    interfaz.escribir_chat = _escribir_chat
    return interfaz, order_store


# --- Escenario 1: SoD fail-closed + cierre del bypass /reposicion (RF-01) ---


def test_escenario_1_bypass_reposicion_y_sod_estricto(tmp_path: Path):
    for rol_prohibido in ("despachador", "picker", "operador", "master", "consulta"):
        interfaz, _store = _crear_interfaz_falsa(tmp_path / rol_prohibido, role=rol_prohibido)
        resp = asyncio.run(procesar_mensaje_chat_agente(interfaz, "/reposicion urgente"))
        assert resp.outcome == "denegado_sod", f"Bypass detectado para {rol_prohibido}"
        assert "Sugerido pedir" not in resp.text

    # Operador y Consulta no pueden consultar /backup ni /metricas
    for rol in ("operador", "consulta"):
        assert not es_intencion_autorizada(rol, "backup")
        assert not es_intencion_autorizada(rol, "metricas")
        assert not es_intencion_autorizada(rol, "metricas_bot")
        assert validar_permiso_intencion(rol, "backup") is not None

    # Administrador no accede a auditoria forense
    assert not es_intencion_autorizada("administrador", "auditoria")
    assert validar_permiso_intencion("administrador", "auditoria") is not None

    # Coherencia 1:1 entre chips, íconos y permisos de los 6 roles
    for rol in TODOS_LOS_ROLES:
        chips = obtener_chips_configuracion(rol)
        assert chips, f"Rol {rol} sin chips"
        for _etiqueta, cmd, icono in chips:
            assert icono in _ICONOS_CHAT, f"Ícono faltante en _ICONOS_CHAT: {icono}"
            intent_cmd = SLASH_TO_INTENT[cmd]
            assert es_intencion_autorizada(rol, intent_cmd), f"Chip {cmd} no autorizado para {rol}"

    # Master tiene chip /auditoria y /metricas_bot
    cmds_master = {cmd for _lbl, cmd, _ico in obtener_chips_configuracion("master")}
    assert "/auditoria" in cmds_master
    assert "/metricas_bot" in cmds_master


# --- Escenario 2: /full, /fabrica, ubicacion en /stock y /backup QA-safe (RF-02) ---


def test_escenario_2_full_fabrica_ubicacion_y_backup_aislado_qa(tmp_path: Path):
    interfaz_picker, store_qa = _crear_interfaz_falsa(tmp_path, role="picker", username="pick1")
    store_qa.crear_plan_mercado_full(
        nombre_envio="Envío Full #42",
        archivo_excel="full_42.xlsx",
        creado_por="admin1",
        items=[("1001", "Filtro A", 10)],
    )
    store_qa.crear_plan_ingreso_fabrica(
        nombre_remito="Remito Fábrica #99",
        archivo_remito="fab_99.pdf",
        creado_por="admin1",
        items=[("1001", "Filtro A", 20)],
    )

    resp_full = asyncio.run(procesar_mensaje_chat_agente(interfaz_picker, "/full"))
    assert resp_full.outcome == "resuelto"
    assert "Envío Full #42" in resp_full.text

    resp_fab = asyncio.run(procesar_mensaje_chat_agente(interfaz_picker, "/fabrica"))
    assert resp_fab.outcome == "resuelto"
    assert "Remito Fábrica #99" in resp_fab.text

    resp_stock = asyncio.run(procesar_mensaje_chat_agente(interfaz_picker, "/stock 1001"))
    assert "Ubicación: A-01-2" in resp_stock.text

    resp_ped_picker = asyncio.run(procesar_mensaje_chat_agente(interfaz_picker, "/pedidos"))
    assert "Cargar / Armar Pedido" not in resp_ped_picker.text

    # Aislamiento Prod vs QA en /backup
    backups_prod = tmp_path / "data" / "backups"
    backups_prod.mkdir(parents=True)
    (backups_prod / "Backup_Deposito_PROD_ONLY.zip").write_bytes(b"zip")

    backups_qa = tmp_path / "data_qa" / "backups"
    backups_qa.mkdir(parents=True)
    (backups_qa / "Backup_Deposito_QA_2026.zip").write_bytes(b"zip")

    interfaz_master, _ = _crear_interfaz_falsa(tmp_path, role="master", username="auditor")
    resp_bk = asyncio.run(procesar_mensaje_chat_agente(interfaz_master, "/backup"))
    assert "Backup_Deposito_QA_2026.zip" in resp_bk.text
    assert "PROD_ONLY" not in resp_bk.text


# --- Escenario 3: Clasificación ponderada sin colisiones (RF-03) ---


def test_escenario_3_scoring_resuelve_colisiones_sin_disparar_simular():
    assert isinstance(LocalIntentClassifier(), IntentClassifierProtocol)
    assert clasificar_mensaje("¿qué pedidos están pendientes?").intent == "pedidos"
    assert clasificar_mensaje("¿cuál es el estado de los pedidos pendientes?").intent == "pedidos"

    m_stock = clasificar_mensaje("necesito ayuda con el stock del 1002")
    assert m_stock.intent == "buscar_stock"
    assert m_stock.entities.get("termino_stock") == "1002"

    m_como_sim = clasificar_mensaje("¿cómo funciona la simulación?")
    assert m_como_sim.intent == "ayuda_procedimiento"

    assert clasificar_mensaje("informe de métricas").intent == "metricas"
    assert clasificar_mensaje("informe de auditoría").intent == "auditoria"
    assert clasificar_mensaje("ubicación del 1001").intent == "buscar_stock"


# --- Escenario 4: Grounding en Centro de Ayuda con citación y SoD (RF-04) ---


def test_escenario_4_grounding_centro_ayuda_y_sod(tmp_path: Path):
    matches_op = buscar_fichas_grounding("¿cómo hago el cierre de jornada?", "operador")
    assert matches_op
    assert "Fuente: Centro de Ayuda" in matches_op[0].respuesta

    interfaz_op, _ = _crear_interfaz_falsa(tmp_path / "op", role="operador", username="op1")
    resp_op = asyncio.run(procesar_mensaje_chat_agente(interfaz_op, "¿cómo hago el cierre de jornada?"))
    assert resp_op.outcome == "grounding_ayuda"
    assert "Fuente: Centro de Ayuda" in resp_op.text
    assert any(a.action_type == "open_button" for a in resp_op.actions)

    # Rol Consulta NO recibe fichas de cierre ni escritura
    matches_cons = buscar_fichas_grounding("¿cómo hago el cierre de jornada?", "consulta")
    assert all("cierre de jornada" not in m.nombre_boton.casefold() for m in matches_cons)

    interfaz_cons, _ = _crear_interfaz_falsa(tmp_path / "cons", role="consulta", username="cons1")
    resp_cons = asyncio.run(procesar_mensaje_chat_agente(interfaz_cons, "¿cómo anulo o cierro la jornada?"))
    assert "Cierre de Jornada" not in resp_cons.text


# --- Escenario 5: Confirmación explícita /simular y flujo multi-turno /stock (RF-05, RF-06) ---


def test_escenario_5_confirmacion_simular_y_multiturno_stock(tmp_path: Path):
    interfaz, _ = _crear_interfaz_falsa(tmp_path, role="administrador", username="admin1")

    # 1. Slot filling en /stock
    r1 = asyncio.run(procesar_mensaje_chat_agente(interfaz, "/stock"))
    assert r1.outcome == "slot_pendiente"
    r2 = asyncio.run(procesar_mensaje_chat_agente(interfaz, "1001"))
    assert r2.outcome == "resuelto"
    assert "Filtro de Aceite A" in r2.text
    assert "A-01-2" in r2.text

    # 2. Selección por índice de resultados múltiples
    r_multi = asyncio.run(procesar_mensaje_chat_agente(interfaz, "/stock filtro"))
    assert "Encontré" in r_multi.text
    r_sel = asyncio.run(procesar_mensaje_chat_agente(interfaz, "el segundo"))
    assert r_sel.outcome == "resuelto"
    assert "1002" in r_sel.text or "1003" in r_sel.text or "1001" in r_sel.text

    # 3. Confirmación explícita para /simular (cancelar y luego confirmar)
    r_sim_ask = asyncio.run(procesar_mensaje_chat_agente(interfaz, "/simular"))
    assert r_sim_ask.outcome == "confirmacion_pendiente"
    assert len(interfaz._simulaciones_ejecutadas) == 0

    r_sim_cancel = asyncio.run(procesar_mensaje_chat_agente(interfaz, "cancelar"))
    assert r_sim_cancel.outcome == "cancelado"
    assert len(interfaz._simulaciones_ejecutadas) == 0

    r_sim_ask2 = asyncio.run(procesar_mensaje_chat_agente(interfaz, "/simular"))
    assert r_sim_ask2.outcome == "confirmacion_pendiente"
    r_sim_ok = asyncio.run(procesar_mensaje_chat_agente(interfaz, "confirmar"))
    assert r_sim_ok.outcome == "confirmado"
    assert len(interfaz._simulaciones_ejecutadas) == 1


# --- Escenario 6: Fallback 4 capas y handoff contextual editable (RF-07, RF-08) ---


def test_escenario_6_fallback_4_capas_y_handoff_editable(tmp_path: Path):
    interfaz, _ = _crear_interfaz_falsa(tmp_path, role="picker", username="pick1")

    # Consulta previa para poblar entidades de contexto
    asyncio.run(procesar_mensaje_chat_agente(interfaz, "/stock 1002"))

    # 1er mensaje ambiguo -> Capa 1 (sugerencias del rol, sin bucle)
    r_f1 = asyncio.run(procesar_mensaje_chat_agente(interfaz, "asdfgh qwerty"))
    assert r_f1.outcome == "fallback_c1"
    assert len(r_f1.actions) >= 2

    # 2do mensaje ambiguo consecutivo -> Capa 3 (corta bucle y ofrece escalar con contexto)
    r_f2 = asyncio.run(procesar_mensaje_chat_agente(interfaz, "zxcvb mnbvc"))
    assert r_f2.outcome == "fallback_c3"
    accion_esc = next((a for a in r_f2.actions if a.action_type == "escalate_draft"), None)
    assert accion_esc is not None
    assert "SKU 1002" in accion_esc.payload
    assert accion_esc.destinatario == "admin1"

    # Trigger inmediato Capa 4 ("quiero hablar con un supervisor")
    r_esc = asyncio.run(procesar_mensaje_chat_agente(interfaz, "quiero hablar con un supervisor"))
    assert r_esc.outcome == "escalado"
    accion_esc_4 = next((a for a in r_esc.actions if a.action_type == "escalate_draft"), None)
    assert accion_esc_4 is not None

    # Verificar que ChatAssistantController precarga borrador editable en Chat Equipo
    host_ui = SimpleNamespace(
        modo_chat_activo="bot",
        chat_visible=True,
        ventana_chat_flotante=SimpleNamespace(visible=True),
        selector_destinatario_equipo=SimpleNamespace(
            value="Todos",
            options=[ft.dropdown.Option("Todos"), ft.dropdown.Option("admin1")],
        ),
        entrada_chat_equipo=SimpleNamespace(value="", focus=lambda: None),
        page=_FakePage(),
    )
    ctrl = ChatAssistantController(host_ui)
    ctrl.preparar_handoff_chat_equipo(accion_esc_4.destinatario, accion_esc_4.payload)
    assert host_ui.modo_chat_activo == "equipo"
    assert host_ui.selector_destinatario_equipo.value == "admin1"
    assert "SKU 1002" in host_ui.entrada_chat_equipo.value


# --- Escenario 7: Analítica SQLite v5, sanitización, feedback y /metricas_bot SoD (RF-09) ---


def test_escenario_7_analitica_sqlite_v5_feedback_y_metricas_sod(tmp_path: Path):
    interfaz_admin, store = _crear_interfaz_falsa(tmp_path, role="administrador", username="admin1")

    # Sanitización de secretos y fórmulas en muestras fallback
    muestra = sanitizar_muestra_consulta("=SUM(A1) Bearer secreto12345678 token=abc123")
    assert "[REDACTADO]" in muestra
    assert not muestra.startswith("=")

    # Registrar interacciones reales vía el orquestador
    asyncio.run(procesar_mensaje_chat_agente(interfaz_admin, "/stock 1001"))
    asyncio.run(procesar_mensaje_chat_agente(interfaz_admin, "consulta rarísima sin sentido"))
    evento_id = interfaz_admin._mensajes_emitidos[0]["evento_id"]
    assert isinstance(evento_id, int) and evento_id > 0

    assert store.actualizar_feedback_chatbot(evento_id, "util") is True
    with pytest.raises(ValueError):
        store.actualizar_feedback_chatbot(evento_id, "invalido")

    metricas = store.obtener_metricas_chatbot(dias=30)
    assert metricas["total_interacciones"] == 2
    assert metricas["reconocidos"] == 1
    assert metricas["fallbacks"] == 1
    assert metricas["tasa_utilidad"] == 100.0
    assert metricas["top_sin_cobertura"]

    # Administrador y Master pueden consultar /metricas_bot
    resp_m_admin = asyncio.run(procesar_mensaje_chat_agente(interfaz_admin, "/metricas_bot"))
    assert resp_m_admin.outcome == "resuelto"
    assert "Tasa de reconocimiento" in resp_m_admin.text

    interfaz_master, _ = _crear_interfaz_falsa(tmp_path, role="master", username="auditor")
    resp_m_master = asyncio.run(procesar_mensaje_chat_agente(interfaz_master, "/metricas_bot"))
    assert resp_m_master.outcome == "resuelto"
    assert "Analítica del Asistente Bot" in resp_m_master.text

    # Operador es denegado por SoD
    interfaz_op, _ = _crear_interfaz_falsa(tmp_path, role="operador", username="op1")
    resp_m_op = asyncio.run(procesar_mensaje_chat_agente(interfaz_op, "/metricas_bot"))
    assert resp_m_op.outcome == "denegado_sod"

    # Tarjeta visual de analítica del bot se construye sin error
    interfaz_admin.texto = ft.Colors.WHITE
    interfaz_admin.secundario = ft.Colors.GREY_400
    interfaz_admin.superficie = ft.Colors.BLUE_GREY_900
    interfaz_admin.fondo_acento = ft.Colors.BLUE_GREY_800
    interfaz_admin.borde = ft.Colors.BLUE_GREY_700
    interfaz_admin.modo_oscuro = True
    tarjeta = construir_bloque_analitica_chatbot(interfaz_admin, dias=30)
    assert isinstance(tarjeta, ft.Container)


def test_puerto_extensible_clasificador_inyectado_y_ayuda_coherente(tmp_path: Path):
    class _CustomClassifier:
        def classify(self, mensaje: str, rol: str = "") -> IntentMatch:
            _ = (mensaje, rol)
            return IntentMatch(intent="criticos", confidence=0.99)

    interfaz, _ = _crear_interfaz_falsa(tmp_path, role="consulta", username="cons1")
    interfaz.chat_classifier = _CustomClassifier()
    resp = asyncio.run(procesar_mensaje_chat_agente(interfaz, "cualquier texto"))
    assert resp.intent == "criticos"
    assert resp.outcome == "resuelto"

    # Verificar que formatear_respuesta_stock incluye ubicación cuando existe
    txt = formatear_respuesta_stock("1001", [{"code": "1001", "name": "Filtro", "stock": 5, "active": 1, "ubicacion": "Z-9"}])
    assert "Ubicación: Z-9" in txt
    assert "/full" in obtener_comandos_ayuda("picker")
    assert "/fabrica" in obtener_comandos_ayuda("picker")

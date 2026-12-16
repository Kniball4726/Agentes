"""Pruebas integrales de la Feature 022: Barra buscadora de pedidos del panel Operador."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import flet as ft
import pytest

from src.core.exceptions import OrderValidationError
from src.orders import (
    OrderStore,
    escapar_like_sqlite,
    extraer_fecha_iso_desde_termino,
    normalizar_termino_busqueda,
    validar_rol_busqueda_panel_operador,
    validar_rol_consulta_pedidos,
)
from src.ui.components.operador_order_search import (
    ALTURA_BARRA_BUSCADOR_OPERADOR_PX,
    ENV_BUSCADOR_PEDIDOS_OPERADOR,
)
from src.ui.components.panels import (
    altura_tarjetas_actividad_desktop,
    construir_panel_informes_actividad,
)
from src.ui.dashboard_presenter import actualizar_estado_dashboard
from src.ui.dialogs.historial_vista import mostrar_historial_pedidos
from src.ui.help.catalog_entries import FICHAS_AYUDA_BOTONES


@dataclass
class _FakeUser:
    username: str
    role: str


class _FakePage:
    def __init__(self, width: float = 1280.0, height: float = 820.0) -> None:
        self.width = width
        self.height = height
        self.controls: list[Any] = [ft.Container()]
        self.update_calls = 0
        self.dialogs_shown: list[Any] = []

    def update(self) -> None:
        self.update_calls += 1

    def show_dialog(self, dlg: Any) -> None:
        self.dialogs_shown.append(dlg)

    def pop_dialog(self) -> None:
        if self.dialogs_shown:
            self.dialogs_shown.pop()


class _FakeMenu:
    def __init__(self, base: Path) -> None:
        self.ruta_excel_base = base / "Productos.xlsx"

    def _obtener_pendientes(self) -> tuple[list[Any], list[Any], list[Any]]:
        return ([], [], [])

    def _obtener_archivados(self) -> tuple[list[Any], list[Any], list[Any]]:
        return ([], [], [])

    def _obtener_generados(self) -> list[Path]:
        return []


def _crear_interfaz_fake(
    store: OrderStore,
    *,
    role: str = "operador",
    username: str = "oper1",
    movil: bool = False,
    width: float = 1280.0,
    height: float = 820.0,
) -> SimpleNamespace:
    page = _FakePage(width=width, height=height)
    llamadas: dict[str, list[Any]] = {
        "detalle": [],
        "editar": [],
        "bultos": [],
        "rotulos": [],
        "historial": [],
        "notificar": [],
    }
    interfaz = SimpleNamespace(
        page=page,
        usuario_actual=_FakeUser(username=username, role=role),
        order_store=store,
        menu=_FakeMenu(store.database_path.parent),
        es_pantalla_movil=movil,
        modo_oscuro=True,
        fondo="#101216",
        superficie="#1A1D24",
        superficie_suave="#20242D",
        fondo_acento="#1E222B",
        borde="#2F3542",
        texto="#F5F7FA",
        secundario="#9CA3AF",
        posicion_sidebar="izquierda",
        lista_informes=ft.ListView(expand=True, spacing=4),
        lista_pedidos_preparados=ft.ListView(expand=True, spacing=6),
        header_pedidos_fecha=ft.Text("Hoy"),
        header_pedidos_subtitulo=ft.Text(""),
        header_pedidos_bultos=ft.Text(""),
        pendientes_texto=ft.Text(""),
        banner_alerta_quiebre=ft.Container(visible=False),
        contadores={},
        llamadas=llamadas,
    )
    interfaz.exigir_roles = lambda *roles: interfaz.usuario_actual.role in roles
    interfaz._actualizar_estado_boton_cierre = lambda _n: None
    interfaz.mostrar_detalle_pedido_modal = lambda ped: llamadas["detalle"].append(ped)
    interfaz.mostrar_dialogo_editar_pedido = lambda ped, al_final=None: llamadas["editar"].append((ped, al_final))
    interfaz.mostrar_dialogo_ajuste_bultos_express = lambda ped, al_final=None: llamadas["bultos"].append((ped, al_final))
    interfaz.imprimir_rotulos_pedido = lambda ped: llamadas["rotulos"].append(ped)
    interfaz.mostrar_historial_pedidos = lambda _e=None, termino_inicial="": llamadas["historial"].append(termino_inicial)
    interfaz.notificar = lambda msg: llamadas["notificar"].append(msg)
    interfaz.boton_dialogo = lambda txt, on_click: ft.TextButton(txt, on_click=on_click)
    interfaz.actualizar_listas = lambda: actualizar_estado_dashboard(interfaz)
    return interfaz


def _registrar_pedido_sample(
    store: OrderStore,
    nota: str,
    *,
    numero: str = "",
    cliente: str = "Ferretería Norte",
    bultos: int = 2,
    logistica: str = "Transporte",
    armador: str = "Juan",
    guia: str = "",
    archivo: str = "remito.pdf",
) -> Any:
    return store.registrar_pedido(
        nota_pedido=nota,
        numero_pedido=numero,
        cliente=cliente,
        bultos=bultos,
        logistica=logistica,
        armador=armador,
        tipo_archivo="pdf",
        nombre_archivo=archivo,
        articulos_descontados=5,
        resumen_items="P01 x5",
        numero_guia=guia,
        rol="operador",
    )


# ---------------------------------------------------------------------------
# 1. Dominio puro (order_search.py)
# ---------------------------------------------------------------------------

def test_dominio_normalizacion_escape_y_fecha_local():
    assert normalizar_termino_busqueda("   Remito   001  ") == "Remito 001"
    assert normalizar_termino_busqueda("   ") == ""
    assert len(normalizar_termino_busqueda("A" * 200)) == 120
    assert escapar_like_sqlite(r"100%_test\ok") == r"100\%\_test\\ok"
    assert extraer_fecha_iso_desde_termino("15/12/2026") == "2026-12-15"
    assert extraer_fecha_iso_desde_termino("5/1/2026") == "2026-01-05"
    assert extraer_fecha_iso_desde_termino("15/12") == "-12-15"
    assert extraer_fecha_iso_desde_termino("39/19/2026") is None
    assert extraer_fecha_iso_desde_termino("cliente sin fecha") is None


def test_dominio_validacion_sod_roles():
    validar_rol_busqueda_panel_operador("operador")
    validar_rol_consulta_pedidos("operador")
    validar_rol_consulta_pedidos("administrador")
    for rol_prohibido in ("master", "picker", "administrador", "despachador", "consulta", ""):
        with pytest.raises(OrderValidationError):
            validar_rol_busqueda_panel_operador(rol_prohibido)
    for rol_segregado in ("master", "picker", ""):
        with pytest.raises(OrderValidationError):
            validar_rol_consulta_pedidos(rol_segregado)


# ---------------------------------------------------------------------------
# 2. Integración SQLite (OrderStore.buscar_pedidos)
# ---------------------------------------------------------------------------

def test_sqlite_busqueda_multicampo_fecha_y_alcance(tmp_path: Path):
    store = OrderStore(tmp_path / "pedidos.sqlite3")
    p_turno = _registrar_pedido_sample(
        store, "R-1001", numero="501", cliente="Distribuidora Sol",
        logistica="Transporte", armador="Lucas", guia="GUIA-8899", archivo="sol_01.pdf",
    )
    p_cerrado = _registrar_pedido_sample(
        store, "R-1002", numero="502", cliente="Distribuidora Sol",
        logistica="Domicilio", armador="Marta", guia="GUIA-1122", archivo="sol_02.pdf",
    )
    p_anulado = _registrar_pedido_sample(
        store, "R-1003", numero="503", cliente="Distribuidora Sol",
        logistica="Canje", armador="Lucas", archivo="sol_03.pdf",
    )
    store.anular_pedido(p_anulado.id, motivo="Error de carga", usuario="oper1", rol="operador")
    with store._connect() as conn, conn:
        conn.execute("UPDATE pedidos SET cierre_id = 7, created_at = '2026-12-15 10:30:00' WHERE id = ?", (p_cerrado.id,))
        conn.execute("UPDATE pedidos SET created_at = '2026-12-16 14:20:00' WHERE id = ?", (p_turno.id,))

    # Escenario 2: búsqueda por cliente en alcance Todos (incluye turno, cerrado y anulado)
    res_todos = store.buscar_pedidos("distribuidora sol", solo_turno_actual=False, rol="operador")
    assert res_todos.total == 3
    assert {p.nota_pedido for p in res_todos.pedidos} == {"R-1001", "R-1002", "R-1003"}

    # Escenario 4: alcance Turno actual (solo p_turno, excluye cerrado y anulado)
    res_turno = store.buscar_pedidos("distribuidora sol", solo_turno_actual=True, rol="operador")
    assert res_turno.total == 1
    assert [p.nota_pedido for p in res_turno.pedidos] == ["R-1001"]

    # Escenario 3: búsqueda por fecha local DD/MM/AAAA equivalente a ISO AAAA-MM-DD
    res_fecha_local = store.buscar_pedidos("15/12/2026", rol="operador")
    res_fecha_iso = store.buscar_pedidos("2026-12-15", rol="operador")
    assert [p.id for p in res_fecha_local.pedidos] == [p_cerrado.id]
    assert [p.id for p in res_fecha_iso.pedidos] == [p_cerrado.id]

    # Multicampo: guía, armador, número de pedido y archivo
    assert [p.id for p in store.buscar_pedidos("GUIA-8899", rol="operador").pedidos] == [p_turno.id]
    assert [p.id for p in store.buscar_pedidos("marta", rol="operador").pedidos] == [p_cerrado.id]
    assert [p.id for p in store.buscar_pedidos("501", rol="operador").pedidos] == [p_turno.id]
    assert [p.id for p in store.buscar_pedidos("sol_02.pdf", rol="operador").pedidos] == [p_cerrado.id]


def test_sqlite_escape_comodines_y_sod_y_truncado(tmp_path: Path):
    store = OrderStore(tmp_path / "pedidos.sqlite3")
    for idx in range(55):
        _registrar_pedido_sample(store, f"RM-{idx:03d}", cliente="Cliente Masivo SA")

    # Escenario 8: comodines SQLite escapados no deben matchear todo
    res_wild = store.buscar_pedidos("%_%", rol="operador")
    assert res_wild.total == 0
    assert res_wild.pedidos == ()

    # Escenario 7: límite 50 + total real + bandera truncado
    res_lote = store.buscar_pedidos("Cliente Masivo", limit=50, rol="operador")
    assert len(res_lote.pedidos) == 50
    assert res_lote.total == 55
    assert res_lote.truncado is True
    assert res_lote.pedidos[0].nota_pedido == "RM-054"

    # Escenario 9: rechazo SoD en repositorio
    with pytest.raises(OrderValidationError):
        store.buscar_pedidos("Cliente Masivo", rol="master")
    with pytest.raises(OrderValidationError):
        store.buscar_pedidos("Cliente Masivo", rol="picker")


def test_aislamiento_prod_vs_qa_en_busqueda(tmp_path: Path):
    # Escenario 10: bases completamente separadas Prod vs QA
    store_prod = OrderStore(tmp_path / "data" / "pedidos.sqlite3")
    store_qa = OrderStore(tmp_path / "data_qa" / "pedidos.sqlite3")
    _registrar_pedido_sample(store_prod, "PROD-900", cliente="Cliente Produccion")
    _registrar_pedido_sample(store_qa, "QA-900", cliente="Cliente QA")

    assert [p.nota_pedido for p in store_qa.buscar_pedidos("QA-900", rol="operador").pedidos] == ["QA-900"]
    assert store_qa.buscar_pedidos("PROD-900", rol="operador").total == 0
    assert store_prod.buscar_pedidos("QA-900", rol="operador").total == 0


# ---------------------------------------------------------------------------
# 3. Composición UI Flet, interacciones, SoD, refresco y kill switch
# ---------------------------------------------------------------------------

def _recorrer_controles(ctrl: Any):
    if ctrl is None:
        return
    yield ctrl
    for attr in ("content",):
        sub = getattr(ctrl, attr, None)
        if sub is not None:
            yield from _recorrer_controles(sub)
    for attr in ("controls", "actions"):
        subs = getattr(ctrl, attr, None)
        if isinstance(subs, list):
            for item in subs:
                yield from _recorrer_controles(item)


def test_ui_operador_ubicacion_busqueda_limpieza_y_alcance(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv(ENV_BUSCADOR_PEDIDOS_OPERADOR, "1")
    store = OrderStore(tmp_path / "pedidos.sqlite3")
    p_activo = _registrar_pedido_sample(store, "REM-201", numero="88", cliente="Alfa Sur", bultos=3)
    p_hist = _registrar_pedido_sample(store, "REM-202", numero="89", cliente="Alfa Sur", bultos=1)
    p_anul = _registrar_pedido_sample(store, "REM-203", numero="90", cliente="Alfa Sur", bultos=2)
    store.anular_pedido(p_anul.id, motivo="Duplicado", usuario="oper1", rol="operador")
    with store._connect() as conn, conn:
        conn.execute("UPDATE pedidos SET cierre_id = 3 WHERE id = ?", (p_hist.id,))

    interfaz = _crear_interfaz_fake(store, role="operador", username="oper1")
    panel = construir_panel_informes_actividad(interfaz)

    # Escenario 1: barra encima de las dos tarjetas, estado inicial muestra tarjetas y oculta resultados
    assert isinstance(panel, ft.Column)
    assert len(panel.controls) == 3
    api = interfaz._buscador_operador_api
    assert api is not None
    assert api["contenedor_tarjetas"].visible is True
    assert api["contenedor_resultados"].visible is False
    assert api["btn_limpiar"].visible is False

    # 1 carácter sin Enter no reemplaza las dos tarjetas
    api["ejecutar_busqueda"]("A", forzar_corto=False)
    assert api["contenedor_tarjetas"].visible is True
    assert api["contenedor_resultados"].visible is False

    # Escenario 2: búsqueda en Todos reemplaza temporalmente las dos tarjetas
    api["ejecutar_busqueda"]("Alfa Sur", forzar_corto=False)
    assert api["contenedor_tarjetas"].visible is False
    assert api["contenedor_resultados"].visible is True
    assert api["btn_limpiar"].visible is True
    assert len(api["lista_resultados"].controls) == 3
    assert "3 pedidos encontrados" in api["texto_resumen"].value

    # Escenario 6: verificar restricciones sobre pedido ANULADO vs activo
    cards = api["lista_resultados"].controls
    textos_cards = [
        [c.value for c in _recorrer_controles(card) if isinstance(c, ft.Text)]
        for card in cards
    ]
    iconos_cards = [
        [c.icon for c in _recorrer_controles(card) if isinstance(c, ft.IconButton)]
        for card in cards
    ]
    idx_anulado = next(i for i, txts in enumerate(textos_cards) if "ANULADO" in txts)
    idx_activo = next(i for i, txts in enumerate(textos_cards) if "Turno actual" in txts)
    assert ft.Icons.EDIT_OUTLINED not in iconos_cards[idx_anulado]
    assert ft.Icons.QR_CODE_2 not in iconos_cards[idx_anulado]
    assert ft.Icons.EDIT_OUTLINED in iconos_cards[idx_activo]
    assert ft.Icons.QR_CODE_2 in iconos_cards[idx_activo]

    # Clic en tarjeta activa abre modal detalle
    cards[idx_activo].on_click(None)
    assert len(interfaz.llamadas["detalle"]) == 1
    assert interfaz.llamadas["detalle"][0].id == p_activo.id

    # Escenario 4: cambiar alcance a Turno actual deja solo el pedido activo del turno
    api["cambiar_alcance"](True)
    assert len(api["lista_resultados"].controls) == 1
    assert "Turno actual" in api["texto_resumen"].value

    # Escenario 10 / RF-10: refresco del dashboard conserva término y actualiza resultados
    store.actualizar_datos_pedido(p_activo.id, cliente="Alfa Sur Editado", usuario="oper1")
    actualizar_estado_dashboard(interfaz)
    assert api["contenedor_resultados"].visible is True
    textos_tras_refresco = [
        c.value
        for c in _recorrer_controles(api["lista_resultados"].controls[0])
        if isinstance(c, ft.Text)
    ]
    assert any("Alfa Sur Editado" in t for t in textos_tras_refresco)

    # Escenario 7: "Abrir en Historial" pasa término precargado
    api["abrir_en_historial"](None)
    assert interfaz.llamadas["historial"] == ["Alfa Sur"]

    # Escenario 8: búsqueda sin coincidencias muestra estado vacío con botón para ampliar/limpiar
    api["ejecutar_busqueda"]("ZZZ-NO-EXISTE", forzar_corto=True)
    textos_vacio = [
        c.value
        for c in _recorrer_controles(api["lista_resultados"].controls[0])
        if isinstance(c, ft.Text)
    ]
    assert any("ZZZ-NO-EXISTE" in t for t in textos_vacio)

    # Escenario 5: limpiar restaura de inmediato las dos tarjetas
    api["restaurar_tarjetas"]()
    assert api["contenedor_resultados"].visible is False
    assert api["contenedor_tarjetas"].visible is True
    assert api["campo_busqueda"].value == ""


def test_ui_historial_acepta_termino_inicial(tmp_path: Path):
    store = OrderStore(tmp_path / "pedidos.sqlite3")
    _registrar_pedido_sample(store, "HIST-01", cliente="Maderera Delta")
    _registrar_pedido_sample(store, "HIST-02", cliente="Pinturería Omega")

    interfaz = _crear_interfaz_fake(store, role="operador")
    mostrar_historial_pedidos(interfaz, termino_inicial="Delta")
    assert len(interfaz.page.dialogs_shown) == 1
    dlg = interfaz.page.dialogs_shown[0]
    campos = [c for c in _recorrer_controles(dlg) if isinstance(c, ft.TextField)]
    assert any(c.value == "Delta" for c in campos)
    textos = [c.value for c in _recorrer_controles(dlg) if isinstance(c, ft.Text) and isinstance(c.value, str)]
    assert any("Maderera Delta" in t for t in textos)
    assert not any("Pinturería Omega" in t for t in textos)


@pytest.mark.parametrize("rol_otro", ["master", "picker", "administrador", "despachador", "consulta"])
def test_ui_otros_roles_no_muestran_buscador_operador(tmp_path: Path, rol_otro: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv(ENV_BUSCADOR_PEDIDOS_OPERADOR, "1")
    store = OrderStore(tmp_path / "pedidos.sqlite3")
    interfaz = _crear_interfaz_fake(store, role=rol_otro, username=f"usr_{rol_otro}")
    interfaz._buscador_operador_api = None
    if rol_otro in ("master", "picker"):
        construir_panel_informes_actividad(interfaz)
        assert interfaz._buscador_operador_api is None
    else:
        # Verificar directamente la guardia del bloque buscador y la altura
        from src.ui.components.operador_order_search import construir_bloque_buscador_operador

        sentinel = ft.Container()
        res = construir_bloque_buscador_operador(interfaz, sentinel)
        assert res is sentinel
        assert interfaz._buscador_operador_api is None


def test_kill_switch_cambio_usuario_movil_altura_y_ayuda(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    store = OrderStore(tmp_path / "pedidos.sqlite3")
    _registrar_pedido_sample(store, "MOB-1", cliente="Cliente Movil")

    # Kill switch = 0 desactiva la barra y devuelve la fila directa de 2 tarjetas
    monkeypatch.setenv(ENV_BUSCADOR_PEDIDOS_OPERADOR, "0")
    interfaz_off = _crear_interfaz_fake(store, role="operador")
    alto_off = altura_tarjetas_actividad_desktop(interfaz_off)
    panel_off = construir_panel_informes_actividad(interfaz_off)
    assert isinstance(panel_off, ft.Row)
    assert getattr(interfaz_off, "_buscador_operador_api", None) is None

    # Kill switch = 1 activa la barra y descuenta altura proporcional en escritorio
    monkeypatch.setenv(ENV_BUSCADOR_PEDIDOS_OPERADOR, "1")
    interfaz_on = _crear_interfaz_fake(store, role="operador", username="oper_a")
    alto_on = altura_tarjetas_actividad_desktop(interfaz_on)
    assert alto_off - alto_on == ALTURA_BARRA_BUSCADOR_OPERADOR_PX

    # Cambio de usuario reinicia el término en memoria
    construir_panel_informes_actividad(interfaz_on)
    interfaz_on._buscador_operador_api["ejecutar_busqueda"]("Cliente Movil")
    assert interfaz_on._buscador_operador_api["contenedor_resultados"].visible is True
    interfaz_on.usuario_actual = _FakeUser(username="oper_b", role="operador")
    construir_panel_informes_actividad(interfaz_on)
    assert interfaz_on._buscador_operador_api["campo_busqueda"].value == ""
    assert interfaz_on._buscador_operador_api["contenedor_resultados"].visible is False

    # Vista móvil apilada también envuelve las tarjetas con la barra arriba
    interfaz_mov = _crear_interfaz_fake(store, role="operador", movil=True, width=390.0, height=780.0)
    panel_mov = construir_panel_informes_actividad(interfaz_mov)
    assert isinstance(panel_mov, ft.Column)
    assert interfaz_mov._buscador_operador_api is not None

    # Ficha de ayuda interactiva registrada exclusivamente para operador
    fichas = [f for f in FICHAS_AYUDA_BOTONES if f.id_boton == "buscador_pedidos_operador"]
    assert len(fichas) == 1
    assert fichas[0].roles_permitidos == frozenset({"operador"})

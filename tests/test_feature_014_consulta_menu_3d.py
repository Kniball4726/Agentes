"""Pruebas unitarias para Feature 014: Panel Consulta 2x2, Menú Syncfusion y Login 3D local."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

from src.api.v1.documentos_acl import rol_autorizado_para_documento
from src.auth import USER_ROLES, User
from src.orders import OrderStore
from src.paths import application_root
from src.server_app.static_routes import registrar_rutas_pwa
from src.ui.components.consulta_dashboard import (
    _abrir_ficha_solo_lectura,
    construir_vista_consulta_clasificada,
)
from src.ui.components.consulta_data_loader import cargar_registros_consulta
from src.ui.components.panels import construir_panel_informes_actividad
from src.ui.components.sidebar import construir_sidebar_controls
from src.ui.components.sidebar_horizontal import construir_sidebar_horizontal_controls
from src.ui.components.sidebar_sections import obtener_secciones_rol
from src.ui.dialogs.auth_styles import renderizar_en_fondo_espejo


def _crear_mock_interfaz(rol: str, order_store: OrderStore | None = None) -> MagicMock:
    interfaz = MagicMock()
    interfaz.usuario_actual = User(1, f"usr_{rol}", rol, True, nombre=f"Usr {rol}")
    interfaz.modo_oscuro = True
    interfaz.es_pantalla_movil = False
    interfaz.texto = "#ffffff"
    interfaz.secundario = "#94a3b8"
    interfaz.borde = "#334155"
    interfaz.superficie = "#1e293b"
    interfaz.fondo = "#0f172a"
    interfaz.fondo_acento = "#0f172a"
    interfaz.page = MagicMock()
    interfaz.page.width = 1280
    interfaz.page.height = 820
    interfaz.page.controls = []
    interfaz.page.web = False
    interfaz.informes = []
    interfaz.pendientes_texto = ft.Text("")
    interfaz.lista_informes = ft.ListView()
    interfaz.lista_pedidos_preparados = ft.ListView()
    interfaz.order_store = order_store
    if order_store is None:
        interfaz.order_store = MagicMock()
        interfaz.order_store.contar_pedidos_pendientes_cierre_por_tipo.return_value = {"total": 0}
    interfaz.menu._obtener_pendientes.return_value = ([], [], [])
    interfaz.menu._obtener_pendientes_fabrica.return_value = []
    interfaz.boton = lambda txt, ico, fn: ft.Button(content=txt, icon=ico, on_click=fn)
    return interfaz


def _recolectar_controles(ctrl: object) -> list[object]:
    res = [ctrl]
    contenido = getattr(ctrl, "content", None)
    if contenido is not None and not isinstance(contenido, str):
        res.extend(_recolectar_controles(contenido))
    for attr in ("controls",):
        hijos = getattr(ctrl, attr, None)
        if isinstance(hijos, list):
            for h in hijos:
                res.extend(_recolectar_controles(h))
    return res


# ---------------------------------------------------------------------------
# RF-01 y RF-02: ACL Fabrica y Dashboard 2x2 para Consulta
# ---------------------------------------------------------------------------


def test_consulta_acl_permite_fabrica_y_bloquea_restringidos(tmp_path: Path) -> None:
    fab = tmp_path / "Fabrica" / "Pedido_Fabrica_01.xlsx"
    prod = tmp_path / "Descuentos" / "Productos.xlsx"
    rot = tmp_path / "Descuentos" / "Rotulos" / "Rotulo_1.pdf"
    mm = tmp_path / "Documentacion" / "Manual_Master.pdf"
    for p in (fab, prod, rot, mm):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"ok")

    assert rol_autorizado_para_documento("consulta", fab, tmp_path, es_qa=False) == (True, "fabrica")
    assert rol_autorizado_para_documento("consulta", prod, tmp_path, es_qa=False)[0] is False
    assert rol_autorizado_para_documento("consulta", rot, tmp_path, es_qa=False)[0] is False
    assert rol_autorizado_para_documento("consulta", mm, tmp_path, es_qa=False)[0] is False


def test_consulta_clasifica_4_categorias_filtra_y_abre_ficha_solo_lectura(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("STOCKAGENT_ENV", "production")
    monkeypatch.setattr("src.ui.components.consulta_data_loader.application_root", lambda: tmp_path)
    monkeypatch.setattr("src.ui.components.consulta_data_loader.get_data_dir", lambda: tmp_path / "data")
    monkeypatch.setattr("src.ui.components.consulta_data_loader.get_descuentos_dir", lambda: tmp_path / "Descuentos")

    doc_remito = tmp_path / "data" / "pedidos_archivos" / "Remito_700.pdf"
    doc_fab = tmp_path / "Fabrica" / "Pedido_Fabrica_20261208.xlsx"
    doc_ml = tmp_path / "data" / "informes" / "Cierre_Mercado_Libre_20261208.pdf"
    doc_full = tmp_path / "data" / "informes" / "Envio_Mercado_Full_20261208.xlsx"
    doc_prod = tmp_path / "Descuentos" / "Productos.xlsx"
    for p in (doc_remito, doc_fab, doc_ml, doc_full, doc_prod):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"%PDF-1.4")

    store = OrderStore(tmp_path / "pedidos.sqlite3")
    store.registrar_pedido(
        nota_pedido="700",
        numero_pedido="NP-700",
        cliente="Cliente Mayorista SA",
        bultos=3,
        logistica="Transporte",
        armador="op_test",
        tipo_archivo="pdf",
        nombre_archivo=str(doc_remito),
        items=[("1001", "Whey 1kg", 5)],
    )
    store.registrar_pedido(
        nota_pedido="ML-901",
        numero_pedido="ML-901",
        cliente="Comprador ML",
        bultos=1,
        logistica="Domicilio",
        armador="picker1",
        tipo_archivo="docx",
        nombre_archivo="ml_901.docx",
        items=[("1002", "Creatina", 2)],
    )
    store.crear_plan_ingreso_fabrica(
        nombre_remito="Remito_Planta_05",
        archivo_remito="Remito_Planta_05.xlsx",
        creado_por="admin1",
        items=[("1001", "Whey 1kg", 20)],
    )
    store.crear_plan_mercado_full(
        nombre_envio="Envio_Full_44",
        archivo_excel="Envio_Full_44.xlsx",
        creado_por="admin1",
        items=[("1002", "Creatina", 15)],
    )

    interfaz = _crear_mock_interfaz("consulta", order_store=store)
    interfaz.informes = [doc_ml, doc_full, doc_prod]

    datos = cargar_registros_consulta(interfaz)
    assert len(datos["pedidos_preparados"]) >= 1
    assert len(datos["fabrica"]) >= 2  # plan + archivo Fabrica/
    assert len(datos["mercado_libre"]) >= 2  # pedido ML + informe ML
    assert len(datos["mercado_full"]) >= 2  # plan Full + informe Full
    # Nunca expone Productos.xlsx en ninguna categoría
    todos_titulos = [r.titulo for lista in datos.values() for r in lista]
    assert "Productos.xlsx" not in todos_titulos

    # Filtro por texto reduce a coincidencias exactas
    filtrados = cargar_registros_consulta(interfaz, texto="Mayorista")
    assert len(filtrados["pedidos_preparados"]) == 1
    assert len(filtrados["fabrica"]) == 0

    # Ficha solo lectura abre AlertDialog con botón "Abrir documento" sin mutación
    reg_con_doc = next(r for r in datos["pedidos_preparados"] if r.ruta_documento is not None)
    _abrir_ficha_solo_lectura(interfaz, reg_con_doc)
    interfaz.page.show_dialog.assert_called_once()
    dlg = interfaz.page.show_dialog.call_args[0][0]
    assert isinstance(dlg, ft.AlertDialog)
    etiquetas_acciones = [getattr(a, "content", "") for a in (dlg.actions or [])]
    assert "Abrir documento" in etiquetas_acciones
    assert "Eliminar" not in etiquetas_acciones

    # Panel principal de Consulta construye vista 2x2 y registra callback de refresco
    vista = construir_panel_informes_actividad(interfaz)
    assert vista is not None
    assert callable(getattr(interfaz, "_refrescar_panel_consulta", None))

    vista_directa, refrescar = construir_vista_consulta_clasificada(interfaz)
    assert isinstance(vista_directa, ft.Column)
    refrescar()


# ---------------------------------------------------------------------------
# RF-03: Menú Syncfusion con íconos visibles y sin duplicados
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rol", list(USER_ROLES))
def test_menu_syncfusion_muestra_iconos_y_sin_duplicados(rol: str) -> None:
    interfaz = _crear_mock_interfaz(rol)
    secciones = obtener_secciones_rol(interfaz)
    nombres_items = [it[0] for sec in secciones for it in sec.items]
    assert len(nombres_items) == len(set(nombres_items)), f"Ítems duplicados en rol {rol}: {nombres_items}"

    controles_v = construir_sidebar_controls(interfaz)
    botones_menu = [
        c for ctrl in controles_v for c in _recolectar_controles(ctrl)
        if isinstance(c, ft.Button)
    ]
    assert len(botones_menu) >= 1
    for btn in botones_menu:
        assert btn.icon is not None, f"Botón '{btn.content}' en rol '{rol}' no tiene ícono visible"

    controles_h = construir_sidebar_horizontal_controls(interfaz)
    menu_items = [
        c for ctrl in controles_h for c in _recolectar_controles(ctrl)
        if isinstance(c, ft.MenuItemButton)
    ]
    assert len(menu_items) >= 1
    for item in menu_items:
        assert isinstance(item.leading, ft.Icon), f"MenuItemButton sin ícono en rol '{rol}'"


# ---------------------------------------------------------------------------
# RF-04: Fondo 3D Three.js local en Login (sin CDN, adaptable a tema)
# ---------------------------------------------------------------------------


def test_assets_3d_locales_y_rutas_estaticas_sin_cdn() -> None:
    root = Path(application_root()).resolve()
    assets = root / "assets"
    assert (assets / "vendor" / "three.module.min.js").is_file()
    assert (assets / "vendor" / "three.core.min.js").is_file()
    assert (assets / "js" / "warehouse_login_bg.js").is_file()

    html = (assets / "index.html").read_text(encoding="utf-8")
    assert 'id="sa-warehouse-bg"' in html
    assert '/js/warehouse_login_bg.js' in html
    assert "__sa_login_bg_state" in html
    assert "viewport-fit=cover" in html
    assert 'name="theme-color"' in html
    assert "color-scheme: dark light" in html
    assert "touch-action: manipulation" in html
    assert 'width="140" height="140"' in html
    assert "unpkg.com" not in html and "cdn.jsdelivr.net" not in html

    app = FastAPI()
    registrar_rutas_pwa(app, assets)
    client = TestClient(app)
    for ruta in ("/js/warehouse_login_bg.js", "/vendor/three.module.min.js", "/vendor/three.core.js"):
        res = client.get(ruta)
        assert res.status_code == 200, f"Ruta {ruta} devolvió {res.status_code}"
        assert "javascript" in res.headers.get("content-type", "")


def test_web_design_guidelines_header_sidebar_y_pendientes() -> None:
    from src.ui.components.header import _obtener_url_red_local, construir_encabezado
    from src.ui.components.sidebar_button_styles import (
        boton_primario_sidebar_sync,
        chip_pendiente_sidebar_sync,
    )

    assert _obtener_url_red_local().startswith("https://")

    chip = chip_pendiente_sidebar_sync("3 pedido(s) pendiente(s) de cierre", True)
    assert chip.visible is True
    assert isinstance(chip.content, ft.Text)
    assert chip.content.value == "3"

    btn = boton_primario_sidebar_sync(
        texto="Cargar Pedido",
        icono=ft.Icons.POST_ADD,
        tooltip="Cargar",
        on_click=lambda _e: None,
    )
    assert isinstance(btn, ft.Button)

    itf = _crear_mock_interfaz("administrador")
    itf.controles_tarea = []
    itf.contenedor_notificaciones = ft.Container()
    enc = construir_encabezado(itf)
    controles_enc = _recolectar_controles(enc)
    botones_actualizar = [c for c in controles_enc if isinstance(c, ft.OutlinedButton) and c.content == "Actualizar"]
    assert len(botones_actualizar) == 1
    assert botones_actualizar[0] in itf.controles_tarea


def test_escala_estandar_tamanos_botones_syncfusion() -> None:
    """Verifica el contrato de 3 tallas (sm=34 / md=38 / lg=44, radio 8px) en toda la botonera."""
    from src.ui.design import (
        ESCALA_BOTONES,
        RADIO_BOTON_ESTANDAR,
        altura_boton,
        boton_cancelar,
        boton_peligro,
        boton_primario,
    )

    assert RADIO_BOTON_ESTANDAR == 8
    assert ESCALA_BOTONES["sm"].height == 34
    assert ESCALA_BOTONES["md"].height == 38
    assert ESCALA_BOTONES["lg"].height == 44
    assert altura_boton("sm", es_movil=True) >= 44
    assert altura_boton("md", es_movil=True) >= 44
    assert altura_boton("lg", es_movil=True) >= 44

    # Botones de diálogo estándar (md = 38px)
    for b in (
        boton_primario("Guardar", lambda _e: None),
        boton_cancelar("Cancelar", lambda _e: None),
        boton_peligro("Eliminar", lambda _e: None),
    ):
        assert b.height == 38

    # Barra horizontal: todos los botones rápidos y Salir exactamente 34px (sm)
    for rol in USER_ROLES:
        itf = _crear_mock_interfaz(rol)
        controles_h = construir_sidebar_horizontal_controls(itf)
        botones_h = [
            c for ctrl in controles_h for c in _recolectar_controles(ctrl)
            if isinstance(c, (ft.Button, ft.OutlinedButton))
        ]
        for btn_h in botones_h:
            assert btn_h.height == 34, f"Botón horizontal fuera de talla sm (34px) en rol '{rol}': {btn_h.height}"

        # Sidebar vertical desktop: solo alturas estándar md (38px) o lg (44px)
        controles_v = construir_sidebar_controls(itf)
        botones_v = [
            c for ctrl in controles_v for c in _recolectar_controles(ctrl)
            if isinstance(c, (ft.Button, ft.OutlinedButton))
        ]
        for btn_v in botones_v:
            assert btn_v.height in (38, 44), f"Botón vertical fuera de escala (38/44px) en rol '{rol}': {btn_v.height}"


def test_estandar_tarjetas_syncfusion_radios_clip_contraste_y_acciones_pie() -> None:
    """Verifica radios canónicos (12/10/8), ANTI_ALIAS, pie de acciones y contraste claro/oscuro."""
    from src.ui.components.card_styles import (
        RADIO_AVATAR_CARD,
        RADIO_TARJETA_ITEM,
        RADIO_TARJETA_RAIZ,
        avatar_icono_sync,
        chip_estado_sync,
        tarjeta_accion_rapida_sync,
        tarjeta_item_lista_sync,
        tarjeta_kpi_sync,
        tarjeta_panel_sync,
    )
    from src.ui.design import boton_primario, tono_legible
    from src.ui.dialogs.auth_styles import boton_cta_auth

    assert RADIO_TARJETA_RAIZ == 12
    assert RADIO_TARJETA_ITEM == 10
    assert RADIO_AVATAR_CARD == 8

    itf_claro = _crear_mock_interfaz("operador")
    itf_claro.modo_oscuro = False
    itf_claro.superficie = "#ffffff"
    itf_claro.fondo_acento = "#f8fafc"
    itf_claro.texto = "#0f172a"
    itf_claro.secundario = "#475569"
    itf_claro.borde = "#cbd5e1"

    kpi = tarjeta_kpi_sync(
        itf_claro,
        titulo="Pedidos",
        valor_control=ft.Text("12"),
        icono=ft.Icons.LOCAL_SHIPPING,
        color_acento=ft.Colors.AMBER_500,
    )
    accion = tarjeta_accion_rapida_sync(
        itf_claro,
        titulo="Cargar",
        subtitulo="Nuevo remito",
        icono=ft.Icons.POST_ADD,
        color_acento=ft.Colors.AMBER_400,
        on_click=lambda _e: None,
    )
    panel = tarjeta_panel_sync(
        itf_claro,
        titulo="Panel",
        contenido=ft.Text("Cuerpo"),
        acciones_pie=[boton_primario("Aplicar", None)],
    )
    item = tarjeta_item_lista_sync(
        itf_claro,
        titulo="REM-001",
        subtitulo="Cliente",
        color_acento=ft.Colors.BLUE_400,
        badge_texto="OK",
    )

    for raiz in (kpi, accion, panel):
        assert raiz.border_radius == 12
        assert raiz.clip_behavior == ft.ClipBehavior.ANTI_ALIAS
    assert item.border_radius == 10
    assert item.clip_behavior == ft.ClipBehavior.ANTI_ALIAS

    # Pie de acciones en tarjeta_panel_sync: cabecera + divider + contenido + divider + row acciones
    col_panel = panel.content
    assert isinstance(col_panel, ft.Column)
    assert len(col_panel.controls) == 5
    fila_pie = col_panel.controls[-1]
    assert isinstance(fila_pie, ft.Row)
    assert fila_pie.alignment == ft.MainAxisAlignment.END

    # Contraste WCAG AA en modo claro para tonos pastel/medios y preservación en oscuro
    av_claro = avatar_icono_sync(ft.Icons.INFO, ft.Colors.AMBER_400, modo_oscuro=False)
    assert av_claro.border_radius == 8
    assert isinstance(av_claro.content, ft.Icon)
    assert av_claro.content.color == tono_legible("AMBER", False)

    chip_claro = chip_estado_sync("PENDIENTE", ft.Colors.AMBER_500, modo_oscuro=False)
    assert isinstance(chip_claro.content, ft.Text)
    assert chip_claro.content.color == tono_legible("AMBER", False)

    chip_oscuro = chip_estado_sync("PENDIENTE", ft.Colors.AMBER_400, modo_oscuro=True)
    assert isinstance(chip_oscuro.content, ft.Text)
    assert chip_oscuro.content.color == ft.Colors.AMBER_400

    # Botón CTA de autenticación respeta talla lg (44 px desktop / 46 px móvil, radio 8 px)
    btn_desk = boton_cta_auth("Ingresar", ft.Icons.LOGIN, width=280, es_movil=False)
    btn_movil = boton_cta_auth("Ingresar", ft.Icons.LOGIN, width=280, es_movil=True)
    assert btn_desk.height == 44
    assert btn_movil.height == 46
    assert btn_desk.style.shape.radius == 8


def test_renderizar_en_fondo_espejo_transparente_en_web_y_opaco_en_desktop() -> None:
    page_web = SimpleNamespace(
        web=True,
        bgcolor="#000000",
        controls=[],
        add=lambda c: page_web.controls.append(c),
        update=lambda: None,
        run_task=MagicMock(),
        _services=[],
    )
    itf_web = SimpleNamespace(page=page_web, fondo="#0f172a")
    renderizar_en_fondo_espejo(itf_web, ft.Text("Login"), es_movil=False, modo_oscuro=True)
    assert page_web.bgcolor == ft.Colors.TRANSPARENT
    assert page_web.controls[0].bgcolor == ft.Colors.TRANSPARENT

    page_desk = SimpleNamespace(
        web=False,
        bgcolor="#000000",
        controls=[],
        add=lambda c: page_desk.controls.append(c),
        update=lambda: None,
    )
    itf_desk = SimpleNamespace(page=page_desk, fondo="#0f172a")
    renderizar_en_fondo_espejo(itf_desk, ft.Text("Login"), es_movil=False, modo_oscuro=False)
    assert page_desk.controls[0].bgcolor == "#0f172a"


def test_login_glass_claro_compacto_y_visible_sobre_3d() -> None:
    """Verifica tarjeta de login compacta (780 px, radio 16, blur <= 14) y fondo 3D despejado."""
    from src.ui.dialogs.auth_login import mostrar_inicio_sesion
    from src.ui.dialogs.auth_styles import _gradiente_tarjeta_espejo

    grad_dark = _gradiente_tarjeta_espejo(True)
    grad_light = _gradiente_tarjeta_espejo(False)
    assert len(grad_dark.colors) == 4
    assert len(grad_light.colors) == 4

    page_web = SimpleNamespace(
        web=True,
        width=1280,
        height=800,
        bgcolor="#000000",
        controls=[],
        overlay=[],
        floating_action_button=None,
        navigation_bar=None,
        drawer=None,
        add=lambda c: page_web.controls.append(c),
        update=lambda: None,
        run_task=MagicMock(),
        _services=[],
    )
    itf = SimpleNamespace(
        page=page_web,
        es_pantalla_movil=False,
        modo_oscuro=True,
        fondo="#0f172a",
        texto="#ffffff",
        secundario="#94a3b8",
        borde="#334155",
        chat_visible=True,
        ancho_adaptable=lambda d, margen=24: min(d, int(page_web.width - margen)),
        alternar_tema=lambda _e: None,
    )
    mostrar_inicio_sesion(itf)
    cont_raiz = page_web.controls[0]
    assert cont_raiz.bgcolor == ft.Colors.TRANSPARENT
    # En desktop: Column([tarjeta_contenido, reflejo_espejo])
    tarjeta = cont_raiz.content.controls[0]
    assert tarjeta.width == 780
    assert tarjeta.border_radius == 16
    assert tarjeta.blur.sigma_x <= 14 and tarjeta.blur.sigma_y <= 14

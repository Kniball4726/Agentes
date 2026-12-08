"""Pruebas unitarias e integración para Feature 010: Creador de Etiquetas Manuales con QR grande."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
from pypdf import PdfReader
import pytest

from src.auth import User
from src.core.exceptions import InvalidRoleError
from src.labels import (
    MAX_BULTOS_ETIQUETA_MANUAL,
    QR_TAMANO_A4_CM,
    QR_TAMANO_TERMICO_CM,
    SolicitudEtiquetaManual,
    construir_payload_qr_manual,
    generar_etiquetas_manuales_pdf,
)
from src.orders import OrderStore
from src.orders.dispatch_qr import extraer_datos_qr_despacho
from src.ui.commands.command_registry import obtener_comandos_rol
from src.ui.components.sidebar_quick_actions import construir_acceso_rapido_sidebar
from src.ui.components.sidebar_sections import obtener_secciones_rol
from src.ui.theme import ROJO
from src.ui.dialogs.dlg_creador_etiquetas import mostrar_dialogo_creador_etiquetas


def test_escenario_1_generacion_pdf_a4_y_termica_con_auditoria_y_sin_tocar_pedidos(
    tmp_path: Path,
) -> None:
    """Escenario 1 (RF-01..RF-05, RF-08): genera PDF A4 (2/hoja) y Térmica (1/hoja), audita y no crea pedidos."""
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    carpeta_rotulos = tmp_path / "Rotulos"

    sol_a4 = SolicitudEtiquetaManual(
        cliente="DISTRIBUIDORA NORTE SRL",
        direccion="Av. Libertador 1234, CABA",
        numero_remito="0001-00045678",
        cantidad_bultos=3,
        contenidos_por_caja=(
            "12x Proteína Vainilla 1kg",
            "24x Creatina Monohidrato 300g",
            "10x Barra Proteica Chocolate",
        ),
        logistica="Transporte",
        fecha_retiro="08/12/2026",
        formato="a4",
    )

    ruta_a4 = generar_etiquetas_manuales_pdf(
        sol_a4,
        rol_usuario="operador",
        usuario="op_etiquetas",
        carpeta_destino=carpeta_rotulos,
        order_store=order_store,
    )
    assert ruta_a4.exists()
    reader_a4 = PdfReader(str(ruta_a4))
    # 3 etiquetas en formato A4 de 2 por hoja => 2 páginas
    assert len(reader_a4.pages) == 2
    texto_a4 = "\n".join(p.extract_text() or "" for p in reader_a4.pages)
    assert "DISTRIBUIDORA NORTE SRL" in texto_a4
    assert "0001-00045678" in texto_a4
    assert "CAJA 1 DE 3" in texto_a4
    assert "CAJA 2 DE 3" in texto_a4
    assert "CAJA 3 DE 3" in texto_a4
    assert "12x Proteína Vainilla 1kg" in texto_a4
    assert "24x Creatina Monohidrato 300g" in texto_a4
    assert "10x Barra Proteica Chocolate" in texto_a4

    # Verificar tamaño grande del QR (>= 4.8 cm)
    assert QR_TAMANO_A4_CM >= 4.8
    assert QR_TAMANO_TERMICO_CM >= 4.8

    # Verificar formato Térmica 100x150 mm (1 página por bulto)
    sol_term = SolicitudEtiquetaManual(
        cliente="DISTRIBUIDORA NORTE SRL",
        numero_remito="0001-00045678",
        cantidad_bultos=2,
        contenidos_por_caja=("Caja Uno", "Caja Dos"),
        formato="termica",
    )
    ruta_term = generar_etiquetas_manuales_pdf(
        sol_term,
        rol_usuario="administrador",
        usuario="admin_etiquetas",
        carpeta_destino=carpeta_rotulos,
        order_store=order_store,
    )
    assert ruta_term.exists()
    reader_term = PdfReader(str(ruta_term))
    assert len(reader_term.pages) == 2

    # No creó pedidos contables y sí registró auditoría forense
    assert order_store.listar_pedidos_pendientes_cierre() == []
    aud = order_store.listar_auditoria(limit=10)
    assert sum(1 for e in aud if e.accion == "CREAR_ETIQUETA_MANUAL") == 2


@pytest.mark.parametrize("rol_bloqueado", ["master", "picker", "despachador", "consulta", ""])
def test_escenario_2_sod_rechaza_roles_no_autorizados_en_dominio_y_menu(
    tmp_path: Path, rol_bloqueado: str
) -> None:
    """Escenario 2 (RF-01): solo operador y administrador acceden en dominio, sidebar y paleta F2."""
    sol = SolicitudEtiquetaManual(
        cliente="Cliente SoD",
        numero_remito="REM-SOD",
        cantidad_bultos=1,
        contenidos_por_caja=("Caja 1",),
    )
    with pytest.raises(InvalidRoleError):
        generar_etiquetas_manuales_pdf(
            sol,
            rol_usuario=rol_bloqueado,
            usuario="usuario_bloqueado",
            carpeta_destino=tmp_path / "Rotulos",
        )
    assert not (tmp_path / "Rotulos").exists()

    if rol_bloqueado:
        interfaz_mock = MagicMock()
        interfaz_mock.usuario_actual = User(1, "u_test", rol_bloqueado, True)
        secciones = obtener_secciones_rol(interfaz_mock)
        nombres_menu = [it[0] for sec in secciones for it in sec.items]
        assert "Crear Etiqueta QR" not in nombres_menu
        assert "Crear Etiqueta" not in nombres_menu

        comandos = [c[0] for c in obtener_comandos_rol(rol_bloqueado, interfaz_mock)]
        assert "Crear Etiqueta QR" not in comandos
        assert "Crear Etiqueta" not in comandos


def _extraer_botones_rapidos(control) -> list[tuple[str, object]]:
    encontrados: list[tuple[str, object]] = []
    if control is None:
        return encontrados
    if hasattr(control, "bgcolor") and hasattr(control, "content"):
        inner = control.content
        if hasattr(inner, "controls"):
            for sub in inner.controls:
                if hasattr(sub, "value") and isinstance(sub.value, str):
                    encontrados.append((sub.value, control.bgcolor))
    if hasattr(control, "controls") and control.controls:
        for child in control.controls:
            encontrados.extend(_extraer_botones_rapidos(child))
    return encontrados


@pytest.mark.parametrize("rol_ok", ["operador", "administrador"])
def test_visibilidad_menu_y_paleta_para_roles_autorizados(rol_ok: str) -> None:
    interfaz_mock = MagicMock()
    interfaz_mock.usuario_actual = User(1, f"u_{rol_ok}", rol_ok, True)
    interfaz_mock.modo_ayuda_activa = False
    interfaz_mock.texto = "#ffffff"
    secciones = obtener_secciones_rol(interfaz_mock)
    nombres_menu = [it[0] for sec in secciones for it in sec.items]
    assert "Crear Etiqueta QR" not in nombres_menu

    bloque_rapido = construir_acceso_rapido_sidebar(interfaz_mock, rol_ok)
    botones = _extraer_botones_rapidos(bloque_rapido)
    assert ("Crear Etiqueta", ROJO) in botones

    comandos = [c[0] for c in obtener_comandos_rol(rol_ok, interfaz_mock)]
    assert "Crear Etiqueta" in comandos
    assert "Crear Etiqueta QR" not in comandos


def test_escenario_3_validacion_y_escape_caracteres_especiales(tmp_path: Path) -> None:
    """Escenario 3 (RF-03, RF-06): bloquea campos inválidos y escapa XML/HTML sin fallar ReportLab."""
    with pytest.raises(ValueError, match="cliente"):
        generar_etiquetas_manuales_pdf(
            SolicitudEtiquetaManual(cliente="  ", numero_remito="REM-1", cantidad_bultos=1),
            rol_usuario="operador",
            usuario="op",
            carpeta_destino=tmp_path,
        )

    with pytest.raises(ValueError, match="remito"):
        generar_etiquetas_manuales_pdf(
            SolicitudEtiquetaManual(cliente="Cliente", numero_remito="", cantidad_bultos=1),
            rol_usuario="operador",
            usuario="op",
            carpeta_destino=tmp_path,
        )

    with pytest.raises(ValueError, match="bultos"):
        generar_etiquetas_manuales_pdf(
            SolicitudEtiquetaManual(
                cliente="Cliente",
                numero_remito="REM-1",
                cantidad_bultos=MAX_BULTOS_ETIQUETA_MANUAL + 1,
            ),
            rol_usuario="operador",
            usuario="op",
            carpeta_destino=tmp_path,
        )

    ruta_xml = generar_etiquetas_manuales_pdf(
        SolicitudEtiquetaManual(
            cliente="A & B <Dist>",
            numero_remito="0001-999",
            cantidad_bultos=1,
            contenidos_por_caja=("<script>alert(1)</script> & <b>5x Proteína</b>",),
            formato="a4",
        ),
        rol_usuario="operador",
        usuario="op",
        carpeta_destino=tmp_path,
    )
    assert ruta_xml.exists()
    assert ruta_xml.stat().st_size > 1000


def test_escenario_4_aislamiento_prod_vs_qa(tmp_path: Path) -> None:
    """Escenario 4 (RF-07): el PDF se escribe exclusivamente en la carpeta destino del ambiente activo."""
    prod_rotulos = tmp_path / "Descuentos" / "Rotulos"
    qa_rotulos = tmp_path / "Descuentos_QA" / "Rotulos"

    ruta_qa = generar_etiquetas_manuales_pdf(
        SolicitudEtiquetaManual(
            cliente="Cliente QA",
            numero_remito="QA-001",
            cantidad_bultos=1,
            contenidos_por_caja=("Muestra QA",),
        ),
        rol_usuario="administrador",
        usuario="admin_qa",
        carpeta_destino=qa_rotulos,
    )
    assert ruta_qa.parent == qa_rotulos.resolve()
    assert not prod_rotulos.exists()


def test_escenario_5_payload_qr_compatible_con_escaner_y_flujo_ui_modal(tmp_path: Path) -> None:
    """Escenario 5 (RF-03..RF-05): QR compatible con dispatch_qr + flujo UI con 'Aplicar a todas'."""
    sol = SolicitudEtiquetaManual(
        cliente="Cliente Scanner",
        numero_remito="0002-00012345",
        cantidad_bultos=2,
        contenidos_por_caja=("12x Proteína Vainilla", "24x Creatina 300g"),
        logistica="Transporte",
    )
    qr1 = construir_payload_qr_manual(sol, 1)
    qr2 = construir_payload_qr_manual(sol, 2)

    parsed1 = extraer_datos_qr_despacho(qr1)
    parsed2 = extraer_datos_qr_despacho(qr2)
    assert parsed1 == {"remito": "0002-00012345", "bulto_num": 1, "total_bultos": 2}
    assert parsed2 == {"remito": "0002-00012345", "bulto_num": 2, "total_bultos": 2}
    assert "CONTENIDO:12x Proteína Vainilla" in qr1
    assert "CONTENIDO:24x Creatina 300g" in qr2

    # Flujo UI completo del diálogo
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    abiertos: list[Path] = []

    class _FakePage:
        def __init__(self) -> None:
            self.dialogos: list[ft.AlertDialog] = []

        def show_dialog(self, dlg: ft.AlertDialog) -> None:
            self.dialogos.append(dlg)

        def pop_dialog(self) -> None:
            if self.dialogos:
                self.dialogos.pop()

        def update(self) -> None:
            pass

    page = _FakePage()
    interfaz = MagicMock()
    interfaz.page = page
    interfaz.usuario_actual = User(1, "operador_ui", "operador", True)
    interfaz.order_store = order_store
    interfaz.menu = SimpleNamespace(carpeta_descuentos=tmp_path / "Descuentos")
    interfaz.modo_oscuro = True
    interfaz.texto = "#ffffff"
    interfaz.secundario = "#aaaaaa"
    interfaz.borde = "#333333"
    interfaz.ancho_adaptable = lambda n: n
    interfaz.boton_dialogo = lambda txt, fn: ft.TextButton(txt, on_click=fn)
    interfaz.abrir_informe = lambda ruta_especifica=None: abiertos.append(ruta_especifica)

    mostrar_dialogo_creador_etiquetas(interfaz)
    assert len(page.dialogos) == 1
    dlg = page.dialogos[0]
    controles = dlg.content.content.controls

    # Rellenar remito (controls[0].controls[0]), cliente (controls[1]), bultos=2 y contenido
    controles[0].controls[0].value = "0003-00077777"
    controles[1].value = "CLIENTE MODAL UI"
    # Sumar 1 bulto (botón + en fila_bultos -> controls[4])
    btn_mas = controles[4].content.controls[1].controls[2]
    btn_mas.on_click(None)

    # Usar "Aplicar a todas" en panel_cajas (controls[7])
    panel_col = controles[7].content.controls
    panel_col[1].controls[0].value = "6x Proteína + 2x Shaker"
    panel_col[1].controls[1].on_click(None)

    # Generar PDF A4 (actions[2])
    dlg.actions[2].on_click(None)
    assert len(page.dialogos) == 0
    assert len(abiertos) == 1
    assert abiertos[0].exists()
    txt_gen = PdfReader(str(abiertos[0])).pages[0].extract_text() or ""
    assert "CLIENTE MODAL UI" in txt_gen
    assert "CAJA 1 DE 2" in txt_gen
    assert "CAJA 2 DE 2" in txt_gen
    assert "6x Proteína + 2x Shaker" in txt_gen

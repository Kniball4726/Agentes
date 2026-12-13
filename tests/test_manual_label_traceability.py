from __future__ import annotations

import base64
import asyncio
from datetime import date
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import flet as ft
from pypdf import PdfReader
import pytest

from src.auth import User
from src.labels import (
    AsignacionProductoCaja,
    ProductoRemitoEtiquetable,
    SolicitudEtiquetaManual,
    construir_payload_qr_manual,
    generar_etiquetas_manuales_pdf,
    validar_solicitud_etiqueta_manual,
)
from src.orders import OrderStore
from src.orders.dispatch_qr import extraer_datos_qr_despacho
from src.ui.dialogs.dlg_creador_etiquetas import mostrar_dialogo_creador_etiquetas
from src.ui.dialogs.etiquetas_asignaciones import PanelAsignacionesCajas


def _solicitud_trazable(*, formato: str = "a4") -> SolicitudEtiquetaManual:
    producto = ProductoRemitoEtiquetable(
        linea_id=0,
        codigo="SKU-001",
        nombre="Proteína Vainilla",
        cantidad=10,
    )
    return SolicitudEtiquetaManual(
        cliente="Cliente",
        numero_remito="0001-00045678",
        cantidad_bultos=2,
        formato=formato,  # type: ignore[arg-type]
        productos_remito=(producto,),
        asignaciones_por_caja=(
            (AsignacionProductoCaja(0, 3, "LOTE-A", date(2025, 1, 31)),),
            (AsignacionProductoCaja(0, 2, "LOTE-B", date(2027, 6, 30)),),
        ),
    )


def test_asignaciones_parciales_admiten_varios_lotes_y_fecha_pasada() -> None:
    solicitud = _solicitud_trazable()

    validada = validar_solicitud_etiqueta_manual(solicitud)

    assert validada.asignaciones_por_caja[0][0].lote == "LOTE-A"
    assert validada.asignaciones_por_caja[0][0].fecha_vencimiento == date(2025, 1, 31)
    assert validada.asignaciones_por_caja[1][0].lote == "LOTE-B"
    assert sum(a.cantidad for caja in validada.asignaciones_por_caja for a in caja) == 5


@pytest.mark.parametrize(
    ("asignaciones", "mensaje"),
    [
        (
            ((AsignacionProductoCaja(0, 1, " ", date(2027, 1, 1)),), ()),
            "lote",
        ),
        (
            ((AsignacionProductoCaja(0, 1, "LOTE", None),), ()),  # type: ignore[arg-type]
            "fecha de vencimiento",
        ),
        (
            ((AsignacionProductoCaja(0, 1, "LOTE", "31/02/2027"),), ()),  # type: ignore[arg-type]
            "fecha de vencimiento",
        ),
        (
            ((AsignacionProductoCaja(4, 1, "LOTE", date(2027, 1, 1)),), ()),
            "inexistente",
        ),
        (
            (
                (AsignacionProductoCaja(0, 6, "LOTE-A", date(2027, 1, 1)),),
                (AsignacionProductoCaja(0, 5, "LOTE-B", date(2027, 1, 1)),),
            ),
            "supera la cantidad",
        ),
    ],
)
def test_validacion_bloquea_asignaciones_invalidas(
    asignaciones: tuple[tuple[AsignacionProductoCaja, ...], ...],
    mensaje: str,
) -> None:
    solicitud = _solicitud_trazable()
    solicitud = SolicitudEtiquetaManual(
        cliente=solicitud.cliente,
        numero_remito=solicitud.numero_remito,
        cantidad_bultos=2,
        productos_remito=solicitud.productos_remito,
        asignaciones_por_caja=asignaciones,
    )

    with pytest.raises(ValueError, match=mensaje):
        validar_solicitud_etiqueta_manual(solicitud)


def test_payload_qr_incluye_trazabilidad_y_conserva_datos_de_despacho() -> None:
    payload = construir_payload_qr_manual(_solicitud_trazable(), 1)

    assert extraer_datos_qr_despacho(payload) == {
        "remito": "0001-00045678",
        "bulto_num": 1,
        "total_bultos": 2,
    }
    encoded = payload.split("TRAZA1:", 1)[1]
    decoded = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
    assert json.loads(decoded) == [
        {
            "c": "SKU-001",
            "p": "Proteína Vainilla",
            "q": 3,
            "l": "LOTE-A",
            "v": "2025-01-31",
        }
    ]


def test_pdf_a4_y_termico_muestran_solo_las_asignaciones_de_cada_caja(tmp_path: Path) -> None:
    for formato in ("a4", "termica"):
        solicitud = _solicitud_trazable(formato=formato)
        ruta = generar_etiquetas_manuales_pdf(
            solicitud,
            rol_usuario="operador",
            usuario="op",
            carpeta_destino=tmp_path / formato,
        )

        texto = "\n".join(p.extract_text() or "" for p in PdfReader(str(ruta)).pages)
        assert "3x Proteína Vainilla [SKU-001]" in texto
        assert "LOTE-A" in texto
        assert "31/01/2025" in texto
        assert "2x Proteína Vainilla [SKU-001]" in texto
        assert "LOTE-B" in texto
        assert "30/06/2027" in texto


def test_panel_asigna_producto_a_caja_y_actualiza_cantidad_disponible() -> None:
    interfaz = type(
        "InterfazFalsa",
        (),
        {
            "texto": "#ffffff",
            "secundario": "#aaaaaa",
            "borde": "#333333",
            "modo_oscuro": True,
            "page": type("PaginaFalsa", (), {"update": lambda self: None})(),
        },
    )()
    panel = PanelAsignacionesCajas(interfaz)
    panel.establecer_productos(
        (ProductoRemitoEtiquetable(0, "SKU-001", "Proteína Vainilla", 10),)
    )

    boton_agregar = panel.lista_cajas.controls[0].content.controls[0].controls[1]
    boton_agregar.on_click(None)
    primera = panel._filas_por_caja[0][0]
    primera["producto"].value = "0"
    primera["cantidad"].value = "3"
    primera["lote"].value = "LOTE-A"
    primera["vencimiento"].value = "31/01/2025"
    primera["producto"].on_select(None)

    panel.lista_cajas.controls[0].content.controls[0].controls[1].on_click(None)
    segunda = panel._filas_por_caja[0][1]
    segunda["producto"].value = "0"
    segunda["cantidad"].value = "2"
    segunda["lote"].value = "LOTE-B"
    segunda["vencimiento"].value = "30/06/2027"
    segunda["producto"].on_select(None)

    opciones = segunda["producto"].options
    assert "quedan 7" in opciones[0].text
    asignaciones = panel.obtener_asignaciones()
    assert [(a.cantidad, a.lote) for a in asignaciones[0]] == [
        (3, "LOTE-A"),
        (2, "LOTE-B"),
    ]


def test_dialogo_completa_flujo_de_remito_a_etiqueta_trazable(
    tmp_path: Path, monkeypatch
) -> None:
    archivo = tmp_path / "remito.pdf"
    archivo.write_bytes(b"%PDF-1.4")
    documento = SimpleNamespace(
        numero_remito="R-200",
        cliente="Cliente Trazable",
        direccion="Calle 2",
        fecha_despacho="",
        items=[SimpleNamespace(codigo="SKU-2", descripcion="Producto Dos", cantidad=5)],
    )
    monkeypatch.setattr("src.ui.dialogs.etiquetas_remito.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr(
        "src.ui.dialogs.etiquetas_remito.parsear_comprobante_pedido",
        lambda *_args: documento,
    )

    class _FakePage:
        def __init__(self) -> None:
            self.dialogos: list[ft.AlertDialog] = []

        def show_dialog(self, dlg: ft.AlertDialog) -> None:
            self.dialogos.append(dlg)

        def pop_dialog(self) -> None:
            self.dialogos.pop()

        def update(self) -> None:
            pass

    page = _FakePage()
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    interfaz = MagicMock()
    interfaz.page = page
    interfaz.usuario_actual = User(1, "op_trazable", "operador", True)
    interfaz.order_store = order_store
    interfaz.menu = SimpleNamespace(
        carpeta_descuentos=tmp_path / "Descuentos",
        ruta_excel_base=tmp_path / "Productos.xlsx",
    )
    interfaz.modo_oscuro = True
    interfaz.texto = "#ffffff"
    interfaz.secundario = "#aaaaaa"
    interfaz.borde = "#333333"
    interfaz.ancho_adaptable = lambda ancho: ancho
    interfaz.boton_dialogo = lambda texto, fn: ft.TextButton(texto, on_click=fn)
    interfaz.abrir_informe = MagicMock()
    interfaz.subir_archivos_desde_pc = AsyncMock(return_value=[archivo])

    mostrar_dialogo_creador_etiquetas(interfaz)
    dialogo = page.dialogos[0]
    controles = dialogo.content.content.controls
    boton_archivo = controles[1].content.controls[1].controls[0]
    asyncio.run(boton_archivo.on_click(None))
    assert controles[0].value == "remito"
    assert controles[1].visible is True
    assert controles[3].value == "Cliente Trazable"

    panel_asignaciones = controles[10]
    boton_agregar = panel_asignaciones.content.controls[1].controls[0].content.controls[0].controls[1]
    boton_agregar.on_click(None)
    caja = panel_asignaciones.content.controls[1].controls[0]
    fila = caja.content.controls[1]
    fila_producto = fila.content.controls[0].controls[0]
    fila_cantidad = fila.content.controls[0].controls[1]
    fila_lote = fila.content.controls[1].controls[0]
    fila_vencimiento = fila.content.controls[1].controls[1]
    fila_producto.value = "0"
    fila_cantidad.value = "2"
    fila_lote.value = "L-22"
    fila_vencimiento.value = "30/11/2028"

    dialogo.actions[2].on_click(None)

    assert page.dialogos == []
    ruta_pdf = interfaz.abrir_informe.call_args.kwargs["ruta_especifica"]
    texto = "\n".join(p.extract_text() or "" for p in PdfReader(str(ruta_pdf)).pages)
    assert "2x Producto Dos [SKU-2]" in texto
    assert "L-22" in texto
    assert "30/11/2028" in texto
    assert order_store.listar_pedidos_pendientes_cierre() == []
    assert any(e.accion == "CREAR_ETIQUETA_MANUAL" for e in order_store.listar_auditoria(limit=5))


def test_dialogo_no_emite_etiquetas_si_no_se_cargo_el_remito(tmp_path: Path) -> None:
    class _FakePage:
        def __init__(self) -> None:
            self.dialogos: list[ft.AlertDialog] = []

        def show_dialog(self, dlg: ft.AlertDialog) -> None:
            self.dialogos.append(dlg)

        def pop_dialog(self) -> None:
            self.dialogos.pop()

        def update(self) -> None:
            pass

    page = _FakePage()
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    interfaz = MagicMock()
    interfaz.page = page
    interfaz.usuario_actual = User(1, "op_trazable", "operador", True)
    interfaz.order_store = order_store
    interfaz.menu = SimpleNamespace(
        carpeta_descuentos=tmp_path / "Descuentos",
        ruta_excel_base=tmp_path / "Productos.xlsx",
    )
    interfaz.modo_oscuro = True
    interfaz.texto = "#ffffff"
    interfaz.secundario = "#aaaaaa"
    interfaz.borde = "#333333"
    interfaz.ancho_adaptable = lambda ancho: ancho
    interfaz.boton_dialogo = lambda texto, fn: ft.TextButton(texto, on_click=fn)
    interfaz.abrir_informe = MagicMock()

    mostrar_dialogo_creador_etiquetas(interfaz)
    dialogo = page.dialogos[0]
    controles = dialogo.content.content.controls
    controles[0].value = "remito"
    controles[0].on_select(None)

    dialogo.actions[2].on_click(None)

    assert page.dialogos == [dialogo]
    assert "Adjunta un remito legible" in controles[11].value
    interfaz.abrir_informe.assert_not_called()
    assert order_store.listar_pedidos_pendientes_cierre() == []
    assert order_store.listar_auditoria(limit=5) == []


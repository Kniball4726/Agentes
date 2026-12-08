"""Pruebas unitarias e integración para Feature 009: Alta guiada de productos nuevos desde remito."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import flet as ft
import openpyxl
import pytest

from src.auth import User
from src.core.exceptions import InvalidRoleError
from src.inventory import (
    SolicitudProductoRemito,
    StockManager,
    detectar_productos_no_catalogados,
    procesar_alta_productos_desde_remito,
)
from src.orders import OrderStore
from src.parsers.remito_parser import ItemRemito, ResultadoRemito
from src.ui.dialogs.dlg_remito_alta_productos import mostrar_dialogo_alta_productos_remito


def _crear_entorno_catalogo(tmp_path: Path, productos: list[tuple[str, str, int]]) -> tuple[StockManager, OrderStore, Path]:
    """Crea un entorno aislado con Productos.xlsx + productos.sqlite3 + pedidos.sqlite3."""
    desc_dir = tmp_path / "Descuentos"
    data_dir = tmp_path / "data"
    desc_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)
    excel_path = desc_dir / "Productos.xlsx"

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Stock"
    ws.append(["Codigo", "Productos", "Descuento"])
    ws.append([])
    ws.append(["Codigo", "Productos / Descripción", "Stock Inicial", "Descuento", "Stock Final"])
    for cod, nom, stk in productos:
        ws.append([int(cod) if cod.isdigit() else cod, nom, stk, None, stk])
    wb.save(excel_path)
    wb.close()

    sm = StockManager(
        ruta_excel_base=excel_path,
        ruta_base_datos=data_dir / "productos.sqlite3",
    )
    order_store = OrderStore(data_dir / "pedidos.sqlite3")
    return sm, order_store, excel_path


def _crear_remito_falso(items: list[tuple[str, str, int]], numero: str = "0001-00001234") -> ResultadoRemito:
    return ResultadoRemito(
        archivo="remito_test.pdf",
        numero_remito=numero,
        fecha="08/12/2026",
        cliente="DISTRIBUIDORA TEST",
        articulos_declarados=sum(c for _, _, c in items),
        articulos_extraidos=sum(c for _, _, c in items),
        verificacion_ok=True,
        items=[ItemRemito(codigo=cod, descripcion=desc, cantidad=cant, origen_remito=numero) for cod, desc, cant in items],
    )


def test_escenario_1_y_8_deteccion_alta_en_posicion_auditoria_y_descuento(tmp_path: Path) -> None:
    """Escenarios 1 y 8 (RF-01, RF-03, RF-04, RF-08): alta en posición exacta, auditoría, notif admin y uso inmediato."""
    sm, order_store, _ = _crear_entorno_catalogo(
        tmp_path,
        [("100", "Proteina Base", 20), ("200", "Creatina Pura", 15), ("300", "Aminoacidos", 10)],
    )
    remito = _crear_remito_falso(
        [("100", "Proteina Base", 2), ("150", "Pre-Entreno Nuevo", 4), ("9902", "Barra Proteica", 5)],
        numero="0001-00009001",
    )

    detectados = detectar_productos_no_catalogados(remito, sm.product_store)
    assert [d.codigo for d in detectados] == ["150", "9902"]
    assert all(d.estado == "nuevo" for d in detectados)

    res = procesar_alta_productos_desde_remito(
        solicitudes=[
            SolicitudProductoRemito(
                codigo="150",
                nombre="Pre-Entreno Nuevo",
                stock_inicial=10,
                estado="nuevo",
                codigo_referencia="100",
            ),
            SolicitudProductoRemito(
                codigo="9902",
                nombre="Barra Proteica",
                stock_inicial=0,
                estado="nuevo",
                codigo_referencia="200",
            ),
        ],
        rol_usuario="operador",
        usuario="operario_test",
        remito_origen="0001-00009001",
        stock_manager=sm,
        order_store=order_store,
    )

    assert res.creados == ["150", "9902"]
    assert res.reactivados == []
    assert res.ya_existentes == []

    # Verificar orden exacto en catálogo: 100 -> 150 -> 200 -> 9902 -> 300
    orden_codigos = [str(r["code"]) for r in sm.product_store.list_catalog_rows(include_inactive=False)]
    assert orden_codigos == ["100", "150", "200", "9902", "300"]

    # Verificar stocks iniciales y disponibilidad inmediata para el descuento del pedido
    assert sm.catalogo["150"][2] == 10
    assert sm.catalogo["9902"][2] == 0

    # Verificar auditoría forense y notificación administrativa
    aud = order_store.listar_auditoria(limit=10)
    acciones = [e.accion for e in aud]
    assert acciones.count("ALTA_PRODUCTO_REMITO") == 2

    notifs = sm.product_store.list_admin_notifications(limit=10)
    assert len(notifs) == 1
    assert notifs[0]["notification_type"] == "alta_producto_remito"
    assert "0001-00009001" in notifs[0]["title"]
    assert "150" in notifs[0]["details"]
    assert "9902" in notifs[0]["details"]


def test_escenario_3_consolidacion_duplicados_y_concurrencia(tmp_path: Path) -> None:
    """Escenario 3 (RF-06): consolida repetidos en el remito y evita error si otro usuario ya creó el código."""
    sm, order_store, _ = _crear_entorno_catalogo(tmp_path, [("100", "Producto Base", 10)])
    remito = _crear_remito_falso([("9950.0", "Producto Repetido", 3), ("9950", "", 4)])

    detectados = detectar_productos_no_catalogados(remito, sm.product_store)
    assert len(detectados) == 1
    assert detectados[0].codigo == "9950"
    assert detectados[0].cantidad_remito == 7
    assert detectados[0].descripcion_remito == "Producto Repetido"

    # Simular que otro usuario creó 9950 con stock 50 antes de que el operario confirmara
    sm.product_store.add_product_after(code="9950", name="Creado por Admin", reference_code="100", stock=50)

    res = procesar_alta_productos_desde_remito(
        solicitudes=[
            SolicitudProductoRemito(
                codigo="9950",
                nombre="Producto Repetido",
                stock_inicial=0,
                estado="nuevo",
                codigo_referencia="100",
            )
        ],
        rol_usuario="operador",
        usuario="operario_1",
        remito_origen="REM-DUP",
        stock_manager=sm,
        order_store=order_store,
    )

    assert res.creados == []
    assert res.ya_existentes == ["9950"]
    # No debe haber pisado nombre ni stock existente
    prod_db = sm.product_store.get_product("9950")
    assert prod_db is not None
    assert prod_db["name"] == "Creado por Admin"
    assert int(prod_db["stock"]) == 50


@pytest.mark.parametrize("rol_bloqueado", ["master", "picker", "despachador", "consulta", ""])
def test_escenario_4_sod_rechaza_roles_no_autorizados(tmp_path: Path, rol_bloqueado: str) -> None:
    """Escenario 4 (RF-09): la capa de dominio bloquea cualquier rol fuera de operador/administrador."""
    sm, order_store, _ = _crear_entorno_catalogo(tmp_path, [("100", "Base", 5)])

    with pytest.raises(InvalidRoleError):
        procesar_alta_productos_desde_remito(
            solicitudes=[
                SolicitudProductoRemito(
                    codigo="9999",
                    nombre="No Autorizado",
                    stock_inicial=0,
                    estado="nuevo",
                    codigo_referencia="100",
                )
            ],
            rol_usuario=rol_bloqueado,
            usuario="intruso",
            remito_origen="REM-SOD",
            stock_manager=sm,
            order_store=order_store,
        )

    assert sm.product_store.get_product("9999") is None


def test_escenario_5_aislamiento_prod_vs_qa(tmp_path: Path) -> None:
    """Escenario 5 (RF-04): alta en QA no muta la base ni planilla de Producción."""
    sm_prod, _, _ = _crear_entorno_catalogo(tmp_path / "prod_env", [("100", "Prod Item", 20)])
    sm_qa, order_qa, _ = _crear_entorno_catalogo(tmp_path / "qa_env", [("100", "QA Item", 5)])

    res = procesar_alta_productos_desde_remito(
        solicitudes=[
            SolicitudProductoRemito(
                codigo="9988",
                nombre="Solo QA",
                stock_inicial=3,
                estado="nuevo",
                codigo_referencia="100",
            )
        ],
        rol_usuario="operador",
        usuario="operador_qa",
        remito_origen="REM-QA",
        stock_manager=sm_qa,
        order_store=order_qa,
    )

    assert res.creados == ["9988"]
    assert sm_qa.product_store.get_product("9988") is not None
    assert sm_prod.product_store.get_product("9988") is None


def test_escenario_6_validacion_y_sanitizacion_anti_formulas(tmp_path: Path) -> None:
    """Escenario 6 (RF-03): bloquea nombre vacío o stock negativo y sanitiza prefijos de fórmula."""
    sm, order_store, _ = _crear_entorno_catalogo(tmp_path, [("100", "Base", 10)])

    with pytest.raises(ValueError, match="descripción"):
        procesar_alta_productos_desde_remito(
            solicitudes=[SolicitudProductoRemito("9100", "   ", 0, "nuevo", "100")],
            rol_usuario="operador",
            usuario="op1",
            remito_origen="REM-VAL",
            stock_manager=sm,
            order_store=order_store,
        )

    with pytest.raises(ValueError, match="negativo"):
        procesar_alta_productos_desde_remito(
            solicitudes=[SolicitudProductoRemito("9100", "Valido", -3, "nuevo", "100")],
            rol_usuario="operador",
            usuario="op1",
            remito_origen="REM-VAL",
            stock_manager=sm,
            order_store=order_store,
        )

    res = procesar_alta_productos_desde_remito(
        solicitudes=[SolicitudProductoRemito("9101", "=SUM(A1:A9)\nMalicioso", 0, "nuevo", "100")],
        rol_usuario="operador",
        usuario="op1",
        remito_origen="REM-SAN",
        stock_manager=sm,
        order_store=order_store,
    )
    assert res.creados == ["9101"]
    prod = sm.product_store.get_product("9101")
    assert prod is not None
    assert not str(prod["name"]).startswith("=")
    assert "\n" not in str(prod["name"])


def test_escenario_7_deteccion_y_reactivacion_producto_inactivo(tmp_path: Path) -> None:
    """Escenario 7 (RF-07, RF-08): detecta inactivo con stock previo, reactiva, audita y notifica al admin."""
    sm, order_store, _ = _crear_entorno_catalogo(tmp_path, [("8801", "Producto Pausado", 4), ("100", "Activo", 10)])
    sm.cambiar_estado_producto("8801", False)

    remito = _crear_remito_falso([("8801", "Producto Pausado", 2)], numero="0001-00008801")
    detectados = detectar_productos_no_catalogados(remito, sm.product_store)

    assert len(detectados) == 1
    assert detectados[0].estado == "inactivo"
    assert detectados[0].stock_actual == 4

    res = procesar_alta_productos_desde_remito(
        solicitudes=[
            SolicitudProductoRemito(
                codigo="8801",
                nombre="Producto Pausado",
                stock_inicial=12,
                estado="inactivo",
            )
        ],
        rol_usuario="operador",
        usuario="operario_react",
        remito_origen="0001-00008801",
        stock_manager=sm,
        order_store=order_store,
    )

    assert res.reactivados == ["8801"]
    prod = sm.product_store.get_product("8801")
    assert prod is not None
    assert int(prod["active"]) == 1
    assert int(prod["stock"]) == 12

    aud = order_store.listar_auditoria(limit=5)
    assert any(e.accion == "REACTIVACION_PRODUCTO_REMITO" for e in aud)
    notifs = sm.product_store.list_admin_notifications(limit=5)
    assert len(notifs) == 1
    assert "8801" in notifs[0]["details"]


def test_fallback_catalogo_vacio_y_excel_vacio(tmp_path: Path) -> None:
    """Si Productos.xlsx está vacío (0 filas) pero SQLite tiene referencia, inserta en SQLite y exporta a Excel."""
    sm, order_store, excel_path = _crear_entorno_catalogo(tmp_path, [("100", "Base", 10)])
    # Simular Productos.xlsx vacío (solo encabezados)
    wb_vacio = openpyxl.Workbook()
    ws = wb_vacio.active
    ws.title = "Stock"
    ws.append(["CÓDIGO", "PRODUCTOS", "STOCK"])
    wb_vacio.save(excel_path)
    wb_vacio.close()

    res = procesar_alta_productos_desde_remito(
        solicitudes=[SolicitudProductoRemito("105", "Nuevo con Excel vacio", 7, "nuevo", "100")],
        rol_usuario="operador",
        usuario="op_excel",
        remito_origen="REM-EXCEL",
        stock_manager=sm,
        order_store=order_store,
    )
    assert res.creados == ["105"]
    assert sm.product_store.get_product("105") is not None


def test_alta_en_catalogo_completamente_vacio_sin_referencia(tmp_path: Path) -> None:
    """Caso borde: cuando el catálogo SQLite está vacío, permite alta inicial sin producto de referencia."""
    sm, order_store, _ = _crear_entorno_catalogo(tmp_path, [])
    res = procesar_alta_productos_desde_remito(
        solicitudes=[SolicitudProductoRemito("5001", "Primer Producto", 15, "nuevo", "")],
        rol_usuario="operador",
        usuario="op_vacio",
        remito_origen="REM-INIT",
        stock_manager=sm,
        order_store=order_store,
    )
    assert res.creados == ["5001"]
    assert sm.catalogo["5001"][2] == 15


def test_escenario_2_modal_ui_seleccion_parcial_y_omision(tmp_path: Path) -> None:
    """Escenario 2 (RF-02, RF-05): el modal permite seleccionar parcialmente, omitir y no rompe el diálogo base."""
    sm, order_store, _ = _crear_entorno_catalogo(tmp_path, [("100", "Base", 10)])
    remito = _crear_remito_falso([("9901", "Nuevo Uno", 2), ("9902", "Nuevo Dos", 3)])
    detectados = detectar_productos_no_catalogados(remito, sm.product_store)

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
    # Simular que el modal de "Cargar Pedido" ya está abierto debajo
    page.show_dialog(ft.AlertDialog(title=ft.Text("Cargar y Armar Pedido")))

    interfaz = MagicMock()
    interfaz.page = page
    interfaz.usuario_actual = User(1, "operario_ui", "operador", True)
    interfaz.order_store = order_store
    interfaz.modo_oscuro = True
    interfaz.texto = "#ffffff"
    interfaz.secundario = "#aaaaaa"
    interfaz.borde = "#333333"
    interfaz.ancho_adaptable = lambda n: n
    interfaz.boton_dialogo = lambda txt, fn: ft.TextButton(txt, on_click=fn)

    # 1) Probar omisión: cierra solo el modal de alta y mantiene el de Cargar Pedido intacto
    mostrar_dialogo_alta_productos_remito(
        interfaz,
        detectados=detectados,
        remito_origen="REM-UI",
        stock_manager=sm,
    )
    assert len(page.dialogos) == 2
    dlg_alta = page.dialogos[-1]
    btn_omitir = dlg_alta.actions[0]
    btn_omitir.on_click(None)
    assert len(page.dialogos) == 1
    assert sm.product_store.get_product("9901") is None

    # 2) Probar selección parcial: solo marcar 9901 debajo de 100 y desmarcar 9902
    resultados_cb = []
    mostrar_dialogo_alta_productos_remito(
        interfaz,
        detectados=detectados,
        remito_origen="REM-UI-2",
        stock_manager=sm,
        on_completado=resultados_cb.append,
    )
    dlg_alta_2 = page.dialogos[-1]
    tarjetas_col = dlg_alta_2.content.content.controls[1]
    assert len(tarjetas_col.controls) == 2

    # Tarjeta 1 (9901): elegir referencia "100"
    t1_controls = tarjetas_col.controls[0].content.controls
    bloque_ref_t1 = t1_controls[2]
    input_ref_t1 = bloque_ref_t1.controls[0]
    input_ref_t1.value = "100"
    input_ref_t1.on_change(None)

    # Tarjeta 2 (9902): desmarcar checkbox
    t2_chk = tarjetas_col.controls[1].content.controls[0].controls[0]
    t2_chk.value = False

    btn_confirmar = dlg_alta_2.actions[1]
    btn_confirmar.on_click(None)

    assert len(page.dialogos) == 1
    assert len(resultados_cb) == 1
    assert resultados_cb[0].creados == ["9901"]
    assert sm.product_store.get_product("9901") is not None
    assert sm.product_store.get_product("9902") is None

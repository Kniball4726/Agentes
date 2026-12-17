"""Pruebas integrales de la Feature 023: Selección de productos y cantidades al cargar un remito."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import flet as ft
import pytest

from src.core.exceptions import OrderValidationError
from src.core.order_partial_tx import ejecutar_armado_parcial_y_backorder_atomico
from src.core.remito_descuento_seleccion import (
    DecisionLineaRemito,
    construir_lineas_seleccionables_remito,
    filtrar_reporte_descuento_por_seleccion,
    formatear_detalle_auditoria_seleccion,
    sanitizar_observacion_seleccion,
    validar_rol_seleccion_descuento_remito,
    validar_y_aplicar_seleccion_remito,
)
from src.core.stock_order_tx import (
    detectar_conflictos_stock_y_reservas,
    ejecutar_descuento_y_registro_atomico,
    ejecutar_reserva_y_registro_atomico,
)
from src.orders import OrderStore
from src.parsers.remito_parser import ItemRemito, ResultadoRemito
from src.products import ProductStore
from src.stock.models import RegistroDescuento, ReporteStock
from src.ui.dialogs.pedidos_crear import mostrar_dialogo_crear_pedido
from src.ui.dialogs.pedidos_crear_modales import (
    construir_kwargs_agente_comprobante,
    resolver_tipo_archivo_comprobante,
)
from src.ui.dialogs.pedidos_crear_productos import (
    ENV_UI_SELECCION_PRODUCTOS_REMITO,
    SelectorProductosRemito,
)
from src.ui.help.catalog_entries import FICHAS_AYUDA_BOTONES


@dataclass
class _FakeUser:
    username: str
    role: str
    nombre_identificador: str = "Operario Test"


class _FakePage:
    def __init__(self) -> None:
        self.width = 1280
        self.height = 800
        self.dialogs_shown: list[Any] = []
        self.update_calls = 0

    def show_dialog(self, dlg: Any) -> None:
        self.dialogs_shown.append(dlg)

    def pop_dialog(self) -> None:
        if self.dialogs_shown:
            self.dialogs_shown.pop()

    def update(self) -> None:
        self.update_calls += 1


class _StockManagerSQLiteFake:
    """StockManager liviano respaldado por ProductStore real en `tmp_path`."""

    def __init__(self, product_store: ProductStore) -> None:
        self.product_store = product_store
        self.catalogo: dict[str, tuple[int, str, int]] = {}
        self.recargar_catalogo()

    def recargar_catalogo(self) -> None:
        self.catalogo.clear()
        for idx, row in enumerate(self.product_store.list_products(solo_activos=True), start=3):
            self.catalogo[str(row["code"])] = (idx, str(row["name"]), int(row["stock"]))

    def actualizar_stock_base(
        self,
        descuentos: list[RegistroDescuento],
        sincronizar_excel: bool = False,
        nombre_archivo: str = "Descuento",
        usuario: str = "sistema",
    ) -> int:
        actualizaciones = {d.codigo: int(d.stock_nuevo) for d in descuentos if not d.es_nuevo_agregado}
        if not actualizaciones:
            return 0
        self.product_store.update_stocks(actualizaciones)
        self.recargar_catalogo()
        return len(actualizaciones)

    def registrar_ingreso_fabrica(self, devoluciones: dict[str, int], sobrescribir: bool = False) -> None:
        nuevos: dict[str, int] = {}
        for cod, cant in devoluciones.items():
            prod = self.product_store.get_product(cod)
            if prod is not None:
                nuevos[cod] = int(cant) if sobrescribir else int(prod["stock"]) + int(cant)
        if nuevos:
            self.product_store.update_stocks(nuevos)
            self.recargar_catalogo()


def _construir_reporte_fake(stock_mgr: _StockManagerSQLiteFake, items: list[tuple[str, int]]) -> Any:
    descuentos: list[RegistroDescuento] = []
    for idx, (cod, cant) in enumerate(items, start=4):
        _, nom, stk_ant = stock_mgr.catalogo[cod]
        descuentos.append(
            RegistroDescuento(
                codigo=cod,
                nombre_producto=nom,
                fila_excel=idx,
                stock_anterior=stk_ant,
                cantidad_descontada=cant,
                stock_nuevo=stk_ant - cant,
            )
        )
    return SimpleNamespace(
        total_documentos=1,
        documentos_verificados=[],
        items_consolidados={},
        duplicados_detectados=[],
        reporte_stock=ReporteStock(descuentos_aplicados=descuentos, archivo_guardado="Pedido_test.xls"),
    )


def _crear_entorno_stores(tmp_path: Path) -> tuple[OrderStore, ProductStore, _StockManagerSQLiteFake]:
    order_store = OrderStore(tmp_path / "pedidos.sqlite3")
    product_store = ProductStore(tmp_path / "productos.sqlite3")
    product_store.add_product_at_end("A01", "Producto A", 20)
    product_store.add_product_at_end("B02", "Producto B", 15)
    product_store.add_product_at_end("C03", "Producto C", 10)
    sm = _StockManagerSQLiteFake(product_store)
    return order_store, product_store, sm


def _crear_interfaz_ui(
    order_store: OrderStore,
    sm: _StockManagerSQLiteFake,
    *,
    role: str = "operador",
    movil: bool = False,
) -> SimpleNamespace:
    page = _FakePage()
    notificaciones: list[str] = []
    return SimpleNamespace(
        page=page,
        order_store=order_store,
        product_store=sm.product_store,
        usuario_actual=_FakeUser(username="oper1", role=role, nombre_identificador="Operario Uno"),
        modo_oscuro=False,
        borde="#cccccc",
        fondo="#ffffff",
        fondo_acento="#f2f2f2",
        texto="#111111",
        secundario="#666666",
        es_pantalla_movil=movil,
        menu=SimpleNamespace(ruta_excel_base=Path("Productos.xlsx"), carpeta_descuentos=Path("Descuentos")),
        _deps=SimpleNamespace(stock_manager_factory=lambda **_kw: sm),
        notificaciones=notificaciones,
        notificar=lambda msg, *_a, **_kw: notificaciones.append(str(msg)),
        boton_dialogo=lambda texto, on_click: ft.TextButton(texto, on_click=on_click),
        ancho_adaptable=lambda ancho: ancho,
    )


def _crear_doc_remito(
    items: list[tuple[str, str, int]],
    *,
    remito: str = "R-0001",
    sin_coincidencia: list[tuple[str, str]] | None = None,
) -> ResultadoRemito:
    item_objs = [ItemRemito(codigo=c, descripcion=d, cantidad=q, origen_remito=remito) for c, d, q in items]
    total = sum(q for _, _, q in items)
    return ResultadoRemito(
        archivo=f"{remito}.pdf",
        numero_remito=remito,
        fecha="17/12/2026",
        cliente="Cliente Demo",
        articulos_declarados=total,
        articulos_extraidos=total,
        verificacion_ok=True,
        items=item_objs,
        descripciones_sin_coincidencia=list(sin_coincidencia or []),
    )


# =============================================================================
# ESCENARIO 1 · Carga por defecto sin cambios + consolidación de repetidos
# =============================================================================


def test_escenario_1_carga_completa_por_defecto_y_consolidacion_repetidos(tmp_path: Path) -> None:
    order_store, product_store, sm = _crear_entorno_stores(tmp_path)
    doc = _crear_doc_remito(
        [
            ("A01", "Producto A", 6),
            ("A01", "Producto A", 4),  # repetido -> consolida a 10
            ("B02", "Producto B", 5),
            ("C03", "Producto C", 2),
        ],
        remito="R-1001",
    )

    catalogadas, no_catalogadas = construir_lineas_seleccionables_remito(doc, sm)
    assert not no_catalogadas
    assert [(ln.codigo, ln.cantidad_remito) for ln in catalogadas] == [("A01", 10), ("B02", 5), ("C03", 2)]

    seleccion, resumen = validar_y_aplicar_seleccion_remito(catalogadas, None)
    assert seleccion == {"A01": 10, "B02": 5, "C03": 2}
    assert resumen.tiene_ajustes is False
    assert resumen.total_unidades_descontar == 17
    assert formatear_detalle_auditoria_seleccion("R-1001", resumen) == ""

    res = ejecutar_descuento_y_registro_atomico(
        order_store=order_store,
        stock_mgr_factory=lambda: (sm, _construir_reporte_fake(sm, [("A01", 10), ("B02", 5), ("C03", 2)])),
        tx_id="TX-1001",
        remito="R-1001",
        num_ped="1",
        cli="Cliente Demo",
        bultos_val=2,
        log="Transporte",
        f_retiro="17/12/2026",
        armador_nom="Operario Uno",
        es_agregado=False,
        tipo_archivo="pdf",
        nombre_archivo="R-1001.pdf",
        archivo_descuento="",
        hash_comprobante="hash-1001",
        seleccion_cantidades=seleccion,
        resumen_seleccion=resumen,
        rol="operador",
    )
    assert res is not None
    _, _, _, pedido = res
    assert product_store.get_product("A01")["stock"] == 10
    assert product_store.get_product("B02")["stock"] == 10
    assert product_store.get_product("C03")["stock"] == 8
    assert order_store.obtener_items_pedido(pedido.id) == [
        ("A01", "Producto A", 10),
        ("B02", "Producto B", 5),
        ("C03", "Producto C", 2),
    ]
    eventos = order_store.listar_eventos_pedido(pedido.id)
    assert not any(ev["tipo_evento"] == "SELECCION_PARCIAL_REMITO" for ev in eventos)


# =============================================================================
# ESCENARIO 2 Y 3 · Exclusión + reducción + auditoría + Desarmar + Cierre + Picking
# =============================================================================


def test_escenario_2_y_3_seleccion_parcial_auditoria_desarmar_y_cierre(tmp_path: Path) -> None:
    order_store, product_store, sm = _crear_entorno_stores(tmp_path)
    doc = _crear_doc_remito(
        [("A01", "Producto A", 10), ("B02", "Producto B", 5), ("C03", "Producto C", 4)],
        remito="R-2002",
    )
    catalogadas, _ = construir_lineas_seleccionables_remito(doc, sm)
    decisiones = [
        DecisionLineaRemito(codigo="A01", seleccionado=True, cantidad_descontar=6),
        DecisionLineaRemito(codigo="B02", seleccionado=False, cantidad_descontar=0),
        DecisionLineaRemito(codigo="C03", seleccionado=True, cantidad_descontar=4),
    ]
    seleccion, resumen = validar_y_aplicar_seleccion_remito(
        catalogadas,
        decisiones,
        observacion="=Sin stock físico en estantería",
    )
    assert seleccion == {"A01": 6, "C03": 4}
    assert resumen.tiene_ajustes is True
    assert resumen.lineas_seleccionadas == 2
    assert resumen.total_lineas_catalogadas == 3
    assert resumen.total_unidades_descontar == 10
    assert resumen.total_unidades_remito == 19
    assert resumen.observacion.startswith("'=Sin stock")

    res = ejecutar_descuento_y_registro_atomico(
        order_store=order_store,
        stock_mgr_factory=lambda: (sm, _construir_reporte_fake(sm, [("A01", 10), ("B02", 5), ("C03", 4)])),
        tx_id="TX-2002",
        remito="R-2002",
        num_ped="2",
        cli="Cliente Demo",
        bultos_val=1,
        log="Transporte",
        f_retiro="",
        armador_nom="Operario Uno",
        es_agregado=False,
        tipo_archivo="pdf",
        nombre_archivo="R-2002.pdf",
        archivo_descuento="",
        hash_comprobante="hash-2002",
        seleccion_cantidades=seleccion,
        resumen_seleccion=resumen,
        rol="operador",
    )
    assert res is not None
    _, _, _, pedido = res

    # Stock: A01 bajó 6 (20->14), B02 intacto (15), C03 bajó 4 (10->6)
    assert product_store.get_product("A01")["stock"] == 14
    assert product_store.get_product("B02")["stock"] == 15
    assert product_store.get_product("C03")["stock"] == 6

    # Pedido, Cierre de Jornada y Picking reflejan exactamente las unidades descontadas
    assert order_store.obtener_items_pedido(pedido.id) == [("A01", "Producto A", 6), ("C03", "Producto C", 4)]
    assert order_store.obtener_items_pendientes_picking(pedido.id) == [("A01", "Producto A", 6), ("C03", "Producto C", 4)]
    pend_cierre = [(c, q) for c, _, q, _ in order_store.obtener_items_pendientes_cierre()]
    assert pend_cierre == [("A01", 6), ("C03", 4)]
    assert "parcial de 19 u. remito" in pedido.resumen_items

    # Auditoría y evento en línea de tiempo
    eventos = order_store.listar_eventos_pedido(pedido.id)
    ev_parcial = [ev for ev in eventos if ev["tipo_evento"] == "SELECCION_PARCIAL_REMITO"]
    assert len(ev_parcial) == 1
    assert "B02" in ev_parcial[0]["motivo"]
    assert "A01" in ev_parcial[0]["motivo"]
    assert "10->6" in ev_parcial[0]["motivo"]
    assert "5->0" in ev_parcial[0]["motivo"]

    audits = order_store.listar_auditoria(filtro_accion="SELECCION_PARCIAL_REMITO")
    assert len(audits) == 1
    assert "R-2002" in audits[0].detalle

    # Escenario 3: Restitución exacta al Desarmar (devuelve 6 de A01 y 4 de C03, 0 de B02)
    items_desarmar = order_store.obtener_items_pedido(pedido.id)
    devoluciones = {cod: cant for cod, _, cant in items_desarmar}
    sm.registrar_ingreso_fabrica(devoluciones, sobrescribir=False)
    assert product_store.get_product("A01")["stock"] == 20
    assert product_store.get_product("B02")["stock"] == 15
    assert product_store.get_product("C03")["stock"] == 10


# =============================================================================
# ESCENARIO 4 Y 5 · Validación de cantidades inválidas, selección vacía y 0 = omitido
# =============================================================================


def test_escenario_4_y_5_validaciones_rango_cero_y_seleccion_vacia(tmp_path: Path) -> None:
    _, _, sm = _crear_entorno_stores(tmp_path)
    doc = _crear_doc_remito([("A01", "Producto A", 5), ("B02", "Producto B", 3)], remito="R-4004")
    catalogadas, _ = construir_lineas_seleccionables_remito(doc, sm)

    # Mayor al remito -> error
    with pytest.raises(OrderValidationError):
        validar_y_aplicar_seleccion_remito(
            catalogadas,
            [DecisionLineaRemito("A01", True, 8), DecisionLineaRemito("B02", True, 3)],
        )

    # Negativo -> error
    with pytest.raises(OrderValidationError):
        validar_y_aplicar_seleccion_remito(
            catalogadas,
            [DecisionLineaRemito("A01", True, -1), DecisionLineaRemito("B02", True, 3)],
        )

    # Booleano -> error
    with pytest.raises(OrderValidationError):
        validar_y_aplicar_seleccion_remito(
            catalogadas,
            [DecisionLineaRemito("A01", True, True), DecisionLineaRemito("B02", True, 3)],  # type: ignore[arg-type]
        )

    # Todos desmarcados -> error selección vacía
    with pytest.raises(OrderValidationError):
        validar_y_aplicar_seleccion_remito(
            catalogadas,
            [DecisionLineaRemito("A01", False, 0), DecisionLineaRemito("B02", False, 0)],
        )

    # Escenario 5: cantidad 0 equivale a omitir
    seleccion, resumen = validar_y_aplicar_seleccion_remito(
        catalogadas,
        [DecisionLineaRemito("A01", True, 5), DecisionLineaRemito("B02", True, 0)],
    )
    assert seleccion == {"A01": 5}
    assert resumen.tiene_ajustes is True
    assert len(resumen.ajustes) == 1
    assert resumen.ajustes[0].codigo == "B02"
    assert resumen.ajustes[0].tipo == "omitido"


# =============================================================================
# ESCENARIO 6 · Coherencia con alerta preventiva de quiebre
# =============================================================================


def test_escenario_6_sin_falsa_alerta_quiebre_al_excluir_o_reducir(tmp_path: Path) -> None:
    _, product_store, sm = _crear_entorno_stores(tmp_path)
    product_store.update_stocks({"B02": 0})
    sm.recargar_catalogo()

    rep_completo = _construir_reporte_fake(sm, [("A01", 4), ("B02", 2)])
    # Sin filtrar, B02 dispara quiebre físico
    conflictos_full = detectar_conflictos_stock_y_reservas(
        rep_completo.reporte_stock.descuentos_aplicados,
        product_store,
    )
    assert any(c["codigo"] == "B02" for c in conflictos_full)

    # Al excluir B02, el reporte filtrado NO dispara alerta de quiebre
    rep_filtrado = filtrar_reporte_descuento_por_seleccion(rep_completo, {"A01": 4})
    conflictos_filtrado = detectar_conflictos_stock_y_reservas(
        rep_filtrado.reporte_stock.descuentos_aplicados,
        product_store,
    )
    assert conflictos_filtrado == []
    # El reporte original no fue mutado
    assert len(rep_completo.reporte_stock.descuentos_aplicados) == 2


# =============================================================================
# ESCENARIO 7 · Compatibilidad con "Solo reservar stock" y "Armado parcial + Backorder"
# =============================================================================


def test_escenario_7_solo_reservar_y_armado_parcial_con_seleccion(tmp_path: Path) -> None:
    order_store, product_store, sm = _crear_entorno_stores(tmp_path)
    doc = _crear_doc_remito([("A01", "Producto A", 10), ("B02", "Producto B", 6)], remito="R-7001")
    catalogadas, _ = construir_lineas_seleccionables_remito(doc, sm)
    sel, res_sel = validar_y_aplicar_seleccion_remito(
        catalogadas,
        [DecisionLineaRemito("A01", True, 7), DecisionLineaRemito("B02", False, 0)],
    )

    # 1. Solo reservar stock
    out_res = ejecutar_reserva_y_registro_atomico(
        order_store=order_store,
        stock_mgr_factory=lambda: (sm, _construir_reporte_fake(sm, [("A01", 10), ("B02", 6)])),
        tx_id="TX-RES-7001",
        remito="R-7001",
        num_ped="7",
        cli="Cliente Reserva",
        bultos_val=1,
        log="Transporte",
        f_retiro="",
        armador_nom="Operario Uno",
        es_agregado=False,
        tipo_archivo="pdf",
        nombre_archivo="R-7001.pdf",
        hash_comprobante="hash-res-7001",
        seleccion_cantidades=sel,
        resumen_seleccion=res_sel,
        rol="operador",
    )
    assert out_res is not None
    _, _, _, ped_res, info_res = out_res
    assert info_res["total_unidades_reservadas"] == 7
    # Stock físico intacto; reserva activa solo para A01=7, B02=0
    assert product_store.get_product("A01")["stock"] == 20
    mapa_res = product_store.obtener_mapa_reservas_activas(["A01", "B02"])
    assert mapa_res.get("A01", 0) == 7
    assert mapa_res.get("B02", 0) == 0
    assert any(ev["tipo_evento"] == "SELECCION_PARCIAL_REMITO" for ev in order_store.listar_eventos_pedido(ped_res.id))

    # 2. Armado parcial + Backorder sobre selección (C03 tiene stock 10; remito pide 15, operador selecciona 12)
    doc_p = _crear_doc_remito([("C03", "Producto C", 15), ("B02", "Producto B", 4)], remito="R-7002")
    cat_p, _ = construir_lineas_seleccionables_remito(doc_p, sm)
    sel_p, res_p = validar_y_aplicar_seleccion_remito(
        cat_p,
        [DecisionLineaRemito("C03", True, 12), DecisionLineaRemito("B02", False, 0)],
    )
    out_par = ejecutar_armado_parcial_y_backorder_atomico(
        order_store=order_store,
        stock_mgr_factory=lambda: (sm, _construir_reporte_fake(sm, [("C03", 15), ("B02", 4)])),
        tx_id="TX-PAR-7002",
        remito="R-7002",
        num_ped="8",
        cli="Cliente Parcial",
        bultos_val=1,
        log="Transporte",
        f_retiro="",
        armador_nom="Operario Uno",
        es_agregado=False,
        tipo_archivo="pdf",
        nombre_archivo="R-7002.pdf",
        hash_comprobante="hash-par-7002",
        seleccion_cantidades=sel_p,
        resumen_seleccion=res_p,
        rol="operador",
    )
    assert out_par is not None
    assert out_par["total_disponible"] == 10
    assert out_par["total_faltante"] == 2  # 12 seleccionadas - 10 disponibles (B02 excluido no genera backorder)
    assert product_store.get_product("B02")["stock"] == 15


# =============================================================================
# ESCENARIO 8 Y 9 · UI SelectorProductosRemito: defaults, 0=omitido, alta SKU, reemplazo y kill switch
# =============================================================================


def test_escenario_8_y_9_ui_selector_alta_sku_reemplazo_y_kill_switch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    order_store, product_store, sm = _crear_entorno_stores(tmp_path)
    interfaz = _crear_interfaz_ui(order_store, sm)
    selector = SelectorProductosRemito(interfaz)

    # Doc con 1 catalogado y 1 nuevo fuera de catálogo
    doc1 = _crear_doc_remito([("A01", "Producto A", 5), ("Z99", "Producto Nuevo Z", 3)], remito="R-8001")
    selector.cargar_desde_documento(doc1, sm)

    assert selector.contenedor.visible is True
    assert len(selector.filas_estado) == 1
    assert len(selector.lineas_no_catalogadas) == 1
    assert selector.txt_no_catalogados.visible is True
    assert selector.filas_estado[0]["checkbox"].value is True
    assert selector.filas_estado[0]["txt_cantidad"].value == "5"

    # Escenario 8: tras dar de alta Z99 en catálogo, recargar muestra ambos seleccionados por defecto
    product_store.add_product_at_end("Z99", "Producto Nuevo Z", 12)
    sm.recargar_catalogo()
    selector.cargar_desde_documento(doc1, sm)
    assert len(selector.filas_estado) == 2
    assert selector.txt_no_catalogados.visible is False
    assert [(f["linea"].codigo, f["checkbox"].value, f["txt_cantidad"].value) for f in selector.filas_estado] == [
        ("A01", True, "5"),
        ("Z99", True, "3"),
    ]

    # Ingresar 0 en Z99 equivale a omitirlo y muestra campo de observación
    selector.filas_estado[1]["txt_cantidad"].value = "0"
    selector._al_escribir_cantidad(selector.filas_estado[1])
    assert selector.filas_estado[1]["checkbox"].value is False
    assert selector.input_observacion.visible is True
    sel_ui, res_ui = selector.obtener_seleccion_validada() or ({}, None)
    assert sel_ui == {"A01": 5}
    assert res_ui is not None and res_ui.tiene_ajustes is True

    # Botón Restablecer vuelve al 100% del remito
    selector.restablecer_original()
    assert selector.filas_estado[1]["checkbox"].value is True
    assert selector.filas_estado[1]["txt_cantidad"].value == "3"
    assert selector.input_observacion.visible is False

    # Cantidad mayor al remito bloquea validación
    selector.filas_estado[0]["txt_cantidad"].value = "9"
    with pytest.raises(OrderValidationError):
        selector.obtener_seleccion_validada()

    # Escenario 9: reemplazar archivo reinicia todo seleccionado por defecto
    doc2 = _crear_doc_remito([("B02", "Producto B", 4)], remito="R-9002")
    selector.cargar_desde_documento(doc2, sm)
    assert len(selector.filas_estado) == 1
    assert selector.filas_estado[0]["linea"].codigo == "B02"
    assert selector.filas_estado[0]["checkbox"].value is True
    assert selector.filas_estado[0]["txt_cantidad"].value == "4"

    # Limpiar (cancelar / duplicado) oculta sin mutar stock
    selector.limpiar()
    assert selector.contenedor.visible is False
    assert product_store.get_product("A01")["stock"] == 20

    # Kill switch = 0 desactiva el selector y devuelve None (flujo legado)
    monkeypatch.setenv(ENV_UI_SELECCION_PRODUCTOS_REMITO, "0")
    selector_off = SelectorProductosRemito(interfaz)
    selector_off.cargar_desde_documento(doc2, sm)
    assert selector_off.contenedor.visible is False
    assert selector_off.obtener_seleccion_validada() is None


# =============================================================================
# ESCENARIO 10 · Control de acceso SoD, rollback compensatorio, DOCX y ayuda
# =============================================================================


@pytest.mark.parametrize("rol_invalido", ["master", "administrador", "picker", "despachador", "consulta", ""])
def test_escenario_10_sod_rechaza_roles_no_operador(tmp_path: Path, rol_invalido: str) -> None:
    order_store, product_store, sm = _crear_entorno_stores(tmp_path)

    with pytest.raises(OrderValidationError):
        validar_rol_seleccion_descuento_remito(rol_invalido)

    with pytest.raises(OrderValidationError):
        ejecutar_descuento_y_registro_atomico(
            order_store=order_store,
            stock_mgr_factory=lambda: (sm, _construir_reporte_fake(sm, [("A01", 2)])),
            tx_id=f"TX-SOD-{rol_invalido}",
            remito=f"R-SOD-{rol_invalido or 'anon'}",
            num_ped="",
            cli="Cliente",
            bultos_val=1,
            log="Transporte",
            f_retiro="",
            armador_nom="Usuario",
            es_agregado=False,
            tipo_archivo="pdf",
            nombre_archivo="r.pdf",
            archivo_descuento="",
            hash_comprobante="",
            seleccion_cantidades={"A01": 2},
            rol=rol_invalido,
        )
    assert product_store.get_product("A01")["stock"] == 20

    # UI también rechaza el diálogo para roles distintos de operador
    interfaz_no_op = _crear_interfaz_ui(order_store, sm, role=rol_invalido or "consulta")
    mostrar_dialogo_crear_pedido(interfaz_no_op)
    assert interfaz_no_op.page.dialogs_shown == []
    assert interfaz_no_op.notificaciones


def test_rollback_compensatorio_devuelve_solo_lo_seleccionado(tmp_path: Path) -> None:
    order_store, product_store, sm = _crear_entorno_stores(tmp_path)

    class _FailingOrderStore:
        def existe_nota_pedido(self, _nota: str) -> bool:
            return False

        def registrar_pedido(self, **_kwargs: Any) -> Any:
            raise RuntimeError("Fallo simulado de persistencia")

    with pytest.raises(RuntimeError, match="Fallo simulado"):
        ejecutar_descuento_y_registro_atomico(
            order_store=_FailingOrderStore(),
            stock_mgr_factory=lambda: (sm, _construir_reporte_fake(sm, [("A01", 10), ("B02", 5)])),
            tx_id="TX-RB-1",
            remito="R-RB-1",
            num_ped="",
            cli="Cliente",
            bultos_val=1,
            log="Transporte",
            f_retiro="",
            armador_nom="Operario Uno",
            es_agregado=False,
            tipo_archivo="pdf",
            nombre_archivo="r.pdf",
            archivo_descuento="",
            hash_comprobante="",
            seleccion_cantidades={"A01": 4},
            rol="operador",
        )
    # Solo se descontaron 4 de A01 y se compensaron exactamente 4; B02 nunca fue tocado
    assert product_store.get_product("A01")["stock"] == 20
    assert product_store.get_product("B02")["stock"] == 15
    assert order_store.existe_nota_pedido("R-RB-1") is False


def test_soporte_docx_sanitizacion_y_ficha_ayuda() -> None:
    assert resolver_tipo_archivo_comprobante(Path("remito.pdf")) == "pdf"
    assert resolver_tipo_archivo_comprobante(Path("ml.docx")) == "docx"
    assert resolver_tipo_archivo_comprobante(Path("canje.xlsx")) == "excel"
    assert construir_kwargs_agente_comprobante("docx", Path("ml.docx")) == {"rutas_mercado_libre": [Path("ml.docx")]}
    assert sanitizar_observacion_seleccion("  +CMD('x')\n\t ok  ").startswith("'+CMD('x') ok")

    ficha_cargar = next(f for f in FICHAS_AYUDA_BOTONES if f.id_boton == "cargar_pedido")
    assert "Productos a descontar" in " ".join(ficha_cargar.pasos)

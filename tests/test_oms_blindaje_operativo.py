"""Pruebas de Feature 011: Blindaje Operativo OMS (FIFO unificado, Picking parcial y QR por Envío)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from src.core.backorder_allocator import asignar_backorders_fifo_por_ingreso
from src.labels import SolicitudEtiquetaManual, construir_payload_qr_manual, generar_etiquetas_manuales_pdf
from src.orders import OrderStore
from src.orders.dispatch_qr import extraer_datos_qr_despacho
from src.orders.picking_wave import consolidar_ola_picking
from src.orders.schema import ORDERS_SCHEMA_VERSION
from src.products import ProductStore


def _crear_stores(tmp_path: Path) -> tuple[OrderStore, ProductStore]:
    orders = OrderStore(tmp_path / "pedidos.sqlite3")
    products = ProductStore(tmp_path / "productos.sqlite3")
    products.import_template_once([(1, "SKU-A", "Producto A", 10), (2, "SKU-B", "Producto B", 0)])
    return orders, products


def _crear_pedido_base(orders: OrderStore, nota: str, items: list[tuple[str, str, int]], bultos: int = 1):
    return orders.registrar_pedido(
        nota_pedido=nota,
        numero_pedido=nota,
        cliente="Cliente Demo",
        bultos=bultos,
        logistica="Domicilio",
        armador="Armador 1",
        tipo_archivo="pdf",
        nombre_archivo=f"{nota}.pdf",
        articulos_descontados=sum(c for _, _, c in items),
        resumen_items=", ".join(f"{c}x{q}" for c, _, q in items),
        items=items,
    )


def test_rf02_fifo_encola_compensacion_si_falla_reserva_y_reintenta(tmp_path: Path) -> None:
    orders, products = _crear_stores(tmp_path)
    ped = _crear_pedido_base(orders, "R-FIFO-1", [("SKU-B", "Producto B", 4)])
    lineas = orders.obtener_lineas_pedido(ped.id)
    orders.registrar_backorder(ped.id, lineas[0]["id"], 4, prioridad="alta", usuario="op")

    class _ProductStoreFallo:
        def obtener_resumen_stock_disponible(self, _sku: str) -> dict[str, int]:
            return {"stock_disponible": 4}

        def reservar_stock(self, *_args, **_kwargs) -> dict[str, object]:
            raise RuntimeError("SQLite productos bloqueado")

    res = asignar_backorders_fifo_por_ingreso(
        order_store=orders,
        items_ingresados={"SKU-B": 4},
        product_store=_ProductStoreFallo(),
        usuario="admin",
        rol="administrador",
        notificar_chat=False,
    )
    assert res["total_unidades_asignadas"] == 4
    assert res["compensaciones_encoladas"] == 1

    pendientes = orders.listar_compensaciones_pendientes(estado="pendiente")
    assert len(pendientes) == 1
    assert pendientes[0]["tipo_operacion"] == "RESERVA_FIFO_BACKORDER"
    assert pendientes[0]["items"] == {"SKU-B": 4}

    # Reintentar contra un ProductStore real con stock
    products.update_stocks({"SKU-B": 6})
    sm_fake = MagicMock(product_store=products)
    resuelta = orders.reintentar_compensacion_pendiente(pendientes[0]["id"], sm_fake, usuario="admin")
    assert resuelta["estado"] == "resuelta"


def test_rf01_rma_vendible_dispara_fifo_automatico(tmp_path: Path) -> None:
    orders, products = _crear_stores(tmp_path)
    # Pedido 1 despachado que luego vuelve en RMA vendible
    ped_rma = _crear_pedido_base(orders, "R-RMA-1", [("SKU-B", "Producto B", 5)])
    orders.actualizar_estado_despacho(ped_rma.id, "despachado", usuario="desp", rol="despachador")
    # Pedido 2 en backorder esperando SKU-B
    ped_bo = _crear_pedido_base(orders, "R-BO-1", [("SKU-B", "Producto B", 5)])
    ln_bo = orders.obtener_lineas_pedido(ped_bo.id)[0]
    orders.registrar_backorder(ped_bo.id, ln_bo["id"], 5, prioridad="urgente", usuario="op")

    ln_rma = orders.obtener_lineas_pedido(ped_rma.id)[0]
    res_rma = orders.registrar_inspeccion_rma(
        ped_rma.id,
        [{"pedido_item_id": ln_rma["id"], "cantidad_vendible": 5, "cantidad_cuarentena": 0, "cantidad_merma": 0}],
        motivo="Devolución cliente cerrada",
        usuario="admin",
        rol="administrador",
        product_store=products,
    )
    assert res_rma["total_vendible"] == 5
    assert res_rma["backorders_asignados"] == 5

    activos = orders.listar_backorders(solo_activos=True)
    assert activos == []
    envios_bo = orders.listar_envios_pedido(ped_bo.id)
    assert len(envios_bo) == 1
    assert envios_bo[0]["estado_envio"] == "pendiente"


def test_rf01_cancelacion_parcial_dispara_fifo_automatico(tmp_path: Path) -> None:
    orders, products = _crear_stores(tmp_path)
    ped_1 = _crear_pedido_base(orders, "R-CANC-1", [("SKU-B", "Producto B", 6)])
    ped_2 = _crear_pedido_base(orders, "R-BO-2", [("SKU-B", "Producto B", 3)])
    ln_bo = orders.obtener_lineas_pedido(ped_2.id)[0]
    orders.registrar_backorder(ped_2.id, ln_bo["id"], 3, usuario="op")

    ln_1 = orders.obtener_lineas_pedido(ped_1.id)[0]
    orders.cancelar_linea_pedido(
        ped_1.id,
        ln_1["id"],
        4,
        motivo="Cliente redujo cantidad",
        usuario="op",
        rol="operador",
        product_store=products,
    )
    assert orders.listar_backorders(solo_activos=True) == []
    assert len(orders.listar_envios_pedido(ped_2.id)) == 1


def test_rf03_ola_picking_excluye_despachado_y_cancelado(tmp_path: Path) -> None:
    orders, products = _crear_stores(tmp_path)
    ped = _crear_pedido_base(orders, "R-PICK-1", [("SKU-A", "Producto A", 10)])
    ln = orders.obtener_lineas_pedido(ped.id)[0]

    # Envío #1 (6 un.) ya despachado, Envío #2 (2 un.) pendiente, 2 un. canceladas
    env1 = orders.crear_envio_parcial(ped.id, [(ln["id"], 6)], usuario="op", rol="operador")
    orders.avanzar_estado_envio(env1["id"], "despachado", usuario="desp", rol="despachador")
    orders.cancelar_linea_pedido(ped.id, ln["id"], 2, motivo="Ajuste", usuario="op", rol="operador", product_store=products)
    orders.crear_envio_parcial(ped.id, [(ln["id"], 2)], usuario="op", rol="operador")

    pendientes = orders.obtener_items_pendientes_picking(ped.id)
    assert pendientes == [("SKU-A", "Producto A", 2)]

    ola = consolidar_ola_picking(orders, [ped], product_store=products)
    assert len(ola) == 1
    assert ola[0]["codigo"] == "SKU-A"
    assert ola[0]["total_unidades"] == 2


def test_rf04_qr_por_envio_parcial_y_etiqueta_manual(tmp_path: Path) -> None:
    assert ORDERS_SCHEMA_VERSION == 10
    datos_std = extraer_datos_qr_despacho("REMITO:R-900|BULTO:1/2")
    assert datos_std.get("envio_num") is None
    assert datos_std["bulto_num"] == 1

    datos_env = extraer_datos_qr_despacho("REMITO:R-900|ENVIO:2|CLIENTE:Demo|BULTO:1/2")
    assert datos_env["remito"] == "R-900"
    assert datos_env["envio_num"] == 2
    assert datos_env["bulto_num"] == 1
    assert datos_env["total_bultos"] == 2

    orders, _ = _crear_stores(tmp_path)
    ped = _crear_pedido_base(orders, "R-SPLIT-9", [("SKU-A", "Producto A", 10)], bultos=3)
    ln = orders.obtener_lineas_pedido(ped.id)[0]
    orders.crear_envio_parcial(ped.id, [(ln["id"], 6)], bultos=2, usuario="op", rol="operador")
    orders.crear_envio_parcial(ped.id, [(ln["id"], 4)], bultos=1, usuario="op", rol="operador")

    # Escanear Envío #1 (2 bultos)
    r1 = orders.registrar_escaneo_bulto_despacho("REMITO:R-SPLIT-9|ENVIO:1|BULTO:1/2", usuario="desp")
    assert r1["ok"] is True and r1["completado"] is False and r1["envio_num"] == 1
    # Duplicado
    r1_dup = orders.registrar_escaneo_bulto_despacho("REMITO:R-SPLIT-9|ENVIO:1|BULTO:1/2", usuario="desp")
    assert r1_dup["ok"] is False and r1_dup["duplicado"] is True
    # Segundo bulto completa Envío #1 -> pedido pasa a parcialmente_despachado
    r2 = orders.registrar_escaneo_bulto_despacho("REMITO:R-SPLIT-9|ENVIO:1|BULTO:2/2", usuario="desp")
    assert r2["ok"] is True and r2["completado"] is True
    assert r2["pedido"].estado_ciclo == "parcialmente_despachado"

    # Escanear Envío #2 (1 bulto) -> pedido pasa a despachado completo
    r3 = orders.registrar_escaneo_bulto_despacho("REMITO:R-SPLIT-9|ENVIO:2|BULTO:1/1", usuario="desp")
    assert r3["ok"] is True and r3["completado"] is True
    assert r3["pedido"].estado_ciclo == "despachado"

    # Etiqueta manual con numero_envio embebe ENVIO:2 en el QR y genera PDF
    sol = SolicitudEtiquetaManual(
        cliente="Cliente Demo",
        numero_remito="R-SPLIT-9",
        cantidad_bultos=2,
        contenidos_por_caja=("SKU-A x4", "SKU-A x2"),
        numero_envio=2,
        formato="a4",
    )
    payload = construir_payload_qr_manual(sol, 1)
    assert "ENVIO:2" in payload
    pdf_path = generar_etiquetas_manuales_pdf(
        sol, rol_usuario="operador", usuario="op", carpeta_destino=tmp_path, order_store=orders
    )
    assert pdf_path.exists() and pdf_path.stat().st_size > 1000

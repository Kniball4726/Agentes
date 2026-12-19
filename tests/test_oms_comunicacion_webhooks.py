"""Pruebas de Feature 013: Comunicación al Cliente en Hitos OMS y Webhooks de Ciclo de Vida."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from src.core.backorder_allocator import asignar_backorders_fifo_por_ingreso
from src.core.exceptions import InvalidRoleError
from src.orders import (
    OrderStore,
    construir_mensaje_cliente_oms,
    detectar_tipo_aviso_sugerido,
    registrar_notificacion_cliente_oms,
)
from src.products import ProductStore
from src.webhook_manager import EVENTOS_DISPONIBLES


def _crear_pedido(orders: OrderStore, nota: str, items: list[tuple[str, str, int]]):
    return orders.registrar_pedido(
        nota_pedido=nota,
        numero_pedido=nota,
        cliente="Cliente Norte",
        bultos=2,
        logistica="Comisionista",
        armador="Armador 1",
        tipo_archivo="pdf",
        nombre_archivo=f"{nota}.pdf",
        articulos_descontados=sum(c for _, _, c in items),
        resumen_items=", ".join(f"{c}x{q}" for c, _, q in items),
        items=items,
    )


def test_rf01_plantillas_aviso_cliente_split_backorder_y_whatsapp_url(tmp_path: Path) -> None:
    orders = OrderStore(tmp_path / "pedidos.sqlite3")
    ped = _crear_pedido(orders, "R-COM-1", [("SKU-1", "Prod 1", 6), ("SKU-2", "Prod 2", 4)])
    lineas = orders.obtener_lineas_pedido(ped.id)
    env1 = orders.crear_envio_parcial(ped.id, [(lineas[0]["id"], 6)], numero_guia="G-900", usuario="op", rol="operador")
    orders.avanzar_estado_envio(env1["id"], "despachado", usuario="desp", rol="despachador")
    orders.registrar_backorder(ped.id, lineas[1]["id"], 4, eta_estimada="2026-12-15", usuario="op")

    ped_actual = orders.obtener_pedido_por_id(ped.id)
    envios = orders.listar_envios_pedido(ped.id)
    bos = [b for b in orders.listar_backorders(solo_activos=True) if b["pedido_id"] == ped.id]

    assert detectar_tipo_aviso_sugerido(ped_actual, envios=envios, backorders=bos) == "despacho_parcial"

    msg = construir_mensaje_cliente_oms(ped_actual, envios=envios, backorders=bos, telefono="+54 9 11 5555-0000")
    assert msg["tipo_aviso"] == "despacho_parcial"
    assert "G-900" in msg["cuerpo"]
    assert "SKU-2" in msg["cuerpo"]
    assert "2026-12-15" in msg["cuerpo"]
    assert msg["whatsapp_url"].startswith("https://wa.me/5491155550000?text=")

    msg_bo = construir_mensaje_cliente_oms(ped_actual, tipo_aviso="backorder", backorders=bos)
    assert "backorder" in msg_bo["asunto"].lower()
    assert "SKU-2" in msg_bo["cuerpo"]

    msg_ent = construir_mensaje_cliente_oms(ped_actual, tipo_aviso="entrega")
    assert "ENTREGADO" in msg_ent["cuerpo"]


def test_rf02_registro_cliente_notificado_en_timeline_y_sod(tmp_path: Path) -> None:
    orders = OrderStore(tmp_path / "pedidos.sqlite3")
    ped = _crear_pedido(orders, "R-AUD-1", [("SKU-1", "Prod 1", 2)])

    with pytest.raises(InvalidRoleError):
        registrar_notificacion_cliente_oms(
            orders,
            ped.id,
            canal="whatsapp",
            tipo_aviso="backorder",
            usuario="lector",
            rol="consulta",
        )

    ev_id = registrar_notificacion_cliente_oms(
        orders,
        ped.id,
        canal="whatsapp",
        tipo_aviso="despacho_parcial",
        usuario="operario1",
        rol="operador",
        detalle="Aviso Envío #1",
    )
    assert ev_id > 0

    eventos = orders.listar_eventos_pedido(ped.id)
    assert any(e["tipo_evento"] == "CLIENTE_NOTIFICADO" and "WHATSAPP" in e["motivo"] for e in eventos)
    auditoria = orders.listar_auditoria(limit=20)
    assert any(a.accion == "CLIENTE_NOTIFICADO" for a in auditoria)


def test_rf03_webhooks_salientes_en_cuatro_eventos_oms(tmp_path: Path) -> None:
    for ev in ("ENVIO_PARCIAL_DESPACHADO", "BACKORDER_ASIGNADO", "PEDIDO_ENTREGADO", "RMA_REGISTRADO"):
        assert ev in EVENTOS_DISPONIBLES

    orders = OrderStore(tmp_path / "pedidos.sqlite3")
    products = ProductStore(tmp_path / "productos.sqlite3")
    products.import_template_once([(1, "SKU-W1", "Prod W1", 10)])

    emitidos: list[tuple[str, dict]] = []

    def _capturar(evento: str, datos: dict) -> None:
        emitidos.append((evento, datos))

    with patch("src.webhook_manager.despachar_evento_webhook", side_effect=_capturar):
        # 1) ENVIO_PARCIAL_DESPACHADO + 2) PEDIDO_ENTREGADO
        ped1 = _crear_pedido(orders, "R-WH-1", [("SKU-W1", "Prod W1", 4)])
        ln1 = orders.obtener_lineas_pedido(ped1.id)[0]
        env1 = orders.crear_envio_parcial(ped1.id, [(ln1["id"], 4)], usuario="op", rol="operador")
        orders.avanzar_estado_envio(env1["id"], "despachado", usuario="desp", rol="despachador")
        orders.avanzar_estado_envio(env1["id"], "entregado", usuario="desp", rol="despachador")

        # 3) BACKORDER_ASIGNADO
        ped2 = _crear_pedido(orders, "R-WH-2", [("SKU-W1", "Prod W1", 3)])
        ln2 = orders.obtener_lineas_pedido(ped2.id)[0]
        orders.registrar_backorder(ped2.id, ln2["id"], 3, usuario="op")
        asignar_backorders_fifo_por_ingreso(
            order_store=orders,
            items_ingresados={"SKU-W1": 3},
            product_store=products,
            usuario="admin",
            rol="administrador",
            notificar_chat=False,
        )

        # 4) RMA_REGISTRADO
        orders.registrar_inspeccion_rma(
            ped1.id,
            [{"pedido_item_id": ln1["id"], "cantidad_vendible": 2, "cantidad_cuarentena": 1, "cantidad_merma": 1}],
            motivo="Prueba webhook RMA",
            usuario="admin",
            rol="administrador",
            product_store=products,
        )

    nombres = [ev for ev, _ in emitidos]
    assert "ENVIO_PARCIAL_DESPACHADO" in nombres
    assert "PEDIDO_ENTREGADO" in nombres
    assert "BACKORDER_ASIGNADO" in nombres
    assert "RMA_REGISTRADO" in nombres

"""Pruebas de Feature 012: Inteligencia SLA (24h/48h, parcialmente_despachado, respaldo) y Reposición con Backorders."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import openpyxl

from src.alertas_canales import despachar_alertas_respaldo
from src.alertas_programadas import construir_resumen, enviar_resumen_ahora
from src.core.sqlite_utils import sqlite_connection
from src.inventory.manager import StockManager
from src.orders import OrderStore
from src.products import ProductStore
from src.stock.replenishment import enriquecer_analisis_con_backorders


def _crear_pedido(orders: OrderStore, nota: str, items: list[tuple[str, str, int]]):
    return orders.registrar_pedido(
        nota_pedido=nota,
        numero_pedido=nota,
        cliente="Cliente SLA",
        bultos=1,
        logistica="Comisionista",
        armador="Armador 1",
        tipo_archivo="pdf",
        nombre_archivo=f"{nota}.pdf",
        articulos_descontados=sum(c for _, _, c in items),
        resumen_items=", ".join(f"{c}x{q}" for c, _, q in items),
        items=items,
    )


def test_rf01_estancados_incluye_parcialmente_despachado_envios_y_niveles_24h_48h(tmp_path: Path) -> None:
    db_ped = tmp_path / "pedidos.sqlite3"
    orders = OrderStore(db_ped)

    p_alerta = _crear_pedido(orders, "R-PARC-30H", [("SKU-1", "Prod 1", 10)])
    ln = orders.obtener_lineas_pedido(p_alerta.id)[0]
    env1 = orders.crear_envio_parcial(p_alerta.id, [(ln["id"], 6)], usuario="op", rol="operador")
    orders.avanzar_estado_envio(env1["id"], "despachado", usuario="desp", rol="despachador")
    env2 = orders.crear_envio_parcial(p_alerta.id, [(ln["id"], 4)], estado_inicial="pendiente", usuario="op", rol="operador")

    p_crit = _crear_pedido(orders, "R-ARM-52H", [("SKU-1", "Prod 1", 2)])

    ahora = datetime(2026, 12, 8, 12, 0, 0)
    ts_30h = (ahora - timedelta(hours=30)).strftime("%Y-%m-%d %H:%M:%S")
    ts_52h = (ahora - timedelta(hours=52)).strftime("%Y-%m-%d %H:%M:%S")
    with sqlite_connection(db_ped) as conn, conn:
        conn.execute("UPDATE pedidos SET created_at = ? WHERE id = ?", (ts_30h, p_alerta.id))
        conn.execute("UPDATE pedido_envios SET created_at = ? WHERE id = ?", (ts_30h, env2["id"]))
        conn.execute("UPDATE pedidos SET created_at = ? WHERE id = ?", (ts_52h, p_crit.id))

    estancados = orders.listar_pedidos_estancados(horas_sla=24, ahora=ahora)
    por_nota = {e["nota_pedido"]: e for e in estancados}
    assert "R-PARC-30H" in por_nota
    assert por_nota["R-PARC-30H"]["estado_ciclo"] == "parcialmente_despachado"
    assert por_nota["R-PARC-30H"]["nivel_sla"] == "alerta"
    assert por_nota["R-ARM-52H"]["nivel_sla"] == "critico"

    envios_sla = orders.listar_envios_pendientes_estancados(horas_sla=24, ahora=ahora)
    assert len(envios_sla) == 1
    assert envios_sla[0]["nota_pedido"] == "R-PARC-30H"
    assert envios_sla[0]["numero_envio"] == 2
    assert envios_sla[0]["nivel_sla"] == "alerta"


def test_rf02_alertas_respaldo_chat_y_telegram_sin_smtp(tmp_path: Path) -> None:
    db_prod = tmp_path / "productos.sqlite3"
    db_ped = tmp_path / "pedidos.sqlite3"
    products = ProductStore(db_prod)
    products.import_template_once([(1, "SKU-CRIT", "Item Critico", 0)])
    orders = OrderStore(db_ped)

    asunto, cuerpo, total = construir_resumen(ruta_productos_db=db_prod, ruta_pedidos_db=db_ped)
    assert total >= 1
    assert "SKU-CRIT" in cuerpo

    enviados_tg: list[str] = []

    def _fake_tg(texto: str, **_kwargs):
        enviados_tg.append(texto)
        return True, "OK"

    res = despachar_alertas_respaldo(
        asunto=asunto,
        cuerpo=cuerpo,
        total_alertas=total,
        order_store=orders,
        cargar_tg_fn=lambda: {"activo": True, "bot_token": "123:ABC", "chat_id": "999"},
        enviar_tg_fn=_fake_tg,
    )
    assert res["chat_equipo"] is True
    assert res["telegram"] is True
    assert len(enviados_tg) == 1
    mensajes_chat = orders.listar_mensajes_chat("admin", limite=10)
    assert any(m.emisor == "Alertas SLA" for m in mensajes_chat)

    # Verificar fallback integrado en enviar_resumen_ahora cuando no hay destinatarios SMTP
    with (
        patch("src.alertas_programadas.obtener_config_email", return_value={"alertas": {"destinatarios": ""}}),
        patch("src.alertas_canales.cargar_config_telegram", return_value={"activo": False}),
    ):
        ok, msg = enviar_resumen_ahora(ruta_productos_db=db_prod, ruta_pedidos_db=db_ped)
    assert ok is True
    assert "Chat Equipo" in msg


def test_rf03_reposicion_fabrica_suma_demanda_backorders_y_preserva_columnas_1_a_7(tmp_path: Path) -> None:
    excel_path = tmp_path / "Productos.xlsx"
    db_prod = tmp_path / "productos.sqlite3"
    db_ped = tmp_path / "pedidos.sqlite3"

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["CÓDIGO", "PRODUCTOS", "STOCK"])
    ws.append([])
    ws.append(["X1", "Producto Con Backorder", 5])
    ws.append(["X2", "Producto Sano", 80])
    wb.save(excel_path)

    manager = StockManager(excel_path, ruta_base_datos=db_prod)
    # Ajustar mínimo/máximo de X1: stock=5 (no crítico aún con min=4), max=10
    with sqlite_connection(db_prod) as conn, conn:
        conn.execute("UPDATE products SET stock_minimo = 4, stock_maximo = 10 WHERE code = 'X1'")

    orders = OrderStore(db_ped)
    ped = _crear_pedido(orders, "R-BO-REP", [("X1", "Producto Con Backorder", 12)])
    ln = orders.obtener_lineas_pedido(ped.id)[0]
    orders.registrar_backorder(ped.id, ln["id"], 12, usuario="op")

    demanda = orders.obtener_demanda_backorders_por_sku()
    assert demanda == {"X1": 12}

    # Test directo de helper puro
    enriq = enriquecer_analisis_con_backorders(
        [],
        demanda,
        catalogo_completo=[
            {
                "code": "X1",
                "name": "Producto Con Backorder",
                "stock": 5,
                "stock_minimo": 4,
                "stock_maximo": 10,
                "cantidad_sugerida_pedir": 0,
                "estado_inventario": "OPTIMO",
            }
        ],
    )
    assert len(enriq) == 1
    assert enriq[0]["unidades_backorder"] == 12
    assert enriq[0]["cantidad_sugerida_pedir"] == 17  # 10 - (5 - 12) = 17
    assert enriq[0]["estado_inventario"] == "BACKORDER"

    # Test end-to-end Excel desde StockManager (autodetecta pedidos.sqlite3 hermano)
    out_xlsx = manager.generar_pedido_sugerido_fabrica(ruta_salida=tmp_path / "Sugerido_BO.xlsx", solo_criticos=True)
    assert out_xlsx.exists()
    wb_out = openpyxl.load_workbook(out_xlsx)
    ws_out = wb_out["Pedido a Fabrica"]
    headers_1_7 = [ws_out.cell(4, c).value for c in range(1, 8)]
    assert headers_1_7 == [
        "CÓDIGO",
        "PRODUCTO",
        "STOCK ACTUAL",
        "STOCK MÍNIMO",
        "STOCK MÁXIMO",
        "CANTIDAD SUGERIDA A PEDIR",
        "ESTADO",
    ]
    assert ws_out.cell(4, 8).value == "EN BACKORDER"
    assert ws_out.cell(5, 1).value == "X1"
    assert ws_out.cell(5, 6).value == 17
    assert ws_out.cell(5, 8).value == 12
    wb_out.close()

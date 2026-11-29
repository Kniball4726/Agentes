"""Operaciones asíncronas y lógica de control para el diálogo de Mercado Libre API."""

from __future__ import annotations

import threading
from typing import Any, Callable

import flet as ft

from ...integrations.mercado_libre_api import (
    consultar_ordenes_ml,
    descontar_orden_ml_api,
    guardar_config_mercadolibre,
    mapear_orden_ml_a_items,
    verificar_credenciales_ml,
)
from ..design import resolver_secreto


def probar_conexion_ml(
    interfaz: Any,
    test_cfg: dict[str, Any],
    texto_estado: ft.Text,
    colores: Any,
    input_seller_id: ft.TextField,
) -> None:
    """Valida las credenciales en la API oficial de Mercado Libre y actualiza la UI."""
    tok = test_cfg.get("access_token")
    if not tok:
        texto_estado.value = "⚠️ Debes ingresar un Access Token para probar la conexión."
        texto_estado.color = colores.advertencia
        interfaz.page.update()
        return

    texto_estado.value = "Comprobando conexión con Mercado Libre..."
    texto_estado.color = interfaz.secundario
    interfaz.page.update()

    ok, msg, data = verificar_credenciales_ml(test_cfg)
    if ok:
        texto_estado.value = f"✅ {msg}"
        texto_estado.color = colores.exito
        if data.get("id") and not input_seller_id.value:
            input_seller_id.value = str(data["id"])
    else:
        texto_estado.value = f"❌ {msg}"
        texto_estado.color = colores.error
    interfaz.page.update()


def guardar_config_ml(
    interfaz: Any,
    cfg_base: dict[str, Any],
    controles: dict[str, Any],
    secret_guardado: str,
    access_guardado: str,
    refresh_guardado: str,
) -> tuple[str, str, str]:
    """Guarda en disco la configuración de Mercado Libre y registra auditoría."""
    nuevo_secret = resolver_secreto(controles["client_secret"], cfg_base.get("client_secret", "") or secret_guardado)
    nuevo_access = resolver_secreto(controles["access_token"], cfg_base.get("access_token", "") or access_guardado)
    nuevo_refresh = resolver_secreto(controles["refresh_token"], cfg_base.get("refresh_token", "") or refresh_guardado)

    nueva_cfg = {
        "app_id": (controles["app_id"].value or "").strip(),
        "client_secret": nuevo_secret,
        "seller_id": (controles["seller_id"].value or "").strip(),
        "access_token": nuevo_access,
        "refresh_token": nuevo_refresh,
        "activo": bool(controles["switch_activo"].value),
        "filtro_estado": "paid",
        "horas_atras": 48,
        "auto_descontar": False,
        "ultima_sincronizacion": cfg_base.get("ultima_sincronizacion", ""),
    }
    guardar_config_mercadolibre(nueva_cfg)
    cfg_base.update(nueva_cfg)

    order_store = getattr(interfaz, "order_store", None)
    if order_store and hasattr(order_store, "registrar_auditoria"):
        usr_nom = getattr(getattr(interfaz, "usuario_actual", None), "username", "Master")
        order_store.registrar_auditoria(
            usr_nom,
            "CONFIG_MERCADOLIBRE_ACTUALIZADA",
            f"App ID: {nueva_cfg['app_id'] or 'N/A'} (activo={nueva_cfg['activo']})",
        )
    interfaz.notificar("Configuración de Mercado Libre API guardada correctamente.")
    return nuevo_secret, nuevo_access, nuevo_refresh


def iniciar_tarea_sincronizar_ml(
    interfaz: Any,
    cfg: dict[str, Any],
    ordenes_cargadas: list[dict[str, Any]],
    seleccionados: dict[str, bool],
    texto_resumen: ft.Text,
    on_renderizar: Callable[[], None],
) -> None:
    """Ejecuta en segundo plano la consulta a la API de órdenes y mapeo contra catálogo."""
    texto_resumen.value = "Consultando órdenes recientes en la API de Mercado Libre..."
    texto_resumen.color = interfaz.secundario
    interfaz.page.update()

    def tarea() -> None:
        ok, msg, ordenes_raw = consultar_ordenes_ml(cfg)
        if not ok:
            texto_resumen.value = f"❌ {msg}"
            texto_resumen.color = ft.Colors.RED_400
            interfaz.page.update()
            return

        from ...inventory import StockManager
        sm = StockManager(interfaz.menu.ruta_excel_base)

        ordenes_cargadas.clear()
        seleccionados.clear()

        nuevas_pendientes = 0
        for ord_data in ordenes_raw:
            mapeada = mapear_orden_ml_a_items(ord_data, sm.catalogo)
            ordenes_cargadas.append(mapeada)
            ref = mapeada["ref_pedido"]
            ya_descontado = interfaz.order_store.existe_nota_pedido(ref)
            if not ya_descontado:
                nuevas_pendientes += 1
                seleccionados[ref] = mapeada["stock_suficiente"]
            else:
                seleccionados[ref] = False

        texto_resumen.value = (
            f"✅ Se sincronizaron {len(ordenes_cargadas)} órdenes ({nuevas_pendientes} listas para descontar)."
        )
        texto_resumen.color = ft.Colors.GREEN_400
        on_renderizar()

    threading.Thread(target=tarea, daemon=True).start()


def iniciar_tarea_descuento_ml(
    interfaz: Any,
    ordenes_a_descontar: list[dict[str, Any]],
    on_terminado: Callable[[], None],
) -> None:
    """Aplica de forma atómica en background el descuento masivo de órdenes seleccionadas."""
    armador = interfaz.usuario_actual.nombre_identificador if interfaz.usuario_actual else "Operario"

    def tarea() -> None:
        from ...inventory import StockManager
        sm = StockManager(interfaz.menu.ruta_excel_base)

        exitos = 0
        errores = []
        total_unidades = 0

        for ord_info in ordenes_a_descontar:
            ok, msg = descontar_orden_ml_api(ord_info, sm, interfaz.order_store, armador=armador)
            if ok:
                exitos += 1
                total_unidades += ord_info["total_unidades"]
            else:
                errores.append(f"{ord_info['ref_pedido']}: {msg}")

        interfaz.actualizar_listas()
        if hasattr(interfaz, "actualizar_estado"):
            interfaz.actualizar_estado()

        on_terminado()
        resumen_msg = f"Se descontaron con éxito {exitos} órdenes de Mercado Libre ({total_unidades} un.)."
        if errores:
            resumen_msg += f" Hubo {len(errores)} con advertencias."
        interfaz.notificar(resumen_msg)

    threading.Thread(target=tarea, daemon=True).start()

"""Widget compacto de envíos parciales (Split Shipments) y cancelación por línea para detalle de pedido."""

from __future__ import annotations

from typing import Any

import flet as ft

from ...orders import Pedido
from ..theme import ROJO
from ._shared import resolve_stock_manager


def construir_bloque_envios_y_lineas(interfaz: Any, ped: Pedido) -> ft.Container:
    """Construye vista compacta de envíos parciales y acción de cancelación por línea (SoD)."""
    store = getattr(interfaz, "order_store", None)
    if store is None or not hasattr(store, "listar_envios_pedido"):
        return ft.Container()

    envios = store.listar_envios_pedido(ped.id)
    lineas = store.obtener_lineas_pedido(ped.id) if hasattr(store, "obtener_lineas_pedido") else []
    rol = interfaz.usuario_actual.role if getattr(interfaz, "usuario_actual", None) else "consulta"
    usuario = interfaz.usuario_actual.username if getattr(interfaz, "usuario_actual", None) else "Sistema"
    puede_cancelar = rol in ("operador", "administrador")
    puede_avisar = rol in ("administrador", "operador", "despachador")

    controles: list[ft.Control] = []
    if envios:
        controles.append(ft.Text("Envíos Parciales (Split Shipments):", weight=ft.FontWeight.BOLD, size=12, color=interfaz.texto))
        for env in envios:
            guia = f" · Guía: {env['numero_guia']}" if env["numero_guia"] else ""
            resumen_it = ", ".join(f"{it['codigo']} x{it['cantidad']}" for it in env["items"])
            demora_txt = ""
            if env.get("demora_motivo"):
                demora_txt = (
                    f"\n    Demora informada: {env['demora_motivo']} "
                    f"(nueva fecha {env.get('demora_estimada_at') or 'a confirmar'})"
                )
            otros_activos = any(
                otro is not env and otro.get("estado_envio") in ("pendiente", "armado")
                for otro in envios
            )
            parcial_txt = (
                " · entrega parcial (otros envíos activos)"
                if env["estado_envio"] == "despachado" and otros_activos
                else ""
            )
            fila_env_controles: list[ft.Control] = [
                ft.Text(
                    f"• Envío #{env['numero_envio']} [{env['estado_envio'].upper()}] · "
                    f"{env['bultos']} bulto(s){guia} ({resumen_it}){parcial_txt}{demora_txt}",
                    size=11,
                    color=interfaz.secundario,
                    expand=True,
                )
            ]
            if puede_cancelar and env["estado_envio"] != "cancelado":
                def _imprimir_etiqueta_envio(_e: Any, env_data: dict[str, Any] = env) -> None:
                    try:
                        from ...core.environment import get_data_dir
                        from ...labels import SolicitudEtiquetaManual, generar_etiquetas_manuales_pdf

                        detalle_caja = "\n".join(
                            f"{it['codigo']} x{it['cantidad']}" for it in env_data.get("items", [])
                        )
                        sol = SolicitudEtiquetaManual(
                            cliente=ped.cliente,
                            numero_remito=ped.nota_pedido,
                            cantidad_bultos=max(1, int(env_data.get("bultos", 1) or 1)),
                            contenidos_por_caja=(detalle_caja,),
                            logistica=str(env_data.get("logistica") or ped.logistica or ""),
                            fecha_retiro=str(getattr(ped, "fecha_retiro", "") or ""),
                            formato="a4",
                            numero_envio=int(env_data["numero_envio"]),
                        )
                        ruta_pdf = generar_etiquetas_manuales_pdf(
                            sol,
                            rol_usuario=rol,
                            usuario=usuario,
                            carpeta_destino=get_data_dir() / "rotulos",
                            order_store=store,
                        )
                        interfaz.notificar(f"Etiqueta QR Envío #{env_data['numero_envio']} generada: {ruta_pdf.name}")
                        if hasattr(interfaz, "abrir_archivo_o_descargar"):
                            interfaz.abrir_archivo_o_descargar(ruta_pdf)
                    except Exception as exc:
                        interfaz.notificar(f"Error al emitir etiqueta QR de envío: {exc}")

                fila_env_controles.append(
                    ft.TextButton(
                        "QR Envío",
                        icon=ft.Icons.QR_CODE_2,
                        on_click=_imprimir_etiqueta_envio,
                    )
                )
            if (
                puede_avisar
                and env["estado_envio"] == "despachado"
                and not env.get("entregado_at")
            ):
                def _recordar_entrega(_e: Any) -> None:
                    from .dlg_aviso_cliente_oms import mostrar_aviso_cliente_oms

                    mostrar_aviso_cliente_oms(interfaz, ped, tipo_inicial="recordatorio_entrega")

                fila_env_controles.append(
                    ft.TextButton(
                        "Recordar entrega",
                        icon=ft.Icons.MARK_CHAT_UNREAD,
                        on_click=_recordar_entrega,
                    )
                )
            controles.append(ft.Row(fila_env_controles, spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER))

    if puede_cancelar and lineas:
        lineas_cancelables = [
            ln
            for ln in lineas
            if (ln["cantidad_solicitada"] - ln["cantidad_despachada"] - ln["cantidad_cancelada"]) > 0
        ]
        if lineas_cancelables:
            def _abrir_cancelar_linea(_e: Any, linea: dict[str, Any]) -> None:
                max_c = linea["cantidad_solicitada"] - linea["cantidad_despachada"] - linea["cantidad_cancelada"]
                campo_cant = ft.TextField(label=f"Cantidad a cancelar (1..{max_c})", value=str(max_c), dense=True)
                campo_motivo = ft.TextField(label="Motivo obligatorio", dense=True)

                def _confirmar(_ev: Any) -> None:
                    try:
                        sm = resolve_stock_manager(interfaz)(interfaz.menu.ruta_excel_base)
                        store.cancelar_linea_pedido(
                            ped.id,
                            linea["id"],
                            int(campo_cant.value or 0),
                            motivo=campo_motivo.value or "",
                            usuario=usuario,
                            rol=rol,
                            stock_mgr=sm,
                            product_store=getattr(sm, "product_store", None),
                        )
                        interfaz.page.pop_dialog()
                        interfaz.notificar(f"Cancelación parcial registrada para SKU {linea['codigo']}.")
                    except Exception as exc:
                        interfaz.notificar(f"Error al cancelar línea: {exc}")

                dlg = ft.AlertDialog(
                    title=ft.Text(f"Cancelar línea · {linea['codigo']}"),
                    content=ft.Column([campo_cant, campo_motivo], tight=True, spacing=8),
                    actions=[
                        ft.TextButton("Volver", on_click=lambda _ev: interfaz.page.pop_dialog()),
                        ft.Button("Confirmar baja de línea", bgcolor=ROJO, color=ft.Colors.WHITE, on_click=_confirmar),
                    ],
                )
                interfaz.page.show_dialog(dlg)

            botones = [
                ft.OutlinedButton(
                    content=ft.Text(f"Cancelar {ln['codigo']}", size=10),
                    on_click=lambda _e, l_item=ln: _abrir_cancelar_linea(_e, l_item),
                )
                for ln in lineas_cancelables[:4]
            ]
            controles.append(ft.Row(botones, wrap=True, spacing=6, run_spacing=4))

    if not controles:
        return ft.Container()
    return ft.Container(
        bgcolor=interfaz.fondo if interfaz.modo_oscuro else ft.Colors.WHITE,
        border=ft.Border.all(1, interfaz.borde),
        border_radius=8,
        padding=8,
        content=ft.Column(controles, spacing=4),
    )


__all__ = ["construir_bloque_envios_y_lineas"]

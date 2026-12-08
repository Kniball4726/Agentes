"""Diálogo modular Flet: Creador de Etiquetas Manuales con contenido por caja y QR grande."""

from __future__ import annotations

from typing import Any, Literal

import flet as ft

from ...labels.manual_labels import (
    MAX_BULTOS_ETIQUETA_MANUAL,
    ROLES_AUTORIZADOS_ETIQUETAS_MANUALES,
    SolicitudEtiquetaManual,
    generar_etiquetas_manuales_pdf,
)
from ...orders import LOGISTICA_OPCIONES
from ..components.print_labels import imprimir_directo_spooler
from ..theme import ROJO
from ..user_preferences import obtener_preferencias_usuario
from .creador_etiquetas_componentes import (
    PanelContenidosCajas,
    buscar_datos_pedido_por_remito,
    construir_fila_bultos_etiqueta,
)
from .pedidos_crear_componentes import SelectorClientePedido, SelectorFechaRetiroPedido


def mostrar_dialogo_creador_etiquetas(interfaz: Any, _evento: Any = None) -> None:
    """Abre el módulo Creador de Etiquetas QR (exclusivo para administrador y operador)."""
    usuario_actual = getattr(interfaz, "usuario_actual", None)
    rol_actual = str(getattr(usuario_actual, "role", "") or "").strip().lower()
    if rol_actual not in ROLES_AUTORIZADOS_ETIQUETAS_MANUALES:
        interfaz.notificar("El Creador de Etiquetas QR es exclusivo de los roles Administrador y Operador.")
        return

    if hasattr(interfaz, "cerrar_drawer_si_movil"):
        interfaz.cerrar_drawer_si_movil()

    direccion_input = ft.TextField(
        label="Dirección / Localidad (opcional)",
        hint_text="Se autocompleta si el cliente tiene dirección registrada",
        dense=True,
        expand=True,
    )

    def _al_elegir_cliente(nombre_sel: str) -> None:
        for cli in selector_cliente.clientes_lista_obj:
            if str(cli.nombre).strip().lower() == nombre_sel.strip().lower() and cli.direccion:
                direccion_input.value = str(cli.direccion).strip()
                break

    selector_cliente = SelectorClientePedido(interfaz, on_cambio_callback=_al_elegir_cliente)
    selector_fecha = SelectorFechaRetiroPedido(interfaz)

    remito_input = ft.TextField(
        label="Número de Remito / Referencia *",
        hint_text="Ej: 0001-00045678",
        dense=True,
        expand=True,
    )
    selector_logistica = ft.Dropdown(
        label="Transporte / Logística (opcional)",
        hint_text="Seleccionar transporte...",
        value=None,
        options=[ft.DropdownOption(key=op, text=op) for op in LOGISTICA_OPCIONES],
        dense=True,
        expand=True,
    )

    panel_cajas = PanelContenidosCajas(interfaz, bultos_iniciales=1)
    bultos_input = ft.TextField(
        value="1",
        keyboard_type=ft.KeyboardType.NUMBER,
        text_align=ft.TextAlign.CENTER,
        width=70,
        dense=True,
    )
    mensaje_estado = ft.Text("", size=12, color=ft.Colors.RED_400)

    def _leer_bultos() -> int:
        try:
            return max(1, min(MAX_BULTOS_ETIQUETA_MANUAL, int(bultos_input.value or "1")))
        except ValueError:
            return 1

    def _ajustar_bultos(delta: int) -> None:
        nuevo = max(1, min(MAX_BULTOS_ETIQUETA_MANUAL, _leer_bultos() + delta))
        bultos_input.value = str(nuevo)
        panel_cajas.sincronizar_cantidad(nuevo, actualizar_ui=True)

    def _al_cambiar_bultos(_e: Any) -> None:
        raw = (bultos_input.value or "").strip()
        if not raw:
            return
        try:
            val = int(raw)
        except ValueError:
            return
        if 1 <= val <= MAX_BULTOS_ETIQUETA_MANUAL:
            panel_cajas.sincronizar_cantidad(val, actualizar_ui=True)

    bultos_input.on_change = _al_cambiar_bultos
    fila_bultos = construir_fila_bultos_etiqueta(interfaz, bultos_input, _ajustar_bultos)

    def _precargar_remito(_e: Any) -> None:
        datos = buscar_datos_pedido_por_remito(getattr(interfaz, "order_store", None), remito_input.value or "")
        if not datos:
            mensaje_estado.value = "No se encontró un pedido registrado con ese remito; podés completar los datos manualmente."
            mensaje_estado.color = ft.Colors.AMBER_400
            interfaz.page.update()
            return
        selector_cliente.value = datos["cliente"]
        if datos["direccion"]:
            direccion_input.value = datos["direccion"]
        bultos_input.value = str(datos["bultos"])
        panel_cajas.sincronizar_cantidad(datos["bultos"], actualizar_ui=False)
        if datos["logistica"] in LOGISTICA_OPCIONES:
            selector_logistica.value = datos["logistica"]
        if datos["fecha_retiro"]:
            selector_fecha.value = datos["fecha_retiro"]
        if datos["contenido_sugerido"]:
            panel_cajas.input_general.value = datos["contenido_sugerido"]
            panel_cajas.establecer_contenidos([datos["contenido_sugerido"]])
        mensaje_estado.value = f"✓ Datos precargados desde el pedido '{remito_input.value.strip()}'."
        mensaje_estado.color = ft.Colors.GREEN_400
        interfaz.page.update()

    fila_remito = ft.Row(
        [
            remito_input,
            ft.IconButton(
                icon=ft.Icons.SEARCH,
                tooltip="Buscar remito en pedidos para precargar cliente, bultos e ítems",
                icon_color=ROJO,
                on_click=_precargar_remito,
            ),
        ],
        spacing=4,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    def _emitir(formato: Literal["a4", "termica"]) -> None:
        mensaje_estado.value = ""
        cant = _leer_bultos()
        if len(panel_cajas.obtener_contenidos()) != cant:
            panel_cajas.sincronizar_cantidad(cant, actualizar_ui=False)

        solicitud = SolicitudEtiquetaManual(
            cliente=selector_cliente.value,
            direccion=(direccion_input.value or "").strip(),
            numero_remito=(remito_input.value or "").strip(),
            cantidad_bultos=cant,
            contenidos_por_caja=panel_cajas.obtener_contenidos(),
            logistica=str(selector_logistica.value or "").strip(),
            fecha_retiro=selector_fecha.value,
            formato=formato,
        )
        nom_usr = (
            getattr(usuario_actual, "nombre_identificador", None)
            or getattr(usuario_actual, "username", "Usuario")
        )
        carpeta_rotulos = interfaz.menu.carpeta_descuentos / "Rotulos"
        try:
            ruta_pdf = generar_etiquetas_manuales_pdf(
                solicitud,
                rol_usuario=rol_actual,
                usuario=str(nom_usr),
                carpeta_destino=carpeta_rotulos,
                order_store=getattr(interfaz, "order_store", None),
            )
        except Exception as exc:
            mensaje_estado.value = str(exc)
            mensaje_estado.color = ft.Colors.RED_400
            interfaz.page.update()
            return

        if formato == "termica":
            username = str(getattr(usuario_actual, "username", "") or "")
            prefs = obtener_preferencias_usuario(username) if username else {}
            impresora = str(prefs.get("impresora_termica", "") or "")
            if bool(prefs.get("impresion_directa", False)) and impresora:
                if imprimir_directo_spooler(ruta_pdf, impresora):
                    interfaz.page.pop_dialog()
                    interfaz.notificar(
                        f"✅ Etiqueta térmica QR enviada a '{impresora}' ({cant} caja(s)).",
                        color=ft.Colors.GREEN_700,
                    )
                    return

        interfaz.page.pop_dialog()
        if hasattr(interfaz, "abrir_informe"):
            interfaz.abrir_informe(ruta_especifica=ruta_pdf)
        interfaz.notificar(
            f"Etiquetas QR ({formato.upper()}) generadas para {cant} caja(s): {ruta_pdf.name}",
            color=ft.Colors.GREEN_700,
        )

    ancho_dlg = interfaz.ancho_adaptable(560) if hasattr(interfaz, "ancho_adaptable") else 560
    dlg = ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.QR_CODE_2, color=ROJO),
                ft.Text("Creador de Etiquetas QR", weight=ft.FontWeight.BOLD, size=17),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=ancho_dlg,
            content=ft.Column(
                [
                    fila_remito,
                    selector_cliente.input_cliente,
                    selector_cliente.sugerencias_lista,
                    direccion_input,
                    fila_bultos,
                    selector_logistica,
                    selector_fecha.fila_control,
                    panel_cajas.contenedor,
                    mensaje_estado,
                ],
                tight=True,
                spacing=10,
                scroll=ft.ScrollMode.AUTO,
            ),
        ),
        actions=[
            interfaz.boton_dialogo("Cancelar", lambda _e: interfaz.page.pop_dialog()),
            ft.Button(
                "Térmica 100×150",
                icon=ft.Icons.LABEL,
                bgcolor=ft.Colors.PURPLE_700,
                color=ft.Colors.WHITE,
                on_click=lambda _e: _emitir("termica"),
            ),
            ft.Button(
                "Generar PDF A4",
                icon=ft.Icons.PRINT,
                bgcolor=ROJO,
                color=ft.Colors.WHITE,
                on_click=lambda _e: _emitir("a4"),
            ),
        ],
    )
    interfaz.page.show_dialog(dlg)

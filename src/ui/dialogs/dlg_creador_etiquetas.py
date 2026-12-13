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
    construir_fila_bultos_etiqueta,
    precargar_datos_pedido_en_etiqueta,
)
from .etiquetas_asignaciones import PanelAsignacionesCajas
from .etiquetas_remito import CargadorRemitoEtiquetas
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
    if hasattr(interfaz, "_asegurar_file_picker"):
        interfaz._asegurar_file_picker()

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
    modo_carga = ft.Dropdown(
        label="Modo de etiquetado",
        value="manual",
        options=[
            ft.DropdownOption(key="manual", text="Descripción manual por caja"),
            ft.DropdownOption(key="remito", text="Asignar productos desde remito"),
        ],
        dense=True,
        on_select=lambda _e: _actualizar_modo(),
    )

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
    panel_asignaciones = PanelAsignacionesCajas(interfaz, bultos_iniciales=1)
    bultos_input = ft.TextField(
        value="1",
        keyboard_type=ft.KeyboardType.NUMBER,
        text_align=ft.TextAlign.CENTER,
        width=70,
        dense=True,
    )
    mensaje_estado = ft.Text("", size=12, color=ft.Colors.RED_400)

    def _al_cargar_remito(documento: Any, productos: tuple[Any, ...]) -> None:
        if getattr(documento, "numero_remito", None):
            remito_input.value = str(documento.numero_remito).strip()
        if getattr(documento, "cliente", None):
            selector_cliente.value = str(documento.cliente).strip()
        direccion = str(getattr(documento, "direccion", "") or "").strip()
        if direccion:
            direccion_input.value = direccion
        fecha_despacho = str(getattr(documento, "fecha_despacho", "") or "").strip()
        if fecha_despacho:
            selector_fecha.value = fecha_despacho
        panel_asignaciones.establecer_productos(productos)
        modo_carga.value = "remito"
        _actualizar_modo(actualizar_ui=False)

    cargador_remito = CargadorRemitoEtiquetas(interfaz, _al_cargar_remito)

    def _actualizar_modo(*, actualizar_ui: bool = True) -> None:
        es_remito = modo_carga.value == "remito"
        cargador_remito.contenedor.visible = es_remito
        btn_buscar_remito.visible = not es_remito
        panel_asignaciones.contenedor.visible = es_remito
        panel_cajas.contenedor.visible = not es_remito
        if actualizar_ui and getattr(interfaz, "page", None):
            interfaz.page.update()

    def _leer_bultos() -> int:
        try:
            return max(1, min(MAX_BULTOS_ETIQUETA_MANUAL, int(bultos_input.value or "1")))
        except ValueError:
            return 1

    def _ajustar_bultos(delta: int) -> None:
        nuevo = max(1, min(MAX_BULTOS_ETIQUETA_MANUAL, _leer_bultos() + delta))
        bultos_input.value = str(nuevo)
        panel_cajas.sincronizar_cantidad(nuevo, actualizar_ui=False)
        panel_asignaciones.sincronizar_cantidad(nuevo, actualizar_ui=False)
        if getattr(interfaz, "page", None):
            interfaz.page.update()

    def _al_cambiar_bultos(_e: Any) -> None:
        raw = (bultos_input.value or "").strip()
        if not raw:
            return
        try:
            val = int(raw)
        except ValueError:
            return
        if 1 <= val <= MAX_BULTOS_ETIQUETA_MANUAL:
            panel_cajas.sincronizar_cantidad(val, actualizar_ui=False)
            panel_asignaciones.sincronizar_cantidad(val, actualizar_ui=False)
            if getattr(interfaz, "page", None):
                interfaz.page.update()

    bultos_input.on_change = _al_cambiar_bultos
    fila_bultos = construir_fila_bultos_etiqueta(interfaz, bultos_input, _ajustar_bultos)

    btn_buscar_remito = ft.IconButton(
        icon=ft.Icons.SEARCH,
        tooltip="Buscar remito en pedidos para precargar datos",
        icon_color=ROJO,
        on_click=lambda _e: precargar_datos_pedido_en_etiqueta(
            interfaz,
            remito_input.value or "",
            selector_cliente,
            direccion_input,
            bultos_input,
            selector_logistica,
            selector_fecha,
            panel_cajas,
            mensaje_estado,
        ),
    )
    fila_remito = ft.Row(
        [
            remito_input,
            btn_buscar_remito,
        ],
        spacing=4,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    _actualizar_modo(actualizar_ui=False)

    def _emitir(formato: Literal["a4", "termica"]) -> None:
        mensaje_estado.value = ""
        cant = _leer_bultos()
        nom_usr = (
            getattr(usuario_actual, "nombre_identificador", None)
            or getattr(usuario_actual, "username", "Usuario")
        )
        carpeta_rotulos = interfaz.menu.carpeta_descuentos / "Rotulos"
        try:
            if modo_carga.value == "remito":
                if not cargador_remito.documento or not cargador_remito.productos:
                    raise ValueError("Adjunta un remito legible antes de asignar productos.")
                asignaciones = panel_asignaciones.obtener_asignaciones()
                productos_remito = cargador_remito.productos
                contenidos = ()
            else:
                if len(panel_cajas.obtener_contenidos()) != cant:
                    panel_cajas.sincronizar_cantidad(cant, actualizar_ui=False)
                asignaciones = ()
                productos_remito = ()
                contenidos = panel_cajas.obtener_contenidos()

            solicitud = SolicitudEtiquetaManual(
                cliente=selector_cliente.value,
                direccion=(direccion_input.value or "").strip(),
                numero_remito=(remito_input.value or "").strip(),
                cantidad_bultos=cant,
                contenidos_por_caja=contenidos,
                logistica=str(selector_logistica.value or "").strip(),
                fecha_retiro=selector_fecha.value,
                formato=formato,
                productos_remito=productos_remito,
                asignaciones_por_caja=asignaciones,
            )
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
                    modo_carga,
                    cargador_remito.contenedor,
                    fila_remito,
                    selector_cliente.input_cliente,
                    selector_cliente.sugerencias_lista,
                    direccion_input,
                    fila_bultos,
                    selector_logistica,
                    selector_fecha.fila_control,
                    panel_cajas.contenedor,
                    panel_asignaciones.contenedor,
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

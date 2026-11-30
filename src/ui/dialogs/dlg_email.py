"""Diálogo de composición de correo electrónico y fachada de compartición."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import flet as ft

from ...auth import USER_ROLES
from ...integrations.email_sender import despachar_correo, guardar_config_email, obtener_config_email
from ...paths import application_root
from ..app_config import guardar_correo_cierre, obtener_correo_cierre_guardado
from .email_cierre import enviar_correo_cierre, mostrar_dialogo_compartir_cierre
from .email_composer_views import (
    asunto_por_defecto,
    construir_acciones_correo,
    construir_dialogo_correo,
    construir_placeholder_sin_adjuntos,
    construir_selector_informes,
    construir_tarjeta_adjunto,
    cuerpo_por_defecto,
    recopilar_adjuntos_iniciales,
)
from .whatsapp_share import compartir_whatsapp, compartir_whatsapp_pedido

# Compatibilidad interna
_recopilar_adjuntos_iniciales = recopilar_adjuntos_iniciales
_asunto_por_defecto = asunto_por_defecto
_cuerpo_por_defecto = cuerpo_por_defecto
_construir_tarjeta_adjunto = construir_tarjeta_adjunto
_construir_placeholder_sin_adjuntos = construir_placeholder_sin_adjuntos


def compartir_correo(
    interfaz: Any,
    _evento: ft.Event | None = None,
    ruta_especifica: Path | None = None,
) -> None:
    """Abre el diálogo de envío de correo para un archivo específico o el seleccionado."""
    if not interfaz.exigir_roles(*USER_ROLES):
        return
    archivos_init = [ruta_especifica] if ruta_especifica and ruta_especifica.exists() else None
    mostrar_dialogo_enviar_correo(interfaz, archivos_iniciales=archivos_init)


def mostrar_dialogo_enviar_correo(
    interfaz: Any,
    archivos_iniciales: list[Path] | None = None,
    asunto_inicial: str = "",
    cuerpo_inicial: str = "",
    destinatarios_iniciales: str = "",
    titulo_dialogo: str = "Enviar por Correo",
) -> None:
    """Ventana modal completa para enviar correos con adjuntos múltiples y selección de informes."""
    if not interfaz.exigir_roles(*USER_ROLES):
        return

    adjuntos_lista = recopilar_adjuntos_iniciales(interfaz, archivos_iniciales)
    cfg_email = obtener_config_email()
    correo_guardado = (
        destinatarios_iniciales
        or obtener_correo_cierre_guardado()
        or cfg_email.get("destinatarios_guardados", "")
    )

    destinatarios_input = ft.TextField(
        label="Destinatarios (separar con comas)",
        value=correo_guardado,
        hint_text="ej: gerencia@empresa.com, compras@empresa.com",
        prefix_icon=ft.Icons.EMAIL,
        expand=True,
        dense=True,
    )
    asunto_input = ft.TextField(
        label="Asunto",
        value=asunto_inicial or asunto_por_defecto(adjuntos_lista),
        prefix_icon=ft.Icons.SUBJECT,
        expand=True,
        dense=True,
    )
    cuerpo_input = ft.TextField(
        label="Mensaje",
        value=cuerpo_inicial or cuerpo_por_defecto(interfaz),
        multiline=True,
        min_lines=3,
        max_lines=6,
        dense=True,
    )
    msg_error = ft.Text("", size=11, color=ft.Colors.RED_400)
    contenedor_adjuntos = ft.Column(spacing=4)

    try:
        interfaz.actualizar_listas()
    except Exception:
        pass

    informes_recientes = getattr(interfaz, "informes", [])
    dropdown_informes = construir_selector_informes(informes_recientes)

    def _quitar_adjunto(arch_quitar: Path) -> None:
        if arch_quitar in adjuntos_lista:
            adjuntos_lista.remove(arch_quitar)
            render_adjuntos()
            interfaz.page.update()

    def render_adjuntos() -> None:
        contenedor_adjuntos.controls.clear()
        if not adjuntos_lista:
            contenedor_adjuntos.controls.append(construir_placeholder_sin_adjuntos(interfaz))
            return
        for arch in adjuntos_lista:
            contenedor_adjuntos.controls.append(
                construir_tarjeta_adjunto(interfaz, arch, _quitar_adjunto)
            )

    render_adjuntos()

    def agregar_desde_dropdown(_e: ft.Event) -> None:
        if not dropdown_informes.value:
            return
        ruta_elegida = Path(dropdown_informes.value)
        if ruta_elegida.exists() and ruta_elegida not in adjuntos_lista:
            adjuntos_lista.append(ruta_elegida)
            render_adjuntos()
            interfaz.page.update()

    async def examinar_pc(_e: ft.Event) -> None:
        try:
            carpeta_adjuntos = application_root() / "data" / "adjuntos_correo"
            subidos = await interfaz.subir_archivos_desde_pc(
                carpeta_destino=carpeta_adjuntos,
                extensiones=["pdf", "xlsx", "xls", "docx", "doc", "zip", "txt", "png", "jpg"],
                titulo="Seleccionar archivo(s) para adjuntar al correo",
            )
            if subidos:
                for subido in subidos:
                    if subido not in adjuntos_lista:
                        adjuntos_lista.append(subido)
                render_adjuntos()
                interfaz.page.update()
        except Exception as err:
            msg_error.value = f"Error al seleccionar archivo: {err}"
            interfaz.page.update()

    def enviar(_e: ft.Event) -> None:
        dest_raw = (destinatarios_input.value or "").strip()
        if not dest_raw:
            msg_error.value = "Por favor ingresa al menos una dirección de correo."
            interfaz.page.update()
            return

        dest_limpios = [d.strip() for d in dest_raw.replace(";", ",").split(",") if d.strip()]
        asunto_final = (asunto_input.value or "").strip() or "Informe de Depósito"
        cuerpo_final = cuerpo_input.value or ""

        rol_actual = getattr(getattr(interfaz, "usuario_actual", None), "role", "")
        if rol_actual in ("operador", "administrador", "master"):
            guardar_correo_cierre(dest_raw)
            cfg = obtener_config_email()
            cfg["destinatarios_guardados"] = dest_raw
            guardar_config_email(cfg)

        interfaz.page.pop_dialog()
        ok, mensaje = despachar_correo(
            destinatarios=dest_limpios,
            asunto=asunto_final,
            cuerpo=cuerpo_final,
            adjuntos=adjuntos_lista,
        )
        interfaz.notificar(f"✅ {mensaje}" if ok else f"⚠️ {mensaje}")

    acciones_correo = construir_acciones_correo(
        interfaz,
        on_enviar=enviar,
        on_cancelar=lambda _e: interfaz.page.pop_dialog(),
    )

    ancho_modal = (
        interfaz.ancho_adaptable(550) if hasattr(interfaz, "ancho_adaptable") else 550
    )
    dialogo = construir_dialogo_correo(
        interfaz,
        titulo=titulo_dialogo,
        ancho=ancho_modal,
        contenedor_adjuntos=contenedor_adjuntos,
        dropdown_informes=dropdown_informes,
        on_agregar_dropdown=agregar_desde_dropdown,
        on_examinar_pc=examinar_pc,
        destinatarios_input=destinatarios_input,
        asunto_input=asunto_input,
        cuerpo_input=cuerpo_input,
        msg_error=msg_error,
        acciones=acciones_correo,
    )
    interfaz.page.show_dialog(dialogo)


__all__ = [
    "compartir_correo",
    "compartir_whatsapp",
    "compartir_whatsapp_pedido",
    "enviar_correo_cierre",
    "mostrar_dialogo_compartir_cierre",
    "mostrar_dialogo_enviar_correo",
]

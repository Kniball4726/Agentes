"""Diálogo de umbrales de envíos sin entrega (feature 016), separado del modal SMTP."""

from __future__ import annotations

from typing import Any

import flet as ft

from ...integrations.email_sender import guardar_config_email, obtener_config_email
from ...orders import leer_umbrales_sin_entrega, validar_umbrales
from ..design import colores_de
from .smtp_views import construir_dialogo_umbrales_sin_entrega


def mostrar_dialogo_umbrales_sin_entrega(interfaz: Any) -> None:
    """Permite al Administrador ajustar y auditar los umbrales temprano/crítico de envíos sin entrega."""
    usuario = getattr(interfaz, "usuario_actual", None)
    rol = str(getattr(usuario, "role", "") or "").strip().lower()
    if rol != "administrador":
        interfaz.notificar("Solo el rol Administrador puede modificar los umbrales de entrega.")
        return

    cfg = obtener_config_email()
    cfg_alertas = cfg.get("alertas", {}) if isinstance(cfg.get("alertas"), dict) else {}
    actuales = leer_umbrales_sin_entrega(cfg_alertas)
    alerta_input = ft.TextField(label="Umbral temprano (horas)", value=str(actuales.alerta), dense=True)
    critico_input = ft.TextField(label="Umbral crítico (horas)", value=str(actuales.critico), dense=True)
    mensaje_error = ft.Text("", size=11, color=colores_de(interfaz).error)

    def guardar(_e: ft.Event) -> None:
        try:
            nuevo_alerta = int(str(alerta_input.value or "").strip())
            nuevo_critico = int(str(critico_input.value or "").strip())
        except ValueError:
            mensaje_error.value = "Ambos umbrales deben ser números enteros de horas."
            interfaz.page.update()
            return
        errores = validar_umbrales(nuevo_alerta, nuevo_critico)
        if errores:
            mensaje_error.value = " ".join(errores)
            interfaz.page.update()
            return

        anterior = (actuales.alerta, actuales.critico)
        nuevo = (nuevo_alerta, nuevo_critico)
        if anterior == nuevo:
            interfaz.page.pop_dialog()
            interfaz.notificar("Los umbrales no cambiaron.")
            return

        guardar_config_email(
            {
                **cfg,
                "alertas": {
                    **cfg_alertas,
                    "horas_sla_sin_entrega": nuevo_alerta,
                    "horas_sla_sin_entrega_critico": nuevo_critico,
                },
            }
        )
        order_store = getattr(interfaz, "order_store", None)
        if order_store and hasattr(order_store, "registrar_auditoria"):
            order_store.registrar_auditoria(
                getattr(usuario, "username", "Administrador"),
                "UMBRALES_SIN_ENTREGA_ACTUALIZADOS",
                f"Anterior: alerta {anterior[0]} h / crítico {anterior[1]} h; "
                f"Nuevo: alerta {nuevo[0]} h / crítico {nuevo[1]} h",
            )
        interfaz.page.pop_dialog()
        interfaz.notificar(
            f"Umbrales actualizados: alerta {nuevo_alerta} h · crítico {nuevo_critico} h."
        )

    ancho_dlg = interfaz.ancho_adaptable(440) if hasattr(interfaz, "ancho_adaptable") else 440
    dialogo = construir_dialogo_umbrales_sin_entrega(
        interfaz,
        ancho_dlg=ancho_dlg,
        alerta_input=alerta_input,
        critico_input=critico_input,
        mensaje_error=mensaje_error,
        on_guardar=guardar,
        on_cancelar=lambda _e: interfaz.page.pop_dialog(),
        color_secundario=interfaz.secundario,
    )
    interfaz.page.show_dialog(dialogo)


__all__ = ["mostrar_dialogo_umbrales_sin_entrega"]

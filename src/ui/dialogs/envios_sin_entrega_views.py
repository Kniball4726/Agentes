"""Componentes visuales de la bandeja de envíos sin entrega (feature 016)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import flet as ft

from ...orders import formatear_antiguedad, texto_nivel
from ..theme import ROJO

COLOR_NIVEL = {
    "alerta": ft.Colors.AMBER_700,
    "critico": ROJO,
}


def texto_fila(fila: dict[str, Any], indice: int) -> str:
    """Compone la etiqueta accesible de una fila (nivel por texto, no solo color)."""
    guia = fila.get("numero_guia") or "guía pendiente"
    logistica = fila.get("logistica") or "sin logística"
    mixto = (
        " · entrega parcial (otros envíos activos)"
        if fila.get("pedido_con_envios_activos")
        else ""
    )
    return (
        f"{indice}. [{texto_nivel(fila.get('nivel', 'alerta'))}] "
        f"Remito #{fila.get('nota_pedido', '-')} · {fila.get('cliente', '')}\n"
        f"    Envío #{fila.get('numero_envio', 1)} · {logistica} · Guía {guia} · "
        f"{int(fila.get('bultos', 1) or 1)} bulto(s)\n"
        f"    Despachado {formatear_antiguedad(fila.get('horas_espera', 0))} sin confirmar{mixto}"
    )


def construir_tarjeta(
    interfaz: Any,
    fila: dict[str, Any],
    indice: int,
    acciones: list[ft.Control],
) -> ft.Container:
    """Envuelve la fila en una tarjeta con la etiqueta y sus acciones."""
    color = COLOR_NIVEL.get(str(fila.get("nivel")), ft.Colors.AMBER_700)
    return ft.Container(
        bgcolor=interfaz.fondo
        if getattr(interfaz, "modo_oscuro", False)
        else ft.Colors.WHITE,
        border=ft.Border.all(1, interfaz.borde),
        border_radius=8,
        padding=8,
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Icon(ft.Icons.LOCAL_SHIPPING, size=16, color=color),
                        ft.Text(
                            texto_fila(fila, indice),
                            size=12,
                            color=interfaz.texto,
                            expand=True,
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
                ft.Row(acciones, wrap=True, spacing=6)
                if acciones
                else ft.Container(),
            ],
            spacing=4,
        ),
    )


def _error_fecha(valor: str) -> str:
    """Devuelve el mensaje de error de la fecha estimada o cadena vacía si es válida."""
    texto = (valor or "").strip()
    if not texto:
        return "La fecha estimada es obligatoria (AAAA-MM-DD)."
    try:
        estimada = datetime.strptime(texto, "%Y-%m-%d").date()
    except ValueError:
        return "Fecha estimada inválida: usá el formato AAAA-MM-DD."
    if estimada <= date.today():
        return "La fecha estimada debe ser posterior a hoy."
    return ""


def construir_dialogo_demora(
    interfaz: Any,
    fila: dict[str, Any],
    usuario: str,
    rol: str,
    al_guardar: Any,
) -> ft.AlertDialog:
    """Formulario de demora logística informada (motivo obligatorio y nueva fecha)."""
    motivo = ft.TextField(
        label="Motivo de la demora (obligatorio, 3-300 caracteres)",
        dense=True,
        max_length=300,
    )
    fecha = ft.TextField(
        label="Fecha estimada de entrega (AAAA-MM-DD)",
        dense=True,
        hint_text="Ej.: 2026-12-31",
    )

    def _guardar(_e: Any) -> None:
        motivo.error_text = "" if len((motivo.value or "").strip()) >= 3 else (
            "Ingresá un motivo de al menos 3 caracteres."
        )
        fecha.error_text = _error_fecha(fecha.value or "")
        if motivo.error_text or fecha.error_text:
            interfaz.page.update()
            return
        store = getattr(interfaz, "order_store", None)
        if store is None:
            interfaz.notificar("No se encontró el almacenamiento de pedidos.")
            return
        try:
            store.registrar_demora_logistica(
                int(fila["envio_id"]),
                motivo=motivo.value or "",
                fecha_estimada=fecha.value or "",
                usuario=usuario,
                rol=rol,
            )
        except Exception as exc:
            interfaz.notificar(f"No se pudo registrar la demora: {exc}")
            return
        interfaz.page.pop_dialog()
        interfaz.notificar(
            f"Demora informada registrada para el envío #{fila['numero_envio']}."
        )
        al_guardar()

    return ft.AlertDialog(
        modal=True,
        title=ft.Text(f"Demora logística · Envío #{fila.get('numero_envio', 1)}"),
        content=ft.Container(
            width=460,
            content=ft.Column(
                [
                    ft.Text(
                        f"Remito #{fila.get('nota_pedido', '-')} · {fila.get('cliente', '')}",
                        size=12,
                        color=interfaz.secundario,
                    ),
                    motivo,
                    fecha,
                    ft.Text(
                        "La demora no cambia el estado del envío: solo pospone la alerta "
                        "hasta la fecha indicada.",
                        size=11,
                        color=interfaz.secundario,
                    ),
                ],
                tight=True,
                spacing=10,
            ),
        ),
        actions=[
            ft.TextButton("Volver", on_click=lambda _e: interfaz.page.pop_dialog()),
            ft.Button("Guardar demora", on_click=_guardar),
        ],
    )


__all__ = [
    "COLOR_NIVEL",
    "construir_dialogo_demora",
    "construir_tarjeta",
    "texto_fila",
]

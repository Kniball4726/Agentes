"""Orquestación de modales de Ayuda Interactiva por Botón y Centro de Ayuda por rol."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ..help import (
    alternar_modo_ayuda_interactiva,
    desactivar_modo_ayuda_interactiva,
    invocar_callback_ui,
    listar_fichas_por_rol,
    obtener_ficha_boton,
    resolver_accion_boton,
)
from ..theme import ROJO
from .ayuda_interactiva_views import (
    construir_contenido_ficha_ayuda,
    construir_tarjeta_centro_ayuda,
)


def _rol_actual(interfaz: Any) -> str:
    usr = getattr(interfaz, "usuario_actual", None)
    return str(getattr(usr, "role", "") or "").strip().lower()


def _cerrar_dialogo(interfaz: Any) -> None:
    if hasattr(interfaz, "page") and interfaz.page and hasattr(interfaz.page, "pop_dialog"):
        interfaz.page.pop_dialog()


def _ancho_modal(interfaz: Any, deseado: int) -> int:
    if hasattr(interfaz, "ancho_adaptable") and callable(interfaz.ancho_adaptable):
        return int(interfaz.ancho_adaptable(deseado))
    return deseado


def _crear_boton_cierre(interfaz: Any) -> ft.Control:
    if hasattr(interfaz, "boton_dialogo") and callable(interfaz.boton_dialogo):
        return interfaz.boton_dialogo("Cerrar", lambda _ev: _cerrar_dialogo(interfaz))
    return ft.TextButton("Cerrar", on_click=lambda _ev: _cerrar_dialogo(interfaz))


def _ejecutar_desde_ayuda(interfaz: Any, accion: Callable[..., Any]) -> None:
    _cerrar_dialogo(interfaz)
    desactivar_modo_ayuda_interactiva(interfaz, actualizar_ui=False)
    invocar_callback_ui(accion, None)


def mostrar_ficha_ayuda_boton(
    interfaz: Any,
    nombre_boton: str,
    accion_ejecutar: Callable[..., Any] | None = None,
) -> bool:
    """Muestra la ficha interactiva del botón respetando SoD y permitiendo 'Ejecutar ahora'."""
    rol = _rol_actual(interfaz)
    ficha = obtener_ficha_boton(nombre_boton, rol)
    if ficha is None:
        if hasattr(interfaz, "notificar") and callable(interfaz.notificar):
            interfaz.notificar(
                f"No hay ficha de ayuda autorizada para '{nombre_boton}' en tu rol actual."
            )
        return False

    accion_final = accion_ejecutar or resolver_accion_boton(interfaz, ficha.nombre, rol)
    acciones: list[ft.Control] = []

    if callable(accion_final):
        acciones.append(
            ft.Button(
                content="Ejecutar ahora",
                icon=ft.Icons.PLAY_ARROW,
                bgcolor=ROJO,
                color=ft.Colors.WHITE,
                on_click=lambda _ev, cb=accion_final: _ejecutar_desde_ayuda(interfaz, cb),
            )
        )

    acciones.append(
        ft.TextButton(
            "Guía completa",
            icon=ft.Icons.HELP_CENTER,
            on_click=lambda _ev: (
                _cerrar_dialogo(interfaz),
                mostrar_centro_ayuda_interactiva(interfaz),
            ),
        )
    )
    if hasattr(interfaz, "mostrar_manual_usuario") and callable(interfaz.mostrar_manual_usuario):
        acciones.append(
            ft.TextButton(
                "Manual PDF",
                icon=ft.Icons.MENU_BOOK,
                on_click=lambda _ev: (
                    _cerrar_dialogo(interfaz),
                    interfaz.mostrar_manual_usuario(),
                ),
            )
        )
    acciones.append(_crear_boton_cierre(interfaz))

    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.HELP_OUTLINE, color=ROJO),
                ft.Text(f"Ayuda · {ficha.nombre}", size=16, weight=ft.FontWeight.BOLD, expand=True),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=_ancho_modal(interfaz, 560),
            content=construir_contenido_ficha_ayuda(interfaz, ficha),
        ),
        actions=acciones,
        actions_alignment=ft.MainAxisAlignment.END,
    )
    interfaz.page.show_dialog(dialogo)
    return True


def mostrar_centro_ayuda_interactiva(interfaz: Any, _evento: Any = None) -> None:
    """Despliega el Centro de Ayuda Interactiva buscable con los botones habilitados para el rol."""
    rol = _rol_actual(interfaz)
    if not rol:
        return

    sec_col = getattr(interfaz, "secundario", ft.Colors.GREY_400)
    lista_cards = ft.ListView(expand=True, spacing=8, height=380)
    input_filtro = ft.TextField(
        hint_text="Buscar botón o función (ej. stock, pedido, auditoría, cierre)...",
        prefix_icon=ft.Icons.SEARCH,
        dense=True,
    )

    def _refrescar(_ev: Any = None) -> None:
        lista_cards.controls.clear()
        fichas = listar_fichas_por_rol(rol, input_filtro.value or "")
        if not fichas:
            lista_cards.controls.append(
                ft.Text("No se encontraron botones coincidentes para tu rol.", size=12, color=sec_col)
            )
        else:
            for ficha in fichas:
                accion_cmd = resolver_accion_boton(interfaz, ficha.nombre, rol)
                lista_cards.controls.append(
                    construir_tarjeta_centro_ayuda(
                        interfaz,
                        ficha,
                        on_ver_pasos=lambda _e, f=ficha, cb=accion_cmd: (
                            _cerrar_dialogo(interfaz),
                            mostrar_ficha_ayuda_boton(interfaz, f.nombre, accion_ejecutar=cb),
                        ),
                        on_ejecutar=(
                            (lambda _e, cb=accion_cmd: _ejecutar_desde_ayuda(interfaz, cb))
                            if callable(accion_cmd)
                            else None
                        ),
                    )
                )
        if hasattr(interfaz, "page") and interfaz.page:
            interfaz.page.update()

    input_filtro.on_change = _refrescar
    _refrescar()

    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.HELP_CENTER, color=ROJO),
                ft.Text(f"Ayuda Interactiva · Rol {rol.capitalize()}", size=16, weight=ft.FontWeight.BOLD, expand=True),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=_ancho_modal(interfaz, 640),
            content=ft.Column([input_filtro, ft.Divider(height=6), lista_cards], tight=True, spacing=8),
        ),
        actions=[
            ft.TextButton(
                "Activar Modo '?'",
                icon=ft.Icons.HELP_OUTLINE,
                on_click=lambda _e: (
                    _cerrar_dialogo(interfaz),
                    alternar_modo_ayuda_interactiva(interfaz),
                ),
            ),
            _crear_boton_cierre(interfaz),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )
    interfaz.page.show_dialog(dialogo)


__all__ = ["mostrar_centro_ayuda_interactiva", "mostrar_ficha_ayuda_boton"]

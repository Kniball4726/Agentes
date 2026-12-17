"""Pruebas unitarias para el botón 'Salir' en el menú lateral y horizontal de todos los roles."""

from __future__ import annotations

from unittest.mock import MagicMock

import flet as ft
import pytest

from src.auth import USER_ROLES, User
from src.ui.components.sidebar import construir_sidebar_controls
from src.ui.components.sidebar_horizontal import construir_sidebar_horizontal_controls
from src.ui.theme import ROJO


def _crear_interfaz_mock(rol: str) -> MagicMock:
    interfaz = MagicMock()
    interfaz.usuario_actual = User(1, f"usr_{rol}", rol, True, nombre=f"Nombre {rol}")
    interfaz.modo_oscuro = True
    interfaz.es_pantalla_movil = False
    interfaz.texto = "#ffffff"
    interfaz.secundario = "#94a3b8"
    interfaz.borde = "#334155"
    interfaz.order_store.contar_pedidos_pendientes_cierre_por_tipo.return_value = {"total": 0}
    interfaz.menu._obtener_pendientes.return_value = ([], [], [])
    interfaz.menu._obtener_pendientes_fabrica.return_value = []
    interfaz.boton = lambda txt, ico, fn: ft.Button(content=txt, icon=ico, on_click=fn)
    return interfaz


@pytest.mark.parametrize("rol", list(USER_ROLES))
def test_sidebar_vertical_incluye_boton_salir_en_todos_los_roles(rol: str) -> None:
    interfaz = _crear_interfaz_mock(rol)
    controles = construir_sidebar_controls(interfaz)

    botones_salir = [
        c for c in controles
        if isinstance(c, ft.Button) and c.content == "Salir"
    ]
    assert len(botones_salir) == 1
    btn = botones_salir[0]
    assert btn.bgcolor == ROJO
    assert btn.color == ft.Colors.WHITE
    assert btn.icon_color == ft.Colors.WHITE
    assert btn.height == 44
    btn.on_click(None)
    interfaz.cerrar_drawer_si_movil.assert_called_once()
    interfaz.cerrar_sesion.assert_called_once()


@pytest.mark.parametrize("rol", list(USER_ROLES))
def test_sidebar_horizontal_incluye_boton_salir_en_todos_los_roles(rol: str) -> None:
    interfaz = _crear_interfaz_mock(rol)
    controles = construir_sidebar_horizontal_controls(interfaz)

    botones_salir = [
        c for c in controles
        if isinstance(c, ft.Button) and c.content == "Salir"
    ]
    assert len(botones_salir) == 1
    btn = botones_salir[0]
    assert btn.bgcolor == ROJO
    assert btn.color == ft.Colors.WHITE
    assert btn.height == 34
    btn.on_click(None)
    interfaz.cerrar_sesion.assert_called_once()

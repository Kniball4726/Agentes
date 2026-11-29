"""Diálogo modal para la gestión y CRUD de clientes."""

from __future__ import annotations

import sys
from typing import Any

import flet as ft

from ..components.debounce import Debouncer
from ..design import colores_de, marcar_error
from ..theme import ROJO
from .clientes_modales import (
    abrir_dialogo_editar_cliente,
    abrir_dialogo_eliminar_cliente,
    construir_fila_cliente,
    construir_placeholder_clientes,
    formatear_subtitulo_cliente,
)

# Compatibilidad interna
_formatear_subtitulo_cliente = formatear_subtitulo_cliente
_construir_placeholder_clientes = construir_placeholder_clientes


class _GestionClientesController:
    """Controlador de estado y eventos para el CRUD modal de clientes."""

    def __init__(self, interfaz: Any) -> None:
        self.interfaz = interfaz
        self.colores = colores_de(interfaz)
        self.usr_nom = interfaz.usuario_actual.username if interfaz.usuario_actual else "Operador"

        self.filtro_txt = ft.TextField(
            hint_text="Buscar cliente por nombre, código o dirección...",
            prefix_icon=ft.Icons.SEARCH,
            dense=True,
            expand=True,
        )
        self.nuevo_cliente_txt = ft.TextField(
            hint_text="Nombre del nuevo cliente *",
            dense=True,
            expand=True,
        )
        self.nuevo_codigo_txt = ft.TextField(
            hint_text="Código (opc)",
            dense=True,
            width=110,
        )
        self.nueva_direccion_txt = ft.TextField(
            hint_text="Dirección para mapas / logística (opcional)...",
            dense=True,
            expand=True,
        )
        self.msg_feedback = ft.Text(size=12, color=ft.Colors.RED_400)
        self.total_txt = ft.Text("", size=11, color=interfaz.secundario)
        self.lista_col = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, height=300)
        self.cache_clientes: list[Any] = []
        self.limite_clientes = 80

        es_test = getattr(interfaz, "_is_mock", False) or "pytest" in sys.modules
        self.debouncer = Debouncer(0.0 if es_test else 0.25)
        self.filtro_txt.on_change = lambda _e: self.debouncer.debounce(
            lambda: self.recargar_clientes(recargar_db=False)
        )
        self.filtro_txt.on_submit = self._al_enviar_filtro
        self.nuevo_cliente_txt.on_submit = self.agregar_cliente

    def _al_enviar_filtro(self, _e: ft.Event) -> None:
        self.debouncer.cancel()
        self.recargar_clientes(recargar_db=False)

    def _mostrar_mas_clientes(self, _e: ft.Event | None = None) -> None:
        self.limite_clientes += 100
        self.recargar_clientes(recargar_db=False, mantener_limite=True)

    def _cargar_clientes_filtrados(self, recargar_db: bool, busqueda: str) -> list[Any] | None:
        if recargar_db or not self.cache_clientes:
            try:
                self.cache_clientes = list(self.interfaz.order_store.listar_clientes())
            except Exception as err:
                self.msg_feedback.value = f"Error al cargar clientes: {err}"
                self.msg_feedback.color = ft.Colors.RED_400
                self.interfaz.page.update()
                return None

        clientes = list(self.cache_clientes)
        if busqueda:
            clientes = [
                c
                for c in clientes
                if busqueda in c.nombre.lower()
                or busqueda in c.codigo.lower()
                or busqueda in c.direccion.lower()
            ]
        return clientes

    def _abrir_dialogo_editar(self, cli: Any) -> None:
        abrir_dialogo_editar_cliente(self.interfaz, cli, self.usr_nom, self.recargar_clientes)

    def _abrir_dialogo_eliminar(self, cli: Any) -> None:
        abrir_dialogo_eliminar_cliente(self.interfaz, cli, self.usr_nom, self.recargar_clientes)

    def _construir_fila_cliente(self, cli: Any) -> ft.Container:
        return construir_fila_cliente(
            self.interfaz, cli, self._abrir_dialogo_editar, self._abrir_dialogo_eliminar
        )

    def recargar_clientes(self, recargar_db: bool = True, mantener_limite: bool = False) -> None:
        if not mantener_limite:
            self.limite_clientes = 80
        self.lista_col.controls.clear()
        self.msg_feedback.value = ""
        busqueda = (self.filtro_txt.value or "").strip().lower()

        clientes = self._cargar_clientes_filtrados(recargar_db, busqueda)
        if clientes is None:
            return

        self.total_txt.value = f"Total: {len(clientes)} cliente(s) activo(s)"
        if not clientes:
            self.lista_col.controls.append(construir_placeholder_clientes(self.interfaz, busqueda))
        else:
            for cli in clientes[: self.limite_clientes]:
                self.lista_col.controls.append(self._construir_fila_cliente(cli))
            restantes_cli = len(clientes) - self.limite_clientes
            if restantes_cli > 0:
                self.lista_col.controls.append(
                    ft.Container(
                        alignment=ft.Alignment.CENTER,
                        padding=4,
                        content=ft.TextButton(
                            f"Mostrar más clientes ({restantes_cli} restantes)...",
                            icon=ft.Icons.EXPAND_MORE,
                            on_click=self._mostrar_mas_clientes,
                        ),
                    )
                )

        self.interfaz.page.update()

    def agregar_cliente(self, _e: ft.Event) -> None:
        nom = (self.nuevo_cliente_txt.value or "").strip()
        cod = (self.nuevo_codigo_txt.value or "").strip()
        dir_c = (self.nueva_direccion_txt.value or "").strip()
        if not nom:
            marcar_error(self.nuevo_cliente_txt, "El nombre del cliente es obligatorio")
            self.msg_feedback.value = "Por favor ingresa un nombre para el cliente."
            self.msg_feedback.color = self.colores.error
            self.interfaz.page.update()
            return
        marcar_error(self.nuevo_cliente_txt, None)
        try:
            self.interfaz.order_store.crear_cliente(
                nom,
                usuario=self.usr_nom,
                codigo=cod,
                direccion=dir_c,
            )
            self.nuevo_cliente_txt.value = ""
            self.nuevo_codigo_txt.value = ""
            self.nueva_direccion_txt.value = ""
            self.msg_feedback.value = f"✓ Cliente '{nom}' agregado correctamente."
            self.msg_feedback.color = self.colores.exito
            self.recargar_clientes()
        except Exception as err:
            err_msg = str(err)
            if "ya existe" in err_msg.lower():
                marcar_error(self.nuevo_cliente_txt, "El cliente ya existe en el sistema")
            self.msg_feedback.value = err_msg
            self.msg_feedback.color = self.colores.error
            self.interfaz.page.update()

    def construir_dialogo(self) -> ft.AlertDialog:
        ancho_dlg = (
            self.interfaz.ancho_adaptable(560)
            if hasattr(self.interfaz, "ancho_adaptable")
            else 560
        )
        return ft.AlertDialog(
            modal=True,
            title=ft.Row(
                [
                    ft.Icon(ft.Icons.PEOPLE_ALT, color=ROJO),
                    ft.Text("Gestión de Clientes", weight=ft.FontWeight.BOLD),
                ]
            ),
            content=ft.Container(
                width=ancho_dlg,
                content=ft.Column(
                    [
                        ft.Text("Registrar nuevo cliente:", size=12, weight=ft.FontWeight.BOLD),
                        ft.Row([self.nuevo_cliente_txt, self.nuevo_codigo_txt], spacing=8),
                        ft.Row(
                            [
                                self.nueva_direccion_txt,
                                ft.Button(
                                    "Agregar",
                                    icon=ft.Icons.PERSON_ADD,
                                    bgcolor=ROJO,
                                    color=ft.Colors.WHITE,
                                    on_click=self.agregar_cliente,
                                ),
                            ],
                            spacing=8,
                        ),
                        self.msg_feedback,
                        ft.Divider(height=16, color=self.interfaz.borde),
                        ft.Row(
                            [
                                ft.Text("Clientes registrados:", size=12, weight=ft.FontWeight.BOLD),
                                self.total_txt,
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        self.filtro_txt,
                        self.lista_col,
                    ],
                    tight=True,
                    spacing=8,
                ),
            ),
            actions=[
                self.interfaz.boton_dialogo("Cerrar", lambda _e: self.interfaz.page.pop_dialog())
            ],
        )

    def mostrar(self) -> None:
        self.interfaz.page.show_dialog(self.construir_dialogo())
        self.recargar_clientes()


def mostrar_dialogo_gestion_clientes(interfaz: Any) -> None:
    """Abre la ventana modal con el CRUD interactivo de clientes."""
    if not interfaz.exigir_roles("operador", "administrador"):
        return

    _GestionClientesController(interfaz).mostrar()


__all__ = [
    "_GestionClientesController",
    "_construir_placeholder_clientes",
    "_formatear_subtitulo_cliente",
    "mostrar_dialogo_gestion_clientes",
]

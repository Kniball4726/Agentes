"""Diálogo interactivo para listar, consultar y abrir informes generados."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
import flet as ft
from ..design import par_accion_tarjeta
from ..theme import ROJO
from .informes_views import (
    construir_dialogo_informes,
    construir_tarjeta_informe,
    formatear_tamano_archivo,
)


def mostrar_dialogo_informes(interfaz: Any) -> None:
    """Muestra el explorador interactivo de informes y reportes generados."""
    if not interfaz.usuario_actual:
        interfaz.notificar("Debes iniciar sesión para acceder a los informes.")
        return

    # Actualizar lista de informes disponibles
    archivos: list[Path] = []
    if getattr(interfaz, "menu", None) and hasattr(interfaz.menu, "_obtener_generados"):
        try:
            archivos = interfaz.menu._obtener_generados()
        except Exception:
            archivos = []

    if not archivos and getattr(interfaz, "informes", None):
        archivos = [Path(p) for p in interfaz.informes if Path(p).exists()]

    if not archivos:
        interfaz.notificar("Todavía no hay informes generados.")
        return

    # Invertir para que los más recientes aparezcan primero
    archivos_recientes = list(reversed(archivos))
    interfaz.informes = archivos

    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    es_web = bool(getattr(interfaz.page, "web", False))

    filtro_input = ft.TextField(
        hint_text="Filtrar informes por nombre o fecha...",
        prefix_icon=ft.Icons.SEARCH,
        expand=True,
        dense=True,
        border_radius=8,
    )

    columna_archivos = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)

    def _abrir_archivo(ruta_sel: Path) -> None:
        interfaz.page.pop_dialog()
        interfaz.abrir_informe(ruta_especifica=ruta_sel)

    def _abrir_carpeta(ruta_sel: Path) -> None:
        interfaz.abrir_carpeta_informe(ruta_sel)

    def actualizar_lista() -> None:
        termino = (filtro_input.value or "").strip().lower()
        filtrados = []
        for a in archivos_recientes:
            if not a.exists():
                continue
            if termino:
                st = a.stat()
                fecha_str = datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M")
                if termino not in a.name.lower() and termino not in fecha_str:
                    continue
            filtrados.append(a)

        tarjetas = []
        for r in filtrados:
            st = r.stat()
            fecha_str = datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M")
            tamano_str = formatear_tamano_archivo(st.st_size)

            card = construir_tarjeta_informe(
                interfaz,
                r,
                es_oscuro=es_oscuro,
                es_web=es_web,
                fecha_str=fecha_str,
                tamano_str=tamano_str,
                on_abrir=_abrir_archivo,
                on_abrir_carpeta=_abrir_carpeta,
            )
            tarjetas.append(card)

        if not tarjetas:
            tarjetas.append(
                ft.Container(
                    content=ft.Text(
                        "No se encontraron informes coincidentes.", color=interfaz.secundario
                    ),
                    padding=20,
                    alignment=ft.Alignment.CENTER,
                )
            )

        columna_archivos.controls = tarjetas
        if hasattr(interfaz, "page") and interfaz.page:
            try:
                interfaz.page.update()
            except Exception:
                pass

    filtro_input.on_change = lambda _e: actualizar_lista()
    actualizar_lista()

    ultimo_informe = archivos_recientes[0] if archivos_recientes else None

    header_row = ft.Row(
        [
            ft.Icon(ft.Icons.ASSESSMENT, color=ROJO, size=24),
            ft.Column(
                [
                    ft.Text(
                        "Informes y Reportes Generados",
                        size=17,
                        weight=ft.FontWeight.BOLD,
                        color=interfaz.texto,
                    ),
                    ft.Text(
                        f"{len(archivos_recientes)} documentos disponibles en el sistema",
                        size=11,
                        color=interfaz.secundario,
                    ),
                ],
                spacing=1,
                expand=True,
            ),
        ],
        spacing=10,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    btn_abrir_ultimo = (
        ft.Button(
            "⚡ Abrir Más Reciente",
            icon=ft.Icons.FLASH_ON,
            style=ft.ButtonStyle(
                bgcolor=ft.Colors.with_opacity(0.18, ROJO),
                color=ROJO,
            ),
            on_click=lambda _e: (
                interfaz.page.pop_dialog(),
                interfaz.abrir_informe(ruta_especifica=ultimo_informe),
            ),
        )
        if ultimo_informe
        else ft.Container()
    )

    ancho_modal = interfaz.ancho_adaptable(720)
    alto_modal = interfaz.alto_adaptable(520)

    barra_filtro = (
        par_accion_tarjeta(interfaz, filtro_input, btn_abrir_ultimo, umbral=540.0, spacing=8)
        if ultimo_informe
        else ft.Row([filtro_input], spacing=8)
    )

    dialogo = construir_dialogo_informes(
        interfaz,
        ancho_modal=ancho_modal,
        alto_modal=alto_modal,
        header_row=header_row,
        barra_filtro=barra_filtro,
        columna_archivos=columna_archivos,
        on_cerrar=lambda _e: interfaz.page.pop_dialog(),
    )

    interfaz.page.show_dialog(dialogo)


__all__ = ["mostrar_dialogo_informes"]

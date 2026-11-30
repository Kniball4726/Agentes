"""Funciones auxiliares y componentes visuales para el procesamiento de planillas Mercado Libre Full."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import shutil
from typing import Any, Callable

import flet as ft

from ...orders import calcular_hash_archivo
from ..theme import ROJO


def construir_fila_preview_full(
    interfaz: Any,
    codigo: str,
    cant: int,
    catalogo: dict[str, Any],
) -> ft.Container:
    """Construye la tarjeta de previsualización para un SKU a descontar con alerta de stock."""
    nom = catalogo.get(codigo, ("", "Producto no encontrado en catálogo", 0))[1]
    stk_actual = catalogo.get(codigo, ("", "", 0))[2]
    stk_nuevo = stk_actual - cant

    color_alerta = None
    alerta_txt = ""
    if codigo not in catalogo:
        color_alerta = ft.Colors.RED_400
        alerta_txt = " [NO EXISTE]"
    elif stk_nuevo < 0:
        color_alerta = ft.Colors.RED_400
        alerta_txt = f" [NEGATIVO: {stk_nuevo}]"
    elif stk_nuevo <= 5:
        color_alerta = ft.Colors.AMBER_400
        alerta_txt = " [QUIEBRE]"

    modo_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=8, vertical=4),
        border_radius=6,
        bgcolor=ft.Colors.WHITE_10 if modo_oscuro else ft.Colors.GREY_100,
        content=ft.Row(
            [
                ft.Text(f"[{codigo}]", weight=ft.FontWeight.BOLD, size=11, width=80),
                ft.Text(nom, size=11, expand=True, no_wrap=True),
                ft.Text(
                    f"-{cant} un.",
                    weight=ft.FontWeight.BOLD,
                    color=ft.Colors.RED_400,
                    size=11,
                    width=65,
                ),
                ft.Text(
                    f"Stock: {stk_actual} -> {stk_nuevo}{alerta_txt}",
                    size=11,
                    color=color_alerta or interfaz.secundario,
                    width=150,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
    )


def archivar_y_registrar_full(
    interfaz: Any,
    arch: Path,
    items_a_descontar: dict[str, int],
    stock_manager_factory: Any,
) -> None:
    """Ejecuta el descuento de Mercado Full, archiva el Excel y registra el pedido en el store."""
    sm = stock_manager_factory()(interfaz.menu.ruta_excel_base)
    res = sm.descontar_mercado_full(
        items_a_descontar,
        nombre_archivo=arch.name,
        sincronizar_excel=True,
    )
    print(f"[OK] Mercado Full: {len(res)} productos descontados desde {arch.name}.")

    dest = interfaz.menu.carpeta_descontados / "MercadoFull"
    dest.mkdir(parents=True, exist_ok=True)
    ruta_archivada = dest / arch.name
    shutil.move(str(arch), str(ruta_archivada))
    print(f"[OK] Archivo movido a: {ruta_archivada}")

    if not (hasattr(interfaz, "order_store") and interfaz.order_store):
        return

    armador_nom = (
        interfaz.usuario_actual.nombre_identificador
        if getattr(interfaz, "usuario_actual", None)
        else "Picker"
    )
    total_unidades = sum(items_a_descontar.values())
    nota_full = f"FULL-{arch.stem}"
    if interfaz.order_store.existe_nota_pedido(nota_full):
        nota_full = f"{nota_full}_{datetime.now().strftime('%H%M%S')}"

    catalogo = getattr(sm, "catalogo", {})
    items_pedido = [
        (cod, catalogo[cod][1] if cod in catalogo else f"Producto {cod}", cant)
        for cod, cant in items_a_descontar.items()
    ]
    hash_full = calcular_hash_archivo(ruta_archivada) if ruta_archivada.exists() else ""
    resumen_it = f"{len(items_a_descontar)} productos ({total_unidades} un.)"
    try:
        interfaz.order_store.registrar_pedido(
            nota_pedido=nota_full,
            numero_pedido=arch.stem,
            cliente="Mercado Envíos Full",
            bultos=1,
            logistica="Transporte",
            armador=armador_nom,
            tipo_archivo="excel",
            nombre_archivo=arch.name,
            agregado=False,
            articulos_descontados=total_unidades,
            resumen_items=resumen_it,
            fecha_retiro=datetime.now().strftime("%Y-%m-%d"),
            archivo_descuento="",
            items=items_pedido,
            archivo_hash=hash_full,
        )
    except Exception as exc_order:
        print(f"[WARN] No se pudo registrar pedido en store para Mercado Full: {exc_order}")


def listar_planillas_full(interfaz: Any, carpeta_full: Path) -> list[Path]:
    """Obtiene los archivos Excel pendientes de procesamiento en Mercado Full."""
    if hasattr(interfaz.menu, "_obtener_pendientes_mercado_full"):
        return interfaz.menu._obtener_pendientes_mercado_full()
    archivos: list[Path] = []
    for ext in ("*.xlsx", "*.xls"):
        archivos.extend(carpeta_full.glob(ext))
    archivos.sort()
    return archivos


def construir_dialogo_mercado_full(
    interfaz: Any,
    *,
    ancho: int,
    selector_archivo: ft.Dropdown,
    resumen_texto: ft.Text,
    lista_previsualizacion: ft.ListView,
    carpeta_full: Path,
    on_subir_pc: Callable[[Any], None],
    on_confirmar: Callable[[Any], None],
) -> ft.AlertDialog:
    """Construye el diálogo modal principal de descuento de Mercado Envíos Full."""
    return ft.AlertDialog(
        modal=True,
        title=ft.Row(
            [
                ft.Icon(ft.Icons.LOCAL_SHIPPING, color=ROJO),
                ft.Text("Descontar Mercado Envíos Full (Excel)", size=16, weight=ft.FontWeight.BOLD),
            ],
            spacing=8,
        ),
        content=ft.Container(
            width=ancho,
            content=ft.Column(
                [
                    ft.Text(
                        "Lee las planillas enviadas a Full desde Descuentos/MercadoFull "
                        "y descuenta las unidades del depósito central.",
                        size=12,
                        color=interfaz.secundario,
                    ),
                    ft.Divider(height=10),
                    ft.Row(
                        [
                            selector_archivo,
                            ft.Button(
                                "Subir desde mi PC",
                                icon=ft.Icons.UPLOAD_FILE,
                                bgcolor=ROJO,
                                color=ft.Colors.WHITE,
                                on_click=on_subir_pc,
                            ),
                            ft.TextButton(
                                "Abrir carpeta",
                                icon=ft.Icons.FOLDER_OPEN,
                                on_click=lambda _e: interfaz.abrir_carpeta_informe(carpeta_full),
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    resumen_texto,
                    ft.Divider(height=10),
                    ft.Text("Previsualización de impacto en stock:", size=12, weight=ft.FontWeight.BOLD),
                    lista_previsualizacion,
                ],
                tight=True,
                spacing=6,
            ),
        ),
        actions=[
            interfaz.boton_dialogo("Cancelar", lambda _e: interfaz.page.pop_dialog()),
            interfaz.boton_dialogo("Confirmar Descuento", on_confirmar),
        ],
    )


__all__ = [
    "construir_fila_preview_full",
    "archivar_y_registrar_full",
    "listar_planillas_full",
    "construir_dialogo_mercado_full",
]

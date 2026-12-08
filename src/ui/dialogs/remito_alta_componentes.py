"""Componentes modulares de tarjeta y selector de referencia para alta de productos desde remito."""

from __future__ import annotations

from typing import Any, Callable

import flet as ft

from ...inventory.remito_catalog_onboarding import ProductoDetectadoRemito
from ...parsers.remito_parser import normalizar_codigo
from ..design import colores_de


def listar_catalogo_referencia(stock_manager: Any) -> list[tuple[str, str]]:
    """Devuelve lista ordenada `[(codigo, nombre), ...]` de productos activos como referencia."""
    filas: list[tuple[str, str]] = []
    vistos: set[str] = set()
    for _, cod, nom, _ in getattr(stock_manager, "productos_base", None) or []:
        c = normalizar_codigo(str(cod))
        if c and c not in vistos:
            vistos.add(c)
            filas.append((c, str(nom or "").strip()))
    if filas:
        return filas

    p_store = getattr(stock_manager, "product_store", None)
    if p_store is not None and hasattr(p_store, "list_products"):
        try:
            for row in p_store.list_products(solo_activos=True):
                c = normalizar_codigo(str(row["code"]))
                if c and c not in vistos:
                    vistos.add(c)
                    filas.append((c, str(row["name"] or "").strip()))
        except Exception:
            pass
    return filas


def _sin_referencia() -> str:
    return ""


def construir_selector_referencia(
    interfaz: Any,
    catalogo_ref: list[tuple[str, str]],
) -> tuple[ft.Column, Callable[[], str]]:
    """Construye un buscador compacto para elegir debajo de qué producto insertar el SKU nuevo."""
    colores = colores_de(interfaz)
    codigos_validos = {cod.lower(): (cod, nom) for cod, nom in catalogo_ref}
    seleccionado: dict[str, str] = {"codigo": ""}

    input_ref = ft.TextField(
        label="Insertar debajo del producto *",
        hint_text="Escribí código o nombre para buscar...",
        dense=True,
        expand=True,
    )
    estado_ref = ft.Text(
        "Elegí el producto anterior en el catálogo.",
        size=11,
        color=interfaz.secundario,
    )
    lista_sug = ft.ListView(spacing=2, height=96, visible=False)

    def _elegir(cod: str, nom: str) -> None:
        seleccionado["codigo"] = cod
        input_ref.value = f"{cod} - {nom}"
        estado_ref.value = f"✓ Se insertará debajo de [{cod}] {nom}"
        estado_ref.color = colores.exito
        lista_sug.visible = False
        if getattr(interfaz, "page", None):
            interfaz.page.update()

    def _al_escribir(_e: Any) -> None:
        q_low = (input_ref.value or "").strip().lower()
        if not q_low:
            seleccionado["codigo"] = ""
            lista_sug.visible = False
            estado_ref.value = "Elegí el producto anterior en el catálogo."
            estado_ref.color = interfaz.secundario
            if getattr(interfaz, "page", None):
                interfaz.page.update()
            return

        if q_low in codigos_validos:
            cod_ex, nom_ex = codigos_validos[q_low]
            seleccionado["codigo"] = cod_ex
            estado_ref.value = f"✓ Se insertará debajo de [{cod_ex}] {nom_ex}"
            estado_ref.color = colores.exito
        else:
            seleccionado["codigo"] = ""
            estado_ref.value = "Seleccioná una coincidencia de la lista."
            estado_ref.color = ft.Colors.AMBER_400

        matches = [
            (c, n) for c, n in catalogo_ref if q_low in c.lower() or q_low in n.lower()
        ][:5]
        lista_sug.controls.clear()
        for c, n in matches:
            lista_sug.controls.append(
                ft.Container(
                    content=ft.Text(f"[{c}] {n}", size=11, color=interfaz.texto),
                    padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                    border_radius=4,
                    ink=True,
                    on_click=lambda _ev, cc=c, nn=n: _elegir(cc, nn),
                )
            )
        lista_sug.visible = bool(matches)
        if getattr(interfaz, "page", None):
            interfaz.page.update()

    input_ref.on_change = _al_escribir

    def _obtener_codigo() -> str:
        if seleccionado["codigo"]:
            return seleccionado["codigo"]
        raw = (input_ref.value or "").strip()
        cand = raw.split(" - ", 1)[0].strip()
        if cand.lower() in codigos_validos:
            return codigos_validos[cand.lower()][0]
        return ""

    return ft.Column([input_ref, lista_sug, estado_ref], spacing=4, tight=True), _obtener_codigo


def construir_tarjeta_producto_remito(
    interfaz: Any,
    prod: ProductoDetectadoRemito,
    catalogo_ref: list[tuple[str, str]],
) -> tuple[ft.Container, dict[str, Any]]:
    """Crea la tarjeta editable para un producto nuevo o inactivo detectado en el remito."""
    es_inactivo = prod.estado == "inactivo"
    chk = ft.Checkbox(value=True)
    badge = ft.Container(
        content=ft.Text(
            f"INACTIVO · Stock actual: {prod.stock_actual}" if es_inactivo else "NUEVO",
            size=10,
            weight=ft.FontWeight.BOLD,
            color=ft.Colors.WHITE,
        ),
        bgcolor=ft.Colors.ORANGE_700 if es_inactivo else ft.Colors.BLUE_700,
        padding=ft.Padding.symmetric(horizontal=7, vertical=2),
        border_radius=6,
    )
    txt_nombre = ft.TextField(
        label="Descripción del producto *",
        value=prod.nombre_actual if (es_inactivo and prod.nombre_actual) else prod.descripcion_remito,
        dense=True,
        expand=True,
    )
    txt_stock = ft.TextField(
        label="Stock inicial",
        value=str(prod.stock_actual if es_inactivo else 0),
        keyboard_type=ft.KeyboardType.NUMBER,
        dense=True,
        width=115,
    )

    controles_tarjeta: list[ft.Control] = [
        ft.Row(
            [
                chk,
                ft.Text(
                    f"Código [{prod.codigo}] · Remito: {prod.cantidad_remito} u.",
                    size=12,
                    weight=ft.FontWeight.BOLD,
                    color=interfaz.texto,
                    expand=True,
                ),
                badge,
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=6,
        ),
        ft.Row([txt_nombre, txt_stock], spacing=8, vertical_alignment=ft.CrossAxisAlignment.START),
    ]

    obtener_ref: Callable[[], str] = _sin_referencia
    if not es_inactivo and catalogo_ref:
        bloque_ref, obtener_ref = construir_selector_referencia(interfaz, catalogo_ref)
        controles_tarjeta.append(bloque_ref)

    tarjeta = ft.Container(
        content=ft.Column(controles_tarjeta, spacing=6, tight=True),
        padding=10,
        border_radius=8,
        border=ft.Border.all(1, interfaz.borde),
        bgcolor=ft.Colors.BLUE_GREY_900 if getattr(interfaz, "modo_oscuro", True) else ft.Colors.GREY_50,
    )
    return tarjeta, {
        "producto": prod,
        "checkbox": chk,
        "txt_nombre": txt_nombre,
        "txt_stock": txt_stock,
        "obtener_ref": obtener_ref,
    }

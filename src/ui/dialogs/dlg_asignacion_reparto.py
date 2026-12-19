"""Vista y diálogo Flet de asignación de reparto (`logistica` operativo / `administrador` solo lectura)."""

from __future__ import annotations

import os
from typing import Any, Callable

import flet as ft

from ...core.exceptions import OrderStoreError
from ...orders import es_logistica_cadete
from ..design import boton_cancelar, boton_primario
from .reparto_admin_views import (
    construir_fila_asignacion_activa,
    construir_fila_pedido_elegible,
    construir_resumen_cadetes_kpi,
)

VARIABLE_KILL_SWITCH_REPARTO = "STOCKAGENT_UI_REPARTO_CADETE"


def reparto_cadete_habilitado() -> bool:
    """Evalúa el kill switch `STOCKAGENT_UI_REPARTO_CADETE` (activo por defecto)."""
    raw = os.environ.get(VARIABLE_KILL_SWITCH_REPARTO, "1").strip().lower()
    return raw not in ("0", "false", "no", "off")


def _listar_cadetes_con_carga(user_store: Any, order_store: Any) -> list[dict[str, Any]]:
    if user_store is None:
        return []
    carga_map = order_store.obtener_resumen_carga_cadetes() if hasattr(order_store, "obtener_resumen_carga_cadetes") else {}
    resultado: list[dict[str, Any]] = []
    for u in user_store.list_users(include_master=False):
        if str(getattr(u, "role", "")).lower() != "cadete" or not getattr(u, "active", False):
            continue
        c = carga_map.get(u.username.lower(), {})
        resultado.append(
            {
                "username": u.username,
                "pendientes_aceptacion": int(c.get("pendientes_aceptacion", 0)),
                "en_reparto": int(c.get("en_reparto", 0)),
                "entregados_hoy": int(c.get("entregados_hoy", 0)),
                "gps_activo": bool(c.get("gps_activo", False)),
            }
        )
    return resultado


def construir_vista_asignacion_reparto(
    interfaz: Any,
    *,
    modo_dialogo: bool = False,
) -> tuple[ft.Control, Callable[[], None]]:
    """Construye la vista de coordinación de reparto (operativa para `logistica`, solo lectura para `administrador`)."""
    order_store = getattr(interfaz, "order_store", None)
    user_store = getattr(interfaz, "user_store", None)
    usuario_obj = getattr(interfaz, "usuario_actual", None)
    rol = str(getattr(usuario_obj, "role", "") or "").strip().lower()
    operador_user = str(getattr(usuario_obj, "username", "") or rol or "logistica")
    puede_asignar = rol == "logistica"
    seleccion_ids: set[int] = set()

    cadetes_carga = _listar_cadetes_con_carga(user_store, order_store) if order_store else []
    dd_cadete = ft.Dropdown(
        label="Cadete (rol cadete)",
        dense=True,
        width=240,
        value=cadetes_carga[0]["username"] if cadetes_carga else None,
        options=[ft.dropdown.Option(c["username"], c["username"]) for c in cadetes_carga],
    )
    txt_nota = ft.TextField(label="Nota / zona (opcional)", dense=True, expand=True, max_length=300)
    txt_buscar = ft.TextField(hint_text="Buscar remito o cliente...", dense=True, width=240, prefix_icon=ft.Icons.SEARCH)
    filtro_estado = ft.Dropdown(
        label="Estado asignación",
        dense=True,
        width=180,
        value="activos",
        options=[
            ft.dropdown.Option("activos", "Pendientes / En reparto"),
            ft.dropdown.Option("pendiente_aceptacion", "Pendiente QR"),
            ft.dropdown.Option("aceptado", "En reparto"),
            ft.dropdown.Option("entregado", "Entregados"),
        ],
    )
    zona_resumen = ft.Container()
    estado_txt = ft.Text("", size=12, color=interfaz.secundario)
    lista_pedidos = ft.ListView(expand=True, spacing=6, height=210)
    lista_asignaciones = ft.ListView(expand=True, spacing=6, height=230 if puede_asignar else 340)

    def _toggle_pedido(pedido_id: int, checked: bool) -> None:
        if checked:
            seleccion_ids.add(pedido_id)
        else:
            seleccion_ids.discard(pedido_id)
        estado_txt.value = f"{len(seleccion_ids)} pedido(s) seleccionado(s) para asignar."
        interfaz.page.update()

    def _desasignar(pedido_id: int) -> None:
        if not puede_asignar or order_store is None:
            return
        try:
            res = order_store.desasignar_pedido_reparto(pedido_id, usuario=operador_user, rol="logistica")
            seleccion_ids.discard(pedido_id)
            estado_txt.value = str(res.get("mensaje", "Pedido desasignado."))
            _recargar()
        except (OrderStoreError, PermissionError) as exc:
            estado_txt.value = str(exc)
            interfaz.page.update()

    def _recargar(_e: Any = None) -> None:
        if order_store is None:
            return
        cadetes_act = _listar_cadetes_con_carga(user_store, order_store)
        zona_resumen.content = construir_resumen_cadetes_kpi(cadetes_act, interfaz)
        dd_cadete.options = [ft.dropdown.Option(c["username"], c["username"]) for c in cadetes_act]
        if cadetes_act and not dd_cadete.value:
            dd_cadete.value = cadetes_act[0]["username"]

        asigs_todas = order_store.listar_asignaciones_reparto(limit=300)
        mapa_asig = {int(a["pedido_id"]): a for a in asigs_todas}

        if puede_asignar:
            termino = (txt_buscar.value or "").strip().lower()
            pedidos_elig = [
                p
                for p in order_store.listar_pedidos_por_estado_despacho(estados=("armado", "despachado"), limit=200)
                if es_logistica_cadete(getattr(p, "logistica", ""))
                and (
                    not termino
                    or termino in str(p.nota_pedido or "").lower()
                    or termino in str(p.cliente or "").lower()
                )
            ]
            lista_pedidos.controls = [
                construir_fila_pedido_elegible(
                    p,
                    seleccionado=int(p.id) in seleccion_ids,
                    asignacion_actual=mapa_asig.get(int(p.id)),
                    on_toggle=_toggle_pedido,
                    interfaz=interfaz,
                )
                for p in pedidos_elig
            ] or [ft.Text("No hay pedidos aptos para asignar con ese filtro.", size=12, color=interfaz.secundario)]

        f_est = str(filtro_estado.value or "activos")
        asigs_vis = (
            [a for a in asigs_todas if a.get("estado_asignacion") != "entregado"]
            if f_est == "activos"
            else [a for a in asigs_todas if a.get("estado_asignacion") == f_est]
        )
        lista_asignaciones.controls = [
            construir_fila_asignacion_activa(
                a,
                on_desasignar=_desasignar if puede_asignar else None,
                interfaz=interfaz,
            )
            for a in asigs_vis
        ] or [ft.Text("Sin asignaciones para el filtro seleccionado.", size=12, color=interfaz.secundario)]
        if getattr(interfaz, "page", None):
            try:
                interfaz.page.update()
            except Exception:
                pass

    def _asignar(_e: Any) -> None:
        if not puede_asignar or order_store is None:
            return
        cadete = str(dd_cadete.value or "").strip()
        if not cadete:
            estado_txt.value = "Selecciona un usuario activo con rol cadete."
            interfaz.page.update()
            return
        if not seleccion_ids:
            estado_txt.value = "Marca al menos un pedido de la lista."
            interfaz.page.update()
            return
        try:
            res = order_store.asignar_pedidos_a_cadete(
                pedido_ids=sorted(seleccion_ids),
                cadete_username=cadete,
                asignado_por=operador_user,
                nota=txt_nota.value or "",
                rol_asignador="logistica",
            )
            estado_txt.value = (
                f"Listo para {cadete}: {len(res.get('asignados', []))} asignado(s), "
                f"{len(res.get('reasignados', []))} reasignado(s), {len(res.get('rechazados', []))} rechazado(s)."
            )
            seleccion_ids.clear()
            txt_nota.value = ""
            _recargar()
        except (OrderStoreError, PermissionError) as exc:
            estado_txt.value = str(exc)
            interfaz.page.update()

    txt_buscar.on_change = _recargar
    filtro_estado.on_change = _recargar

    bloques: list[ft.Control] = [zona_resumen]
    if puede_asignar:
        bloques.extend([
            ft.Row([dd_cadete, txt_nota, boton_primario("Asignar seleccionados", ft.Icons.SEND, _asignar)], spacing=8, wrap=True),
            estado_txt,
            ft.Row([ft.Text("Pedidos aptos (solo Domicilio / Transporte)", size=13, weight=ft.FontWeight.BOLD, color=interfaz.texto), txt_buscar], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Container(content=lista_pedidos, height=200),
            ft.Divider(height=10),
        ])
    else:
        bloques.append(
            ft.Container(
                padding=10,
                border_radius=8,
                bgcolor=ft.Colors.with_opacity(0.12, ft.Colors.BLUE_500),
                border=ft.Border.all(1, ft.Colors.BLUE_400),
                content=ft.Text(
                    "Modo supervisión (solo lectura): la asignación y reasignación de pedidos a cadetes corresponde exclusivamente al rol Logística.",
                    size=12,
                    color=interfaz.texto,
                ),
            )
        )

    bloques.extend([
        ft.Row([ft.Text("Asignaciones de reparto", size=13, weight=ft.FontWeight.BOLD, color=interfaz.texto), filtro_estado], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        ft.Container(content=lista_asignaciones, height=220 if puede_asignar else 340),
    ])
    _recargar()

    col = ft.Column(bloques, spacing=8, tight=modo_dialogo, width=760 if modo_dialogo else None, scroll=ft.ScrollMode.AUTO, expand=not modo_dialogo)
    contenedor = ft.Container(
        expand=not modo_dialogo,
        bgcolor=interfaz.superficie if not modo_dialogo else None,
        border=ft.Border.all(1, interfaz.borde) if not modo_dialogo else None,
        border_radius=14 if not modo_dialogo else 0,
        padding=16 if not modo_dialogo else 0,
        content=col,
    )
    return contenedor, _recargar


def mostrar_asignacion_reparto(interfaz: Any, _evento: ft.Event | None = None) -> None:
    """Abre el diálogo de reparto: operativo para `logistica`, supervisión solo lectura para `administrador`."""
    if not reparto_cadete_habilitado():
        interfaz.notificar("El módulo Asignar Reparto está deshabilitado por configuración.")
        return
    if not interfaz.exigir_roles("logistica", "administrador"):
        return
    if getattr(interfaz, "order_store", None) is None:
        interfaz.notificar("No se encontró el almacenamiento de pedidos.")
        return

    rol = str(getattr(getattr(interfaz, "usuario_actual", None), "role", "")).strip().lower()
    titulo = "Asignar Reparto a Cadete" if rol == "logistica" else "Supervisión de Reparto (Solo Lectura)"
    vista, recargar = construir_vista_asignacion_reparto(interfaz, modo_dialogo=True)
    dialogo = ft.AlertDialog(
        modal=True,
        title=ft.Row([ft.Icon(ft.Icons.DELIVERY_DINING, color=ft.Colors.BLUE_500), ft.Text(titulo, weight=ft.FontWeight.BOLD)], spacing=8),
        content=vista,
        actions=[
            boton_cancelar("Actualizar", lambda _e: recargar(), icono=ft.Icons.REFRESH),
            boton_cancelar("Cerrar", lambda _e: interfaz.page.pop_dialog()),
        ],
    )
    interfaz.page.show_dialog(dialogo)


__all__ = [
    "VARIABLE_KILL_SWITCH_REPARTO",
    "construir_vista_asignacion_reparto",
    "mostrar_asignacion_reparto",
    "reparto_cadete_habilitado",
]

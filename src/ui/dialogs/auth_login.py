"""Pantalla principal de inicio de sesión."""

from __future__ import annotations

from datetime import datetime
import logging
from pathlib import Path
from typing import Any

import flet as ft

from ..design import colores_de, fijar_ocupado
from ..theme import ROJO
from .auth_styles import (
    _borde_espejo,
    _estilizar_campo_espejo,
    _gradiente_tarjeta_espejo,
    _sombra_espejo,
    limpiar_chrome_auth,
    notificar_fondo_3d_login,
    renderizar_en_fondo_espejo,
)

logger = logging.getLogger("stockagent")


def _enfocar_control(ctrl: Any) -> None:
    """Enfoca un control Flet de forma segura (soporta focus síncrono y asíncrono)."""
    try:
        fn = getattr(ctrl, "focus", None)
        if callable(fn):
            res = fn()
            if hasattr(res, "close"):
                res.close()
    except Exception:
        pass


def _construir_controles_utilidad_login(interfaz: Any, modo_oscuro: bool) -> ft.Row:
    """Botones discretos de tema Claro/Oscuro y pausa de animación 3D (WCAG 2.2.2)."""
    es_web = getattr(getattr(interfaz, "page", None), "web", False) is True
    botones: list[ft.Control] = []

    if es_web:
        pausado_inicial = bool(getattr(interfaz, "_login_bg_pausado", False))
        btn_pausa = ft.IconButton(
            icon=ft.Icons.PLAY_CIRCLE_OUTLINE if pausado_inicial else ft.Icons.PAUSE_CIRCLE_OUTLINE,
            icon_size=19,
            icon_color=interfaz.secundario,
            tooltip="Reanudar animación 3D del fondo" if pausado_inicial else "Pausar animación 3D del fondo",
        )

        def _alternar_pausa(_e: Any) -> None:
            nuevo = not bool(getattr(interfaz, "_login_bg_pausado", False))
            interfaz._login_bg_pausado = nuevo
            btn_pausa.icon = ft.Icons.PLAY_CIRCLE_OUTLINE if nuevo else ft.Icons.PAUSE_CIRCLE_OUTLINE
            btn_pausa.tooltip = "Reanudar animación 3D del fondo" if nuevo else "Pausar animación 3D del fondo"
            notificar_fondo_3d_login(interfaz, True, bool(getattr(interfaz, "modo_oscuro", True)), pausado=nuevo)
            try:
                interfaz.page.update()
            except Exception:
                pass

        btn_pausa.on_click = _alternar_pausa
        botones.append(btn_pausa)

    if callable(getattr(interfaz, "alternar_tema", None)):
        botones.append(
            ft.IconButton(
                icon=ft.Icons.WB_SUNNY_OUTLINED if modo_oscuro else ft.Icons.DARK_MODE_OUTLINED,
                icon_size=19,
                icon_color=ft.Colors.AMBER_300 if modo_oscuro else interfaz.secundario,
                tooltip="Cambiar a modo claro" if modo_oscuro else "Cambiar a modo oscuro",
                on_click=lambda e: interfaz.alternar_tema(e),
            )
        )

    return ft.Row(botones, spacing=2, tight=True, alignment=ft.MainAxisAlignment.END)


def _logo_badge(logo_bytes: bytes, container_size: int, image_size: int, radius: int, with_shadow: bool = False) -> ft.Container:
    return ft.Container(
        width=container_size,
        height=container_size,
        border_radius=radius,
        bgcolor=ft.Colors.with_opacity(0.92, ft.Colors.RED_50),
        border=ft.Border.all(1.5, ft.Colors.with_opacity(0.65, ft.Colors.WHITE)),
        shadow=(
            ft.BoxShadow(blur_radius=12, color=ft.Colors.with_opacity(0.25, ROJO), offset=ft.Offset(0, 4))
            if with_shadow
            else None
        ),
        alignment=ft.Alignment.CENTER,
        content=ft.Image(src=logo_bytes, width=image_size, height=image_size, fit=ft.BoxFit.CONTAIN),
    )


def _construir_panel_izquierdo_login(interfaz: Any, modo_oscuro: bool, logo_bytes: bytes, ancho_panel_izq: int, alto_tarjeta: int) -> ft.Container:
    gradiente_izq = (
        ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=[
                ft.Colors.with_opacity(0.28, ROJO),
                ft.Colors.with_opacity(0.12, ROJO),
                ft.Colors.with_opacity(0.08, ft.Colors.WHITE),
                ft.Colors.with_opacity(0.18, ROJO),
            ],
            stops=[0.0, 0.45, 0.62, 1.0],
        )
        if modo_oscuro
        else ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=[
                ft.Colors.with_opacity(0.85, ft.Colors.RED_50),
                ft.Colors.with_opacity(0.92, ft.Colors.WHITE),
                ft.Colors.with_opacity(0.75, ft.Colors.RED_100),
            ],
            stops=[0.0, 0.5, 1.0],
        )
    )

    items_branding = [
        (ft.Icons.INVENTORY_2_OUTLINED, "Control de stock y remitos en vivo"),
        (ft.Icons.QR_CODE_SCANNER, "Etiquetado QR y trazabilidad de bultos"),
        (ft.Icons.SHIELD_OUTLINED, "Acceso multi-equipo y auditoría por rol"),
    ]
    features_col = ft.Column(
        [
            ft.Row(
                [ft.Icon(icono, color=ROJO, size=18), ft.Text(label, size=12, color=interfaz.texto, expand=True)],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
            for icono, label in items_branding
        ],
        spacing=10,
        tight=True,
    )

    return ft.Container(
        width=ancho_panel_izq,
        height=alto_tarjeta,
        padding=36,
        alignment=ft.Alignment.CENTER_LEFT,
        gradient=gradiente_izq,
        border=ft.Border(right=ft.BorderSide(1, ft.Colors.with_opacity(0.22 if modo_oscuro else 0.45, ft.Colors.WHITE))),
        content=ft.Column(
            [
                ft.Column(
                    [
                        ft.Row(
                            [
                                _logo_badge(logo_bytes, 54, 44, 14, with_shadow=True),
                                ft.Column(
                                    [
                                        ft.Text("StockAgent", size=24, weight=ft.FontWeight.BOLD, color=interfaz.texto),
                                        ft.Text("Depósito Pasteur", size=13, color=interfaz.secundario),
                                    ],
                                    spacing=2,
                                    tight=True,
                                ),
                            ],
                            spacing=14,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        ft.Divider(
                            height=24,
                            color=ft.Colors.with_opacity(0.20, ft.Colors.WHITE) if modo_oscuro else interfaz.borde,
                        ),
                        ft.Text("Sistema de Gestión de Inventario, Pedidos y Despacho", size=16, weight=ft.FontWeight.BOLD, color=interfaz.texto),
                        ft.Text(
                            "Plataforma centralizada para control de stock en tiempo real, preparación de remitos, canjes y sincronización logística.",
                            size=13,
                            color=interfaz.secundario,
                        ),
                        ft.Container(height=4),
                        features_col,
                    ],
                    spacing=12,
                    tight=True,
                ),
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=12, vertical=6),
                    border_radius=20,
                    bgcolor=ft.Colors.with_opacity(0.08 if modo_oscuro else 0.55, ft.Colors.WHITE),
                    border=ft.Border.all(1, ft.Colors.with_opacity(0.18 if modo_oscuro else 0.4, ft.Colors.WHITE)),
                    content=ft.Row(
                        [
                            ft.Icon(ft.Icons.CIRCLE, color=ft.Colors.GREEN_400, size=10),
                            ft.Text("Servidor web activo en red local", size=12, color=interfaz.secundario),
                        ],
                        spacing=8,
                        tight=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            horizontal_alignment=ft.CrossAxisAlignment.START,
        ),
    )


def mostrar_inicio_sesion(interfaz: Any, error: str = "") -> None:
    """Pantalla de inicio de sesión adaptable con acabado cristal/espejo (Glassmorphism)."""
    es_movil = bool(getattr(interfaz, "es_pantalla_movil", False))
    modo_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    interfaz._modo_movil_previo = es_movil

    clave = ft.TextField(
        label="Contraseña",
        prefix_icon=ft.Icons.LOCK_OUTLINE,
        password=True,
        can_reveal_password=True,
        autocorrect=False,
        enable_suggestions=False,
        autofill_hints=[ft.AutofillHint.PASSWORD],
        on_submit=lambda e: iniciar(e),
    )
    usuario = ft.TextField(
        label="Usuario",
        prefix_icon=ft.Icons.PERSON_OUTLINE,
        autofocus=not es_movil,
        autocorrect=False,
        enable_suggestions=False,
        autofill_hints=[ft.AutofillHint.USERNAME],
        on_submit=lambda _e: _enfocar_control(clave),
    )
    _estilizar_campo_espejo(usuario, modo_oscuro)
    _estilizar_campo_espejo(clave, modo_oscuro)

    colores = colores_de(interfaz)
    mensaje = ft.Text(error, color=colores.error, size=12, expand=True)
    banner_error = ft.Container(
        visible=bool(error),
        bgcolor=ft.Colors.with_opacity(0.14 if modo_oscuro else 0.10, ROJO),
        border=ft.Border.all(1, ft.Colors.with_opacity(0.45, ROJO)),
        border_radius=10,
        padding=ft.Padding.symmetric(horizontal=10, vertical=8),
        content=ft.Row(
            [
                ft.Icon(ft.Icons.ERROR_OUTLINE, size=17, color=colores.error),
                mensaje,
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )
    btn_login_ref: list[ft.Button] = []
    en_progreso = [False]

    def iniciar(_evento: ft.Event) -> None:
        if en_progreso[0]:
            return
        en_progreso[0] = True
        for b in btn_login_ref:
            fijar_ocupado(b, True, "Ingresando…")
        try:
            interfaz.page.update()
        except Exception:
            pass

        try:
            nom_intento = (usuario.value or "").strip() or "desconocido"
            res = interfaz.user_store.authenticate_detailed(usuario.value or "", clave.value or "")
            if res.user is None:
                base_err = res.error or "Usuario o contraseña incorrectos, o cuenta inactiva."
                sugerencia = (
                    " Contactá a Master o Administrador si tu cuenta requiere desbloqueo."
                    if res.locked
                    else " Verificá tus credenciales e intentá nuevamente."
                )
                mensaje.value = base_err if base_err.endswith(".") and "contact" in base_err.lower() else f"{base_err}{sugerencia}"
                banner_error.visible = True
                try:
                    interfaz.order_store.registrar_auditoria(
                        usuario=nom_intento,
                        accion="CUENTA_BLOQUEADA" if res.locked else "LOGIN_FALLIDO",
                        detalle=res.error or "Intento de acceso fallido",
                    )
                except Exception:
                    pass
                logger.warning("Intento de login fallido para '%s': %s", nom_intento, res.error)
                for b in btn_login_ref:
                    fijar_ocupado(b, False)
                _enfocar_control(usuario if not (usuario.value or "").strip() else clave)
                interfaz.page.update()
                return

            interfaz.usuario_actual = res.user
            interfaz.ultima_actividad = datetime.now()
            try:
                interfaz.order_store.registrar_auditoria(
                    usuario=res.user.username,
                    accion="LOGIN_EXITOSO",
                    detalle=f"Inicio de sesión exitoso (rol: {res.user.role})",
                )
            except Exception:
                pass
            logger.info("Inicio de sesión exitoso: %s (%s)", res.user.username, res.user.role)
            if getattr(res.user, "must_change_password", False):
                interfaz.mostrar_cambio_clave_obligatorio()
            else:
                interfaz.construir()
        finally:
            en_progreso[0] = False
            for b in btn_login_ref:
                if getattr(b, "disabled", False):
                    fijar_ocupado(b, False)

    limpiar_chrome_auth(interfaz)

    logo_path = Path(__file__).resolve().parent.parent.parent / "img" / "ultratech.png"
    logo_bytes = logo_path.read_bytes() if logo_path.exists() else b""
    w_actual = getattr(interfaz.page, "width", None)
    if isinstance(w_actual, (int, float)) and w_actual > 0:
        interfaz._ancho_previo = float(w_actual)

    usar_layout_compacto = es_movil or interfaz.ancho_adaptable(880, margen=48) < 720
    if usar_layout_compacto:
        padding_tarjeta = 18
        ancho_tarjeta = interfaz.ancho_adaptable(350, margen=24)
        ancho_boton = max(220, ancho_tarjeta - (padding_tarjeta * 2))
        usuario.width = ancho_boton
        clave.width = ancho_boton
        encabezado_movil: list[ft.Control] = []
        if logo_bytes:
            encabezado_movil.append(_logo_badge(logo_bytes, 42, 32, 12))
        encabezado_movil.append(
            ft.Column(
                [
                    ft.Text("StockAgent", size=19, weight=ft.FontWeight.BOLD, color=interfaz.texto),
                    ft.Text("Depósito Pasteur · Iniciar sesión", size=12, color=interfaz.secundario),
                ],
                spacing=2,
                tight=True,
                expand=True,
            )
        )
        utilidades_login = _construir_controles_utilidad_login(interfaz, modo_oscuro)
        btn_ingresar_movil = ft.Button("Ingresar", icon=ft.Icons.LOGIN, on_click=iniciar, bgcolor=ROJO, color=ft.Colors.WHITE, width=ancho_boton, height=46)
        btn_login_ref.append(btn_ingresar_movil)
        tarjeta_contenido = ft.Container(
            width=ancho_tarjeta,
            padding=padding_tarjeta,
            gradient=_gradiente_tarjeta_espejo(modo_oscuro),
            blur=ft.Blur(20, 20),
            border=_borde_espejo(modo_oscuro),
            border_radius=18,
            shadow=_sombra_espejo(modo_oscuro),
            content=ft.Column(
                [
                    ft.Row([*encabezado_movil, utilidades_login], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    usuario,
                    clave,
                    banner_error,
                    btn_ingresar_movil,
                ],
                width=ancho_boton,
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                spacing=12,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
        )
        contenido_central: ft.Control = ft.Column(
            [tarjeta_contenido],
            tight=True,
            scroll=ft.ScrollMode.AUTO,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
    else:
        ancho_tarjeta = interfaz.ancho_adaptable(880, margen=48)
        ancho_panel_izq = 320 if ancho_tarjeta < 820 else 380
        padding_derecho = 28 if ancho_tarjeta < 820 else 40
        ancho_form = max(340, ancho_tarjeta - ancho_panel_izq)
        ancho_boton = ancho_form - (padding_derecho * 2)
        alto_tarjeta = 468
        usuario.width = ancho_boton
        clave.width = ancho_boton

        utilidades_login = _construir_controles_utilidad_login(interfaz, modo_oscuro)
        btn_ingresar_desk = ft.Button(
            "Ingresar al sistema",
            icon=ft.Icons.LOGIN,
            on_click=iniciar,
            bgcolor=ROJO,
            color=ft.Colors.WHITE,
            width=ancho_boton,
            height=46,
        )
        btn_login_ref.append(btn_ingresar_desk)
        panel_izquierdo = _construir_panel_izquierdo_login(interfaz, modo_oscuro, logo_bytes, ancho_panel_izq, alto_tarjeta)
        panel_derecho = ft.Container(
            width=ancho_form,
            padding=padding_derecho,
            alignment=ft.Alignment.CENTER,
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text("Iniciar sesión", size=28, weight=ft.FontWeight.BOLD, color=interfaz.texto, expand=True),
                            utilidades_login,
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(
                        "Ingresa tu usuario y contraseña para acceder al panel de control.",
                        size=14,
                        color=interfaz.secundario,
                    ),
                    ft.Container(height=2),
                    usuario,
                    clave,
                    banner_error,
                    ft.Container(height=2),
                    btn_ingresar_desk,
                ],
                width=ancho_boton,
                tight=True,
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                scroll=ft.ScrollMode.AUTO,
                spacing=14,
            ),
        )
        tarjeta_contenido = ft.Container(
            width=ancho_tarjeta,
            gradient=_gradiente_tarjeta_espejo(modo_oscuro),
            blur=ft.Blur(22, 22),
            border=_borde_espejo(modo_oscuro),
            border_radius=20,
            shadow=_sombra_espejo(modo_oscuro),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=ft.Row([panel_izquierdo, panel_derecho], spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        )
        reflejo_espejo = ft.Container(
            width=ancho_tarjeta - 16,
            height=28,
            border_radius=ft.BorderRadius.only(top_left=20, top_right=20),
            gradient=ft.LinearGradient(
                begin=ft.Alignment.TOP_CENTER,
                end=ft.Alignment.BOTTOM_CENTER,
                colors=[
                    ft.Colors.with_opacity(0.14 if modo_oscuro else 0.25, ft.Colors.WHITE),
                    ft.Colors.with_opacity(0.05 if modo_oscuro else 0.08, ROJO),
                    ft.Colors.TRANSPARENT,
                ],
                stops=[0.0, 0.45, 1.0],
            ),
            blur=ft.Blur(8, 8),
        )
        contenido_central = ft.Column(
            [tarjeta_contenido, reflejo_espejo],
            spacing=2,
            tight=True,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )

    renderizar_en_fondo_espejo(interfaz, contenido_central, es_movil, modo_oscuro)

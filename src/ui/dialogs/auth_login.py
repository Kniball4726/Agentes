"""Pantalla principal de inicio de sesión."""

from __future__ import annotations

from datetime import datetime
import logging
from pathlib import Path
from typing import Any

import flet as ft

from ..design import colores_de, fijar_ocupado
from ..theme import ROJO
from .auth_login_panels import (
    _construir_controles_utilidad_login,
    _construir_panel_izquierdo_login,
    _logo_badge,
)
from .auth_styles import (
    _borde_espejo,
    _estilizar_campo_espejo,
    _gradiente_tarjeta_espejo,
    _sombra_espejo,
    boton_cta_auth,
    limpiar_chrome_auth,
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
        btn_ingresar_movil = boton_cta_auth(
            "Ingresar",
            ft.Icons.LOGIN,
            width=ancho_boton,
            es_movil=True,
            on_click=iniciar,
        )
        btn_login_ref.append(btn_ingresar_movil)
        tarjeta_contenido = ft.Container(
            width=ancho_tarjeta,
            padding=padding_tarjeta,
            gradient=_gradiente_tarjeta_espejo(modo_oscuro),
            blur=ft.Blur(12, 12),
            border=_borde_espejo(modo_oscuro),
            border_radius=16,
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
        ancho_tarjeta = interfaz.ancho_adaptable(780, margen=48)
        ancho_panel_izq = 270 if ancho_tarjeta < 760 else 300
        padding_derecho = 24 if ancho_tarjeta < 760 else 30
        ancho_form = max(320, ancho_tarjeta - ancho_panel_izq)
        ancho_boton = ancho_form - (padding_derecho * 2)
        alto_tarjeta = 416
        usuario.width = ancho_boton
        clave.width = ancho_boton

        utilidades_login = _construir_controles_utilidad_login(interfaz, modo_oscuro)
        btn_ingresar_desk = boton_cta_auth(
            "Ingresar al sistema",
            ft.Icons.LOGIN,
            width=ancho_boton,
            es_movil=False,
            on_click=iniciar,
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
                            ft.Text("Iniciar sesión", size=24, weight=ft.FontWeight.BOLD, color=interfaz.texto, expand=True),
                            utilidades_login,
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(
                        "Ingresa tu usuario y contraseña para acceder al panel de control.",
                        size=13,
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
                spacing=12,
            ),
        )
        tarjeta_contenido = ft.Container(
            width=ancho_tarjeta,
            gradient=_gradiente_tarjeta_espejo(modo_oscuro),
            blur=ft.Blur(14, 14),
            border=_borde_espejo(modo_oscuro),
            border_radius=16,
            shadow=_sombra_espejo(modo_oscuro),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=ft.Row([panel_izquierdo, panel_derecho], spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        )
        reflejo_espejo = ft.Container(
            width=ancho_tarjeta - 16,
            height=20,
            border_radius=ft.BorderRadius.only(top_left=16, top_right=16),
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

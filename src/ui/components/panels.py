"""Componentes visuales del panel principal: tarjetas de métricas e informes de actividad."""

from typing import Any

import flet as ft

from ..design import es_viewport_estrecho, fila_cabecera_responsiva, grilla_tarjetas_responsiva
from ..theme import ROJO
from .admin_operations_bar import construir_panel_seguimiento_admin
from .card_styles import (
    RADIO_TARJETA_ITEM,
    sombra_tarjeta_sync,
    tarjeta_accion_rapida_sync,
    tarjeta_kpi_sync,
    tarjeta_panel_sync,
)
from .operador_order_search import (
    ALTURA_BARRA_BUSCADOR_OPERADOR_PX,
    buscador_operador_habilitado,
    construir_bloque_buscador_operador,
)


def construir_panel_metricas(interfaz: Any) -> ft.Control:
    """Genera las tarjetas KPI estilo Syncfusion para la jornada activa según el rol."""
    if interfaz.usuario_actual and interfaz.usuario_actual.role == "master":
        metricas = [
            ("Usuarios Registrados", "usuarios_total", ft.Icons.GROUP, ft.Colors.BLUE_500, "Cuentas IAM"),
            ("Cuentas Activas", "usuarios_activos", ft.Icons.VERIFIED_USER, ft.Colors.GREEN_500, "Habilitadas"),
            ("Eventos Auditoría", "auditoria_eventos", ft.Icons.SECURITY, ROJO, "Bitácora forense"),
            ("Copias de Respaldo", "backups_total", ft.Icons.BACKUP, ft.Colors.PURPLE_500, "Respaldos .ZIP"),
            ("Espacio en Disco", "telemetria_disco", ft.Icons.STORAGE, ft.Colors.AMBER_500, "Almacenamiento"),
            ("Salud Servidor", "telemetria_salud", ft.Icons.HEALTH_AND_SAFETY, ft.Colors.TEAL_500, "Estado en vivo"),
        ]
    elif interfaz.usuario_actual and interfaz.usuario_actual.role in ("picker", "administrador", "logistica", "despachador", "cadete", "consulta"):
        # Administrador, Picker, Despachador y Consulta usan sus propios paneles/KPIs dedicados
        # en lugar de la hilera clásica del operador ("PDF de la jornada", "Canjes", etc.).
        if hasattr(interfaz, "contadores") and isinstance(interfaz.contadores, dict):
            for clave in ("pdf", "canjes", "ml", "total", "informes", "quiebres"):
                interfaz.contadores[clave] = ft.Text("0", visible=False)
        return ft.Container(visible=False, height=0)
    else:
        metricas = [
            ("PDF de la jornada", "pdf", ft.Icons.DESCRIPTION, ROJO, "Remitos procesados"),
            ("Canjes de la jornada", "canjes", ft.Icons.SHOPPING_BAG, ft.Colors.AMBER_500, "Planillas canje"),
            ("Pedidos ML", "ml", ft.Icons.LOCAL_SHIPPING, ft.Colors.BLUE_500, "Mercado Libre"),
            ("Total Jornada", "total", ft.Icons.RECEIPT_LONG, ft.Colors.GREEN_500, "Pedidos activos"),
            ("Informes", "informes", ft.Icons.INSERT_CHART, ft.Colors.PURPLE_500, "Comprobantes"),
        ]

    estrecho = es_viewport_estrecho(interfaz)
    tarjetas = []
    for titulo, clave, icono, color_acento, subtitulo in metricas:
        valor = ft.Text(
            "0",
            size=20 if estrecho else 23,
            weight=ft.FontWeight.BOLD,
            color=interfaz.texto,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        interfaz.contadores[clave] = valor
        tarjetas.append(
            tarjeta_kpi_sync(
                interfaz,
                titulo=titulo,
                valor_control=valor,
                icono=icono,
                color_acento=color_acento,
                subtitulo=subtitulo,
                compacto=estrecho,
            )
        )
    return grilla_tarjetas_responsiva(
        tarjetas,
        interfaz=interfaz,
        compacto=True,
        spacing=8 if estrecho else 10,
        run_spacing=8 if estrecho else 10,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )


def altura_tarjetas_actividad_desktop(interfaz: Any) -> int:
    """Calcula una altura uniforme para las tarjetas inferiores en escritorio."""
    page = getattr(interfaz, "page", None)
    alto = getattr(page, "height", None)
    if isinstance(alto, (int, float)) and not isinstance(alto, bool) and alto > 0:
        pos_sidebar = getattr(interfaz, "posicion_sidebar", "izquierda")
        descuento_barra = 56 if pos_sidebar in ("arriba", "abajo") else 0
        rol = str(getattr(getattr(interfaz, "usuario_actual", None), "role", "")).lower()
        descuento_rapido = 0 if rol in ("consulta", "despachador", "cadete", "logistica", "") else 104
        descuento_buscador = (
            ALTURA_BARRA_BUSCADOR_OPERADOR_PX
            if rol == "operador" and buscador_operador_habilitado()
            else 0
        )
        return max(320, int(alto) - 306 - descuento_rapido - descuento_barra - descuento_buscador)
    return 420


def construir_panel_informes_actividad(interfaz: Any) -> ft.Control:
    """Genera el panel principal:
    - Lado izquierdo: Pedidos preparados en vivo del turno con contador de bultos acumulados y fecha.
    - Lado derecho: Pedidos armados por fecha (para Operador), eventos de auditoría (para Master) o Informes generados.
    """
    interfaz._panel_tarjetas_row = None
    es_master = bool(interfaz.usuario_actual and interfaz.usuario_actual.role == "master")
    es_picker = bool(interfaz.usuario_actual and interfaz.usuario_actual.role == "picker")
    es_operador = bool(interfaz.usuario_actual and interfaz.usuario_actual.role == "operador")
    es_despachador = bool(interfaz.usuario_actual and interfaz.usuario_actual.role == "despachador")
    es_cadete = bool(interfaz.usuario_actual and interfaz.usuario_actual.role == "cadete")
    es_logistica = bool(interfaz.usuario_actual and interfaz.usuario_actual.role == "logistica")
    es_consulta = bool(interfaz.usuario_actual and interfaz.usuario_actual.role == "consulta")
    es_movil = bool(interfaz.es_pantalla_movil)
    apilar_vertical = es_movil or es_viewport_estrecho(interfaz, umbral=900.0)
    if es_logistica:
        from ..dialogs.dlg_asignacion_reparto import construir_vista_asignacion_reparto
        vista_log, refrescar_log = construir_vista_asignacion_reparto(
            interfaz, modo_dialogo=False
        )
        interfaz._refrescar_modulo_logistica = refrescar_log
        interfaz._refrescar_modulo_cadete = None
        interfaz._refrescar_modulo_despacho = None
        interfaz._refrescar_panel_consulta = None
        return vista_log
    interfaz._refrescar_modulo_logistica = None
    if es_cadete:
        from ..dialogs.dlg_mis_entregas_cadete import construir_vista_mis_entregas_cadete
        vista_cadete, refrescar_cadete = construir_vista_mis_entregas_cadete(
            interfaz, modo_dialogo=False
        )
        interfaz._refrescar_modulo_cadete = refrescar_cadete
        interfaz._refrescar_modulo_despacho = None
        interfaz._refrescar_panel_consulta = None
        return vista_cadete
    interfaz._refrescar_modulo_cadete = None
    if es_despachador:
        from ..dialogs.dlg_modulo_despacho import construir_vista_modulo_despacho
        vista_despacho, refrescar_despacho = construir_vista_modulo_despacho(
            interfaz, modo_dialogo=False
        )
        interfaz._refrescar_modulo_despacho = refrescar_despacho
        interfaz._refrescar_panel_consulta = None
        return vista_despacho
    interfaz._refrescar_modulo_despacho = None
    if es_consulta:
        from .consulta_dashboard import construir_vista_consulta_clasificada
        vista_consulta, refrescar_consulta = construir_vista_consulta_clasificada(interfaz)
        interfaz._refrescar_panel_consulta = refrescar_consulta
        return vista_consulta
    interfaz._refrescar_panel_consulta = None
    if es_master:
        titulo_derecha = "Eventos de auditoría recientes"
        subtitulo_derecha = "Trazabilidad forense de seguridad e IAM"
        icono_derecha = ft.Icons.SECURITY
        color_derecha = ROJO
    elif es_operador:
        titulo_derecha = "Pedidos armados por fecha"
        subtitulo_derecha = "Resumen histórico agrupado por jornada"
        icono_derecha = ft.Icons.CALENDAR_MONTH
        color_derecha = ft.Colors.BLUE_500
    else:
        titulo_derecha = "Informes generados"
        subtitulo_derecha = "Comprobantes, remitos y planillas recientes"
        icono_derecha = ft.Icons.DESCRIPTION
        color_derecha = ft.Colors.PURPLE_500

    # En pantallas móviles o apiladas el dashboard usa scroll=AUTO (altura vertical no acotada).
    # Por ello desactivamos expand=True vertical y asignamos alturas acotadas
    # a los ListView para evitar excepciones RenderFlex / RenderViewport en Flutter.
    interfaz.lista_informes.expand = not apilar_vertical
    interfaz.lista_informes.height = 240 if apilar_vertical else None
    interfaz.lista_pedidos_preparados.expand = not apilar_vertical
    interfaz.lista_pedidos_preparados.height = 260 if apilar_vertical else None

    tarjeta_der = tarjeta_panel_sync(
        interfaz,
        titulo=titulo_derecha,
        subtitulo=subtitulo_derecha,
        icono=icono_derecha,
        color_acento=color_derecha,
        contenido=interfaz.lista_informes,
        expand=not apilar_vertical,
    )

    # El Administrador dispone del panel ejecutivo de estadísticas y flujo de stock en tiempo real
    es_admin = bool(interfaz.usuario_actual and interfaz.usuario_actual.role == "administrador")
    if es_admin:
        from .admin_flow_analytics import construir_panel_analitica_flujo_admin
        panel_flujo = construir_panel_analitica_flujo_admin(interfaz)
        if panel_flujo:
            return panel_flujo

    # El usuario Master no gestiona ni visualiza pedidos operativos (Segregación SoD)
    # El rol Picker se dedica exclusivamente al picking/despacho y no debe ver pedidos armados
    if es_master or es_picker:
        return tarjeta_der

    # Panel LADO IZQUIERDO: Pedidos preparados en tiempo real (estilo Syncfusion Card)
    banner_turno = ft.Container(
        bgcolor=ft.Colors.with_opacity(0.12, ROJO) if interfaz.modo_oscuro else ft.Colors.RED_50,
        border=ft.Border.all(1, ft.Colors.with_opacity(0.28, ROJO)),
        border_radius=RADIO_TARJETA_ITEM,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        padding=ft.Padding.symmetric(horizontal=12, vertical=8),
        content=fila_cabecera_responsiva(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(
                                ft.Icons.CALENDAR_TODAY,
                                size=14,
                                color=ft.Colors.RED_300 if interfaz.modo_oscuro else ROJO,
                            ),
                            interfaz.header_pedidos_fecha,
                        ],
                        spacing=6,
                        tight=True,
                    ),
                    interfaz.header_pedidos_subtitulo,
                ],
                spacing=2,
                tight=True,
            ),
            ft.Container(
                content=interfaz.header_pedidos_bultos,
                bgcolor=ROJO,
                padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                border_radius=14,
                shadow=sombra_tarjeta_sync(bool(interfaz.modo_oscuro), sutil=True),
            ),
        ),
    )
    contenido_izq = ft.Column(
        [banner_turno, interfaz.lista_pedidos_preparados],
        expand=not apilar_vertical,
        tight=apilar_vertical,
        spacing=8,
    )
    tarjeta_izq = tarjeta_panel_sync(
        interfaz,
        titulo="Pedidos preparados del turno",
        subtitulo="Actividad operativa en tiempo real",
        icono=ft.Icons.LOCAL_SHIPPING,
        color_acento=ROJO,
        contenido=contenido_izq,
        expand=not apilar_vertical,
    )

    if apilar_vertical:
        contenedor_tarjetas: ft.Control = ft.Column(
            [
                tarjeta_izq,
                tarjeta_der,
            ],
            spacing=12,
            tight=True,
        )
        if es_operador:
            return construir_bloque_buscador_operador(
                interfaz,
                contenedor_tarjetas,
                apilar_vertical=True,
            )
        return contenedor_tarjetas

    alto_desktop = altura_tarjetas_actividad_desktop(interfaz)
    fila_tarjetas = ft.Row(
        [
            tarjeta_izq,
            tarjeta_der,
        ],
        spacing=12,
        expand=True,
        height=alto_desktop,
        vertical_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    interfaz._panel_tarjetas_row = fila_tarjetas
    if es_operador:
        return construir_bloque_buscador_operador(
            interfaz,
            fila_tarjetas,
            apilar_vertical=False,
            altura_desktop=alto_desktop,
        )
    return fila_tarjetas



def construir_panel_acceso_rapido(interfaz: Any) -> ft.Control:
    """Genera el panel de accesos rápidos táctiles según el rol del usuario:
    - Master: Accesos rápidos de seguridad.
    - Picker: Ingreso, Egreso y Descontar Mercado Libre.
    - Administrador: Sin accesos rápidos táctiles (solo seguimiento operativo en vivo).
    - Operador: Cargar Pedido, Ingreso y Egreso.
    - Consulta / Otros: Oculto.
    """
    rol = str(getattr(getattr(interfaz, "usuario_actual", None), "role", "")).lower()
    if rol in ("consulta", "despachador", "cadete", "logistica", ""):
        return ft.Container(height=0, visible=False)

    es_movil = bool(getattr(interfaz, "es_pantalla_movil", False))
    es_estrecho = es_viewport_estrecho(interfaz, umbral=900.0)

    # El Administrador no tiene tarjetas de accesos rápidos; en su lugar muestra el seguimiento operativo en vivo
    if rol == "administrador":
        panel_seg = construir_panel_seguimiento_admin(interfaz, es_movil=es_movil)
        if panel_seg:
            titulo_seg = ft.Row(
                [
                    ft.Icon(ft.Icons.TIMELAPSE, size=16, color=ROJO),
                    ft.Text(
                        "Seguimiento Operativo en Vivo",
                        size=13,
                        weight=ft.FontWeight.BOLD,
                        color=interfaz.texto,
                    ),
                ],
                spacing=6,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
            return ft.Container(
                content=(
                    ft.Column([titulo_seg, panel_seg], spacing=6)
                    if es_estrecho
                    else fila_cabecera_responsiva(titulo_seg, panel_seg)
                ),
                padding=ft.Padding.only(bottom=4),
            )
        return ft.Container(height=0, visible=False)

    items_config = []
    if rol == "master":
        items_config = [
            (
                "Gestionar Usuarios",
                "Control de cuentas y credenciales IAM",
                ft.Icons.MANAGE_ACCOUNTS,
                ft.Colors.BLUE_600,
                interfaz.mostrar_gestion_usuarios,
            ),
            (
                "Registro de Auditoría",
                "Trazabilidad forense e historial de eventos",
                ft.Icons.SECURITY,
                ROJO,
                interfaz.mostrar_registro_auditoria,
            ),
        ]
    elif rol == "picker":
        items_config = [
            (
                "Descontar Mercado Libre",
                "Escaneo de paquetes y etiquetas ML",
                ft.Icons.STOREFRONT,
                ft.Colors.AMBER_600,
                interfaz.mostrar_descuento_mercado_libre,
            ),
            (
                "Ingreso de Stock",
                "Entrada rápida / Fábrica",
                ft.Icons.INPUT,
                ft.Colors.GREEN_700,
                interfaz.mostrar_dialogo_ingreso_rapido,
            ),
            (
                "Egreso de Stock",
                "Salida rápida de mercadería",
                ft.Icons.OUTPUT,
                ft.Colors.DEEP_ORANGE_600,
                interfaz.mostrar_dialogo_salida_rapida,
            ),
        ]
    elif rol == "operador":
        items_config = [
            (
                "Cargar / Armar Pedido",
                "Nuevo remito o canje",
                ft.Icons.POST_ADD,
                ft.Colors.BLUE_600,
                interfaz.mostrar_crear_pedido,
            ),
            (
                "Ingreso de Stock",
                "Entrada rápida de fábrica",
                ft.Icons.INPUT,
                ft.Colors.GREEN_700,
                interfaz.mostrar_dialogo_ingreso_rapido,
            ),
            (
                "Egreso de Stock",
                "Salida rápida de mercadería",
                ft.Icons.OUTPUT,
                ft.Colors.DEEP_ORANGE_600,
                interfaz.mostrar_dialogo_salida_rapida,
            ),
        ]

    if not items_config:
        return ft.Container(height=0, visible=False)

    tarjetas = [
        tarjeta_accion_rapida_sync(
            interfaz,
            titulo=titulo,
            subtitulo=subtitulo,
            icono=icono,
            color_acento=color_icono,
            on_click=accion,
        )
        for titulo, subtitulo, icono, color_icono, accion in items_config
    ]

    contenedor_tarjetas = grilla_tarjetas_responsiva(
        tarjetas,
        interfaz=interfaz,
        compacto=False,
        spacing=8 if es_movil else 10,
        run_spacing=8 if es_movil else 10,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )

    titulo_rapido = "Accesos Rápidos de Seguridad y Control" if rol == "master" else "Accesos Rápidos de Operación"
    icono_rapido = ft.Icons.SECURITY if rol == "master" else ft.Icons.FLASH_ON

    cabecera = ft.Row(
        [
            ft.Icon(icono_rapido, size=16, color=ROJO),
            ft.Text(titulo_rapido, size=13, weight=ft.FontWeight.BOLD, color=interfaz.texto),
        ],
        spacing=6,
    )

    return ft.Container(
        content=ft.Column(
            [
                cabecera,
                contenedor_tarjetas,
            ],
            spacing=8,
            tight=True,
        ),
        padding=ft.Padding.only(bottom=4),
    )

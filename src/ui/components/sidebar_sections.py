"""Definición de secciones de menú, categorías y permisos por rol para el Sidebar."""

from __future__ import annotations

from typing import Any, Callable
import flet as ft

from ..design import altura_boton
from ..dialogs.dlg_ayuda_interactiva import mostrar_centro_ayuda_interactiva
from ..dialogs.dlg_envios_sin_entrega import envios_sin_entrega_habilitado
from ..dialogs.dlg_asignacion_reparto import reparto_cadete_habilitado
from ..dialogs.dlg_mapa_clientes import mapa_clientes_habilitado
from ..dialogs.dlg_preferencias import mostrar_dialogo_preferencias
from ..help import envolver_accion_con_ayuda
from .sidebar_button_styles import (
    color_categoria_sidebar,
    estilo_boton_flat_icono_sync,
    extraer_etiqueta_pendiente,
)


def _callback_opcional(interfaz: Any, nombre_metodo: str) -> Callable[[Any], None]:
    """Resuelve métodos opcionales en `interfaz` sin romper mocks mínimos en pruebas."""
    def _ejecutar(_evento: Any = None) -> None:
        fn = getattr(interfaz, nombre_metodo, None)
        if callable(fn):
            fn()

    return _ejecutar


def _items_envios_sin_entrega(interfaz: Any) -> list[tuple[str, ft.IconData, Callable[..., Any]]]:
    """Devuelve la entrada de bandeja salvo que el kill switch esté desactivado."""
    if not envios_sin_entrega_habilitado():
        return []
    return [
        (
            "Envíos sin entrega",
            ft.Icons.PENDING_ACTIONS,
            _callback_opcional(interfaz, "mostrar_envios_sin_entrega"),
        )
    ]


def _items_mapa_clientes(interfaz: Any) -> list[tuple[str, ft.IconData, Callable[..., Any]]]:
    """Devuelve la entrada del Mapa de Clientes salvo que el kill switch esté desactivado."""
    if not mapa_clientes_habilitado():
        return []
    return [
        (
            "Mapa de Clientes",
            ft.Icons.MAP,
            _callback_opcional(interfaz, "mostrar_mapa_clientes"),
        )
    ]


def _items_asignar_reparto(interfaz: Any) -> list[tuple[str, ft.IconData, Callable[..., Any]]]:
    """Devuelve la entrada Asignar Reparto salvo que el kill switch esté desactivado."""
    if not reparto_cadete_habilitado():
        return []
    return [
        (
            "Asignar Reparto",
            ft.Icons.DELIVERY_DINING,
            _callback_opcional(interfaz, "mostrar_asignacion_reparto"),
        )
    ]


def _seccion_clientes(interfaz: Any) -> SeccionMenu:
    """Desplegable minimalista CLIENTES con Gestión de Clientes y Mapa de Clientes."""
    return SeccionMenu(
        titulo="CLIENTES",
        icono=ft.Icons.PEOPLE_ALT,
        items=[
            ("Gestión de Clientes", ft.Icons.PEOPLE_ALT, _callback_opcional(interfaz, "mostrar_gestion_clientes")),
            *_items_mapa_clientes(interfaz),
        ],
    )


def _crear_boton_cierre_jornada(interfaz: Any, ancho: int | None = 218) -> ft.Button:
    """Genera y registra el botón de Cierre de Jornada con ícono semántico y contador dinámico."""
    es_oscuro = bool(getattr(interfaz, "modo_oscuro", True))
    color_icono = color_categoria_sidebar("FÁBRICA Y CONTROL", es_oscuro)
    accion_cierre = envolver_accion_con_ayuda(interfaz, "Cierre de Jornada", interfaz.mostrar_cierre_jornada)
    btn = interfaz.boton("Cierre de Jornada", ft.Icons.TASK_ALT, accion_cierre)
    if ancho is not None:
        btn.width = ancho
    btn.icon = ft.Icons.TASK_ALT
    btn.icon_color = color_icono
    btn.bgcolor = ft.Colors.TRANSPARENT
    btn.color = interfaz.texto
    btn.elevation = 0
    btn.height = altura_boton("md", es_movil=bool(getattr(interfaz, "es_pantalla_movil", False)))
    btn.style = estilo_boton_flat_icono_sync(interfaz.texto, color_icono, modo_oscuro=es_oscuro)
    interfaz.btn_cierre_jornada = btn
    if not hasattr(interfaz, "botones_cierre_jornada") or interfaz.botones_cierre_jornada is None:
        interfaz.botones_cierre_jornada = []
    if btn not in interfaz.botones_cierre_jornada:
        interfaz.botones_cierre_jornada.append(btn)
    total_p = 0
    if hasattr(interfaz, "order_store") and interfaz.order_store:
        try:
            conteo_init = interfaz.order_store.contar_pedidos_pendientes_cierre_por_tipo()
            total_p = int(conteo_init.get("total", 0))
        except Exception:
            total_p = 0
    btn.disabled = (total_p == 0)
    btn.content = f"Cierre de Jornada ({total_p})" if total_p > 0 else "Cierre de Jornada"
    btn.tooltip = (
        "No hay pedidos pendientes de cierre"
        if total_p == 0
        else f"{total_p} pedido(s) pendiente(s) de cierre"
    )
    return btn


class SeccionMenu:
    """Definición canónica de una sección o módulo del sistema."""

    def __init__(
        self,
        titulo: str,
        icono: ft.IconData,
        items: list[tuple[str, ft.IconData, Callable[..., Any]]],
        es_control_cierre: bool = False,
    ):
        self.titulo = titulo
        self.icono = icono
        self.items = items
        self.es_control_cierre = es_control_cierre


def obtener_secciones_rol(interfaz: Any) -> list[SeccionMenu]:
    """Retorna la lista de secciones agrupadas por función según el rol actual."""
    rol = interfaz.usuario_actual.role if interfaz.usuario_actual else "consulta"

    herramientas_comunes = [
        ("Preferencias de Interfaz", ft.Icons.TUNE, lambda _: mostrar_dialogo_preferencias(interfaz)),
        ("Chat Interno", ft.Icons.CHAT_BUBBLE, interfaz.alternar_chat_flotante),
        ("Ayuda Interactiva (Botones)", ft.Icons.HELP_CENTER, lambda _: mostrar_centro_ayuda_interactiva(interfaz)),
        ("Manual de Uso", ft.Icons.MENU_BOOK, interfaz.mostrar_manual_usuario),
        ("Búsqueda Rápida (F2)", ft.Icons.SEARCH, interfaz.mostrar_command_palette),
    ]

    if rol == "logistica":
        return [
            SeccionMenu(
                titulo="LOGÍSTICA Y REPARTO",
                icono=ft.Icons.DELIVERY_DINING,
                items=[
                    *_items_asignar_reparto(interfaz),
                    *_items_mapa_clientes(interfaz),
                    *_items_envios_sin_entrega(interfaz),
                    ("Historial de Pedidos", ft.Icons.RECEIPT_LONG, _callback_opcional(interfaz, "mostrar_historial_pedidos")),
                ],
            ),
            SeccionMenu(
                titulo="HERRAMIENTAS",
                icono=ft.Icons.BUILD,
                items=herramientas_comunes,
            ),
        ]

    if rol == "cadete":
        return [
            SeccionMenu(
                titulo="REPARTO",
                icono=ft.Icons.DELIVERY_DINING,
                items=[
                    ("Mis Entregas", ft.Icons.DELIVERY_DINING, _callback_opcional(interfaz, "mostrar_mis_entregas_cadete")),
                    ("Mapa de Reparto", ft.Icons.MAP, _callback_opcional(interfaz, "mostrar_mapa_clientes")),
                ],
            ),
            SeccionMenu(
                titulo="HERRAMIENTAS",
                icono=ft.Icons.BUILD,
                items=herramientas_comunes,
            ),
        ]

    if rol == "despachador":
        herramientas_despachador = [
            ("Preferencias de Interfaz", ft.Icons.TUNE, lambda _: mostrar_dialogo_preferencias(interfaz)),
            ("Chat Interno", ft.Icons.CHAT_BUBBLE, interfaz.alternar_chat_flotante),
            ("Ayuda Interactiva (Botones)", ft.Icons.HELP_CENTER, lambda _: mostrar_centro_ayuda_interactiva(interfaz)),
            ("Búsqueda Rápida (F2)", ft.Icons.SEARCH, interfaz.mostrar_command_palette),
        ]
        return [
            SeccionMenu(
                titulo="DESPACHO",
                icono=ft.Icons.LOCAL_SHIPPING,
                items=[
                    ("Despacho", ft.Icons.QR_CODE_SCANNER, interfaz.mostrar_modulo_despacho),
                    *_items_mapa_clientes(interfaz),
                    *_items_envios_sin_entrega(interfaz),
                ],
            ),
            SeccionMenu(
                titulo="HERRAMIENTAS",
                icono=ft.Icons.BUILD,
                items=herramientas_despachador,
            ),
        ]

    if rol == "picker":
        return [
            SeccionMenu(
                titulo="PICKING Y E-COMMERCE",
                icono=ft.Icons.LOCAL_SHIPPING,
                items=[
                    ("Ola de Picking", ft.Icons.WAVES, lambda _: interfaz.mostrar_dialogo_ola_picking()),
                    ("Preparar Mercado Full", ft.Icons.LOCAL_SHIPPING, interfaz.mostrar_picking_guiado_full),
                    ("Descontar Mercado Libre", ft.Icons.STOREFRONT, interfaz.mostrar_descuento_mercado_libre),
                    ("Descontar Mercado Full", ft.Icons.MOVE_TO_INBOX, interfaz.mostrar_descuento_mercado_full),
                    ("Cerrar Mercado", ft.Icons.FACT_CHECK, interfaz.mostrar_cierre_mercado),
                ],
            ),
            SeccionMenu(
                titulo="MOVIMIENTOS DE STOCK",
                icono=ft.Icons.SWAP_VERT,
                items=[
                    ("Control de Ingreso (Fábrica)", ft.Icons.FACT_CHECK, interfaz.mostrar_control_ingreso_fabrica),
                    ("Ingreso de Mercadería", ft.Icons.ADD_CIRCLE_OUTLINE, interfaz.mostrar_dialogo_ingreso_rapido),
                    ("Ingreso de Fábrica", ft.Icons.INVENTORY_2, interfaz.mostrar_ingreso_fabrica),
                    ("Egreso de Mercadería", ft.Icons.REMOVE_CIRCLE_OUTLINE, interfaz.mostrar_dialogo_salida_rapida),
                ],
            ),
            SeccionMenu(
                titulo="HERRAMIENTAS",
                icono=ft.Icons.BUILD,
                items=herramientas_comunes,
            ),
        ]

    if rol == "operador":
        return [
            SeccionMenu(
                titulo="PEDIDOS Y DEPÓSITO",
                icono=ft.Icons.LOCAL_SHIPPING,
                items=[
                    ("Cargar / Armar Pedido", ft.Icons.POST_ADD, interfaz.mostrar_crear_pedido),
                    ("Ola de Picking", ft.Icons.WAVES, lambda _: interfaz.mostrar_dialogo_ola_picking()),
                    ("Historial de Pedidos", ft.Icons.RECEIPT_LONG, interfaz.mostrar_historial_pedidos),
                    *_items_envios_sin_entrega(interfaz),
                ],
            ),
            _seccion_clientes(interfaz),
            SeccionMenu(
                titulo="CANALES E-COMMERCE",
                icono=ft.Icons.STOREFRONT,
                items=[
                    ("Descontar Mercado Libre", ft.Icons.STOREFRONT, interfaz.mostrar_descuento_mercado_libre),
                    ("Cerrar Mercado", ft.Icons.FACT_CHECK, interfaz.mostrar_cierre_mercado),
                ],
            ),
            SeccionMenu(
                titulo="FÁBRICA Y CONTROL",
                icono=ft.Icons.INVENTORY_2,
                items=[
                    ("Ingreso de Fábrica", ft.Icons.INVENTORY_2, interfaz.mostrar_ingreso_fabrica),
                    ("Inventario en Vivo (Escáner)", ft.Icons.DOCUMENT_SCANNER, interfaz.mostrar_dialogo_inventario_vivo),
                    ("Cierre de Jornada", ft.Icons.TASK_ALT, interfaz.mostrar_cierre_jornada),
                ],
                es_control_cierre=True,
            ),
            SeccionMenu(
                titulo="INFORMES Y ENVÍO",
                icono=ft.Icons.ASSESSMENT,
                items=[
                    ("Centro de Reportes", ft.Icons.ASSESSMENT, interfaz.mostrar_centro_reportes),
                    ("Abrir informe", ft.Icons.OPEN_IN_NEW, interfaz.abrir_informe),
                    ("Compartir por correo", ft.Icons.EMAIL, interfaz.compartir_correo),
                    ("WhatsApp Web", ft.Icons.CHAT, interfaz.compartir_whatsapp),
                ],
            ),
            SeccionMenu(
                titulo="HERRAMIENTAS",
                icono=ft.Icons.BUILD,
                items=herramientas_comunes,
            ),
        ]

    if rol == "administrador":
        return [
            SeccionMenu(
                titulo="INVENTARIO Y CATÁLOGO",
                icono=ft.Icons.INVENTORY_2,
                items=[
                    ("Gestionar productos", ft.Icons.INVENTORY_2, _callback_opcional(interfaz, "mostrar_gestion_productos")),
                    ("Ajuste de inventario", ft.Icons.TUNE, _callback_opcional(interfaz, "mostrar_ingreso_fabrica")),
                    ("Generar Pedido", ft.Icons.FACT_CHECK, _callback_opcional(interfaz, "generar_pedido_fabrica")),
                    ("Sincronizar", ft.Icons.SYNC, _callback_opcional(interfaz, "sincronizar_catalogo_excel")),
                ],
            ),
            SeccionMenu(
                titulo="PLANIFICACIÓN",
                icono=ft.Icons.EVENT_NOTE,
                items=[
                    ("Planificar ingreso de fábrica", ft.Icons.ADD_TASK, _callback_opcional(interfaz, "mostrar_planificar_ingreso_fabrica")),
                    ("Planificar mercado full", ft.Icons.LOCAL_SHIPPING, _callback_opcional(interfaz, "mostrar_planificar_full")),
                ],
            ),
            SeccionMenu(
                titulo="SUPERVISIÓN",
                icono=ft.Icons.FACT_CHECK,
                items=[
                    ("Despacho (Pedidos Despachados)", ft.Icons.LOCAL_SHIPPING, interfaz.mostrar_modulo_despacho),
                    *_items_asignar_reparto(interfaz),
                    ("Cierres de Operarios", ft.Icons.FACT_CHECK, interfaz.mostrar_historial_cierres_admin),
                    ("Historial de Pedidos", ft.Icons.RECEIPT_LONG, interfaz.mostrar_historial_pedidos),
                    ("Radar de anomalías", ft.Icons.AUTO_GRAPH, interfaz.mostrar_dialogo_anomalias),
                    ("Umbrales de entrega", ft.Icons.TIMER, _callback_opcional(interfaz, "mostrar_umbrales_sin_entrega")),
                    *_items_envios_sin_entrega(interfaz),
                ],
            ),
            _seccion_clientes(interfaz),
            SeccionMenu(
                titulo="ANALÍTICA",
                icono=ft.Icons.INSIGHTS,
                items=[
                    ("Métricas y Rendimiento", ft.Icons.INSIGHTS, interfaz.mostrar_dashboard_metricas),
                    ("Estadísticas de salida", ft.Icons.BAR_CHART, interfaz.mostrar_estadisticas),
                    ("Heatmap y Picking", ft.Icons.GRID_VIEW_ROUNDED, interfaz.mostrar_dialogo_heatmap),
                ],
            ),
            SeccionMenu(
                titulo="INFORMES",
                icono=ft.Icons.ASSESSMENT,
                items=[
                    ("Centro de Reportes", ft.Icons.ASSESSMENT, interfaz.mostrar_centro_reportes),
                    ("Abrir informe", ft.Icons.OPEN_IN_NEW, interfaz.abrir_informe),
                    ("Compartir por correo", ft.Icons.EMAIL, interfaz.compartir_correo),
                    ("WhatsApp Web", ft.Icons.CHAT, interfaz.compartir_whatsapp),
                ],
            ),
            SeccionMenu(
                titulo="ADMINISTRACIÓN Y RESGUARDO",
                icono=ft.Icons.ADMIN_PANEL_SETTINGS,
                items=[
                    ("Gestionar usuarios", ft.Icons.GROUP, interfaz.mostrar_gestion_usuarios),
                    ("Copia de Seguridad", ft.Icons.BACKUP, interfaz.mostrar_dialogo_backup),
                ],
            ),
            SeccionMenu(
                titulo="HERRAMIENTAS",
                icono=ft.Icons.BUILD,
                items=[*herramientas_comunes],
            ),
        ]

    if rol == "master":
        return [
            SeccionMenu(
                titulo="SEGURIDAD Y ACCESOS",
                icono=ft.Icons.SECURITY,
                items=[
                    ("Gestionar usuarios", ft.Icons.MANAGE_ACCOUNTS, interfaz.mostrar_gestion_usuarios),
                    ("Registro de Auditoría", ft.Icons.SECURITY, interfaz.mostrar_registro_auditoria),
                    ("Claves de API Externas", ft.Icons.VPN_KEY, getattr(interfaz, "mostrar_dialogo_api_keys", getattr(interfaz, "mostrar_gestion_api_keys", None))),
                ],
            ),
            SeccionMenu(
                titulo="API REST Y SERVICIOS",
                icono=ft.Icons.API,
                items=[
                    ("Gestión de Claves API", ft.Icons.VPN_KEY, interfaz.mostrar_gestion_api_keys),
                    ("Documentación y Estado", ft.Icons.CODE, interfaz.mostrar_estado_api),
                    ("Sesiones de API Activas", ft.Icons.DEVICES, interfaz.mostrar_sesiones_api),
                ],
            ),
            SeccionMenu(
                titulo="DATOS Y RESGUARDO",
                icono=ft.Icons.BACKUP,
                items=[
                    ("Ambientes (Prod / QA)", ft.Icons.TUNE, interfaz.mostrar_gestion_ambientes),
                    ("Centro de Reportes", ft.Icons.ASSESSMENT, interfaz.mostrar_centro_reportes),
                    ("Copia de Seguridad", ft.Icons.BACKUP, interfaz.mostrar_dialogo_backup),
                    ("Restaurar documentos", ft.Icons.RESTORE, interfaz.confirmar_restaurar),
                    ("Archivado Histórico", ft.Icons.AUTO_DELETE, interfaz.mostrar_dialogo_archivo_historico),
                ],
            ),
            SeccionMenu(
                titulo="INTEGRACIONES",
                icono=ft.Icons.SETTINGS_APPLICATIONS,
                items=[
                    ("Configuración SMTP", ft.Icons.EMAIL, interfaz.mostrar_configuracion_smtp),
                    ("Alertas Telegram", ft.Icons.SEND, interfaz.mostrar_configuracion_telegram),
                    ("Mercado Libre API (Credenciales)", ft.Icons.CLOUD_SYNC, interfaz.mostrar_sincronizacion_mercadolibre),
                    ("Mapa de Clientes (Config)", ft.Icons.MAP, _callback_opcional(interfaz, "mostrar_configuracion_mapa")),
                ],
            ),
            SeccionMenu(
                titulo="HERRAMIENTAS",
                icono=ft.Icons.BUILD,
                items=herramientas_comunes,
            ),
        ]

    # Rol Consulta
    return [
        SeccionMenu(
            titulo="INFORMES Y PEDIDOS",
            icono=ft.Icons.ASSESSMENT,
            items=[
                ("Centro de Reportes", ft.Icons.ASSESSMENT, interfaz.mostrar_centro_reportes),
                ("Historial de Pedidos", ft.Icons.RECEIPT_LONG, interfaz.mostrar_historial_pedidos),
                ("Abrir informe", ft.Icons.OPEN_IN_NEW, interfaz.abrir_informe),
                *_items_mapa_clientes(interfaz),
                *_items_envios_sin_entrega(interfaz),
            ],
        ),
        SeccionMenu(
            titulo="COMPARTIR",
            icono=ft.Icons.SHARE,
            items=[
                ("Compartir por correo", ft.Icons.EMAIL, interfaz.compartir_correo),
                ("WhatsApp Web", ft.Icons.CHAT, interfaz.compartir_whatsapp),
            ],
        ),
        SeccionMenu(
            titulo="HERRAMIENTAS",
            icono=ft.Icons.BUILD,
            items=herramientas_comunes,
        ),
    ]


def _obtener_seccion_predeterminada(rol: str) -> str:
    """Devuelve la sección que debe abrirse por defecto según el rol del usuario."""
    mapa = {
        "logistica": "LOGÍSTICA Y REPARTO",
        "cadete": "REPARTO",
        "despachador": "DESPACHO",
        "picker": "PICKING Y E-COMMERCE",
        "operador": "PEDIDOS Y DEPÓSITO",
        "administrador": "SUPERVISIÓN",
        "master": "SEGURIDAD Y ACCESOS",
        "consulta": "INFORMES Y PEDIDOS",
    }
    return mapa.get(rol, "INFORMES Y PEDIDOS")


def verificar_pendientes_categoria(interfaz: Any, titulo_categoria: str) -> tuple[bool, str]:
    """Retorna si una categoría tiene tareas o ítems pendientes y su texto explicativo."""
    try:
        if titulo_categoria in ("CONTROL Y CIERRE", "FÁBRICA Y CONTROL", "SUPERVISIÓN"):
            if hasattr(interfaz, "order_store") and interfaz.order_store:
                conteo = interfaz.order_store.contar_pedidos_pendientes_cierre_por_tipo()
                total = int(conteo.get("total", 0))
                if total > 0:
                    return (True, f"{total} pedido(s) pendiente(s) de cierre")

        if titulo_categoria in ("ENTRADA DE MERCADERÍA", "FÁBRICA Y CONTROL", "MOVIMIENTOS DE STOCK", "PLANIFICACIÓN"):
            if hasattr(interfaz, "menu") and interfaz.menu and hasattr(interfaz.menu, "_obtener_pendientes_fabrica"):
                fab = interfaz.menu._obtener_pendientes_fabrica()
                if len(fab) > 0:
                    return (True, f"{len(fab)} remito(s) de fábrica pendiente(s)")

        if titulo_categoria in (
            "PREPARACIÓN Y DESPACHO",
            "PEDIDOS Y DEPÓSITO",
            "CANALES DE VENTA",
            "CANALES E-COMMERCE",
            "PICKING Y E-COMMERCE",
            "DESPACHO",
        ):
            if hasattr(interfaz, "menu") and interfaz.menu:
                pendientes = interfaz.menu._obtener_pendientes()
                total_archivos = sum(len(p) for p in pendientes if isinstance(p, list))
                if total_archivos > 0:
                    return (True, f"{total_archivos} archivo(s) de pedidos pendiente(s)")

        if titulo_categoria in ("INVENTARIO Y REPOSICIÓN", "INVENTARIO Y CATÁLOGO", "SUPERVISIÓN", "ANALÍTICA"):
            if getattr(interfaz, "alerta_quiebre_activa", False):
                return (True, "Productos en quiebre de stock o bajo el mínimo")
    except Exception:
        pass
    return (False, "")


def actualizar_puntos_pendientes_sidebar(interfaz: Any) -> None:
    """Refresca visibilidad y contador accesible de los chips de pendientes en tiempo real."""
    for attr in ("puntos_pendientes_sidebar", "puntos_pendientes_horizontal"):
        mapa = getattr(interfaz, attr, None)
        if not isinstance(mapa, dict):
            continue
        for cat, badge in list(mapa.items()):
            tiene, tooltip = verificar_pendientes_categoria(interfaz, cat)
            badge.visible = tiene
            badge.tooltip = tooltip if tiene else None
            txt_interno = getattr(badge, "content", None)
            if isinstance(txt_interno, ft.Text):
                txt_interno.value = extraer_etiqueta_pendiente(tooltip) if tiene else ""

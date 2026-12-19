"""Módulo de gestión de pedidos, clientes, cierres de jornada, auditoría y concurrencia."""

from .models import (
    LOGISTICA_OPCIONES,
    LOGISTICAS_CADETE,
    LOGISTICAS_LOCAL_DESPACHADOR,
    ESTADOS_DESPACHO,
    _COLUMNAS_DESPACHO,
    calcular_hash_archivo,
    es_logistica_cadete,
    es_logistica_local_despachador,
    Cliente,
    CierreJornada,
    CierreMercado,
    RegistroAuditoria,
    Pedido,
    MensajeChat,
)
from ..core.exceptions import (
    OrderStoreError,
    OrderNotFoundError,
    OrderValidationError,
    OrderConcurrencyError,
)
from .schema import inicializar_esquema_pedidos
from .audit_repo import AuditRepository
from .backorder_repo import (
    DEFAULT_SLA_BACKORDERS_HORAS,
    ESTADOS_BACKORDER,
    PRIORIDADES_BACKORDER,
    BackorderRepository,
)
from .audit_exporter import (
    FORMATOS_EXPORTACION_AUDITORIA,
    LIMITE_DEFECTO_EXPORTACION,
    LIMITE_MAXIMO_EXPORTACION,
    FiltroAuditoria,
    ResultadoExportacionAuditoria,
    exportar_auditoria_forense,
    guardar_exportacion_auditoria_local,
    validar_filtros_auditoria,
)
from .channel_report_repo import ChannelReportRepository
from .chat_analytics_repo import ChatAnalyticsRepository
from .chat_repo import ChatRepository
from .client_repo import ClientRepository
from .closure_repo import ClosureRepository
from .compensation_repo import CompensationRepository
from .concurrency_repo import ConcurrencyRepository
from .customer_notifications import (
    CANALES_AVISO_CLIENTE,
    ETIQUETAS_TIPO_AVISO,
    ROLES_AVISO_CLIENTE,
    TIPOS_AVISO_CLIENTE,
    construir_mensaje_cliente_oms,
    detectar_tipo_aviso_sugerido,
    registrar_notificacion_cliente_oms,
)
from .delivery_assignment_repo import (
    ESTADOS_ASIGNACION_REPARTO,
    UMBRAL_GPS_DESACTUALIZADO_SEG,
    DeliveryAssignmentRepository,
)
from .delivery_geofence import (
    GEOFENCE_DENTRO_RADIO,
    GEOFENCE_FUERA_DE_RADIO,
    GEOFENCE_SIN_COORDENADAS,
    GEOFENCE_SIN_GPS,
    ResultadoGeofence,
    evaluar_geofence_entrega,
)
from .delivery_notifications import notificar_entrega_reparto_admin
from .dispatch_repo import DispatchRepository
from .envio_alertas import (
    MAX_UMBRAL_HORAS,
    UMBRAL_SIN_ENTREGA_CRITICO_HORAS,
    UMBRAL_SIN_ENTREGA_HORAS,
    UmbralesSinEntrega,
    clasificar_nivel,
    formatear_antiguedad,
    leer_umbrales_sin_entrega,
    texto_nivel,
    validar_umbrales,
)
from .factory_plan_repo import FactoryPlanRepository
from .fulfillment_repo import ESTADOS_ENVIO, FulfillmentRepository
from .full_plan_repo import FullPlanRepository
from .order_core_repo import OrderCoreRepository
from .order_search import (
    DEFAULT_LIMIT_BUSQUEDA_PEDIDOS,
    MAX_LIMIT_BUSQUEDA_PEDIDOS,
    MAX_TERMINO_BUSQUEDA_CHARS,
    ROLES_BUSQUEDA_PANEL_OPERADOR,
    ROLES_SEGREGADOS_BUSQUEDA_PEDIDOS,
    ResultadoBusquedaPedidos,
    escapar_like_sqlite,
    extraer_fecha_iso_desde_termino,
    normalizar_termino_busqueda,
    validar_rol_busqueda_panel_operador,
    validar_rol_consulta_pedidos,
)
from .order_events_repo import (
    DEFAULT_SLA_ALERTA_TEMPRANA_HORAS,
    DEFAULT_SLA_ESTANCADOS_HORAS,
    OrderEventsRepository,
)
from .rma_repo import DEFAULT_UBICACION_CUARENTENA, RmaRepository
from .state_machine import (
    ESTADOS_CICLO_OMS,
    ESTADOS_ESTANCABLES_SLA,
    derivar_estado_ciclo,
    validar_transicion_oms,
)
from .stock_flow_repo import StockFlowRepository
from .picking_wave import (
    consolidar_ola_picking,
    consolidar_y_despachar_ola_picking,
    crear_y_reservar_ola_picking,
    generar_referencia_ola,
    liberar_ola_picking,
)
from .store import OrderStore

__all__ = [
    "LOGISTICA_OPCIONES",
    "LOGISTICAS_CADETE",
    "LOGISTICAS_LOCAL_DESPACHADOR",
    "ESTADOS_DESPACHO",
    "_COLUMNAS_DESPACHO",
    "calcular_hash_archivo",
    "es_logistica_cadete",
    "es_logistica_local_despachador",
    "inicializar_esquema_pedidos",
    "consolidar_ola_picking",
    "crear_y_reservar_ola_picking",
    "consolidar_y_despachar_ola_picking",
    "liberar_ola_picking",
    "generar_referencia_ola",
    "OrderStoreError",
    "OrderNotFoundError",
    "OrderValidationError",
    "OrderConcurrencyError",
    "Cliente",
    "CierreJornada",
    "CierreMercado",
    "RegistroAuditoria",
    "Pedido",
    "MensajeChat",
    "AuditRepository",
    "BackorderRepository",
    "DEFAULT_SLA_BACKORDERS_HORAS",
    "ESTADOS_BACKORDER",
    "ESTADOS_ENVIO",
    "FulfillmentRepository",
    "MAX_UMBRAL_HORAS",
    "UMBRAL_SIN_ENTREGA_CRITICO_HORAS",
    "UMBRAL_SIN_ENTREGA_HORAS",
    "UmbralesSinEntrega",
    "clasificar_nivel",
    "formatear_antiguedad",
    "leer_umbrales_sin_entrega",
    "texto_nivel",
    "validar_umbrales",
    "PRIORIDADES_BACKORDER",
    "FORMATOS_EXPORTACION_AUDITORIA",
    "LIMITE_DEFECTO_EXPORTACION",
    "LIMITE_MAXIMO_EXPORTACION",
    "FiltroAuditoria",
    "ResultadoExportacionAuditoria",
    "exportar_auditoria_forense",
    "guardar_exportacion_auditoria_local",
    "validar_filtros_auditoria",
    "ChannelReportRepository",
    "ChatAnalyticsRepository",
    "ChatRepository",
    "ClientRepository",
    "ClosureRepository",
    "CompensationRepository",
    "ConcurrencyRepository",
    "CANALES_AVISO_CLIENTE",
    "ETIQUETAS_TIPO_AVISO",
    "ROLES_AVISO_CLIENTE",
    "TIPOS_AVISO_CLIENTE",
    "construir_mensaje_cliente_oms",
    "detectar_tipo_aviso_sugerido",
    "registrar_notificacion_cliente_oms",
    "DEFAULT_SLA_ALERTA_TEMPRANA_HORAS",
    "DEFAULT_SLA_ESTANCADOS_HORAS",
    "ESTADOS_ASIGNACION_REPARTO",
    "UMBRAL_GPS_DESACTUALIZADO_SEG",
    "DeliveryAssignmentRepository",
    "GEOFENCE_DENTRO_RADIO",
    "GEOFENCE_FUERA_DE_RADIO",
    "GEOFENCE_SIN_COORDENADAS",
    "GEOFENCE_SIN_GPS",
    "ResultadoGeofence",
    "evaluar_geofence_entrega",
    "notificar_entrega_reparto_admin",
    "DispatchRepository",
    "ESTADOS_CICLO_OMS",
    "ESTADOS_ESTANCABLES_SLA",
    "FullPlanRepository",
    "FactoryPlanRepository",
    "OrderCoreRepository",
    "DEFAULT_LIMIT_BUSQUEDA_PEDIDOS",
    "MAX_LIMIT_BUSQUEDA_PEDIDOS",
    "MAX_TERMINO_BUSQUEDA_CHARS",
    "ROLES_BUSQUEDA_PANEL_OPERADOR",
    "ROLES_SEGREGADOS_BUSQUEDA_PEDIDOS",
    "ResultadoBusquedaPedidos",
    "escapar_like_sqlite",
    "extraer_fecha_iso_desde_termino",
    "normalizar_termino_busqueda",
    "validar_rol_busqueda_panel_operador",
    "validar_rol_consulta_pedidos",
    "OrderEventsRepository",
    "DEFAULT_UBICACION_CUARENTENA",
    "RmaRepository",
    "derivar_estado_ciclo",
    "validar_transicion_oms",
    "StockFlowRepository",
    "OrderStore",
]

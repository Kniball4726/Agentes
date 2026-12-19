"""Diálogos y ventanas modales de la interfaz de usuario."""

from .dlg_auth import (
    mostrar_inicio_sesion,
    mostrar_cambio_clave_obligatorio,
    mostrar_cambiar_mi_clave,
    mostrar_mi_perfil,
    mostrar_configuracion_inicial,
)
from .dlg_clientes import mostrar_dialogo_gestion_clientes
from .dlg_usuarios import mostrar_dialogo_gestion_usuarios
from .dlg_api_keys import mostrar_dialogo_api_keys
from .dlg_smtp import mostrar_dialogo_configuracion_smtp, mostrar_dialogo_umbrales_sin_entrega
from .dlg_backup import mostrar_dialogo_backup
from .dlg_productos import (
    mostrar_dialogo_gestion_productos,
    mostrar_dialogo_historial_movimientos_stock,
    mostrar_dialogo_formulario_producto,
)
from .dlg_ubicaciones_lotes import mostrar_dialogo_ubicaciones_lotes
from .dlg_ver_stock import mostrar_dialogo_ver_stock
from .dlg_informes import mostrar_dialogo_informes
from .dlg_document_options import mostrar_dialogo_opciones_documento
from .dlg_escaner import mostrar_dialogo_escaner_qr_despacho
from .dlg_modulo_despacho import construir_vista_modulo_despacho, mostrar_modulo_despacho
from .dlg_cierre import (
    mostrar_dialogo_cierre_jornada,
    mostrar_dialogo_cierres_operarios,
    mostrar_detalle_pedidos_cierre,
    mostrar_dialogo_cierre_mercado,
)
from .dlg_pedidos import (
    mostrar_dialogo_crear_pedido,
    mostrar_dialogo_confirmar_anulacion_pedido,
    mostrar_dialogo_editar_pedido,
    mostrar_dialogo_ajuste_bultos_express,
    mostrar_dialogo_confirmar_desarmar_pedido,
    mostrar_dialogo_confirmar_eliminacion_pedido,
)
from .dlg_historial_pedidos import (
    mostrar_historial_pedidos,
    mostrar_imprimir_descuentos,
)
from .dlg_email import (
    compartir_correo,
    compartir_whatsapp,
    compartir_whatsapp_pedido,
    enviar_correo_cierre,
    mostrar_dialogo_compartir_cierre,
    mostrar_dialogo_enviar_correo,
)
from .dlg_analytics import (
    mostrar_dashboard_metricas,
    mostrar_registro_auditoria,
    mostrar_estadisticas,
    mostrar_notificaciones_admin,
)
from .dlg_stock_ops import (
    generar_pedido_fabrica,
    mostrar_ingreso_fabrica,
    mostrar_descuento_mercado_full,
    mostrar_descuento_mercado_libre,
    mostrar_stock_fisico_operario,
    mostrar_comparativa_stock_fisico_admin,
)
from .dlg_mercadolibre_descuento import (
    MercadoLibreScannerComponent,
    MercadoLibreDocxComponent,
)
from .pedido_fabrica_revision import mostrar_revision_pedido_fabrica
from .dlg_inventario_vivo import mostrar_dialogo_inventario_vivo
from .dlg_command_palette import mostrar_command_palette
from .dlg_quiebre import actualizar_alerta_quiebre, mostrar_detalle_quiebre
from .dlg_restaurar import confirmar_restaurar, restaurar_documentos
from .dlg_preferencias import mostrar_dialogo_preferencias
from .dlg_movimientos_rapidos import (
    mostrar_dialogo_ingreso_rapido,
    mostrar_dialogo_salida_rapida,
    MotivoIngresoRapido,
    MotivoSalidaRapida,
)
from .dlg_planificar_full import mostrar_planificar_full
from .dlg_picking_guiado_full import mostrar_picking_guiado_full
from .dlg_ola_picking import mostrar_dialogo_ola_picking
from .dlg_planificar_ingreso_fabrica import mostrar_planificar_ingreso_fabrica
from .dlg_control_ingreso_fabrica import mostrar_control_ingreso_fabrica
from .dlg_gestion_ambientes import mostrar_gestion_ambientes
from .dlg_reportes import mostrar_centro_reportes
from .dlg_sincronizar_excel import mostrar_dialogo_sincronizar_excel
from .dlg_creador_etiquetas import mostrar_dialogo_creador_etiquetas
from .dlg_envios_sin_entrega import (
    envios_sin_entrega_habilitado,
    mostrar_envios_sin_entrega,
)
from .dlg_asignacion_reparto import (
    mostrar_asignacion_reparto,
    reparto_cadete_habilitado,
)
from .dlg_mis_entregas_cadete import (
    construir_vista_mis_entregas_cadete,
    mostrar_mis_entregas_cadete,
)
from .dlg_mapa_clientes import (
    mapa_clientes_habilitado,
    mostrar_configuracion_mapa,
    mostrar_mapa_clientes,
)

from .dlg_api import (
    mostrar_dialogo_api_master,
    mostrar_gestion_api_keys,
    mostrar_estado_api,
    mostrar_sesiones_api,
)

__all__ = [
    # API REST & Keys
    "mostrar_dialogo_api_master",
    "mostrar_gestion_api_keys",
    "mostrar_estado_api",
    "mostrar_sesiones_api",

    # Auth & Profile
    "mostrar_inicio_sesion",
    "mostrar_cambio_clave_obligatorio",
    "mostrar_cambiar_mi_clave",
    "mostrar_mi_perfil",
    "mostrar_configuracion_inicial",
    "mostrar_dialogo_preferencias",
    "mostrar_centro_reportes",
    # Clientes & Usuarios
    "mostrar_dialogo_gestion_clientes",
    "mostrar_mapa_clientes",
    "mostrar_configuracion_mapa",
    "mapa_clientes_habilitado",
    "mostrar_asignacion_reparto",
    "reparto_cadete_habilitado",
    "construir_vista_mis_entregas_cadete",
    "mostrar_mis_entregas_cadete",
    "mostrar_dialogo_gestion_usuarios",
    "mostrar_dialogo_api_keys",
    # Config & Backup & Restauración & Ambientes
    "mostrar_dialogo_configuracion_smtp",
    "mostrar_dialogo_umbrales_sin_entrega",
    "mostrar_dialogo_backup",
    "mostrar_gestion_ambientes",
    "confirmar_restaurar",
    # Catálogo & Productos & Ver Stock
    "mostrar_dialogo_gestion_productos",
    "mostrar_dialogo_historial_movimientos_stock",
    "mostrar_dialogo_formulario_producto",
    "mostrar_dialogo_ubicaciones_lotes",
    "mostrar_dialogo_ver_stock",
    "mostrar_dialogo_informes",
    "mostrar_dialogo_opciones_documento",
    # Escáner & Despacho
    "mostrar_dialogo_escaner_qr_despacho",
    "construir_vista_modulo_despacho",
    "mostrar_modulo_despacho",
    "mostrar_dialogo_creador_etiquetas",
    "mostrar_envios_sin_entrega",
    "envios_sin_entrega_habilitado",
    # Cierre de Jornada
    "mostrar_dialogo_cierre_jornada",
    "mostrar_dialogo_cierre_mercado",
    "mostrar_dialogo_cierres_operarios",
    "mostrar_detalle_pedidos_cierre",
    # Pedidos
    "mostrar_dialogo_crear_pedido",
    "mostrar_dialogo_confirmar_anulacion_pedido",
    "mostrar_dialogo_editar_pedido",
    "mostrar_dialogo_ajuste_bultos_express",
    "mostrar_dialogo_confirmar_desarmar_pedido",
    "mostrar_dialogo_confirmar_eliminacion_pedido",
    "mostrar_historial_pedidos",
    "mostrar_imprimir_descuentos",
    # Correo & Compartir
    "compartir_correo",
    "compartir_whatsapp",
    "compartir_whatsapp_pedido",
    "enviar_correo_cierre",
    "mostrar_dialogo_compartir_cierre",
    "mostrar_dialogo_enviar_correo",
    # Métricas & Auditoría & Quiebres
    "mostrar_dashboard_metricas",
    "mostrar_registro_auditoria",
    "mostrar_estadisticas",
    "mostrar_notificaciones_admin",
    "actualizar_alerta_quiebre",
    "mostrar_detalle_quiebre",
    # Operaciones de Stock & Fábrica
    "generar_pedido_fabrica",
    "mostrar_revision_pedido_fabrica",
    "mostrar_ingreso_fabrica",
    "mostrar_planificar_ingreso_fabrica",
    "mostrar_control_ingreso_fabrica",
    "mostrar_descuento_mercado_full",
    "mostrar_planificar_full",
    "mostrar_picking_guiado_full",
    "mostrar_dialogo_ola_picking",
    "mostrar_descuento_mercado_libre",
    "MercadoLibreScannerComponent",
    "MercadoLibreDocxComponent",
    "mostrar_stock_fisico_operario",
    "mostrar_comparativa_stock_fisico_admin",
    "mostrar_dialogo_inventario_vivo",
    "mostrar_command_palette",
    "mostrar_dialogo_ingreso_rapido",
    "mostrar_dialogo_salida_rapida",
    "mostrar_dialogo_sincronizar_excel",
    "restaurar_documentos",
    "MotivoIngresoRapido",
    "MotivoSalidaRapida",
]

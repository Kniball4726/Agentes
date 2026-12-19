# -*- coding: utf-8 -*-
"""Generador de Manual de Procedimiento y Uso Botón por Botón para el Rol Cadete."""

from __future__ import annotations

from pathlib import Path

from .fichas import (
    VERSION_PROC_ACTUAL,
    agregar_fichas_modulo,
    construir_cierre_manual_rol,
    crear_ficha_ayuda_interactiva,
    iniciar_manual_rol,
)


def construir_manual_cadete(ruta_destino: Path) -> Path:
    """Genera el Manual de Procedimiento y Uso Botón por Botón para el Rol Cadete."""
    codigo_doc = "MAN-PROC-CAD-2026"
    titulo_doc = "Manual de Procedimiento y Uso de Botones (Rol Cadete)"
    doc, est, story = iniciar_manual_rol(
        ruta_destino,
        codigo_doc,
        titulo_doc,
        "Rol Cadete (Reparto Externo Domicilio/Transporte, QR, Mapa GPS y Geofencing Auditado)",
        "Guía operativa botón por botón para repartidores externos conectados vía Tailscale HTTPS "
        "(tanto en navegador móvil/web como en la app StockAgent Móvil): visualización aislada de pedidos asignados, "
        "aceptación en lote por QR, mapa de paradas, activación automática de entrega por cercanía GPS y excepción auditada.",
    )

    agregar_fichas_modulo(
        story,
        est,
        "1. Principios de Segregación SoD y Alcance del Rol Cadete",
        [],
        intro_texto=(
            "El perfil <b>Cadete</b> (7° rol oficial de StockAgent) está dedicado exclusivamente a entregas externas "
            "para pedidos cuya logística sea <b>Domicilio</b> o <b>Transporte</b>, asignados previamente por el rol <b>Logística</b>. "
            "Por Segregación de Funciones (SoD), cada Cadete visualiza <b>únicamente los pedidos asignados a su propia cuenta</b>, "
            "sin acceso a existencias de stock, pedidos de otros cadetes, pedidos de retiro en local (exclusivos del rol Despachador) "
            "ni a la base general de clientes."
        ),
    )

    agregar_fichas_modulo(
        story,
        est,
        "2. Operación en Web HTTPS (Tailscale) y App Móvil Flutter",
        [
            {
                "nombre_boton": "🛵 Mis Entregas (Aceptación por QR / Remito)",
                "icono_str": "[🛵 Mis Entregas]",
                "modulo": "REPARTO EXTERNO",
                "proposito_funcional": "Muestra en dos listas separadas únicamente tus pedidos <b>Pendientes de aceptación</b> y tus pedidos <b>En reparto activo</b> (logística Domicilio o Transporte). Permite escanear consecutivamente los QR de rótulos o aceptar pedidos asignados para iniciar el recorrido.",
                "datos_modificados": "Actualiza `pedido_asignaciones_reparto` (`pendiente_aceptacion` -> `aceptado`), cambia pedidos `armado` a `despachado` y registra auditoría `REPARTO_ACEPTADO`.",
                "pasos_procedimiento": [
                    "Activar <b>Tailscale</b> en el teléfono e iniciar sesión con tu usuario y contraseña de Cadete.",
                    "Abrir <b>'Mis Entregas'</b> (Web) o <b>'Reparto y Entregas'</b> (App Móvil).",
                    "Escanear el QR de cada bulto asignado (o seleccionarlos) y pulsar <b>'Aceptar'</b> / <b>'Aceptar e iniciar reparto'</b>.",
                ],
                "resultado_obtenido": "Los pedidos aceptados pasan a tu hoja de reparto activo y aparecen en tu Mapa de Reparto.",
                "validaciones_advertencias": "Cualquier intento de escanear o aceptar un pedido asignado a otro cadete o sin asignar es rechazado (403) y auditado.",
            },
            {
                "nombre_boton": "🗺️ Mapa de Reparto (GPS en Vivo y Geofencing de Entrega)",
                "icono_str": "[🗺️ Mapa GPS]",
                "modulo": "REPARTO EXTERNO",
                "proposito_funcional": "Muestra exclusivamente los clientes de tus paradas asignadas junto al Depósito Pasteur (Pasteur 731), calcula tu distancia real en metros mediante GPS (Web HTTPS o App Móvil) y habilita automáticamente el botón <b>'Registrar Entrega'</b> cuando te encontrás dentro del radio configurado (por defecto <b>200 m</b>).",
                "datos_modificados": "Reporta última posición en `cadete_ubicaciones` mientras tengas paradas activas; al confirmar entrega actualiza `pedido_asignaciones_reparto` (coordenadas, precisión, distancia real y estado geofence), `pedidos.estado_despacho = 'entregado'`, auditoría y notifica al Administrador (campanita + Chat Equipo).",
                "pasos_procedimiento": [
                    "Pulsar <b>'Mapa de Reparto'</b> / <b>'Ver mapa'</b> y otorgar permiso de ubicación GPS.",
                    "Usar <b>'Cómo llegar'</b> / <b>'Navegar'</b> para abrir el recorrido en tu app de mapas.",
                    "Al llegar al domicilio del cliente (distancia <= radio configurado), verificar la insignia verde <i>'En destino (a X m)'</i> y pulsar <b>'Registrar Entrega'</b>.",
                ],
                "resultado_obtenido": "Entrega verificada en destino con distancia GPS registrada, aviso inmediato al Administrador y corte automático del GPS al cerrar la última parada.",
                "validaciones_advertencias": "La validación de distancia se ejecuta también en el servidor. Al entregar la última parada o cerrar sesión, el seguimiento GPS se detiene automáticamente.",
            },
            {
                "nombre_boton": "⚠️ Registrar Entrega con Excepción Auditada",
                "icono_str": "[⚠️ Excepción]",
                "modulo": "REPARTO EXTERNO",
                "proposito_funcional": "Mecanismo controlado para evitar bloqueos reales cuando el cliente no tiene coordenadas cargadas, hay deriva de GPS en ciudad o edificios, o no hay señal GPS disponible. Exige un <b>motivo obligatorio</b> (mínimo 5 caracteres).",
                "datos_modificados": "Registra `entrega_geofence_estado` (`fuera_de_radio`, `sin_coordenadas_cliente` o `sin_gps`), `entrega_excepcion_motivo`, evento `ENTREGA_FUERA_DE_RADIO` y dispara una alerta destacada al Administrador en campanita y Chat Equipo.",
                "pasos_procedimiento": [
                    "Si el botón estándar 'Registrar Entrega' aparece deshabilitado, pulsar <b>'Registrar con excepción'</b>.",
                    "Escribir claramente el motivo real (ej.: <i>'GPS impreciso dentro de galería comercial'</i> o <i>'Cliente sin coordenadas cargadas'</i>).",
                    "Confirmar la excepción. En App Móvil también funciona sin señal de datos y se sincroniza al reconectar preservando hora real, coordenadas y motivo.",
                ],
                "resultado_obtenido": "Entrega cerrada sin demorar al cliente, con trazabilidad forense completa y aviso inmediato a Administración.",
                "validaciones_advertencias": "Motivos vacíos o menores a 5 caracteres son rechazados tanto en la pantalla como en el servidor.",
            },
            {
                "nombre_boton": "💬 Chat Interno, Preferencias y Manual de Uso",
                "icono_str": "[💬 / 📖]",
                "modulo": "HERRAMIENTAS DE APOYO",
                "proposito_funcional": "Canal de coordinación directa con el Administrador (`/equipo`), ajuste de modo claro/oscuro y consulta de este manual oficial (`Manual_Cadete.pdf`).",
                "datos_modificados": "Mensajes en `chat_messages` y preferencias visuales del usuario.",
                "pasos_procedimiento": [
                    "Usar <b>'Chat Interno'</b> ante cualquier novedad en la entrega o cambio de dirección.",
                    "Pulsar <b>'Manual de Uso'</b> para consultar este instructivo sobre HTTPS.",
                ],
                "resultado_obtenido": "Comunicación directa con Administración sin exponer datos ajenos.",
                "validaciones_advertencias": "El chatbot del Cadete solo habilita coordinación por `/equipo` y consultas de ayuda de su rol.",
            },
            crear_ficha_ayuda_interactiva(
                "Cadete",
                "Mis Entregas o Mapa de Reparto",
            ),
        ],
        page_break=True,
    )

    return construir_cierre_manual_rol(
        doc,
        story,
        est,
        codigo_doc,
        titulo_doc,
        ruta_destino,
        incluir_distribucion=True,
        incluir_acta=True,
        version=VERSION_PROC_ACTUAL,
    )

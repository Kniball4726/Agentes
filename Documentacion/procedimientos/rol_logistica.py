# -*- coding: utf-8 -*-
"""Generador de Manual de Procedimiento y Uso Botón por Botón para el Rol Logística."""

from __future__ import annotations

from pathlib import Path

from .fichas import (
    VERSION_PROC_ACTUAL,
    agregar_fichas_modulo,
    construir_cierre_manual_rol,
    crear_ficha_ayuda_interactiva,
    iniciar_manual_rol,
)


def construir_manual_logistica(ruta_destino: Path) -> Path:
    """Genera el Manual de Procedimiento y Uso Botón por Botón para el Rol Logística."""
    codigo_doc = "MAN-PROC-LOG-2026"
    titulo_doc = "Manual de Procedimiento y Uso de Botones (Rol Logística)"
    doc, est, story = iniciar_manual_rol(
        ruta_destino,
        codigo_doc,
        titulo_doc,
        "Rol Logística (Coordinación de Reparto, Asignación Exclusiva de Cadetes, Mapa GPS y Demoras)",
        "Guía operativa botón por botón para el encargado de Logística y Tráfico (operación Web/Escritorio): "
        "asignación exclusiva de pedidos Domicilio/Transporte a cadetes activos, seguimiento GPS en vivo, "
        "corrección/geocodificación de direcciones de clientes, gestión de envíos demorados y alertas de entrega.",
    )

    agregar_fichas_modulo(
        story,
        est,
        "1. Principios de Segregación SoD y Alcance del Rol Logística",
        [],
        intro_texto=(
            "El perfil <b>Logística</b> (8° rol oficial de StockAgent · ADR-0002) es el <b>único rol habilitado</b> "
            "para asignar, reasignar y desasignar pedidos con logística <b>Domicilio</b> o <b>Transporte</b> a usuarios activos "
            "con rol <b>Cadete</b>. Bajo Segregación de Funciones estricta (Opción B), el Administrador supervisa las asignaciones "
            "en modo solo lectura y Logística no tiene acceso a existencias de stock, catálogo, carga/anulación de remitos, "
            "gestión de usuarios IAM, backups ni auditoría forense. Su operación es 100% Web/Escritorio."
        ),
    )

    agregar_fichas_modulo(
        story,
        est,
        "2. Consola de Coordinación, Mapa GPS y Seguimiento de Entregas",
        [
            {
                "nombre_boton": "🛵 Asignar Reparto (Exclusivo Logística)",
                "icono_str": "[🛵 Reparto]",
                "modulo": "LOGÍSTICA Y REPARTO",
                "proposito_funcional": "Consola principal para seleccionar 1..N pedidos precargados con logística <b>Domicilio</b> o <b>Transporte</b> y asignarlos, reasignarlos o desasignarlos a cuentas activas con rol <b>Cadete</b> antes de su entrega.",
                "datos_modificados": "Tabla `pedido_asignaciones_reparto`, eventos `REPARTO_ASIGNADO` / `REPARTO_REASIGNADO` / `REPARTO_DESASIGNADO` en `pedido_eventos` y `logs_auditoria`.",
                "pasos_procedimiento": [
                    "Al iniciar sesión, la consola de <b>Asignar Reparto</b> se abre directamente en el panel principal.",
                    "Elegir el <b>Cadete</b> activo en el selector superior y revisar la carga actual de cada repartidor (pendientes QR, en calle y estado GPS).",
                    "Tildar los pedidos aptos (solo <b>Domicilio</b> o <b>Transporte</b>), agregar una nota o zona opcional y pulsar <b>'Asignar seleccionados'</b>.",
                    "Para cambiar de cadete o retirar un pedido aún no entregado, reasignar o pulsar el botón <b>Desasignar</b> en la lista inferior.",
                ],
                "resultado_obtenido": "Cada cadete visualiza únicamente sus propios pedidos asignados en Web HTTPS y en la App Móvil.",
                "validaciones_advertencias": "Pedidos con logística local (`Centro de distribución`, `Comisionista`, `Mabel`, `Canje`) son excluidos porque corresponden al rol Despachador. Ningún otro rol (incluido Administrador) puede mutar asignaciones.",
            },
            {
                "nombre_boton": "🗺️ Mapa de Clientes (GPS en Vivo + Edición de Direcciones)",
                "icono_str": "[🗺️ Mapa GPS]",
                "modulo": "LOGÍSTICA Y REPARTO",
                "proposito_funcional": "Visualiza en tiempo real la ubicación GPS de los cadetes en reparto activo (actualización cada 15s) junto con los clientes y el Depósito Pasteur 731, permitiendo además <b>editar direcciones postales, fijar coordenadas manuales y geocodificar clientes pendientes</b> para asegurar el correcto funcionamiento del geofencing.",
                "datos_modificados": "Actualiza dirección y coordenadas (`lat`/`lng`) de clientes en SQLite y registra auditoría cuando se corrige una ubicación.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Mapa de Clientes'</b> para abrir `/mapa-clientes`.",
                    "Supervisar marcadores verdes (GPS en vivo) o ámbar (señal > 3 min) de cada cadete activo.",
                    "Ante un cliente sin ubicación antes de enviar al cadete, usar <b>'Editar dirección'</b>, <b>'Ubicar pendientes'</b> o fijar coordenadas manuales.",
                ],
                "resultado_obtenido": "Rutas verificables y coordenadas precisas para que el botón 'Registrar Entrega' del cadete se habilite automáticamente por geofencing.",
                "validaciones_advertencias": "La configuración global del depósito y del radio de geofence (`50–1000 m`) permanece reservada a Administrador y Master.",
            },
            {
                "nombre_boton": "⏳ Envíos sin Entrega y Demoras Logísticas",
                "icono_str": "[⏳ Sin entrega]",
                "modulo": "LOGÍSTICA Y REPARTO",
                "proposito_funcional": "Permite monitorear envíos despachados sin confirmación de recepción y registrar <b>demoras logísticas informadas</b> (motivo + fecha estimada), posponiendo la alerta sin alterar el estado del pedido.",
                "datos_modificados": "Columnas `demora_*` en `pedido_envios`, evento `DEMORA_LOGISTICA_INFORMADA` y auditoría `REGISTRAR_DEMORA_LOGISTICA`.",
                "pasos_procedimiento": [
                    "Abrir <b>'Envíos sin entrega'</b> y filtrar por nivel (<i>Alerta temprana</i> / <i>Crítico</i>).",
                    "Ante una demora informada por transporte o cliente, pulsar <b>'Demora'</b>, escribir el motivo (mín. 3 caracteres) y la nueva fecha estimada.",
                ],
                "resultado_obtenido": "Seguimiento ordenado de incidencias en tránsito sin perder trazabilidad.",
                "validaciones_advertencias": "Logística no confirma entregas físicas (facultad exclusiva de Cadete en calle y Despachador en local).",
            },
            {
                "nombre_boton": "📄 Historial de Pedidos (Solo Lectura) y Alertas en Chat Equipo",
                "icono_str": "[📄 / 💬]",
                "modulo": "CONSULTA Y COORDINACIÓN",
                "proposito_funcional": "Consulta en modo solo lectura de remitos, clientes, bultos y estados de despacho, más recepción inmediata en <b>Chat Equipo</b> de cada entrega confirmada por cadete y alertas destacadas de <b>excepciones fuera de radio</b>.",
                "datos_modificados": "Mensajes en `chat_messages`.",
                "pasos_procedimiento": [
                    "Usar <b>'Historial de Pedidos'</b> para verificar el detalle y logística de cualquier remito.",
                    "Revisar <b>'Chat Interno'</b> (incluye comandos `/pedidos`, `/estancados` y `/equipo`) ante avisos de entregas o alertas `⚠️ Entrega con excepción`.",
                ],
                "resultado_obtenido": "Visibilidad inmediata de entregas e incidencias compartida con Administración.",
                "validaciones_advertencias": "El rol Logística está bloqueado en la App Móvil (Terminal Lector) por SoD; opera desde navegador Web o escritorio.",
            },
            crear_ficha_ayuda_interactiva(
                "Logística",
                "Asignar Reparto, Mapa de Clientes o Envíos sin entrega",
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

"""Mensajes de bienvenida, ayuda de comandos y chips rápidos parametrizados por rol.

Fachada retrocompatible delegada a `src/chat/intent_registry.py` (fuente única de verdad SoD).
"""

from __future__ import annotations

from .intent_registry import (
    generar_chips_rol,
    generar_comandos_ayuda,
    generar_pie_ayuda,
)


def obtener_mensaje_bienvenida(rol: str, nombre_usuario: str = "") -> str:
    """Genera un mensaje de bienvenida contextualizado al rol del usuario."""
    nombre = f" {nombre_usuario}" if nombre_usuario else ""
    plantillas = {
        "operador": (
            f"¡Hola{nombre}! 👋 Soy tu asistente bot de depósito.\n"
            "Puedo ayudarte a consultar stock y ubicación en estantería (/stock <código>), "
            "ver el estado de pedidos (/pedidos), planes Full (/full) o fábrica (/fabrica), "
            "guiarte con procedimientos del Centro de Ayuda o derivar dudas al Chat de Equipo.\n"
            "Escribe /ayuda para ver todos tus comandos."
        ),
        "picker": (
            f"¡Hola{nombre}! 👋 Soy tu asistente bot de Picking y Movimientos.\n"
            "Puedo ayudarte a localizar productos en estantería (/stock <código>), "
            "ver planes de Mercado Full (/full), ingresos de fábrica (/fabrica), "
            "remitos Mercado Libre (/mercadolibre) o pedidos del turno (/pedidos).\n"
            "Escribe /ayuda para ver todos tus comandos."
        ),
        "despachador": (
            f"¡Hola{nombre}! 👋 Soy tu asistente bot del Módulo de Despacho.\n"
            "Puedo mostrarte el estado de pedidos para despacho (/pedidos), "
            "responder guías de escaneo QR o derivar incidencias con contexto al depósito (/equipo).\n"
            "Escribe /ayuda para ver tus opciones."
        ),
        "master": (
            f"¡Hola{nombre}! 👋 Soy tu asistente bot de Seguridad y Auditoría.\n"
            "Puedes auditar eventos (/auditoria), consultar respaldos del ambiente activo (/backup), "
            "revisar salud del sistema (/estado), ver analítica del chatbot (/metricas_bot) "
            "o coordinar por /equipo.\n"
            "Escribe /ayuda para ver el listado de comandos."
        ),
        "administrador": (
            f"¡Hola{nombre}! 👋 Soy tu asistente bot de Gestión Operativa.\n"
            "Puedes supervisar stock crítico (/criticos), calcular reposición (/reposicion), "
            "revisar planes (/full, /fabrica), simular con confirmación (/simular), "
            "consultar analítica del asistente (/metricas_bot) y auditar inventario (/stock).\n"
            "Escribe /ayuda para ver el listado de comandos."
        ),
    }
    return plantillas.get(
        rol,
        (
            f"¡Hola{nombre}! 👋 Soy tu asistente bot de Consulta (solo lectura).\n"
            "Puedes consultar existencias y ubicación (/stock <código>), productos críticos (/criticos), "
            "informes (/informes) o guías habilitadas para tu rol.\n"
            "Escribe /ayuda para más información."
        ),
    )


def obtener_comandos_ayuda(rol: str) -> str:
    """Retorna la lista de comandos permitidos según el rol."""
    return generar_comandos_ayuda(rol)


def obtener_chips_configuracion(rol: str) -> list[tuple[str, str, str]]:
    """Devuelve tuplas `(nombre_funcionalidad, comando, icono)` para los botones rápidos."""
    return generar_chips_rol(rol)


def obtener_pie_ayuda(rol: str) -> str:
    """Texto de ayuda en el pie de la ventana de chat según el rol."""
    return generar_pie_ayuda(rol)

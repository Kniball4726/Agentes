"""Consultas operativas cohesivas (pedidos, cierres, reposición, backups, estado y chat equipo)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from ...core.environment import get_data_dir
from ..dialogs._shared import resolve_stock_manager


def _resolver_carpeta_backups(interfaz: Any) -> Path:
    """Resuelve la carpeta de respaldos respetando el aislamiento Prod vs. QA."""
    for attr in ("_deps", "deps"):
        deps = getattr(interfaz, attr, None)
        if deps is not None and getattr(deps, "data_dir", None):
            return Path(deps.data_dir) / "backups"
    return get_data_dir() / "backups"


def responder_pedidos(interfaz: Any, rol: str) -> str:
    """Resumen de pedidos con orientación final adaptada al rol del usuario."""
    pendientes = interfaz.order_store.listar_pedidos_pendientes_cierre()
    recientes = interfaz.order_store.listar_pedidos(limit=5)
    lineas = [
        "📦 Resumen de Pedidos del Sistema:\n",
        f"• Pendientes de cierre de jornada: {len(pendientes)} pedido(s) acumulados.",
    ]
    if pendientes:
        total_items = sum(p.articulos_descontados for p in pendientes)
        lineas.append(f"• Total unidades en pedidos pendientes: {total_items} ítem(s).")
    if recientes:
        lineas.append("\nÚltimos pedidos registrados:")
        for p in recientes[:4]:
            cli = p.cliente or "Consumidor Final"
            nota = f" [NP: {p.nota_pedido}]" if p.nota_pedido else ""
            est = "🟡 Pendiente" if p.cierre_id is None else "🟢 Cerrado"
            lineas.append(
                f"• {est} {p.created_at[:16]} - {cli}{nota} ({p.articulos_descontados} un., {p.estado_despacho})"
            )

    if rol == "despachador":
        lineas.append("\n👉 Usa el módulo 'Despacho' para escanear rótulos QR o registrar entregas.")
    elif rol == "picker":
        lineas.append("\n👉 Usa 'Ola de Picking' o los módulos Full/Fábrica para continuar la preparación.")
    else:
        lineas.append("\n👉 Puedes cargar o revisar pedidos desde 'Cargar / Armar Pedido' o 'Historial de Pedidos'.")
    return "\n".join(lineas)


def responder_cierre(interfaz: Any) -> str:
    pendientes = interfaz.order_store.listar_pedidos_pendientes_cierre()
    ultimos_cierres = interfaz.order_store.listar_cierres(limit=1)
    lineas = [
        "🖨️ Estado de Cierre de Jornada y Descuentos:\n",
        f"• Pedidos acumulados para el próximo cierre: {len(pendientes)}",
    ]
    if pendientes:
        lineas.append("  (Al realizar el cierre, estos pedidos se consolidarán e imprimirán en el informe diario).")
    else:
        lineas.append("  (No hay pedidos pendientes de cierre en este momento).")
    if ultimos_cierres:
        uc = ultimos_cierres[0]
        lineas.extend([
            "\nÚltimo cierre realizado:",
            f"• Fecha: {uc.created_at[:16]}",
            f"• Responsable: {uc.usuario}",
            f"• Pedidos consolidados: {uc.cantidad_pedidos} ({uc.articulos_totales} artículos)",
        ])
    lineas.append("\nPara generar un cierre formal, presiona 'Cierre de Jornada' en el menú lateral.")
    return "\n".join(lineas)


def responder_reposicion(interfaz: Any) -> str:
    stock_mgr = resolve_stock_manager(interfaz)(interfaz.menu.ruta_excel_base)
    analisis = stock_mgr.obtener_analisis_reposicion(solo_criticos=True)
    if not analisis:
        return "¡Excelente! No hay productos en quiebre de stock ni bajo su umbral mínimo."
    lineas = [f"📋 Análisis de reposición ({len(analisis)} productos a pedir a fábrica):\n"]
    for r in analisis[:12]:
        cod = str(r["code"])
        nom = str(r["name"])[:30]
        stk = int(r["stock"])
        s_min = int(r["stock_minimo"])
        s_max = int(r["stock_maximo"])
        pedir = int(r["cantidad_sugerida_pedir"])
        est = str(r["estado_inventario"])
        lineas.append(f"• [{est}] [{cod}] {nom} -> Stock: {stk} (Mín: {s_min}, Máx: {s_max}) | Sugerido pedir: +{pedir} un.")
    if len(analisis) > 12:
        lineas.append(f"\n... y {len(analisis) - 12} productos más.")
    return "\n".join(lineas)


def responder_backup(interfaz: Any) -> str:
    carpeta_bks = _resolver_carpeta_backups(interfaz)
    bks = (
        sorted(carpeta_bks.glob("Backup_Deposito_*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
        if carpeta_bks.exists()
        else []
    )
    if bks:
        ultimo = bks[0]
        t_str = datetime.fromtimestamp(ultimo.stat().st_mtime).strftime("%d/%m/%Y %H:%M")
        return (
            "💾 **Copia de Seguridad (ambiente activo):**\n"
            f"• Último respaldo: {ultimo.name}\n"
            f"• Fecha: {t_str}\n"
            f"• Respaldos en carpeta activa ({carpeta_bks.parent.name}/backups): {len(bks)}\n\n"
            "💡 Puedes generar un respaldo manual en cualquier momento desde 'Copia de Seguridad' en el menú lateral."
        )
    return (
        f"💾 Aún no hay copias de seguridad en {carpeta_bks.parent.name}/backups. "
        "Puedes generar una desde 'Copia de Seguridad' en el menú lateral."
    )


def responder_estado(interfaz: Any, rol: str) -> str:
    if rol == "master":
        try:
            from ...backup_manager import ejecutar_diagnostico_salud_sistema

            diag = ejecutar_diagnostico_salud_sistema()
            sql_status = "🟢 Íntegras (PRAGMA OK)" if diag["sqlite_ok"] else "🔴 Advertencia en BD"
            disco_txt = f"{diag['disco_libre_gb']} GB disponibles"
            espejo_txt = "Configurado" if diag["espejo_red"] else "Solo local"
            resumen_base = interfaz.resumen_estado()
            return (
                "🛡️ **Telemetría & Salud del Sistema (Master):**\n"
                f"• Bases SQLite: {sql_status}\n"
                f"• Espacio en disco: {disco_txt}\n"
                f"• Copias de seguridad: {diag['total_backups']} respaldos (Último: {diag['ultimo_backup']})\n"
                f"• Resguardo espejo/red: {espejo_txt}\n\n"
                f"{resumen_base}"
            )
        except Exception:
            return interfaz.resumen_estado()
    return interfaz.resumen_estado()


def responder_chat_equipo(interfaz: Any, mensaje: str) -> tuple[str, bool]:
    """Envía un mensaje rápido `/msg` al equipo o cambia directamente a la pestaña Chat Equipo."""
    cuerpo_msg = ""
    destinatario = "Todos"
    texto_limpio = mensaje.strip()

    if texto_limpio.lower().startswith(("/msg", "/mensaje", "/avisar", "msg ", "mensaje ")):
        partes = texto_limpio.split(maxsplit=2)
        if len(partes) > 1:
            if partes[1].startswith("@") and len(partes) > 2:
                destinatario = partes[1].lstrip("@")
                cuerpo_msg = partes[2]
            elif not partes[1].startswith("@"):
                cuerpo_msg = texto_limpio.split(maxsplit=1)[1]
    elif texto_limpio.startswith("@"):
        partes = texto_limpio.split(maxsplit=1)
        destinatario = partes[0].lstrip("@")
        if len(partes) > 1:
            cuerpo_msg = partes[1]

    if not cuerpo_msg:
        cambiar_fn = getattr(interfaz, "cambiar_pestaña_chat", None) or getattr(interfaz, "cambiar_pestana_chat", None)
        if callable(cambiar_fn):
            cambiar_fn("equipo")
        return (
            "👥 Cambiado al canal de **Chat de Equipo**.\n"
            "Aquí puedes escribir directamente a tus compañeros o al canal general.",
            True,
        )

    emisor_nom = interfaz.usuario_actual.username if interfaz.usuario_actual else "Operador"
    cuerpo_enriq = interfaz._enriquecer_mensaje_con_pedidos(cuerpo_msg)
    interfaz.order_store.enviar_mensaje_chat(emisor=emisor_nom, mensaje=cuerpo_enriq, destinatario=destinatario)
    interfaz.sincronizar_sesiones(notificar_chat=(emisor_nom, destinatario, cuerpo_msg))
    interfaz.cargar_mensajes_equipo()
    tag_dest_txt = f"@{destinatario}" if destinatario != "Todos" else "📢 Todos los usuarios"
    return (
        "💬 **Mensaje enviado al equipo:**\n"
        f"• Para: {tag_dest_txt}\n"
        f"• Mensaje: \"{cuerpo_msg}\"\n\n"
        "💡 Puedes cambiar a la pestaña 'Chat Equipo' para ver la conversación completa.",
        False,
    )


__all__ = [
    "responder_backup",
    "responder_chat_equipo",
    "responder_cierre",
    "responder_estado",
    "responder_pedidos",
    "responder_reposicion",
]

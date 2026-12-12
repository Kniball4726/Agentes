"""Plantillas estructuradas y trazabilidad auditable de avisos al cliente en hitos OMS."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

from ..core.exceptions import InvalidRoleError, OrderValidationError

TIPOS_AVISO_CLIENTE: tuple[str, ...] = (
    "despacho_parcial",
    "backorder",
    "despacho_completo",
    "entrega",
    "recordatorio_entrega",
)
CANALES_AVISO_CLIENTE: tuple[str, ...] = ("whatsapp", "email", "copiado")
ROLES_AVISO_CLIENTE: frozenset[str] = frozenset({"administrador", "operador", "despachador"})

ETIQUETAS_TIPO_AVISO: dict[str, str] = {
    "despacho_parcial": "Despacho parcial (Split Shipment)",
    "backorder": "Aviso de Backorder / Demora",
    "despacho_completo": "Despacho completo / Guía",
    "entrega": "Confirmación de entrega",
    "recordatorio_entrega": "Recordatorio de entrega sin confirmar",
}


def _campo(obj: Any, nombre: str, default: Any = "") -> Any:
    if isinstance(obj, dict):
        val = obj.get(nombre, default)
        return default if val is None else val
    val = getattr(obj, nombre, default)
    return default if val is None else val


def detectar_tipo_aviso_sugerido(
    pedido: Any,
    *,
    envios: list[dict[str, Any]] | None = None,
    backorders: list[dict[str, Any]] | None = None,
) -> str:
    """Determina el escenario de comunicación más adecuado según el estado actual del pedido."""
    ciclo = str(_campo(pedido, "estado_ciclo") or _campo(pedido, "estado_despacho") or "").strip().lower()
    env_list = list(envios or [])
    bo_activos = [b for b in (backorders or []) if str(b.get("estado", "")) in ("pendiente", "parcialmente_asignado")]

    if ciclo == "entregado":
        return "entrega"
    if ciclo == "parcialmente_despachado":
        return "despacho_parcial"
    if bo_activos:
        tiene_envio_salido = any(str(e.get("estado_envio", "")) in ("despachado", "entregado") for e in env_list)
        return "despacho_parcial" if tiene_envio_salido else "backorder"
    if ciclo == "en_backorder":
        return "backorder"
    if len([e for e in env_list if str(e.get("estado_envio", "")) != "cancelado"]) > 1:
        return "despacho_parcial"
    return "despacho_completo"


def _formatear_envios(envios: list[dict[str, Any]]) -> list[str]:
    lineas: list[str] = []
    for env in envios:
        est = str(env.get("estado_envio", "pendiente")).lower()
        if est == "cancelado":
            continue
        guia = f" · Guía: {env['numero_guia']}" if env.get("numero_guia") else ""
        log = f" ({env['logistica']})" if env.get("logistica") else ""
        items_txt = ", ".join(f"{it['codigo']} x{it['cantidad']}" for it in (env.get("items") or []))
        lineas.append(
            f"• Envío #{env.get('numero_envio', 1)} [{est.upper()}]{log}{guia} · "
            f"{env.get('bultos', 1)} bulto(s)" + (f": {items_txt}" if items_txt else "")
        )
    return lineas


def _formatear_backorders(backorders: list[dict[str, Any]]) -> list[str]:
    lineas: list[str] = []
    for bo in backorders:
        if str(bo.get("estado", "pendiente")) not in ("pendiente", "parcialmente_asignado"):
            continue
        eta = str(bo.get("eta_estimada", "") or "").strip()
        eta_txt = f" (ETA estimada: {eta})" if eta else " (ETA a confirmar)"
        lineas.append(
            f"• [{bo.get('product_code', '')}] {bo.get('descripcion', '')} x{bo.get('cantidad_pendiente', 0)} un.{eta_txt}"
        )
    return lineas


def construir_mensaje_cliente_oms(
    pedido: Any,
    *,
    tipo_aviso: str | None = None,
    envios: list[dict[str, Any]] | None = None,
    backorders: list[dict[str, Any]] | None = None,
    telefono: str = "",
) -> dict[str, str]:
    """Genera asunto, cuerpo editable y enlace WhatsApp seguro para avisar al cliente."""
    env_list = list(envios or [])
    bo_list = list(backorders or [])
    tipo = (tipo_aviso or detectar_tipo_aviso_sugerido(pedido, envios=env_list, backorders=bo_list)).strip().lower()
    if tipo not in TIPOS_AVISO_CLIENTE:
        raise OrderValidationError(f"Tipo de aviso al cliente inválido: '{tipo_aviso}'.")

    cliente = str(_campo(pedido, "cliente", "Cliente") or "Cliente").strip()
    remito = str(_campo(pedido, "nota_pedido", "") or _campo(pedido, "numero_pedido", "") or "-").strip()
    logistica = str(_campo(pedido, "logistica", "") or "").strip()
    bultos = int(_campo(pedido, "bultos", 1) or 1)
    guia_ped = str(_campo(pedido, "numero_guia", "") or "").strip()

    lineas_env = _formatear_envios(env_list)
    lineas_bo = _formatear_backorders(bo_list)

    if tipo == "despacho_parcial":
        asunto = f"Envío parcial en camino · Remito #{remito} ({cliente})"
        partes = [
            f"Hola {cliente}, te informamos el avance de tu pedido (Remito #{remito}):",
            "",
            "📦 Detalle de envíos:",
            *(lineas_env or [f"• Despacho parcial registrado · {bultos} bulto(s) vía {logistica or 'transporte'}."]),
        ]
        if lineas_bo:
            partes.extend([
                "",
                "⏳ Artículos pendientes en backorder (se enviarán apenas ingresen):",
                *lineas_bo,
                "",
                "Podés respondernos si preferís aguardar el saldo, reemplazar algún artículo o cancelar las unidades pendientes.",
            ])
        partes.extend(["", "Gracias por tu compra."])

    elif tipo == "backorder":
        asunto = f"Aviso de disponibilidad / Backorder · Remito #{remito} ({cliente})"
        partes = [
            f"Hola {cliente}, te escribimos por tu pedido (Remito #{remito}).",
            "",
            "⏳ Los siguientes artículos quedaron reservados en cola de backorder por faltante temporal:",
            *(lineas_bo or ["• Artículos pendientes sujetos a próximo ingreso de fábrica."]),
            "",
            "Apenas ingrese mercadería se asignarán con prioridad por orden de llegada. "
            "Si preferís esperar, cambiar por otro SKU o cancelar esas unidades, avisanos por este medio.",
        ]

    elif tipo == "recordatorio_entrega":
        envio = next(
            (e for e in env_list if str(e.get("estado_envio", "")).lower() == "despachado"),
            env_list[0] if env_list else {},
        )
        numero_envio = envio.get("numero_envio", 1)
        logistica_env = str(envio.get("logistica") or logistica).strip()
        guia_env = str(envio.get("numero_guia") or guia_ped).strip()
        bultos_env = int(envio.get("bultos") or bultos)
        dias = envio.get("dias_transcurridos")
        if dias is None:
            horas = envio.get("horas_espera")
            try:
                dias = int(float(horas) // 24) if horas is not None else 0
            except (TypeError, ValueError):
                dias = 0
        asunto = f"Recordatorio de entrega · Remito #{remito} ({cliente})"
        partes = [
            f"Hola {cliente}, te escribimos por tu pedido (Remito #{remito}).",
            f"• Envío: #{numero_envio}",
            f"• Logística: {logistica_env or 'a confirmar'}",
            f"• Guía: {guia_env or 'guía pendiente'}",
            f"• Bultos: {bultos_env}",
            f"• Días transcurridos desde el despacho: {dias}",
            "",
            "Queremos confirmar si recibiste la mercadería. Si ya la tenés, avisanos; "
            "si tuviste algún inconveniente con la entrega, respondé este mensaje y lo revisamos.",
            "",
            "Gracias por tu compra.",
        ]

    elif tipo == "entrega":
        asunto = f"Pedido entregado · Remito #{remito} ({cliente})"
        partes = [
            f"Hola {cliente}, confirmamos que tu pedido (Remito #{remito}) figura como ENTREGADO.",
            f"• Bultos: {bultos}" + (f" | Logística: {logistica}" if logistica else ""),
            "",
            "Ante cualquier consulta o novedad con la mercadería, estamos a disposición.",
        ]

    else:  # despacho_completo
        asunto = f"Pedido despachado · Remito #{remito} ({cliente})"
        partes = [
            f"Hola {cliente}, tu pedido (Remito #{remito}) ya fue despachado.",
            f"• Bultos: {bultos}" + (f" | Logística: {logistica}" if logistica else ""),
        ]
        if guia_ped:
            partes.append(f"• Número de guía / seguimiento: {guia_ped}")
        if lineas_env:
            partes.extend(["", "📦 Envíos asociados:", *lineas_env])
        partes.extend(["", "Gracias por elegirnos."])

    cuerpo = "\n".join(partes)
    digitos_tel = re.sub(r"\D+", "", str(telefono or ""))
    base_wa = f"https://wa.me/{digitos_tel}" if digitos_tel else "https://wa.me/"
    whatsapp_url = f"{base_wa}?text={quote(cuerpo, safe='')}"

    return {
        "tipo_aviso": tipo,
        "asunto": asunto,
        "cuerpo": cuerpo,
        "whatsapp_url": whatsapp_url,
    }


def registrar_notificacion_cliente_oms(
    order_store: Any,
    pedido_id: int,
    *,
    canal: str,
    tipo_aviso: str,
    usuario: str,
    rol: str,
    detalle: str = "",
) -> int:
    """Valida SoD y registra `CLIENTE_NOTIFICADO` en `pedido_eventos` y `logs_auditoria`."""
    rol_norm = str(rol or "").strip().lower()
    if rol_norm not in ROLES_AVISO_CLIENTE:
        raise InvalidRoleError(
            f"El rol '{rol}' no está autorizado para registrar avisos al cliente.",
            codigo="ROL_NO_AUTORIZADO_AVISO_CLIENTE",
            detalles={"rol": rol},
        )
    canal_norm = str(canal or "").strip().lower()
    if canal_norm not in CANALES_AVISO_CLIENTE:
        raise OrderValidationError(f"Canal de aviso al cliente inválido: '{canal}'.")
    tipo_norm = str(tipo_aviso or "").strip().lower()
    if tipo_norm not in TIPOS_AVISO_CLIENTE:
        raise OrderValidationError(f"Tipo de aviso al cliente inválido: '{tipo_aviso}'.")

    motivo = f"Canal: {canal_norm.upper()} | Escenario: {tipo_norm}"
    if detalle.strip():
        motivo += f" | {detalle.strip()[:180]}"

    return int(
        order_store.registrar_evento_personalizado(
            pedido_id=int(pedido_id),
            tipo_evento="CLIENTE_NOTIFICADO",
            usuario=str(usuario or "Usuario").strip() or "Usuario",
            rol=rol_norm,
            motivo=motivo,
            accion_auditoria="CLIENTE_NOTIFICADO",
        )
    )


__all__ = [
    "CANALES_AVISO_CLIENTE",
    "ETIQUETAS_TIPO_AVISO",
    "ROLES_AVISO_CLIENTE",
    "TIPOS_AVISO_CLIENTE",
    "construir_mensaje_cliente_oms",
    "detectar_tipo_aviso_sugerido",
    "registrar_notificacion_cliente_oms",
]

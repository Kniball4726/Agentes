"""Alertas automáticas por correo: resumen diario de stock crítico, pedidos y despachos.

Se ejecuta en un hilo de fondo dentro del servidor. Solo envía por SMTP (no depende de que haya
un usuario con la interfaz abierta). La configuración vive en ``data/email_config.json`` bajo la
clave ``alertas`` y se edita desde Administración → Configurar correo.
"""

from __future__ import annotations

import logging
import threading
from datetime import date, datetime
from pathlib import Path

from .alertas_canales import despachar_alertas_respaldo
from .core.environment import get_data_dir
from .integrations.email_sender import enviar_via_smtp, guardar_config_email, obtener_config_email
from .orders import (
    DEFAULT_SLA_ALERTA_TEMPRANA_HORAS,
    DEFAULT_SLA_BACKORDERS_HORAS,
    DEFAULT_SLA_ESTANCADOS_HORAS,
    OrderStore,
    formatear_antiguedad,
    leer_umbrales_sin_entrega,
    texto_nivel,
)
from .paths import application_root  # noqa: F401 - compatibilidad retrocompatible con patches
from .products import ProductStore

logger = logging.getLogger("stockagent.alertas")


def construir_resumen(
    ruta_productos_db: Path | None = None,
    ruta_pedidos_db: Path | None = None,
    horas_sla_estancados: int | None = None,
    horas_sla_backorders: int | None = None,
) -> tuple[str, str, int]:
    """Arma (asunto, cuerpo, cantidad_de_alertas) usando el ambiente activo (Prod o QA) y SLA de estancados/backorders."""
    raiz = get_data_dir()
    productos = ProductStore(ruta_productos_db or raiz / "productos.sqlite3")
    pedidos = OrderStore(ruta_pedidos_db or raiz / "pedidos.sqlite3")

    cfg_alertas: dict[str, object] = {}
    try:
        cfg_alertas = obtener_config_email().get("alertas", {})
    except Exception:
        cfg_alertas = {}

    horas_sla = (
        max(1, int(horas_sla_estancados))
        if horas_sla_estancados is not None
        else int(cfg_alertas.get("horas_sla_estancados", DEFAULT_SLA_ESTANCADOS_HORAS))
    )
    horas_bo = (
        max(1, int(horas_sla_backorders))
        if horas_sla_backorders is not None
        else int(cfg_alertas.get("horas_sla_backorders", DEFAULT_SLA_BACKORDERS_HORAS))
    )

    hoy = date.today().isoformat()
    criticos = productos.get_replenishment_analysis(only_critical=True)
    metricas_hoy = pedidos.obtener_metricas_dashboard(hoy, hoy)
    pendientes_cierre = len(pedidos.listar_pedidos_pendientes_cierre())
    estancados = pedidos.listar_pedidos_estancados(horas_sla=horas_sla, limit=25)
    horas_envios_sla = min(horas_sla, DEFAULT_SLA_ALERTA_TEMPRANA_HORAS)
    envios_estancados = pedidos.listar_envios_pendientes_estancados(
        horas_sla=horas_envios_sla,
        horas_critico=horas_sla,
        limit=25,
    )
    backorders_demorados = pedidos.listar_backorders_demorados(horas_sla=horas_bo, limit=25)
    umbrales_sin_entrega = leer_umbrales_sin_entrega(cfg_alertas)
    try:
        envios_sin_entrega = pedidos.listar_envios_despachados_sin_entrega(
            horas_sla=umbrales_sin_entrega.alerta,
            horas_critico=umbrales_sin_entrega.critico,
            limit=25,
        )
        error_sin_entrega = False
    except Exception:  # noqa: BLE001 - el resumen no debe abortar por un bloque
        envios_sin_entrega = []
        error_sin_entrega = True
    despacho = metricas_hoy["estados_despacho"]

    agotados = [r for r in criticos if r["estado_inventario"] == "AGOTADO"]
    inminentes = [r for r in criticos if r["estado_inventario"] != "AGOTADO"]

    lineas = [
        f"Resumen diario del depósito - {datetime.now().strftime('%d/%m/%Y %H:%M')}",
        "",
        "PEDIDOS DE HOY",
        f"• Pedidos cargados: {metricas_hoy['total_pedidos']} ({metricas_hoy['total_bultos']} bultos)",
        f"• Pendientes de cierre de jornada: {pendientes_cierre}",
        f"• Armados: {despacho['armado']} | Despachados: {despacho['despachado']} | "
        f"Entregados: {despacho['entregado']}",
        "",
        f"PEDIDOS ESTANCADOS (> {horas_sla}h sin despachar): {len(estancados)}",
    ]
    if not estancados:
        lineas.append(f"• Sin pedidos demorados por encima del umbral SLA ({horas_sla}h).")
    else:
        for est in estancados[:15]:
            etiqueta_sla = str(est.get("nivel_sla", "critico")).upper()
            lineas.append(
                f"• [{etiqueta_sla}] [#{est['nota_pedido']}] {est['cliente']} ({est['estado_ciclo'].upper()}) "
                f"→ {est['horas_espera']}h esperando despacho"
            )
        if len(estancados) > 15:
            lineas.append(f"  ... y {len(estancados) - 15} pedido(s) estancado(s) más.")

    if envios_estancados:
        lineas.extend([
            "",
            f"ENVÍOS PARCIALES PENDIENTES (> {horas_envios_sla}h sin salir): {len(envios_estancados)}",
        ])
        for env in envios_estancados[:15]:
            etq_env = str(env.get("nivel_sla", "alerta")).upper()
            lineas.append(
                f"• [{etq_env}] [#{env['nota_pedido']}] Envío #{env['numero_envio']} ({env['cliente']}) "
                f"[{env['estado_envio'].upper()}] → {env['horas_espera']}h"
            )

    lineas.extend([
        "",
        f"ENVÍOS DESPACHADOS SIN ENTREGA (> {umbrales_sin_entrega.alerta}h): {len(envios_sin_entrega)}",
    ])
    if error_sin_entrega:
        lineas.append("• No se pudo calcular el bloque de envíos sin entrega.")
    elif not envios_sin_entrega:
        lineas.append("• Sin envíos pendientes de confirmación de entrega.")
    else:
        for env in envios_sin_entrega[:15]:
            etq_nivel = texto_nivel(env.get("nivel", "alerta")).upper()
            guia_txt = f" · Guía {env['numero_guia']}" if env.get("numero_guia") else " · Guía pendiente"
            mixto_txt = " · pedido con otros envíos activos" if env.get("pedido_con_envios_activos") else ""
            lineas.append(
                f"• [{etq_nivel}] [#{env['nota_pedido']}] Envío #{env['numero_envio']} ({env['cliente']}) "
                f"{env['logistica'] or 'sin logística'}{guia_txt} → "
                f"{formatear_antiguedad(env['horas_espera'])} sin confirmar{mixto_txt}"
            )
        if len(envios_sin_entrega) > 15:
            lineas.append(f"  ... y {len(envios_sin_entrega) - 15} envío(s) sin entrega más.")

    lineas.extend([
        "",
        f"BACKORDERS DEMORADOS (> {horas_bo}h esperando stock): {len(backorders_demorados)}",
    ])
    if not backorders_demorados:
        lineas.append(f"• Sin backorders pendientes por encima del umbral SLA ({horas_bo}h).")
    else:
        for bo in backorders_demorados[:15]:
            lineas.append(
                f"• [#{bo['nota_pedido']}] {bo['cliente']} · {bo['product_code']} x{bo['cantidad_pendiente']} "
                f"({bo['prioridad'].upper()}, {bo['horas_espera']}h)"
            )
        if len(backorders_demorados) > 15:
            lineas.append(f"  ... y {len(backorders_demorados) - 15} backorder(s) más.")

    lineas.extend([
        "",
        f"STOCK CRÍTICO ({len(criticos)} producto(s))",
    ])
    if not criticos:
        lineas.append("• Sin productos en quiebre ni bajo el mínimo de seguridad.")
    for titulo, grupo in (("AGOTADOS", agotados), ("QUIEBRE INMINENTE", inminentes)):
        if not grupo:
            continue
        lineas.append(f"-- {titulo} --")
        for r in grupo[:25]:
            lineas.append(
                f"• [{r['code']}] {r['name']}: stock {r['stock']} "
                f"(mín {r['stock_minimo']}) → sugerido pedir +{r['cantidad_sugerida_pedir']}"
            )
        if len(grupo) > 25:
            lineas.append(f"  ... y {len(grupo) - 25} más.")
    lineas += ["", "Mensaje generado automáticamente por StockAgent."]
    total_alertas = (
        len(criticos)
        + len(estancados)
        + len(envios_estancados)
        + len(backorders_demorados)
        + len(envios_sin_entrega)
    )
    asunto = (
        f"[StockAgent] {total_alertas} alerta(s) ({len(criticos)} stock, {len(estancados)} estancados >{horas_sla}h, {len(backorders_demorados)} backorders >{horas_bo}h) - {datetime.now().strftime('%d/%m/%Y')}"
        if total_alertas
        else f"[StockAgent] Resumen diario sin alertas - {datetime.now().strftime('%d/%m/%Y')}"
    )
    return asunto, "\n".join(lineas), total_alertas


def enviar_resumen_ahora(
    destinatarios: list[str] | None = None,
    *,
    ruta_productos_db: Path | None = None,
    ruta_pedidos_db: Path | None = None,
) -> tuple[bool, str]:
    """Envía el resumen por SMTP; si SMTP no está disponible o falla y hay alertas, usa respaldo Telegram + Chat."""
    config = obtener_config_email()
    if not destinatarios:
        destinatarios = [
            d.strip()
            for d in str(config["alertas"].get("destinatarios", "")).replace(";", ",").split(",")
            if d.strip()
        ]
    asunto, cuerpo, total_alertas = construir_resumen(
        ruta_productos_db=ruta_productos_db,
        ruta_pedidos_db=ruta_pedidos_db,
    )
    razon_smtp = ""
    if destinatarios:
        ok_smtp, msg_smtp = enviar_via_smtp(destinatarios, asunto, cuerpo, [], config)
        if ok_smtp:
            return True, msg_smtp
        razon_smtp = msg_smtp
    else:
        razon_smtp = "No hay destinatarios configurados para las alertas."

    if total_alertas > 0:
        respaldo = despachar_alertas_respaldo(
            asunto=asunto,
            cuerpo=cuerpo,
            total_alertas=total_alertas,
            ruta_pedidos_db=ruta_pedidos_db,
        )
        canales = respaldo.get("canales_exitosos") or []
        if canales:
            return True, f"Respaldo enviado vía {', '.join(canales)} (SMTP: {razon_smtp})"
    return False, razon_smtp


class PlanificadorAlertas(threading.Thread):
    """Revisa cada minuto si corresponde enviar el resumen diario."""

    def __init__(self) -> None:
        super().__init__(name="PlanificadorAlertas", daemon=True)
        self._detener = threading.Event()

    def detener(self) -> None:
        self._detener.set()

    def run(self) -> None:
        while not self._detener.wait(60):
            try:
                self.revisar()
            except Exception:  # noqa: BLE001 - el hilo nunca debe morir
                logger.exception("Error en el planificador de alertas")

    @staticmethod
    def revisar(ahora: datetime | None = None) -> bool:
        """Envía el resumen si está activo, es la hora y aún no se envió hoy. Devuelve si envió."""
        ahora = ahora or datetime.now()
        config = obtener_config_email()
        alertas = config["alertas"]
        if not alertas.get("activo"):
            return False
        if alertas.get("ultimo_envio") == ahora.date().isoformat():
            return False
        try:
            hh, mm = (int(x) for x in str(alertas.get("hora", "08:00")).split(":", 1))
        except ValueError:
            hh, mm = 8, 0
        if (ahora.hour, ahora.minute) < (hh, mm):
            return False
        ok, mensaje = enviar_resumen_ahora()
        if ok:
            alertas["ultimo_envio"] = ahora.date().isoformat()
            config["alertas"] = alertas
            guardar_config_email(config)
            logger.info("Resumen diario enviado: %s", mensaje)
            return True
        logger.warning("No se pudo enviar el resumen diario: %s", mensaje)
        return False


_planificador: PlanificadorAlertas | None = None


def iniciar_planificador() -> None:
    """Arranca (una sola vez) el hilo de alertas programadas."""
    global _planificador
    if _planificador is None or not _planificador.is_alive():
        _planificador = PlanificadorAlertas()
        _planificador.start()


def obtener_estado_planificador() -> dict[str, object]:
    """Devuelve métricas operativas y configuración actual del planificador de alertas."""
    activo_hilo = bool(_planificador is not None and _planificador.is_alive())
    try:
        config = obtener_config_email()
        alertas = config.get("alertas", {})
        destinatarios_raw = str(alertas.get("destinatarios", "") or "").replace(";", ",")
        destinatarios = [d.strip() for d in destinatarios_raw.split(",") if d.strip()]
        return {
            "iniciado": _planificador is not None,
            "hilo_activo": activo_hilo,
            "habilitado": bool(alertas.get("activo", False)),
            "hora_programada": str(alertas.get("hora", "08:00") or "08:00"),
            "ultimo_envio": str(alertas.get("ultimo_envio", "") or ""),
            "destinatarios_configurados": len(destinatarios),
        }
    except Exception:
        return {
            "iniciado": _planificador is not None,
            "hilo_activo": activo_hilo,
            "habilitado": False,
            "hora_programada": "08:00",
            "ultimo_envio": "",
            "destinatarios_configurados": 0,
        }

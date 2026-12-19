# -*- coding: utf-8 -*-
"""Generador de Manual de Procedimiento y Uso Botón por Botón para el Rol Despachador."""

from __future__ import annotations

from pathlib import Path

from .fichas import (
    VERSION_PROC_ACTUAL,
    agregar_fichas_modulo,
    construir_cierre_manual_rol,
    crear_ficha_ayuda_interactiva,
    iniciar_manual_rol,
)


def construir_manual_despachador(ruta_destino: Path) -> Path:
    """Genera el Manual de Procedimiento y Uso Botón por Botón para el Rol Despachador."""
    codigo_doc = "MAN-PROC-DSP-2026"
    titulo_doc = "Manual de Procedimiento y Uso de Botones (Rol Despachador)"
    doc, est, story = iniciar_manual_rol(
        ruta_destino,
        codigo_doc,
        titulo_doc,
        "Rol Despachador (Control de Muelle y Entregas en Local · Centro de distribución, Comisionista, Mabel, Canje)",
        "Guía técnica y operativa botón por botón: módulo exclusivo de Despacho y Entregas en Local, verificación bulto a bulto "
        "por código QR, avance de estados logísticos (Armado -> Despachado -> Entregado) y operación móvil con cola FIFO offline.",
    )

    agregar_fichas_modulo(
        story,
        est,
        "1. Principios de Segregación SoD y Responsabilidades del Rol Despachador",
        [],
        intro_texto=(
            "El perfil <b>Despachador</b> está diseñado exclusivamente para el control físico de salida y entregas <b>en local / muelle</b> "
            "(logísticas <b>Centro de distribución</b>, <b>Comisionista</b>, <b>Mabel</b> y <b>Canje</b>). "
            "Los pedidos con logística <b>Domicilio</b> o <b>Transporte</b> corresponden exclusivamente al rol <b>Cadete</b> y están bloqueados por SoD (HTTP 403) para el Despachador. "
            "Bajo el principio de Segregación de Funciones (ISO/IEC 27001 §5.3), el Despachador verifica y libera bultos de pedidos locales ya "
            "preparados por Operadores o Pickers, sin permisos para alterar existencias del catálogo maestro, crear remitos, "
            "modificar usuarios IAM ni revertir pedidos despachados hacia el estado Armado (facultad reservada a Administrador/Master)."
        ),
    )

    agregar_fichas_modulo(
        story,
        est,
        "2. Módulo Principal: DESPACHO DE PEDIDOS Y CONTROL DE BULTOS",
        [
            {
                "nombre_boton": "🚚 Despacho de Pedidos (Consola de Muelle)",
                "icono_str": "[🚚 Despacho]",
                "modulo": "DESPACHO Y LOGÍSTICA",
                "proposito_funcional": "Consola centralizada y responsiva (móvil/tablet/escritorio) con KPIs adaptables, pestañas de Pedidos Pendientes (Armados) y Despachados, buscador instantáneo, filtro por transporte y progreso de bultos escaneados.",
                "datos_modificados": "Actualiza `estado_despacho` (`armado` -> `despachado` -> `entregado`) y registra cada bulto verificado en `pedidos_bultos_despacho` y `logs_auditoria`.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Despacho de Pedidos'</b> en la barra de acceso rápido o barra inferior móvil.",
                    "Filtrar por cliente, número de remito o empresa de logística.",
                    "Inspeccionar la cantidad de bultos requeridos (`X / N bultos`) de cada pedido listo en muelle.",
                ],
                "resultado_obtenido": "Control visual en tiempo real de todos los pedidos pendientes de carga a transporte.",
                "validaciones_advertencias": "No permite despachar pedidos anulados ni retroceder estados ya despachados sin autorización de Administrador.",
            },
            {
                "nombre_boton": "📷 Escaneo de Rótulos QR Bulto a Bulto",
                "icono_str": "[📷 Escanear QR]",
                "modulo": "DESPACHO Y LOGÍSTICA",
                "proposito_funcional": "Verifica cada caja o bulto mediante lectura óptica del rótulo QR (`REMITO:...|BULTO:i/N` o por envío parcial `REMITO:...|ENVIO:k|BULTO:i/N`). El pedido (o el envío parcial correspondiente) transiciona automáticamente a `DESPACHADO` únicamente cuando se completan los `N` bultos del remito/envío, recalculando el estado OMS padre (`parcialmente_despachado` o `despachado`) y consolidando su reserva previa de stock si existía.",
                "datos_modificados": "Tabla `pedidos_bultos_despacho` (control anti-duplicado por índice de bulto), transición automática en `pedidos` al completar `N/N` y consolidación atómica en `stock_reservations` / `stock_lots` / `products` (para pedidos cargados en modo reserva).",
                "pasos_procedimiento": [
                    "En el campo de escaneo superior (o desde la app móvil `stockagent_mobile`), apuntar el lector láser o cámara al código QR del bulto.",
                    "Confirmar la señal acústica aguda (880 Hz) y el indicador de progreso `Bulto i de N verificado`.",
                    "Al verificar el último bulto (`N/N`), el sistema marca el pedido como `DESPACHADO` y consolida automáticamente toda reserva activa del pedido descontando el stock físico por FEFO.",
                ],
                "resultado_obtenido": "Garantía física 100% libre de bultos olvidados en muelle y descuento definitivo sincronizado con SQLite/Excel al momento real de salida.",
                "validaciones_advertencias": "Si se intenta escanear dos veces el mismo número de bulto (`i/N`), el sistema emite alerta sonora grave y rechaza el duplicado; si un pedido reservado no tiene stock físico suficiente al consolidar, se bloquea y alerta en pantalla.",
            },
            {
                "nombre_boton": "✋ Despacho Manual con Confirmación de Bultos",
                "icono_str": "[✔ Despachar]",
                "modulo": "DESPACHO Y LOGÍSTICA",
                "proposito_funcional": "Permite registrar la salida de un pedido cuando la etiqueta QR física se encuentra dañada, exigiendo confirmación explícita de la cantidad exacta de bultos contados físicamente y consolidando su reserva de stock si estaba reservado.",
                "datos_modificados": "Transiciona el pedido a `despachado` o `entregado`, consolida automáticamente la reserva activa asociada (`referencia_tipo = 'pedido'`) descontando el inventario por FEFO si corresponde, y asienta auditoría forense.",
                "pasos_procedimiento": [
                    "Ubicar el pedido en la lista de pendientes y pulsar <b>'Despachar'</b>.",
                    "Ingresar o confirmar la cantidad exacta de bultos verificados físicamente.",
                    "Confirmar la operación en el diálogo de validación.",
                ],
                "resultado_obtenido": "Pedido marcado como despachado y reserva consolidada sin riesgo de doble descuento.",
                "validaciones_advertencias": "Si la cantidad ingresada no coincide con los bultos declarados en el remito, la operación es bloqueada.",
            },
        ],
    )

    agregar_fichas_modulo(
        story,
        est,
        "3. Bandeja de Envíos Despachados sin Confirmación de Entrega",
        [
            {
                "nombre_boton": "⏳ Envíos sin entrega (Alerta temprana / Crítico)",
                "icono_str": "[⏳ Sin entrega]",
                "modulo": "CONTROL DE ENTREGAS Y POST-VENTA LOGÍSTICA",
                "proposito_funcional": "Bandeja de solo lectura que lista los envíos con estado `despachado` y sin confirmación de recepción, ordenados por antigüedad descendente y clasificados en <b>Alerta temprana</b> (por defecto &gt; 72 h) y <b>Crítico</b> (&gt; 120 h, ambos configurables por el Administrador). Señala los pedidos con otros envíos activos como <i>entrega parcial</i>.",
                "datos_modificados": "Ninguno al consultar. Las acciones disponibles registran auditoría y eventos OMS según se detalla en las fichas siguientes.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Envíos sin entrega'</b> en el menú lateral (sección Despacho y logística).",
                    "Filtrar por nivel (<i>Todos</i>, <i>Alerta temprana</i>, <i>Crítico</i>) y revisar antigüedad, remito, cliente, envío, logística y guía.",
                    "Ante un caso demorado, pulsar <b>'Recordar entrega'</b> para abrir el borrador de aviso al cliente (no se envía automáticamente) o <b>'Demora'</b> para posponer la alerta.",
                    "Usar <b>'Actualizar'</b> para refrescar la bandeja tras confirmar una entrega o informar una demora.",
                ],
                "resultado_obtenido": "Visibilidad inmediata de todo envío que salió del depósito y aún no tiene confirmación de entrega.",
                "validaciones_advertencias": "La bandeja puede deshabilitarse con la variable de entorno <code>STOCKAGENT_UI_ENVIOS_SIN_ENTREGA=0</code>. El nivel se informa con texto además del color para accesibilidad.",
            },
            {
                "nombre_boton": "📌 Informar Demora Logística (motivo y nueva fecha)",
                "icono_str": "[📌 Demora]",
                "modulo": "CONTROL DE ENTREGAS Y POST-VENTA LOGÍSTICA",
                "proposito_funcional": "Permite declarar una demora informada por el transportista con motivo obligatorio y nueva fecha estimada de entrega, posponiendo la alerta hasta ese vencimiento sin cambiar el estado del envío.",
                "datos_modificados": "Columnas `demora_motivo`, `demora_estimada_at`, `demora_registrada_at` y `demora_por` en `pedido_envios`; evento `DEMORA_LOGISTICA_INFORMADA` en `pedido_eventos` y auditoría `REGISTRAR_DEMORA_LOGISTICA`.",
                "pasos_procedimiento": [
                    "En la fila del envío pulsar <b>'Demora'</b>.",
                    "Escribir el motivo (mínimo 3 caracteres, máximo 300) y la nueva fecha estimada (`AAAA-MM-DD`, posterior a hoy).",
                    "Confirmar con <b>'Guardar demora'</b>.",
                ],
                "resultado_obtenido": "El envío deja de alertar mientras la demora esté vigente y vuelve a la bandeja cuando la fecha estimada vence.",
                "validaciones_advertencias": "Exclusivo de <b>Administrador</b> y <b>Despachador</b> (validado en backend y API). Una fecha pasada, un motivo demasiado corto o un formato inválido bloquean el guardado.",
            },
            {
                "nombre_boton": "✅ Confirmar Entrega desde la Bandeja",
                "icono_str": "[✅ Entregado]",
                "modulo": "CONTROL DE ENTREGAS Y POST-VENTA LOGÍSTICA",
                "proposito_funcional": "Registra la recepción del envío reutilizando el flujo vigente de avance de estado (`despachado` -> `entregado`), retirándolo de la bandeja y de las alertas.",
                "datos_modificados": "Estado del envío y del pedido, `entregado_at`, evento de ciclo OMS y auditoría correspondiente.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Confirmar entrega'</b> en la fila correspondiente.",
                    "Verificar el mensaje de confirmación y actualizar la bandeja.",
                ],
                "resultado_obtenido": "Envío cerrado como entregado, con trazabilidad de usuario y marca temporal.",
                "validaciones_advertencias": "Una segunda confirmación sobre el mismo envío es rechazada por la máquina de estados (transición inválida).",
            },
            {
                "nombre_boton": "🗺️ Mapa de Clientes (Solo Lectura Logística)",
                "icono_str": "[🗺️ Mapa]",
                "modulo": "DESPACHO Y LOGÍSTICA",
                "proposito_funcional": "Consulta en mapa interactivo (OpenStreetMap) los clientes ubicados respecto al pin del <b>Depósito Pasteur (Pasteur 731)</b>, priorizando pedidos <b>Listos para despacho</b> o del <b>Turno actual</b>, con distancia directa, orden por cercanía, trazado de <b>ruta real por calles</b> y enlace <b>'Cómo llegar (OSM)'</b> saliendo desde el depósito.",
                "datos_modificados": "Ninguno (vista de solo lectura protegida por token `?dt=` y control SoD).",
                "pasos_procedimiento": [
                    "Pulsar <b>'Mapa de Clientes'</b> en el menú lateral (sección Despacho) para abrir el mapa interactivo.",
                    "Filtrar por <i>Listos despacho</i> o <i>Turno actual</i> y ordenar por <b>'Más cercanos al depósito'</b>.",
                    "Pulsar <b>'Ver ruta por calles'</b> para visualizar el recorrido desde Pasteur 731 (km y minutos estimados) o abrir <b>'Cómo llegar (OSM)'</b>.",
                ],
                "resultado_obtenido": "Planificación rápida de recorridos y entregas por zona sin alterar datos maestros.",
                "validaciones_advertencias": "Por segregación de funciones (SoD), el Despachador no puede editar direcciones ni disparar geocodificaciones; ante una dirección faltante, solicitar actualización a Operador o Administrador.",
            },
        ],
        page_break=True,
    )

    agregar_fichas_modulo(
        story,
        est,
        "4. App Móvil Nativa (`stockagent_mobile`), Modo Lector Láser y Herramientas",
        [
            {
                "nombre_boton": "📱 Despacho Móvil con Cola FIFO y Persistencia Offline",
                "icono_str": "[📱 App Móvil]",
                "modulo": "TERMINAL MÓVIL ANDROID / iOS",
                "proposito_funcional": "Operación dedicada en muelle desde colectores de datos (Zebra/Sunmi/Urovo) o smartphones sobre HTTPS con Certificate Pinning (TOFU) usando los modos <b>Despacho QR</b> y <b>Ver Stock</b> (solo lectura), cola FIFO para ráfagas de escaneo y sincronización automática al recuperar Wi-Fi.",
                "datos_modificados": "Almacén seguro `AndroidKeyStore`, cola persistente `colaOffline` por usuario y endpoints `/api/v1/despacho/escanear` / `/escanear-lote` (que además consolidan reservas activas de pedidos despachados).",
                "pasos_procedimiento": [
                    "Al iniciar sesión en el <b>Terminal Lector Móvil</b>, seleccionar <b>'Despacho QR'</b> (o <b>'Ver Stock'</b> para consultar existencias/ubicación sin editar); activar <b>'Modo Lector Láser'</b> si se utiliza colector físico o <b>'Modo Claro Alto Contraste'</b> bajo luz solar directa.",
                    "Pistolear los rótulos QR de forma continua (la cola FIFO procesa cada lectura en orden sin descartar disparos rápidos; la gestión administrativa OMS/envíos parciales se realiza desde Web/Escritorio).",
                    "Si el muelle pierde cobertura Wi-Fi, continuar escaneando: al reconectar, la app sincroniza automáticamente el lote acumulado y consolida los despachos en el servidor.",
                ],
                "resultado_obtenido": "Expedición continua en muelle exterior o interior con 0 pérdida de lecturas.",
                "validaciones_advertencias": "Los errores de negocio o permisos (400/403/404) se informan al instante y no contaminan la cola offline.",
            },
            {
                "nombre_boton": "🚫 Separación SoD: Entregas en Local vs. Reparto Externo (Cadete)",
                "icono_str": "[🚫 SoD Local]",
                "modulo": "SEGREGACIÓN DE FUNCIONES",
                "proposito_funcional": "A partir de la Feature 029, el reparto externo en calle (logísticas <b>Domicilio</b> y <b>Transporte</b>) se gestiona exclusivamente bajo el rol dedicado <b>Cadete</b>. El Despachador opera únicamente pedidos locales y recibe bloqueo auditado (HTTP 403) si intenta escanear o cambiar condición de pedidos Domicilio o Transporte.",
                "datos_modificados": "Cualquier intento no autorizado registra `ACCESO_DESPACHO_DENEGADO` en `logs_auditoria`.",
                "pasos_procedimiento": [
                    "Operar exclusivamente pedidos de retiro/muelle local en la consola de Despacho o en 'Despacho QR' de la app móvil.",
                    "Derivar al Administrador cualquier pedido con logística Domicilio o Transporte para su asignación a un Cadete.",
                ],
                "resultado_obtenido": "Separación limpia entre entregas en local y reparto externo por Tailscale.",
                "validaciones_advertencias": "El Despachador no recibe asignaciones de reparto externo ni visualiza el módulo 'Reparto y Entregas' en la app móvil.",
            },
            {
                "nombre_boton": "🔍 Historial de Pedidos, Chat Interno y Paleta F2",
                "icono_str": "[💬 / F2]",
                "modulo": "HERRAMIENTAS DE APOYO",
                "proposito_funcional": "Consulta de comprobantes y rótulos QR, comunicación en tiempo real con Operadores y Administración, y acceso al manual oficial firmado con `?dt=`.",
                "datos_modificados": "Mensajes en `chat_messages` y preferencias visuales del usuario.",
                "pasos_procedimiento": [
                    "Presionar <b>F2</b> o <b>Ctrl + K</b> para abrir rápidamente el módulo de Despacho o Escáner QR.",
                    "Usar <b>'Chat Interno'</b> (incluye <code>/pedidos</code>, <code>/estancados</code> para detectar demoras > 48h SLA y menciones <code>#REMITO</code>) para reportar discrepancias en muelle.",
                    "Pulsar <b>'Manual de Uso'</b> para consultar este instructivo actualizado sobre HTTPS.",
                ],
                "resultado_obtenido": "Coordinación fluida entre preparación de pedidos y muelle de expedición.",
                "validaciones_advertencias": "La barra de navegación móvil adapta automáticamente sus destinos a las funciones autorizadas al Despachador.",
            },
            crear_ficha_ayuda_interactiva(
                "Despachador",
                "Despacho de Pedidos, Escáner QR de Bultos o Historial de Pedidos",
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

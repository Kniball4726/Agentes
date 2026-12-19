# -*- coding: utf-8 -*-
"""Generador de Manual de Procedimiento y Uso Botón por Botón para el Rol Administrador."""

from __future__ import annotations

from pathlib import Path

from .fichas import (
    VERSION_PROC_ACTUAL,
    agregar_fichas_modulo,
    construir_cierre_manual_rol,
    crear_ficha_ayuda_interactiva,
    iniciar_manual_rol,
)


def construir_manual_administrador(ruta_destino: Path) -> Path:
    """Genera el Manual de Procedimiento y Uso Botón por Botón para el Rol Administrador."""
    codigo_doc = "MAN-PROC-ADM-2026"
    titulo_doc = "Manual de Procedimiento y Uso de Botones (Rol Administrador)"
    doc, est, story = iniciar_manual_rol(
        ruta_destino, codigo_doc, titulo_doc,
        "Rol Administrador (Jefatura de Depósito, Compras, Catálogo y Supervisión)",
        "Guía técnica y operativa botón por botón: administración del catálogo maestro, entradas de fábrica, "
        "auditoría descendente de Cierres de Operarios, radar de anomalías, heatmap de picking y usuarios.",
    )

    agregar_fichas_modulo(
        story, est,
        "1. Responsabilidades y Alcance del Rol Administrador", [],
        intro_texto=(
            "El Administrador ejerce la supervisión integral de existencias, compras y desempeño operativo del depósito. "
            "Este manual detalla los comandos organizados en: Catálogo y Stock, Ventas y Despachos (con <b>auditoría descendente "
            "de Cierres de Operarios</b>), Analítica y Picking, Resguardo e IAM."
        ),
    )

    agregar_fichas_modulo(
        story, est,
        "2. Botonera Operativa Principal del Administrador (Orden Oficial de Comandos)",
        [
            {
                "nombre_boton": "1. Gestionar inventario",
                "icono_str": "[📊 Inventario]",
                "modulo": "BOTONERA PRINCIPAL",
                "proposito_funcional": "Consulta consolidada en tiempo real de todas las existencias con semáforo de stock (Normal/Bajo/Crítico), desglose <b>Físico / Reservado / Disponible Neto</b>, acceso directo al modal <b>Ubicaciones y Lotes FEFO</b>, filtros y punto de reorden.",
                "datos_modificados": "Ninguno en la vista general; permite abrir el modal modular de ubicaciones por zona y lotes FEFO por SKU.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Gestionar inventario'</b> (primer botón rojo del panel lateral o barra superior).",
                    "Filtrar por SKU, descripción o código de barras e inspeccionar `Físico`, `Reservado` y `Disponible`.",
                    "Pulsar el acceso <b>'Ubicaciones / FEFO'</b> sobre un artículo para revisar bins (`picking`, `pulmon`, `pallet`) y caducidades de lotes.",
                ],
                "resultado_obtenido": "Visibilidad 360° del stock físico y comprometido por reservas sin interrumpir despachos activos.",
                "validaciones_advertencias": "El saldo Disponible Neto (`Físico - Reservado`) previene sobreasignaciones entre pedidos y olas de picking.",
            },
            {
                "nombre_boton": "2. Planificar ingreso de fábrica",
                "icono_str": "[📥 Plan Fábrica]",
                "modulo": "BOTONERA PRINCIPAL",
                "proposito_funcional": "Carga y estructuración de remitos de planta, definición de tandas de recepción y cantidades esperadas para el equipo operativo.",
                "datos_modificados": "Registra el plan en `factory_plans` y prepara la recepción física en depósito.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Planificar ingreso de fábrica'</b>.",
                    "Adjuntar la planilla de remito o ingresar los productos y cantidades enviadas por planta.",
                    "Confirmar la planificación para habilitar el control de ingreso al personal de depósito.",
                ],
                "resultado_obtenido": "Tanda de recepción planificada y visible en el Seguimiento Operativo en Vivo.",
                "validaciones_advertencias": "Evita ingresos desordenados cotejando unidades previstas vs reales.",
            },
            {
                "nombre_boton": "3. Planificar mercado full",
                "icono_str": "[🚚 Plan Full]",
                "modulo": "BOTONERA PRINCIPAL",
                "proposito_funcional": "Armado y estructuración de tandas de envío masivo hacia los centros de distribución de Mercado Envíos Full.",
                "datos_modificados": "Crea el plan de envío en `full_plans` con desglose de ítems y bultos requeridos.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Planificar mercado full'</b>.",
                    "Cargar la planilla Excel suministrada por Mercado Libre.",
                    "Validar existencias y habilitar el picking guiado bulto a bulto.",
                ],
                "resultado_obtenido": "Plan operativo listo para el armado y escaneo por el personal de picking.",
                "validaciones_advertencias": "Verifica suficiencia de stock antes de iniciar la preparación física.",
            },
            {
                "nombre_boton": "4. Gestionar productos",
                "icono_str": "[📦 Catálogo]",
                "modulo": "BOTONERA PRINCIPAL",
                "proposito_funcional": "Administración maestra del catálogo: altas, bajas, modificación de códigos de barra EAN-13, umbrales y ubicación en racks (Slotting).",
                "datos_modificados": "Tabla `products` en SQLite, sincronización a `Productos.xlsx` y registro de auditoría.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Gestionar productos'</b> en la botonera principal.",
                    "Para crear: presionar <b>'Nuevo Producto'</b>, ingresar SKU, descripción, código de barras, mínimos y ubicación.",
                    "Para editar: localizar el artículo (incluyendo artículos recién dados de alta o reactivados por operarios desde remitos, informados en la campana de <b>Notificaciones</b>), pulsar <b>'Editar'</b> para completar umbrales/código de barras y confirmar con <b>'Guardar'</b>.",
                ],
                "resultado_obtenido": "Catálogo maestro sincronizado y actualizado para todos los puestos de trabajo.",
                "validaciones_advertencias": "No admite códigos SKU duplicados.",
            },
            {
                "nombre_boton": "5. Ajuste de inventario",
                "icono_str": "[🔧 Ajuste Stock]",
                "modulo": "BOTONERA PRINCIPAL",
                "proposito_funcional": "Recepción controlada con lector (múltiplos x12 y ajustes +/-), arqueos de stock y regularizaciones de mercadería.",
                "datos_modificados": "Actualización de `productos.sqlite3` y `Productos.xlsx`; trazabilidad en `stock_movements`.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Ajuste de inventario'</b>.",
                    "Escanear el artículo o seleccionarlo de la lista, indicar las unidades a ajustar (+ o -).",
                    "Ingresar el motivo del ajuste y confirmar la operación.",
                ],
                "resultado_obtenido": "Existencias regularizadas con trazabilidad auditable inmediata.",
                "validaciones_advertencias": "Los ajustes quedan asentados en la bitácora de auditoría con fecha y responsable.",
            },
            {
                "nombre_boton": "6. Generar Pedido",
                "icono_str": "[📝 Pedido Fábrica]",
                "modulo": "BOTONERA PRINCIPAL",
                "proposito_funcional": "Cálculo automatizado de reposición para productos bajo stock de seguridad integrando la demanda activa en cola de Backorders (columna <b>EN BACKORDER</b>). Antes de escribir la planilla, el sistema muestra una <b>vista previa editable</b> con las cantidades sugeridas.",
                "datos_modificados": "Genera la planilla confirmada en `Fabrica/Pedidos_Sugeridos/` y registra el evento `PEDIDO_FABRICA_GENERADO` en la auditoría.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Generar Pedido'</b>.",
                    "Revisar la vista previa: código, producto, stock actual/mínimo/máximo, unidades en backorder y cantidad sugerida. Todavía no se crea ningún archivo.",
                    "Ajustar la <b>cantidad a pedir</b> de los artículos que correspondan. Dejar un artículo en <b>0</b> lo excluye del pedido sin quitarlo de la lista.",
                    "Verificar el total de unidades y la diferencia contra la sugerencia calculada.",
                    "Si hubo cambios, escribir una <b>observación obligatoria</b> que explique el motivo.",
                    "Pulsar <b>'Generar planilla'</b> para emitir el Excel definitivo. Cancelar descarta los ajustes y no deja rastros.",
                ],
                "resultado_obtenido": "Planilla formal de pedido a proveedores con las cantidades aprobadas, lista para su procesamiento.",
                "validaciones_advertencias": "La observación es obligatoria cuando se modifica al menos una cantidad. Las cantidades deben ser enteras y no negativas. La sugerencia original queda inmutable: la auditoría guarda qué se sugirió, qué se confirmó, quién lo hizo y cuándo. Si el stock cambió entre la vista previa y la confirmación, el sistema pide recalcular antes de generar.",
            },
            {
                "nombre_boton": "7. Sincronizar",
                "icono_str": "[🔁 Sincronizar]",
                "modulo": "BOTONERA PRINCIPAL",
                "proposito_funcional": "Gestión de catálogo Excel (SQLite-First): Importación masiva desde planillas hacia SQLite y exportación completa con pestaña de Inactivos. La operación diaria funciona autónomamente en SQLite sin bloqueos de archivo.",
                "datos_modificados": "Actualiza `productos.sqlite3` o exporta a `Productos.xlsx` según la acción seleccionada.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Sincronizar'</b>.",
                    "Elegir <b>'Volcar Catálogo a Excel'</b> para generar la planilla actualizada con hojas de activos e inactivos, o <b>'Importar desde Excel'</b> para incorporar cambios externos.",
                ],
                "resultado_obtenido": "Control total entre la base de datos de producción y los archivos de intercambio en Excel.",
                "validaciones_advertencias": "Para volcar o exportar a Excel, asegurarse de tener cerrado el archivo en Microsoft Excel para evitar bloqueos del sistema operativo.",
            },
            {
                "nombre_boton": "8. Entrada y Salida Rápida (Botonera Dúo)",
                "icono_str": "[➕ Entrada / ➖ Salida]",
                "modulo": "BOTONERA PRINCIPAL (DEBAJO DE SINCRONIZAR)",
                "proposito_funcional": "Ingresos y egresos express por escaneo continuo para devoluciones, mermas, muestras comerciales o traslados.",
                "datos_modificados": "Ajuste directo en SQLite y Excel; asiento en `stock_movements`.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Entrada'</b> o <b>'Salida'</b> según el movimiento a registrar.",
                    "Escanear el código de barras con lector óptico o teclado.",
                    "Indicar cantidad, motivo obligatorio y confirmar.",
                ],
                "resultado_obtenido": "Impacto inmediato en existencias y en los KPIs de flujo en tiempo real.",
                "validaciones_advertencias": "Motivo y cantidad estrictamente obligatorios.",
            },
        ],
    )

    agregar_fichas_modulo(
        story, est,
        "3. Centro de Control Ejecutivo y Analítica 360° en Tiempo Real",
        [
            {
                "nombre_boton": "Tablero de Flujo y KPIs en Vivo",
                "icono_str": "[📊 Centro de Control]",
                "modulo": "PANEL PRINCIPAL EJECUTIVO",
                "proposito_funcional": "Monitoreo integral de la jornada en tiempo real: Entradas Hoy, Salidas Hoy, Balance Neto (superávit o sobredemanda), Bultos Totales y Salud de Stock (Semáforo de Catálogo).",
                "datos_modificados": "Lectura en tiempo real sobre transacciones activas de SQLite.",
                "pasos_procedimiento": [
                    "El tablero se actualiza automáticamente con cada operación de depósito.",
                    "Hacer clic en la tarjeta <b>'Salud de Stock'</b> para abrir el catálogo consolidado.",
                ],
                "resultado_obtenido": "Visibilidad ejecutiva instantánea sin necesidad de generar reportes manuales.",
                "validaciones_advertencias": "El balance neto se destaca en verde (superávit) o rojo (demanda mayor a ingresos).",
            },
            {
                "nombre_boton": "Banner Adaptativo de Alerta de Quiebre de Stock",
                "icono_str": "[⚠️ Alerta Quiebre]",
                "modulo": "PANEL PRINCIPAL EJECUTIVO",
                "proposito_funcional": "Notificación destacada inteligente y 100% responsiva (móvil, tablet y escritorio) que alerta sobre productos sin stock o por debajo del umbral de seguridad, con desglose cuantitativo y sugerencia de compra a fábrica.",
                "datos_modificados": "Consulta en tiempo real sobre existencias y umbrales mínimos del catálogo.",
                "pasos_procedimiento": [
                    "Visualizar los badges dinámicos: <b>Agotados</b> (rojo), <b>En Quiebre</b> (amarillo) y <b>Sugerido</b> (azul).",
                    "Hacer clic en <b>'Vista rápida'</b> para desplegar/colapsar los productos más críticos directamente en el panel sin abrir ventanas emergentes.",
                    "Presionar <b>'Ver detalle'</b> para abrir el modal responsivo con buscador en vivo y filtros por estado.",
                    "Utilizar el acceso directo <b>'Generar pedido fábrica'</b> para descargar la orden en Excel (el operario realizará el control por escaneo en depósito).",
                ],
                "resultado_obtenido": "Acción preventiva inmediata ante riesgos de desabastecimiento en cualquier dispositivo.",
                "validaciones_advertencias": "El panel se auto-adapta al ancho de pantalla (apilamiento vertical en móviles y fila balanceada en PC).",
            },
            {
                "nombre_boton": "Mix por Canal, Evolución 7 Días y Productividad",
                "icono_str": "[📈 Gráficos de Flujo]",
                "modulo": "PANEL PRINCIPAL EJECUTIVO",
                "proposito_funcional": "Gráficas de barras de distribución por canal de venta (Mercado Libre, Full, Mayoristas, Canjes), historial de pedidos de los últimos 7 días, productividad de armadores en vivo y Radar de Reposición (Stock Crítico).",
                "datos_modificados": "Consulta analítica sobre pedidos despachados y vista `v_analisis_reposicion`.",
                "pasos_procedimiento": [
                    "Inspeccionar el <b>Mix de Salidas por Canal</b> para evaluar la presión logística.",
                    "Consultar la <b>Productividad de Armadores</b> para balancear cargas operativas.",
                    "Revisar el <b>Radar de Reposición</b> para identificar artículos agotados o en quiebre inminente.",
                ],
                "resultado_obtenido": "Detección temprana de cuellos de botella y prevención de quiebres de inventario.",
                "validaciones_advertencias": "El radar crítico calcula y exhibe automáticamente la cantidad sugerida a pedir.",
            },
            {
                "nombre_boton": "Gestión de Ambientes (Producción vs QA Sandbox)",
                "icono_str": "[🧪 Ambientes]",
                "modulo": "SUPERVISIÓN Y PRUEBAS",
                "proposito_funcional": "Aislamiento seguro para pruebas y capacitación sin riesgo de alterar la base de datos de producción de la empresa.",
                "datos_modificados": "Alterna entre directorios `data/` y `data_qa/`, así como `Descuentos/` y `Descuentos_QA/`.",
                "pasos_procedimiento": [
                    "Hacer clic en el botón <b>'Ambientes'</b> en la cabecera.",
                    "Seleccionar 'Ambiente QA' para pruebas de operarios o 'Producción' para operación real.",
                    "Confirmar el cambio (se refleja en el badge visual amarillo del encabezado).",
                ],
                "resultado_obtenido": "Entorno de pruebas totalmente estanco y seguro.",
                "validaciones_advertencias": "En ambiente QA los datos son sintéticos y no afectan existencias reales.",
            },
        ],
    )

    agregar_fichas_modulo(
        story, est,
        "4. Módulo: VENTAS Y DESPACHOS (Botón por Botón)",
        [
            {
                "nombre_boton": "Crear Etiqueta",
                "icono_str": "[🏷️ QR]",
                "modulo": "BOTONERA PRINCIPAL (BOTÓN ROJO)",
                "proposito_funcional": "Confección de etiquetas manuales o desde remito en formato A4 o Térmica 100×150 mm; el modo por remito registra productos, cantidades, lote y vencimiento por caja.",
                "datos_modificados": "Guarda el PDF en `Rotulos/` del ambiente activo y asienta `CREAR_ETIQUETA_MANUAL` en auditoría sin modificar stock ni pedidos.",
                "pasos_procedimiento": [
                    "Pulsar el botón rojo <b>'Crear Etiqueta'</b> en los accesos rápidos del menú lateral/superior (o F2 / Ctrl+K).",
                    "Elegir modo manual o <b>'Asignar productos desde remito'</b> y adjuntar un PDF, Excel o DOCX legible.",
                    "En modo remito, distribuir productos y cantidades por caja; ingresar lote y fecha de vencimiento obligatorios para cada asignación. En modo manual, completar cliente, remito, bultos y descripción por caja.",
                    "Emitir en <b>PDF A4</b> (QR 5,4 cm) o <b>Térmica 100×150</b> (QR 5,0 cm).",
                ],
                "resultado_obtenido": "Rótulos impresos/descargables con QR compatible con el escáner de muelle y datos de trazabilidad.",
                "validaciones_advertencias": "Disponible únicamente para Administrador y Operador (SoD); lote y vencimiento son obligatorios en modo remito; aislado entre Prod y QA y sin alterar inventario.",
            },
            {
                "nombre_boton": "Historial de Pedidos, Despacho (Solo Lectura) y Clientes",
                "icono_str": "[🧾]",
                "modulo": "VENTAS Y DESPACHOS",
                "proposito_funcional": "Supervisión global en tarjetas responsivas (móvil/tablet/PC) de pedidos paginados (10/25/50/100), acceso al módulo <b>Despacho de Pedidos</b> en modo estrictamente solo lectura (KPIs del día y filtro 'Solo despachados hoy'), impresión en lote A4/térmico y padrón de clientes.",
                "datos_modificados": "Consulta tablas `pedidos` y `despacho_bultos_escaneados`; actualiza padrón `clientes` (CUIT, domicilio, logística).",
                "pasos_procedimiento": [
                    "Pulsar <b>'Historial de Pedidos'</b> para filtrar por cliente, logística o fecha e imprimir rótulos.",
                    "Abrir <b>'Despacho de Pedidos'</b> para auditar en solo lectura pedidos despachados hoy e históricos.",
                    "Pulsar <b>'Gestión de Clientes'</b> para alta o edición de destinatarios comerciales.",
                ],
                "resultado_obtenido": "Trazabilidad integral de armados y despachos con padrón comercial al día.",
                "validaciones_advertencias": "Los botones rápidos de edición, desarmado y eliminación en tarjetas y listas del turno están reservados al Operador (SoD).",
            },
            {
                "nombre_boton": "Cierres de Operarios",
                "icono_str": "[📋]",
                "modulo": "VENTAS Y DESPACHOS",
                "proposito_funcional": "Auditoría descendente (Cierre #ID más reciente arriba) de los cierres de jornada ejecutados por operarios, con resumen de pedidos, Consolidado Administrador (suma total por producto de Mayoristas + Mercado Libre + Full + Salidas Rápidas), Hoja de Ruta, PDF, Excel y reenvío por correo.",
                "datos_modificados": "Consulta inmutable sobre tabla `cierres_jornada` y emisión/consulta de comprobantes (`Cierre_Admin_Consolidado` PDF/Excel).",
                "pasos_procedimiento": [
                    "Pulsar <b>'Cierres de Operarios'</b> en el panel lateral.",
                    "Filtrar por nombre de operario, número de cierre o fecha.",
                    "Usar acciones: <b>Ver Pedidos</b>, <b>Consolidado Admin</b> (suma total por SKU), <b>Hoja de Ruta</b>, <b>PDF</b>, <b>Excel</b> o <b>Correo</b>.",
                ],
                "resultado_obtenido": "Control administrativo completo de cada cierre de turno con sumatoria consolidada por producto.",
                "validaciones_advertencias": "Solo Operador ejecuta el cierre; Administrador audita de forma inmutable.",
            },
            {
                "nombre_boton": "Descontar Mercado Libre / Full / Sincronizar API",
                "icono_str": "[🏪]",
                "modulo": "VENTAS Y DESPACHOS",
                "proposito_funcional": "Ejecución y supervisión de canales Mercado Libre (escáner en vivo/DOCX), envíos a bodega Mercado Full (.xlsx) y sincronización OAuth 2.0 con la API oficial.",
                "datos_modificados": "Decrementos atómicos en base de datos SQLite principal (con exportación opcional a Excel) usando hash SHA-256 e idempotencia.",
                "pasos_procedimiento": [
                    "Seleccionar 'Descontar Mercado Libre', 'Descontar Mercado Full' o 'Sincronizar Mercado Libre (API)'.",
                    "Revisar ítems extraídos y confirmar la deducción en tiempo real.",
                ],
                "resultado_obtenido": "Prevención de sobreventa online entre depósito físico y e-commerce.",
                "validaciones_advertencias": "Credenciales API resguardadas por rol Master.",
            },
        ],
        page_break=True,
    )

    agregar_fichas_modulo(
        story, est,
        "5. Módulos: ANALÍTICA, PICKING, USUARIOS Y RESGUARDO",
        [
            {
                "nombre_boton": "Métricas, Estadísticas, Radar de Anomalías y Heatmap (Reposición & FEFO)",
                "icono_str": "[📈]",
                "modulo": "ANALÍTICA Y PICKING",
                "proposito_funcional": "Tablero KPI ejecutivo, ranking de rotación de salidas, detección estadística de anomalías (> mu + 2 sigma), mapa térmico ABC para reubicación Golden Zone y banner/panel de <b>Reposición urgente de Picking & Alertas FEFO</b> con traslado 1-clic desde Pulmón/Pallet.",
                "datos_modificados": "Consulta analítica y actualización de `product_locations` / `stock_lots` al ejecutar traslados de reposición (`pulmon -> picking`) o ediciones de slotting.",
                "pasos_procedimiento": [
                    "Consultar <b>'Métricas y Rendimiento'</b> (incluye KPIs de depósito y bloque de <b>Analítica del Asistente Bot</b>, también accesible con <code>/metricas_bot</code>) o <b>'Estadísticas de salida'</b> por rango temporal. Revisar pedidos demorados (niveles SLA 24h alerta / 48h crítico, incluyendo <i>parcialmente despachados</i> y envíos pendientes, con respaldo automático en Chat Equipo y Telegram cuando SMTP no está activo) con <code>/estancados</code>, gestionar la cola FIFO de <b>Backorders</b> (prioridades, disparo FIFO automático en fábrica/RMA/bajas, <b>Aviso Cliente</b> 1-clic y alertas SLA > 72h), auditar envíos parciales (con <b>QR Envío</b> individual) / cancelaciones por línea, ejecutar <b>Inspección RMA</b> por línea, configurar <b>Webhooks OMS</b> y gestionar <b>Compensaciones</b> pendientes desde Notificaciones.",
                    "Abrir <b>'Radar de anomalías'</b> para alertas tempranas y <b>'Heatmap y Picking'</b> para slotting.",
                    "Revisar el bloque <b>'Reposición urgente & FEFO'</b>: cuando la zona `picking` caiga por debajo del umbral y exista saldo en `pulmon`/`pallet`, pulsar <b>'Reponer Picking'</b> para trasladar el stock junto con sus lotes más próximos a vencer.",
                ],
                "resultado_obtenido": "Estanterías de picking abastecidas a 1 clic, control proactivo de vencimientos (`VENCIDO` / `CRITICO <=7d` / `PROXIMO <=30d`) y menor recorrido en depósito.",
                "validaciones_advertencias": "Requiere ubicaciones multi-zona asignadas y lotes FEFO registrados cuando aplica caducidad.",
            },
            {
                "nombre_boton": "Reservas Activas de Stock y Ubicaciones / Lotes FEFO",
                "icono_str": "[🔒]",
                "modulo": "ANALÍTICA, PICKING Y RESERVAS",
                "proposito_funcional": "Panel unificado para auditar todas las reservas activas (`pedido` y `ola_picking`), inspeccionar lotes FEFO asignados, consolidar salidas pendientes o liberar bloqueos obsoletos hacia el saldo `Disponible`.",
                "datos_modificados": "Tabla `stock_reservations`, `product_locations` y `stock_lots` en `productos.sqlite3`.",
                "pasos_procedimiento": [
                    "Abrir <b>'Reservas Activas'</b> desde las herramientas de inventario o la pestaña móvil <b>'Reservas'</b>.",
                    "Filtrar por referencia (`pedido` / `ola_picking`) o SKU y pulsar <b>'Consolidar'</b> o <b>'Liberar'</b> según corresponda.",
                ],
                "resultado_obtenido": "Control total sobre el stock comprometido y liberación inmediata de reservas vencidas o canceladas.",
                "validaciones_advertencias": "Al consolidar una reserva se verifica disponibilidad física real y se actualiza el historial por FEFO.",
            },
            {
                "nombre_boton": "Centro de Reportes, Copia de Seguridad y Gestionar Usuarios",
                "icono_str": "[👥]",
                "modulo": "INFORMES, RESGUARDO E IAM",
                "proposito_funcional": "Centro Unificado de Reportes SQLite (`Movimientos Estándar`, `Descuentos por Canal`, `Planilla Toma de Inventario Físico` ciega/valorizada, `Auditoría Física`, `Kardex SKU`, `Rotación y Cobertura`), acceso protegido (`?dt=`), respaldo `.zip` en `data/backups/` y alta/reseteo de cuentas Operador, Picker, Despachador y Consulta.",
                "datos_modificados": "Consultas SQLite de solo lectura, reportes PDF A4/Excel con sanitización anti-fórmulas, tabla `users` (PBKDF2-SHA256) y archivos `Backup_StockAgent_*.zip`.",
                "pasos_procedimiento": [
                    "En <b>'Gestionar usuarios'</b>, crear o resetear cuentas Operador, Picker, Despachador o Consulta.",
                    "En <b>'Copia de Seguridad'</b>, generar respaldo manual verificado con `PRAGMA integrity_check` antes de inventarios anuales.",
                ],
                "resultado_obtenido": "Gestión delegada de personal y continuidad operativa con confirmación de acciones destructivas.",
                "validaciones_advertencias": "Un Administrador NO puede crear ni modificar Administradores ni la cuenta Master (SoD).",
            },
            {
                "nombre_boton": "Docking Adaptativo (5 Posiciones), F2 y Semáforo LAN",
                "icono_str": "[📡]",
                "modulo": "INTERFAZ Y TELEMETRÍA",
                "proposito_funcional": "Reubicación del menú (Izquierda/Derecha/Arriba/Abajo/Oculto), lanzador F2 / Ctrl+K y monitor de latencia RTT en red HTTPS Privada.",
                "datos_modificados": "Preferencias locales de sesión.",
                "pasos_procedimiento": [
                    "Pulsar <b>F2</b> para navegar sin mouse y ajustar el docking según la pantalla.",
                    "Verificar LED verde (<50 ms) antes de importaciones masivas.",
                ],
                "resultado_obtenido": "Operación ergonómica y monitoreo constante de red LAN.",
                "validaciones_advertencias": "La paleta F2 solo muestra comandos autorizados al perfil activo.",
            },
            crear_ficha_ayuda_interactiva(
                "Administrador",
                "Gestionar Usuarios, Reservas Activas o Heatmap y Picking",
            ),
        ],
        page_break=True,
    )

    agregar_fichas_modulo(
        story, est,
        "6. Envíos Despachados sin Entrega, Demora Informada y Umbrales de Alerta",
        [
            {
                "nombre_boton": "⏳ Bandeja de Envíos sin Entrega (Supervisión)",
                "icono_str": "[⏳ Sin entrega]",
                "modulo": "CONTROL DE ENTREGAS Y POST-VENTA LOGÍSTICA",
                "proposito_funcional": "Bandeja de solo lectura con los envíos `despachado` sin confirmación de recepción, ordenados por antigüedad y clasificados en <b>Alerta temprana</b> (por defecto &gt; 72 h) y <b>Crítico</b> (&gt; 120 h). El mismo bloque se incluye en el resumen diario por correo y en el badge <b>'Sin entrega'</b> del panel de seguimiento administrativo.",
                "datos_modificados": "Ninguno al consultar; las acciones de entrega, demora y recordatorio registran evento OMS y auditoría.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Envíos sin entrega'</b> en el menú lateral (visible también para Operador, Despachador y Consulta).",
                    "Revisar antigüedad, remito, cliente, envío, logística y guía; filtrar por nivel si hay muchos casos.",
                    "Confirmar la entrega, informar una demora o generar el borrador de <b>'Recordar entrega'</b> según corresponda.",
                ],
                "resultado_obtenido": "Control gerencial de la mercadería entregada sin confirmación y de los casos que escalan a crítico.",
                "validaciones_advertencias": "La bandeja se deshabilita con <code>STOCKAGENT_UI_ENVIOS_SIN_ENTREGA=0</code>. El estado del envío no cambia al informar una demora.",
            },
            {
                "nombre_boton": "⏱️ Umbrales de entrega (Alerta temprana / Crítico)",
                "icono_str": "[⏱️ Umbrales]",
                "modulo": "CONFIGURACIÓN DE ALERTAS",
                "proposito_funcional": "Ajusta las horas desde el despacho para alertar y para escalar a crítico, aplicadas a la bandeja, al resumen diario, al badge administrativo y a la API `/api/v1/despacho/envios/sin-entrega`.",
                "datos_modificados": "Claves `horas_sla_sin_entrega` y `horas_sla_sin_entrega_critico` en `alertas` de `email_config.json`; auditoría `UMBRALES_SIN_ENTREGA_ACTUALIZADOS` con valor anterior, nuevo, usuario y fecha.",
                "pasos_procedimiento": [
                    "Abrir <b>'Umbrales de entrega'</b> desde el menú de administración.",
                    "Ingresar el umbral temprano y el crítico en horas (enteros positivos; el crítico debe ser mayor).",
                    "Pulsar <b>'Guardar umbrales'</b> y verificar la confirmación.",
                ],
                "resultado_obtenido": "Alertas de entrega calibradas a la operación real, con trazabilidad del cambio.",
                "validaciones_advertencias": "Exclusivo del rol <b>Administrador</b>. Valores no positivos, superiores al máximo permitido o un crítico menor o igual al temprano bloquean el guardado y conservan la configuración previa.",
            },
            {
                "nombre_boton": "🗺️ Mapa de Clientes (OpenStreetMap) y Configuración Regional",
                "icono_str": "[🗺️ Mapa]",
                "modulo": "SUPERVISIÓN Y GEOLOCALIZACIÓN",
                "proposito_funcional": "Supervisa la distribución geográfica de clientes activos respecto al pin fijo del <b>Depósito Pasteur (Pasteur 731)</b> en un mapa interactivo 100% gratuito (OpenStreetMap + Leaflet local + OSRM), muestra distancias directas y rutas reales por calles, filtra por pedidos en turno o despacho y configura la ubicación del depósito y el sesgo regional.",
                "datos_modificados": "Coordenadas en caché SQLite (`clientes`), archivo `maps_config.json` del ambiente activo (incluyendo dirección/coordenadas del depósito) y eventos de auditoría `CLIENTES_GEOCODIFICADOS`, `CLIENTE_UBICACION_MANUAL` y `MAPS_CONFIG_ACTUALIZADA`.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Mapa de Clientes'</b> en la sección Supervisión del menú lateral para abrir `/mapa-clientes` con token temporal seguro `?dt=`.",
                    "Usar <b>'Centrar en Depósito'</b>, ordenar por <b>'Más cercanos al depósito'</b> o pulsar <b>'Ver ruta por calles'</b> sobre un cliente para trazar el recorrido con km y minutos estimados (o línea guía Haversine si no hay red).",
                    "Ejecutar <b>'Ubicar pendientes'</b> (hasta 25 por lote) o editar direcciones directamente sobre el mapa.",
                    "Pulsar <b>'Mapa de Clientes (Config)'</b> para actualizar la dirección/coordenadas del depósito (por defecto <i>Pasteur 731</i>) o la región por defecto.",
                ],
                "resultado_obtenido": "Cobertura geográfica centralizada de la cartera sin API Keys ni cargos de facturación.",
                "validaciones_advertencias": "Respeta SoD: Despachador y Consulta operan en solo lectura; Picker no tiene acceso; Master solo puede editar la configuración global. Kill switch: <code>STOCKAGENT_UI_MAPA_CLIENTES=0</code>.",
            },
            {
                "nombre_boton": "🛵 Supervisión de Reparto (Solo Lectura), Geofencing y GPS en Vivo",
                "icono_str": "[🛵 Reparto]",
                "modulo": "SUPERVISIÓN Y REPARTO EN CALLE",
                "proposito_funcional": "Permite al Administrador supervisar en <b>solo lectura</b> las asignaciones de reparto gestionadas exclusivamente por el rol <b>Logística</b> (ADR-0002 · Opción B), configurar el radio de proximidad GPS (<b>200 m</b> por defecto, rango 50–1000 m), seguir la <b>última posición GPS en vivo</b> en el Mapa de Clientes y recibir notificaciones inmediatas por <b>campanita</b> y <b>Chat Equipo</b> (con alerta destacada si el cadete registró una entrega por excepción fuera de radio).",
                "datos_modificados": "Solo lectura en asignaciones; configuración de `radio_entrega_metros` en `maps_config.json` y gestión de cuentas `Logística`/`Cadete` en `usuarios.sqlite3`.",
                "pasos_procedimiento": [
                    "En <b>'Gestionar usuarios'</b>, crear y mantener cuentas activas con rol <b>Logística</b> (quien asigna repartos) y <b>Cadete</b> (quien entrega en calle).",
                    "Abrir <b>'Asignar Reparto'</b> en modo supervisión solo lectura para auditar qué pedidos tiene cada cadete y su estado (pendiente QR, en reparto, entregado).",
                    "Ajustar opcionalmente el radio de geofencing desde <b>'Mapa de Clientes (Config)'</b> (50 a 1000 metros).",
                    "Abrir <b>'Mapa de Clientes'</b> para seguir en vivo a los cadetes con reparto activo y revisar en campanita/Chat Equipo cualquier entrega confirmada o alerta de excepción fuera de radio.",
                ],
                "resultado_obtenido": "Supervisión gerencial limpia con Segregación de Funciones estricta frente a la asignación operativa delegada a Logística.",
                "validaciones_advertencias": "Por SoD estricto (Opción B), el Administrador no asigna ni desasigna pedidos a cadetes (operación exclusiva de <b>Logística</b>). Kill switch: <code>STOCKAGENT_UI_REPARTO_CADETE=0</code>.",
            },
        ],
        page_break=True,
    )

    return construir_cierre_manual_rol(
        doc, story, est, codigo_doc, titulo_doc, ruta_destino,
        incluir_distribucion=True, incluir_acta=True, version=VERSION_PROC_ACTUAL,
    )

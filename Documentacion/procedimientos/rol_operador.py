# -*- coding: utf-8 -*-
"""Generador de Manual de Procedimiento y Uso Botón por Botón para el Rol Operador."""

from __future__ import annotations

from pathlib import Path

from .fichas import (
    VERSION_PROC_ACTUAL,
    agregar_fichas_modulo,
    construir_cierre_manual_rol,
    crear_ficha_ayuda_interactiva,
    iniciar_manual_rol,
)


def construir_manual_operador(ruta_destino: Path) -> Path:
    """Genera el Manual de Procedimiento y Uso Botón por Botón para el Rol Operador."""
    codigo_doc = "MAN-PROC-OPE-2026"
    titulo_doc = "Manual de Procedimiento y Uso de Botones (Rol Operador)"
    doc, est, story = iniciar_manual_rol(
        ruta_destino, codigo_doc, titulo_doc,
        "Rol Operador (Preparación de Pedidos, Escaneo, Despachos y Cierre de Jornada)",
        "Guía técnica y operativa botón por botón: funcionalidad detallada, flujo paso a paso, "
        "modificación de bases de datos, rótulos térmicos QR, hojas de ruta y operación segura en LAN HTTPS.",
    )

    agregar_fichas_modulo(
        story, est,
        "1. Alcance, Rol y Flujo Diario del Operador", [],
        intro_texto=(
            "El presente manual describe de forma procedimental cada comando visible para el perfil <b>Operador</b>. "
            "El operario de depósito recepciona remitos, prepara bultos, escanea inventario en vivo, procesa envíos "
            "de Mercado Libre y ejecuta de manera exclusiva el <b>Cierre de Jornada</b> con emisión de Hojas de Ruta."
        ),
    )

    agregar_fichas_modulo(
        story, est,
        "2. Botonera de Acceso Rápido (Entrada, Salida, Cargar Pedido y Mercado Libre)",
        [
            {
                "nombre_boton": "⚡ Entrada Rápida (+ Stock)",
                "icono_str": "[➕ Entrada]",
                "modulo": "ACCESO RÁPIDO (CABECERA)",
                "proposito_funcional": "Recepción instantánea por devoluciones, transferencias o sobrantes con modo pistoleo continuo y motivo tipificado obligatorio.",
                "datos_modificados": "Incremento atómico SQLite-first en `productos.sqlite3` (sincronizable a `Productos.xlsx`); asiento en `stock_movements` (`ingreso_rapido`), `logs_auditoria` y webhook saliente.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Entrada'</b> en la cabecera (o F2 / Ctrl+K -> 'Entrada Rápida').",
                    "Escanear el código de barras con pistola o tipear SKU y presionar Enter.",
                    "Confirmar cantidad o botones rápidos (+1, +5, +10, +50) o habilitar modo pistoleo continuo.",
                    "Seleccionar el motivo obligatorio y presionar <b>'Confirmar Entrada'</b>.",
                ],
                "resultado_obtenido": "Aumento atómico inmediato del stock disponible con trazabilidad forense.",
                "validaciones_advertencias": "Motivo estrictamente obligatorio. Si el código no existe, emite alerta sonora de error.",
            },
            {
                "nombre_boton": "⚡ Salida Rápida (- Stock)",
                "icono_str": "[➖ Salida]",
                "modulo": "ACCESO RÁPIDO (CABECERA)",
                "proposito_funcional": "Baja inmediata por roturas, mermas, muestras comerciales, consumo interno o devoluciones a proveedor con motivo obligatorio.",
                "datos_modificados": "Decremento SQLite-first en `productos.sqlite3` (con exportación a `Productos.xlsx`); asiento en `stock_movements` (`salida_rapida`), auditoría y evento webhook.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Salida'</b> en la cabecera (o F2 / Ctrl+K -> 'Salida Rápida').",
                    "Escanear código de barras o tipear SKU y revisar stock proyectado.",
                    "Indicar cantidad, seleccionar motivo obligatorio y presionar <b>'Confirmar Salida'</b>.",
                ],
                "resultado_obtenido": "Descuento inmediato del inventario con auditoría de usuario y motivo.",
                "validaciones_advertencias": "Si la salida dejase el saldo negativo, el sistema advierte preventivamente en rojo.",
            },
            {
                "nombre_boton": "📄 Cargar Pedido",
                "icono_str": "[➕ Pedido]",
                "modulo": "ACCESO RÁPIDO (CABECERA)",
                "proposito_funcional": "Acceso directo prioritario para escanear y cargar remitos mayoristas, planillas de canje o pedidos DOCX permitiendo seleccionar qué productos descontar y ajustar cantidades menores cuando salen menos unidades que en el comprobante, en modo Descuento Inmediato o 'Solo reservar stock'.",
                "datos_modificados": "Inserta pedido en `pedidos` (estado 'Preparado'); descuenta existencias o crea reserva activa (`stock_reservations`, tipo `pedido`) en `productos.sqlite3` por las cantidades efectivamente seleccionadas, resguarda copia en `data/pedidos_archivos/` y audita `SELECCION_PARCIAL_REMITO` en `pedido_eventos` y `logs_auditoria` si hubo exclusiones o reducciones.",
                "pasos_procedimiento": [
                    "Pulsar el botón azul <b>'Cargar Pedido'</b> en la botonera superior.",
                    "Adjuntar el remito PDF/Excel/DOCX, verificar cliente y asignar transporte/bultos.",
                    "Si el remito contiene códigos inexistentes (<b>NUEVO</b>) o desactivados (<b>INACTIVO</b>), el sistema desplegará el modal <b>'Productos no encontrados en catálogo'</b>: confirmar cuáles dar de alta/reactivar (ajustando descripción, stock inicial sugerido 0 y producto de referencia) o pulsar <b>'Omitir por ahora'</b>; la lista de productos se refresca automáticamente.",
                    "En el bloque <b>'Productos a descontar'</b> (todos marcados por defecto con la cantidad total del remito), desmarcar los artículos que no salgan o reducir la cantidad con los botones <b>- / +</b> o el campo numérico (ingresar <b>0</b> omite el producto; usar <b>Todos</b> o <b>Restablecer</b> para volver al remito completo). Si hubo ajustes, puede indicarse un motivo opcional.",
                    "Opcional: activar <b>'Solo reservar stock (descontar recién al despachar)'</b> si se desea bloquear existencias en `Disponible Neto` manteniendo intacto el `Físico` hasta la salida en muelle.",
                    "Confirmar con <b>'Confirmar y Descontar'</b> (o <b>'Confirmar y Reservar'</b>).",
                ],
                "resultado_obtenido": "Pedido registrado en tiempo real con las cantidades exactas seleccionadas (coherente con Cierre de Jornada, Picking y Desarmar). Si hubo selección parcial, las unidades omitidas o reducidas no se descuentan y quedan trazadas en la línea de tiempo y auditoría forense.",
                "validaciones_advertencias": "Exclusivo del rol Operador (SoD). Exige al menos 1 producto seleccionado con cantidad entre 1 y la declarada en el remito; valida hash SHA-256 anti-duplicados, suficiencia de `Disponible Neto` sobre lo seleccionado y evita doble descuento.",
            },
            {
                "nombre_boton": "🛍️ Mercado Libre",
                "icono_str": "[🛒 MeLi]",
                "modulo": "ACCESO RÁPIDO (CABECERA)",
                "proposito_funcional": "Acceso directo para escanear paquetes con pistola o cargar comprobantes DOCX de Mercado Libre.",
                "datos_modificados": "Descuenta existencias SQLite-first en `productos.sqlite3` (con exportación opcional a `Productos.xlsx`) usando auditoría y hash SHA-256.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Mercado Libre'</b> en la cabecera.",
                    "Escanear ítems con el lector (EAN-13 / SKU) o cambiar a pestaña Archivo (.docx).",
                    "Confirmar el descuento y emitir rótulos de envío si corresponde.",
                ],
                "resultado_obtenido": "Despacho ágil e-commerce con confirmación acústica 880 Hz.",
                "validaciones_advertencias": "Requiere códigos catalogados en el maestro de productos.",
            },
        ],
        intro_texto="Ubicada permanentemente en la cabecera, reúne las 4 operaciones de mayor frecuencia en el depósito.",
    )

    agregar_fichas_modulo(
        story, est,
        "3. Módulos: ENTRADA DE MERCADERÍA, PREPARACIÓN Y DESPACHO",
        [
            {
                "nombre_boton": "Ingreso de Fábrica",
                "icono_str": "[📥]",
                "modulo": "ENTRADA DE MERCADERÍA",
                "proposito_funcional": "Recepción ágil de mercadería entrante de planta mediante lector de barras/SKU, bultos múltiplos de 12 y ajustes (+/-).",
                "datos_modificados": "Incremento atómico SQLite-first en `productos.sqlite3` (con sincronización opcional a `Productos.xlsx`); historial `stock_movements` (`ingreso_fabrica`).",
                "pasos_procedimiento": [
                    "Pulsar <b>'Ingreso de Fábrica'</b> en el menú lateral.",
                    "Elegir lote de entrada ([12], [24], [36], [48], [60], [120]) o ajustar (+/-).",
                    "Pistolear cada código y pulsar <b>'Confirmar Ingreso a Depósito'</b>.",
                ],
                "resultado_obtenido": "Existencias actualizadas en depósito para su despacho inmediato.",
                "validaciones_advertencias": "El rol Operador únicamente suma ingresos; sobrescribir stock está reservado a Administrador.",
            },
            {
                "nombre_boton": "Cargar / Armar Pedido",
                "icono_str": "[➕]",
                "modulo": "PREPARACIÓN Y DESPACHO",
                "proposito_funcional": "Carga formal de Remito PDF o Planilla de Canje Excel con cálculo de bultos, transporte, fecha de retiro y selector opcional de 'Solo reservar stock' hasta su despacho.",
                "datos_modificados": "Inserta en `pedidos` (`cierre_id = NULL`), decrementa existencias en SQLite o asienta reserva activa FEFO en `stock_reservations`, y guarda comprobante en `data/pedidos_archivos/`.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Cargar / Armar Pedido'</b> en el panel lateral.",
                    "Adjuntar comprobante .pdf o .xlsx y validar razón social separada del código de cliente.",
                    "Ajustar bultos (`[-]` / `[+]`), elegir empresa de logística, validar fecha de retiro y elegir si se descuenta al instante o con <b>'Solo reservar stock'</b>.",
                    "Pulsar <b>'Cargar y Descontar'</b> (confirmación sonora 880 Hz).",
                ],
                "resultado_obtenido": "Pedido listo para rotulación QR y sumado al contador pendiente de Cierre de Jornada (o con reserva activa pendiente de consolidación en muelle).",
                "validaciones_advertencias": "Verifica hash criptográfico SHA-256 para bloquear comprobantes ya procesados y valida `Disponible Neto`.",
            },
            {
                "nombre_boton": "Crear Etiqueta",
                "icono_str": "[🏷️ QR]",
                "modulo": "ACCESO RÁPIDO (BOTÓN ROJO)",
                "proposito_funcional": "Generación de etiquetas de despacho en modo manual o desde remito, en A4 o Térmica 100×150 mm; el modo por remito registra productos, cantidades, lote y vencimiento en cada caja.",
                "datos_modificados": "Emite PDF en `Rotulos/` del ambiente activo y registra evento `CREAR_ETIQUETA_MANUAL` en `logs_auditoria` sin alterar stock ni crear pedidos.",
                "pasos_procedimiento": [
                    "Pulsar el botón rojo <b>'Crear Etiqueta'</b> en los accesos rápidos del menú lateral/superior (o F2 / Ctrl+K -> 'Crear Etiqueta').",
                    "Elegir <b>'Descripción manual por caja'</b> para la carga habitual o <b>'Asignar productos desde remito'</b> y adjuntar un PDF, Excel o DOCX legible.",
                    "En modo manual, ingresar remito y cliente (la lupa puede precargar datos de un pedido), ajustar bultos (`1..100`) y detallar cada caja.",
                    "En modo remito, distribuir los productos y cantidades entre las cajas; cada asignación requiere lote y fecha de vencimiento. Se puede asignar parcialmente una línea o repetirla para lotes distintos.",
                    "Elegir <b>'Generar PDF A4'</b> (QR 5,4 cm) o <b>'Térmica 100×150'</b> (QR 5,0 cm).",
                ],
                "resultado_obtenido": "Etiquetas listas para imprimir con productos por caja y datos de lote/vencimiento incluidos en el QR.",
                "validaciones_advertencias": "Exclusivo de Operador y Administrador (SoD). En modo remito lote y vencimiento son obligatorios; no modifica inventario ni crea pedidos.",
            },
            {
                "nombre_boton": "Descontar Mercado Libre",
                "icono_str": "[🏪]",
                "modulo": "PREPARACIÓN Y DESPACHO",
                "proposito_funcional": "Despacho de órdenes de Mercado Libre en modo Escáner en Vivo (con botón Undo) o carga de archivos DOCX.",
                "datos_modificados": "Deducción SQLite-first en `productos.sqlite3` (sincronizable con `Productos.xlsx`), creación del pedido `docx` con hash SHA-256.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Descontar Mercado Libre'</b>.",
                    "Pistolear códigos de barras (usar <b>'↩️ Deshacer Último'</b> si hubo lectura errónea).",
                    "Ingresar opcionalmente guía y destinatario y pulsar <b>'Confirmar y Descontar'</b>.",
                ],
                "resultado_obtenido": "Descuento exacto unitario y rótulos térmicos o A4 a 1 clic.",
                "validaciones_advertencias": "Emite alerta acústica grave si el SKU no existe y advertencia ámbar si entra en quiebre.",
            },
            {
                "nombre_boton": "Descontar Mercado Full",
                "icono_str": "[🚚]",
                "modulo": "PREPARACIÓN Y DESPACHO",
                "proposito_funcional": "Procesa transferencias en bloque hacia centros de fulfillment Mercado Libre Full desde planilla Excel oficial.",
                "datos_modificados": "Descuento masivo de depósito central y registro en tabla de pedidos con logística 'Mercado Libre Full'.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Descontar Mercado Full'</b> y adjuntar planilla .xlsx.",
                    "Verificar unidades totales y bultos y presionar <b>'Procesar Envío Full'</b>.",
                ],
                "resultado_obtenido": "Documento de descuento consolidado y rótulos de bulto.",
                "validaciones_advertencias": "Verifica suficiencia previa de existencias antes de confirmar la transferencia.",
            },
            {
                "nombre_boton": "Buscador de Pedidos del Panel Principal",
                "icono_str": "[🔍]",
                "modulo": "PANEL PRINCIPAL (OPERADOR)",
                "proposito_funcional": "Barra de búsqueda rápida ubicada directamente encima de las tarjetas 'Pedidos preparados del turno' y 'Pedidos armados por fecha' para localizar pedidos del turno actual o del histórico completo sin abrir el modal de Historial.",
                "datos_modificados": "Ninguno (consulta de solo lectura en `pedidos.sqlite3` con escape seguro de comodines). Las ediciones o ajustes posteriores disparados desde un resultado mantienen su trazabilidad habitual en `logs_auditoria` y `pedido_eventos`.",
                "pasos_procedimiento": [
                    "Escribir al menos 2 caracteres en la barra buscadora (remito, N° de pedido, cliente, logística, armador, guía o fecha `DD/MM/AAAA`) o presionar <b>Enter</b> para búsquedas cortas.",
                    "Alternar el alcance entre <b>'Todos'</b> (turno actual + histórico completo, mostrando pedidos anulados con insignia roja `ANULADO` sin edición ni rótulos) y <b>'Turno actual'</b> (solo pendientes de cierre).",
                    "Hacer clic sobre un resultado para ver su detalle completo, o usar los accesos rápidos para editar, ajustar bultos del turno o reimprimir rótulos QR.",
                    "Pulsar <b>'×'</b> (Limpiar) para restaurar de inmediato las dos tarjetas, o <b>'Abrir en Historial'</b> para continuar con filtros avanzados o acciones en lote.",
                ],
                "resultado_obtenido": "Localización instantánea de hasta 50 pedidos coincidentes ordenados del más reciente al más antiguo, conservando el filtro tras refrescos del panel.",
                "validaciones_advertencias": "Exclusivo del rol Operador (SoD). Respeta el aislamiento Prod/QA y bloquea edición y rótulos sobre pedidos anulados.",
            },
            {
                "nombre_boton": "Historial de Pedidos y Reimpresión (Desarmar / Eliminar)",
                "icono_str": "[🧾]",
                "modulo": "PREPARACIÓN E INFORMES",
                "proposito_funcional": "Consulta en tarjetas responsivas (móvil/tablet/PC), reimpresión de comprobantes y rótulos QR (A4 o térmico 80 mm), edición exclusiva de bultos/transporte y baja diferenciada mediante Desarmar (borrado lógico) o Eliminar (borrado físico definitivo), detectando pedidos con reserva activa.",
                "datos_modificados": "Tabla `pedidos`: actualiza bultos, fecha o estado despachado. En <b>Anular / Desarmar / Eliminar</b>, si el pedido tenía reserva activa sin descontar (`stock_reservations`), libera únicamente la reserva sin devolver stock físico duplicado; si ya había descontado stock, restituye existencias en SQLite y Excel.",
                "pasos_procedimiento": [
                    "Abrir <b>'Historial de Pedidos'</b> (menú lateral o F2) o revisar el panel de pedidos del turno. Desde la barra superior también puede abrir la cola FIFO de <b>'Backorders'</b> (con botón <b>'Aviso Cliente'</b> 1-clic o consulta <code>/backorders</code> en el Asistente Bot). Al cargar un remito con faltante de stock, la alerta preventiva ofrece el botón 1-clic <b>'Armar disponible + Backorder faltante'</b> para crear automáticamente el Envío #1 y encolar el resto en FIFO.",
                    "Filtrar por cliente, remito o estado (incluidos pedidos reservados, en backorder o parcialmente despachados) y usar: Ver Detalle (con <b>Envíos Parciales / Split Shipments</b>, emisión de <b>QR Envío</b> individual con <code>ENVIO:&lt;N&gt;</code>, <b>Cancelación parcial por línea</b> con motivo obligatorio y <b>Aviso Cliente</b> por WhatsApp/Correo auditado como <code>CLIENTE_NOTIFICADO</code>), Rótulos QR, Editar (Operador), <b>Desarmar pedido</b> (icono naranja) o <b>Eliminar definitivamente</b> (icono rojo).",
                ],
                "resultado_obtenido": "Reimpresión ágil y control exacto sobre cancelaciones o errores de carga con liberación limpia de reservas o retorno atómico de inventario.",
                "validaciones_advertencias": "Desarmar conserva la trazabilidad del remito; Eliminar borra el registro permitiendo volver a procesar el archivo original. Nunca produce doble devolución sobre pedidos reservados.",
            },
            {
                "nombre_boton": "Ubicaciones por Zona, Traslados y Lotes FEFO",
                "icono_str": "[📦]",
                "modulo": "PREPARACIÓN Y DEPÓSITO",
                "proposito_funcional": "Consulta de multi-ubicación logística (`picking`, `pulmon`, `pallet`, `recepcion`, `cuarentena`), traslado físico entre ubicaciones y seguimiento/consumo ordenado por vencimiento FEFO (First Expired, First Out).",
                "datos_modificados": "Actualiza `product_locations`, `stock_lots` (consumos y traslados FEFO) y saldos cuando se solicita descuento general.",
                "pasos_procedimiento": [
                    "Desde la tarjeta de producto en Web/Escritorio, abrir el detalle de ubicaciones y lotes (en el Terminal Lector Móvil podés usar los 5 modos de stock + Despacho QR + Ver Stock).",
                    "Transferir unidades desde `pulmon` hacia `picking` o ejecutar consumo siguiendo estrictamente los lotes de vencimiento más próximo.",
                ],
                "resultado_obtenido": "Reposición ordenada de estanterías de picking y reducción de mermas por caducidad.",
                "validaciones_advertencias": "Los traslados entre ubicaciones acompañan automáticamente los lotes más próximos a vencer sin alterar el stock físico total del SKU.",
            },
            {
                "nombre_boton": "Gestión de Clientes",
                "icono_str": "[👤]",
                "modulo": "CLIENTES",
                "proposito_funcional": "Consulta, alta y actualización del directorio comercial de clientes y transportes habituales.",
                "datos_modificados": "Tabla `clientes` (razón social, código y dirección; al modificar la dirección se invalida automáticamente su caché de coordenadas).",
                "pasos_procedimiento": [
                    "Pulsar <b>'Gestión de Clientes'</b>.",
                    "Buscar cliente o pulsar <b>'Nuevo Cliente'</b>, completar datos y guardar.",
                ],
                "resultado_obtenido": "Padrón actualizado para autocompletado de remitos y geolocalización en mapa.",
                "validaciones_advertencias": "No se admiten razones sociales duplicadas.",
            },
            {
                "nombre_boton": "Mapa de Clientes (OpenStreetMap)",
                "icono_str": "[🗺️ Mapa]",
                "modulo": "CLIENTES Y LOGÍSTICA",
                "proposito_funcional": "Visualiza en un mapa interactivo gratuito (OpenStreetMap / Leaflet local) la ubicación geográfica de los clientes activos respecto al pin fijo del <b>Depósito Pasteur (Pasteur 731)</b>, con distancia directa inmediata, orden por cercanía y trazado bajo demanda de ruta real por calles (OSRM).",
                "datos_modificados": "Columnas de geolocalización en `clientes` (`lat`, `lng`, `direccion_normalizada`, `geocode_estado`, `geocode_fuente`, `geocoded_at`) y auditoría `CLIENTES_GEOCODIFICADOS` / `CLIENTE_UBICACION_MANUAL`.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Mapa de Clientes'</b> en el menú lateral para abrir el mapa interactivo con el pin del <b>Depósito Pasteur (Pasteur 731)</b> y los pines de clientes.",
                    "Filtrar por <i>Todos</i>, <i>Turno actual</i> o <i>Listos despacho</i>, ordenar por <b>'Más cercanos al depósito'</b>, pulsar <b>'Ver ruta por calles'</b> (km y minutos estimados) o abrir <b>'Cómo llegar (OSM)'</b> saliendo desde Pasteur 731.",
                    "Para clientes pendientes, usar <b>'Ubicar pendientes'</b>, <b>'Ubicar ahora'</b> o <b>'Editar dirección'</b> directamente en el mapa.",
                ],
                "resultado_obtenido": "Padrón georreferenciado sin costo de licencias y con 0 re-consultas externas gracias al caché local SQLite.",
                "validaciones_advertencias": "Las coordenadas manuales validan rango geográfico y rechazan (0, 0). El módulo puede ocultarse con <code>STOCKAGENT_UI_MAPA_CLIENTES=0</code>.",
            },
        ],
    )

    agregar_fichas_modulo(
        story, est,
        "4. Módulo: CONTROL DE DEPÓSITO Y CIERRE DE JORNADA",
        [
            {
                "nombre_boton": "Inventario en Vivo (Escáner)",
                "icono_str": "[📷]",
                "modulo": "CONTROL Y CIERRE",
                "proposito_funcional": "Conteo físico rápido mediante cámara móvil o pistola USB (EAN-13 / SKU) para comparar existencias en estanterías.",
                "datos_modificados": "Sesión de relevamiento físico en memoria/SQLite para auditoría de diferencias.",
                "pasos_procedimiento": [
                    "Pulsar <b>'Inventario en Vivo (Escáner)'</b>.",
                    "Escanear códigos de barra o ajustar cajas (+12 / +24).",
                    "Presionar <b>'Guardar Conteo'</b> al concluir la ronda.",
                ],
                "resultado_obtenido": "Relevamiento físico digitalizado en tiempo real.",
                "validaciones_advertencias": "Alerta sonora inmediata ante códigos no catalogados.",
            },
            {
                "nombre_boton": "Cierre de Jornada",
                "icono_str": "[✅]",
                "modulo": "CONTROL Y CIERRE",
                "proposito_funcional": "Función exclusiva del Operador. Exhibe contador vivo `'Cierre de Jornada (N)'`, consolida pedidos preparados pendientes y movimientos en SQLite (sin requerir `Productos.xlsx`) y emite reporte compacto de cierre (solo productos con movimiento discriminados en 3 columnas: Mayoristas / Mercado Libre / Full, más Ingresos), el Consolidado Administrador y Hoja de Ruta.",
                "datos_modificados": "Crea registro en `cierres_jornada`, vincula pedidos con `cierre_id` en SQLite y emite `Cierre_Descuento` (Operario por canales), `Cierre_Admin_Consolidado` (suma total por producto) y `Hoja_Ruta_#ID.pdf`.",
                "pasos_procedimiento": [
                    "Al finalizar el turno, pulsar <b>'Cierre de Jornada'</b> y revisar la pestaña Pendientes.",
                    "(Opcional) Indicar correo destinatario y pulsar <b>'Ejecutar Cierre de Jornada'</b>.",
                    "Imprimir Hoja de Ruta General o segmentada por transporte para firma del chofer.",
                ],
                "resultado_obtenido": "Consolidación contable del turno, copia de seguridad automática y bandeja lista para el turno siguiente.",
                "validaciones_advertencias": "Solo habilitado con pedidos pendientes. Tras cerrar, los pedidos quedan inmutables.",
            },
            {
                "nombre_boton": "Interfaz Responsiva, Barra Móvil por Rol (Thumb Zone) y Semáforo LAN",
                "icono_str": "[📱]",
                "modulo": "ERGONOMÍA MÓVIL Y RED",
                "proposito_funcional": "Tarjetas y grillas auto-adaptables a celular, tablet y PC (`<768 px`, `900 px`, `928 px`), navegación inferior adaptada al rol, app móvil nativa con cola FIFO de escaneo, hojas modales `Zonas / FEFO`, alertas de vencimiento FEFO, visor de reservas activas, Modo Claro Alto Contraste / Lector Láser y semáforo RTT.",
                "datos_modificados": "Almacén seguro `AndroidKeyStore`, borradores aislados por usuario y cola offline persistente sincronizada al recuperar señal Wi-Fi/LAN.",
                "pasos_procedimiento": [
                    "Supervisar el indicador superior (`ONLINE` / `OFFLINE` y latencia LAN) y los saldos `Físico / Reservado / Disponible Neto`.",
                    "Ante cortes breves en pasillos, continuar escaneando inventario o despacho: los conteos se guardan offline y se sincronizan automáticamente al reconectar.",
                ],
                "resultado_obtenido": "Continuidad operativa con objetivos táctiles >= 48dp aptos para guantes y 0 pérdida de lecturas.",
                "validaciones_advertencias": "Todos los lotes offline son revalidados en servidor al sincronizar.",
            },
        ],
        page_break=True,
    )

    agregar_fichas_modulo(
        story, est,
        "5. Módulos: INFORMES, PREFERENCIAS Y RED LOCAL HTTPS",
        [
            {
                "nombre_boton": "Centro de Reportes / Abrir Informe",
                "icono_str": "[📊]",
                "modulo": "INFORMES",
                "proposito_funcional": "Genera reportes estandarizados desde SQLite (`Movimientos Estándar` de Salidas/Ingresos/Consolidado, `Descuentos por Canal`, `Planilla Toma de Inventario Físico`, `Auditoría Física`, `Kardex SKU`, `Rotación y Cobertura`) y abre los PDF/Excel generados en el visor autenticado con token temporal `?dt=`.",
                "datos_modificados": "Ninguno (visualización segura mediante rutas autenticadas `/api/v1/documentos/`).",
                "pasos_procedimiento": [
                    "Pulsar <b>'Centro de Reportes'</b> o <b>'Abrir informe'</b> en el panel lateral.",
                    "Seleccionar el comprobante para abrirlo o descargarlo sobre HTTPS.",
                ],
                "resultado_obtenido": "Visualización protegida con token efímero HMAC.",
                "validaciones_advertencias": "Requiere sesión iniciada; los enlaces `?dt=` caducan automáticamente.",
            },
            {
                "nombre_boton": "Compartir por Correo / WhatsApp Web",
                "icono_str": "[✉️]",
                "modulo": "INFORMES",
                "proposito_funcional": "Envío rápido de comprobantes adjuntos vía SMTP cifrado o apertura de WhatsApp Web con resumen de despacho.",
                "datos_modificados": "Asienta registro de envío en `logs_auditoria`.",
                "pasos_procedimiento": [
                    "Elegir <b>'Compartir por correo'</b> (ingresar destinatario) o <b>'WhatsApp Web'</b>.",
                    "Confirmar despacho del mensaje al cliente o transportista.",
                ],
                "resultado_obtenido": "Notificación inmediata al destinatario.",
                "validaciones_advertencias": "Correo requiere configuración SMTP activa (custodiada por Master).",
            },
            {
                "nombre_boton": "Impresión Térmica Directa y Manual de Uso (?dt=)",
                "icono_str": "[🖨️]",
                "modulo": "HERRAMIENTAS Y ACCESO LAN",
                "proposito_funcional": "Envía rótulos 100x150 mm directo al Spooler Windows (`user_preferences`) y abre el PDF oficial vía `/documentacion/Manual_Operador.pdf?dt=...`. En PC cliente de red local se utiliza `crear_acceso_directo_cliente.bat` sobre HTTPS (puerto 8550, Firewall Privado).",
                "datos_modificados": "Tabla `user_preferences` en SQLite.",
                "pasos_procedimiento": [
                    "En 'Preferencias de Interfaz', activar Spooler directo y seleccionar impresora térmica.",
                    "Para obtener esta guía actualizada, pulsar <b>'Manual de Uso'</b> (URL firmada `?dt=`).",
                ],
                "resultado_obtenido": "Impresión instantánea y manual oficial vigente en un clic.",
                "validaciones_advertencias": "Si una PC cliente muestra alerta SSL, instalar `data/certs/stockagent.crt` con `instalar_certificado.bat`.",
            },
            crear_ficha_ayuda_interactiva(
                "Operador",
                "Preparar Pedido, Cierre de Jornada o Centro de Reportes",
            ),
        ],
    )

    return construir_cierre_manual_rol(
        doc, story, est, codigo_doc, titulo_doc, ruta_destino,
        incluir_distribucion=True, incluir_acta=True, version=VERSION_PROC_ACTUAL,
    )

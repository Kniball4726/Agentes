# Feature 013 · Comunicación al Cliente en Hitos OMS y Webhooks de Ciclo de Vida

- **Estado:** `Implemented`
- **Fecha:** `2026-12-08`
- **Responsable:** Equipo StockAgent

## 1. Problema y Motivación

StockAgent notifica internamente al equipo operativo, pero carece de dos capacidades esenciales para cerrar el ciclo de un OMS moderno:

1. **Comunicación estructurada al cliente:** Cuando un pedido se divide en envíos parciales (*Split Shipments*), queda con ítems en *backorder* o se despacha con guía, el operador debe redactar manualmente mensajes dispersos sin trazabilidad en el historial del pedido.
2. **Webhooks salientes de ciclo OMS:** El gestor de webhooks actual solo publica `QUIEBRE_STOCK`, `CIERRE_JORNADA` y `MOVIMIENTO_RAPIDO`, impidiendo que sistemas externos (e-commerce, ERP o bots de mensajería) reaccionen automáticamente a despachos parciales, liberación de *backorders*, entregas y devoluciones RMA.

## 2. Roles e IAM / Segregación de Funciones (SoD)

| Rol | Permisos en esta Feature | Restricciones |
| :--- | :--- | :--- |
| `master` | Auditoría forense de notificaciones y configuración de integraciones | Sin envío operativo sobre pedidos |
| `administrador` | Generar/enviar avisos al cliente (WhatsApp/Email), consultar trazabilidad y suscribir webhooks OMS | Todo aviso queda auditado |
| `operador` | Generar/enviar avisos al cliente desde Detalle de Pedido y Cola de Backorders | Sin acceso a gestión de webhooks |
| `picker` | Sin acceso a avisos al cliente ni webhooks | Solo picking |
| `despachador` | Puede registrar aviso al cliente en hitos de despacho/entrega | Sin acceso a webhooks ni edición de pedidos |
| `consulta` | Solo lectura en timeline del pedido | Sin emisión de avisos ni cambios |

## 3. Requisitos Funcionales

- **RF-01 (Generador de Avisos al Cliente por Hito OMS):**
  - Proveer plantillas estructuradas y editables para cuatro escenarios: `despacho_parcial`, `backorder`, `despacho_completo` y `entrega`.
  - Cada plantilla debe incluir los datos reales del pedido (remito, cliente, ítems del envío parcial y guía si existe, ítems en backorder con ETA si existe, y opción de esperar o consultar reemplazo/cancelación).
  - Generar tanto texto/asunto para correo como enlace seguro `https://wa.me/?text=...` para WhatsApp.
- **RF-02 (Trazabilidad Auditable y Acceso 1-Clic en UI):**
  - Registrar el evento `CLIENTE_NOTIFICADO` en la línea de tiempo del pedido (`pedido_eventos`) y en auditoría general (`logs_auditoria`) indicando canal (`whatsapp`, `email`, `copiado`), tipo de aviso y usuario, validando SoD en dominio.
  - Exponer acceso directo **Aviso Cliente** en el Detalle de Pedido y en la Cola de Backorders para roles autorizados (`operador`, `administrador`).
- **RF-03 (Eventos OMS en Webhooks Salientes):**
  - Incorporar cuatro nuevos eventos suscribibles en el gestor de webhooks: `ENVIO_PARCIAL_DESPACHADO`, `BACKORDER_ASIGNADO`, `PEDIDO_ENTREGADO` y `RMA_REGISTRADO`.
  - Despachar cada evento de forma asíncrona, no bloqueante, firmada con HMAC y anti-SSRF al completarse la transacción OMS correspondiente, sin comprometer nunca la persistencia ante fallos de red.

## 4. Criterios de Aceptación (Given / When / Then)

- **Escenario 1 (RF-01 · Plantilla de despacho parcial con backorder y ETA):**
  - **Dado** un pedido con `Envío #1` despachado (guía `G-900`) y un backorder activo de `SKU-2` con ETA `2026-12-15`
  - **Cuando** el operador genera el aviso al cliente en modo `despacho_parcial`
  - **Entonces** el mensaje detalla los ítems que viajan en `Envío #1`, la guía `G-900`, los ítems pendientes en backorder con su ETA y produce una URL de WhatsApp válida.
- **Escenario 2 (RF-02 · Registro SoD de `CLIENTE_NOTIFICADO`):**
  - **Dado** un usuario `operador` o `administrador` que envía o copia un aviso al cliente
  - **Cuando** se registra la notificación
  - **Entonces** aparece un evento `CLIENTE_NOTIFICADO` en el timeline del pedido y un asiento en auditoría; si intenta un rol no autorizado (`consulta` o `picker`), el dominio rechaza la operación.
- **Escenario 3 (RF-03 · Webhooks salientes en eventos OMS):**
  - **Dado** un webhook activo suscrito a `ENVIO_PARCIAL_DESPACHADO`, `BACKORDER_ASIGNADO`, `PEDIDO_ENTREGADO` y `RMA_REGISTRADO`
  - **Cuando** ocurren esas transiciones OMS en los repositorios correspondientes
  - **Entonces** se invoca el despachador de webhooks con el nombre de evento y payload estructurado del pedido/envío/RMA sin bloquear ni abortar la transacción.

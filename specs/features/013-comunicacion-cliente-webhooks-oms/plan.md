# Plan Técnico · Feature 013 · Comunicación al Cliente y Webhooks OMS

- **Estado:** `Completed`
- **Spec:** [spec.md](./spec.md)

## 1. Validación contra `specs/constitution.md`

- **IAM / SoD:** `registrar_notificacion_cliente_oms` valida `rol in {"operador", "administrador", "despachador"}` en dominio (`InvalidRoleError`), y los botones UI respetan el rol.
- **Seguridad:** Sanitización de texto y URL encoding estricto en enlaces WhatsApp; webhooks mantienen `validar_url_externa_segura`, `NoRedirectHandler`, TLS estricto y firma HMAC-SHA256.
- **Modularidad:** Nuevo módulo puro `src/orders/customer_notifications.py` + diálogo dedicado `src/ui/dialogs/dlg_aviso_cliente_oms.py` (`< 220` líneas) para no engrosar `historial_detalle.py` ni `dlg_backorders.py`.

## 2. Arquitectura y Módulos Impactados

1. **Dominio de Comunicación al Cliente (`RF-01`, `RF-02`):**
   - `src/orders/customer_notifications.py` (nuevo):
     - `TIPOS_AVISO_CLIENTE = ("despacho_parcial", "backorder", "despacho_completo", "entrega")`
     - `CANALES_AVISO_CLIENTE = ("whatsapp", "email", "copiado")`
     - `ROLES_AVISO_CLIENTE = frozenset({"administrador", "operador", "despachador"})`
     - `detectar_tipo_aviso_sugerido(pedido, envios, backorders) -> str`
     - `construir_mensaje_cliente_oms(pedido, *, tipo_aviso, envios, backorders) -> dict[str, str]` (`tipo_aviso`, `asunto`, `cuerpo`, `whatsapp_url`)
     - `registrar_notificacion_cliente_oms(order_store, pedido_id, *, canal, tipo_aviso, usuario, rol, detalle="") -> int`
   - `src/orders/order_events_repo.py` (+ `OrderStore`): Agregar método `registrar_evento_personalizado(...)` para registrar `CLIENTE_NOTIFICADO` atómicamente en `pedido_eventos` + `logs_auditoria` bajo `BEGIN IMMEDIATE`.
2. **UI Modular 1-Clic (`RF-02`):**
   - `src/ui/dialogs/dlg_aviso_cliente_oms.py` (nuevo, `< 220` líneas): Diálogo con selector de escenario, texto editable, botones **WhatsApp**, **Correo** (abre `mostrar_dialogo_enviar_correo` prellenado) y **Copiar texto**; cada acción registra `CLIENTE_NOTIFICADO`.
   - `src/ui/dialogs/historial_detalle.py`: Agregar botón `Aviso Cliente` (para `operador`/`administrador`).
   - `src/ui/dialogs/dlg_backorders.py`: Agregar botón compacto `Aviso Cliente` por cada backorder (para `operador`/`administrador`).
3. **Webhooks Salientes OMS (`RF-03`):**
   - `src/webhook_manager.py`: Ampliar `EVENTOS_DISPONIBLES` con `ENVIO_PARCIAL_DESPACHADO`, `BACKORDER_ASIGNADO`, `PEDIDO_ENTREGADO` y `RMA_REGISTRADO`.
   - Helper seguro `_emitir_webhook_oms_seguro(evento, datos)` (evita acoplamiento duro y registra `logger.warning` ante fallo sin romper transacciones) invocado tras commit en:
     - `src/orders/fulfillment_repo.py` (`ENVIO_PARCIAL_DESPACHADO`, `PEDIDO_ENTREGADO`)
     - `src/orders/dispatch_repo.py` / `src/orders/dispatch_envio_qr.py` (`ENVIO_PARCIAL_DESPACHADO`, `PEDIDO_ENTREGADO`)
     - `src/core/backorder_allocator.py` (`BACKORDER_ASIGNADO`)
     - `src/orders/rma_repo.py` (`RMA_REGISTRADO`)

## 3. Estrategia de Pruebas

- `tests/test_oms_comunicacion_webhooks.py`: Pruebas de plantillas (4 escenarios + auto-detección + WhatsApp URL), registro `CLIENTE_NOTIFICADO` + SoD, y emisión de los 4 nuevos eventos webhook OMS en cada flujo real.

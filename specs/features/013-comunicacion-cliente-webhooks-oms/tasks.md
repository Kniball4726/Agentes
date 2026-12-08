# Tasks · Feature 013 · Comunicación al Cliente y Webhooks OMS

- **Estado:** `Completed`
- **Plan:** [plan.md](./plan.md)

## Lista de Tareas

- [x] **T-01 (`RF-01`, `RF-02`):** Agregar `registrar_evento_personalizado` en `src/orders/order_events_repo.py` (+ `OrderStore`) y crear `src/orders/customer_notifications.py`.
- [x] **T-02 (`RF-02`):** Crear `src/ui/dialogs/dlg_aviso_cliente_oms.py` (`< 220` líneas) y conectarlo en `src/ui/dialogs/historial_detalle.py` y `src/ui/dialogs/dlg_backorders.py`.
- [x] **T-03 (`RF-03`):** Extender `EVENTOS_DISPONIBLES` en `src/webhook_manager.py` y conectar emisión no bloqueante en `fulfillment_repo.py`, `dispatch_repo.py` / `dispatch_envio_qr.py`, `backorder_allocator.py` y `rma_repo.py`.
- [x] **T-04 (Tests):** Crear `tests/test_oms_comunicacion_webhooks.py` cubriendo RF-01 a RF-03.
- [x] **T-05 (Refactor y Verificación):** Revisión modular, actualización de documentación (`README.md`, `MEMORY.md`, manuales por rol), lint (`ruff`), `compileall`, `pytest` y auditoría `sdd-verify`.

# Tasks · Feature 011 · Blindaje Operativo OMS

- **Estado:** `Completed`
- **Plan:** [plan.md](./plan.md)

## Lista de Tareas

- [x] **T-01 (`RF-02`):** Encolar `RESERVA_FIFO_BACKORDER` en `src/core/backorder_allocator.py` ante fallo de reserva y soportar su reintento en `src/orders/compensation_repo.py`.
- [x] **T-02 (`RF-01`):** Conectar disparador FIFO automático en `src/orders/rma_repo.py`, `src/orders/fulfillment_repo.py` / `fulfillment_helpers.py`, `src/ui/dialogs/ingreso_fabrica_archivo.py` y `src/ui/dialogs/pedidos_baja_ops.py`.
- [x] **T-03 (`RF-03`):** Implementar `obtener_items_pendientes_picking` en `src/orders/order_core_repo.py` (+ `OrderStore`) y actualizar `src/orders/picking_wave.py`.
- [x] **T-04 (`RF-04`):** Agregar migración SQLite `v9` (`despacho_envio_bultos_escaneados`) en `src/orders/schema.py`, soporte `ENVIO:<N>` en `src/orders/dispatch_qr.py`, crear `src/orders/dispatch_envio_qr.py` y delegar desde `src/orders/dispatch_repo.py`.
- [x] **T-05 (`RF-04`):** Agregar `numero_envio` opcional a `src/labels/manual_labels.py` / `manual_labels_render.py` y botón de etiqueta QR por envío en `src/ui/dialogs/historial_envios_widget.py`.
- [x] **T-06 (Tests):** Crear `tests/test_oms_blindaje_operativo.py` cubriendo RF-01 a RF-04 y ejecutar pruebas de regresión.
- [x] **T-07 (Refactor y Verificación):** Revisión modular, lint (`ruff`), `compileall` y auditoría `sdd-verify`.

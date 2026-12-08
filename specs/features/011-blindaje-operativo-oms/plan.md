# Plan Técnico · Feature 011 · Blindaje Operativo OMS

- **Estado:** `Completed`
- **Spec:** [spec.md](./spec.md)

## 1. Validación contra `specs/constitution.md`

- **SQLite-First:** Migración idempotente `v9` (`ORDERS_SCHEMA_VERSION = 9`) en `src/orders/schema.py` agregando tabla `despacho_envio_bultos_escaneados` con `FOREIGN KEY (envio_id) REFERENCES pedido_envios(id) ON DELETE CASCADE` y `UNIQUE(envio_id, bulto_num)`. Todas las operaciones bajo `sqlite_connection` y `BEGIN IMMEDIATE`.
- **IAM / SoD:** Validación en dominio (`generar_etiquetas_manuales_pdf` exige `operador`/`administrador`; `rma_repo` exige `administrador`; `despacho` mantiene control por rol).
- **Composición pura:** Extraer lógica de escaneo QR por envío a `src/orders/dispatch_envio_qr.py` para evitar engrosar `dispatch_repo.py`. Sin `try/except: pass` en backend/core.
- **Aislamiento Prod/QA:** Cero rutas hardcodeadas a `data/` o `Descuentos/`.

## 2. Arquitectura y Módulos Impactados

1. **FIFO Unificado + Compensación Cross-DB (`RF-01`, `RF-02`):**
   - `src/core/backorder_allocator.py`: Si `product_store.reservar_stock(...)` falla o retorna `ok=False`, encolar `RESERVA_FIFO_BACKORDER` vía `order_store.registrar_compensacion_pendiente(...)` e incluir `compensaciones_encoladas` en el resultado. Agregar helper reutilizable `disparar_fifo_desde_repo_o_store(...)`.
   - `src/orders/compensation_repo.py`: Soportar `tipo == "RESERVA_FIFO_BACKORDER"` en `reintentar_compensacion_pendiente` invocando `product_store.reservar_stock(...)`.
   - `src/orders/rma_repo.py`: Al reingresar `vendibles_map` exitosamente en `_aplicar_efectos_stock_rma`, disparar asignación FIFO con `BackorderRepository(connect_fn)` + `product_store` efectivo.
   - `src/orders/fulfillment_helpers.py` & `src/orders/fulfillment_repo.py`: Al restituir stock en cancelación parcial, disparar FIFO sobre `{sku: unidades_fisicas}`.
   - `src/ui/dialogs/ingreso_fabrica_archivo.py` & `src/ui/dialogs/pedidos_baja_ops.py`: Invocar `disparar_fifo_desde_interfaz(...)` tras ingresos de fábrica (escáner/archivo) y restituciones de desarme.
2. **Ola de Picking Consciente de Split/Cancelación (`RF-03`):**
   - `src/orders/order_core_repo.py` + `src/orders/store.py`: Agregar `obtener_items_pendientes_picking(pedido_id: int) -> list[tuple[str, str, int]]` que prioriza ítems de `pedido_envios` abiertos (`pendiente`/`armado`) si existen envíos parciales, o calcula `max(0, sol - despachada - cancelada)` en pedidos estándar.
   - `src/orders/picking_wave.py`: Usar `obtener_items_pendientes_picking` cuando esté disponible en `order_store` (fallback retrocompatible a `obtener_items_pedido` para mocks).
3. **QR y Etiquetas por Envío Parcial `ENVIO:<N>` (`RF-04`):**
   - `src/orders/schema.py`: Migración `v9` (`despacho_envio_bultos_escaneados`).
   - `src/orders/dispatch_qr.py`: Parsear `ENVIO:\s*(\d+)` en `extraer_datos_qr_despacho` y aceptar `envio_num` en `construir_respuesta_escaneo`.
   - `src/orders/dispatch_envio_qr.py` (nuevo módulo cohesivo): Lógica transaccional de escaneo de bultos por `pedido_envios`, actualización de `pedido_items.cantidad_despachada`, recálculo OMS padre y auditoría `DESPACHO_ENVIO_QR`.
   - `src/orders/dispatch_repo.py`: Delegar a `dispatch_envio_qr` cuando `datos["envio_num"]` no es `None`.
   - `src/labels/manual_labels.py` & `src/labels/manual_labels_render.py`: Campo opcional `numero_envio: int | None = None` embebido como `ENVIO:<N>` en el QR y mostrado en la cabecera del rótulo.
   - `src/ui/dialogs/historial_envios_widget.py`: Botón `Etiqueta QR` por cada envío parcial para `operador`/`administrador`.

## 3. Estrategia de Pruebas

- `tests/test_oms_blindaje_operativo.py`: Cobertura unitaria e integración SQLite de RF-01 (RMA vendible, cancelación parcial, archivo fábrica), RF-02 (compensación `RESERVA_FIFO_BACKORDER` y reintento), RF-03 (ola de picking con split y cancelación parcial), y RF-04 (QR con `ENVIO:<N>`, bultos múltiples por envío, recálculo `parcialmente_despachado` -> `despachado`, retrocompatibilidad sin `ENVIO:` y etiqueta manual con `numero_envio`).

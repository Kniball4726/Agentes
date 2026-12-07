# Plan Técnico: 008 - Backorder 1-Clic en Carga de Pedidos, Inspección RMA y Alineación App Móvil OMS

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed` *(Draft | Approved | In Progress | Completed)*
- **Fecha:** `2026-12-06`
- **ADRs relacionados:** `Ninguno`

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First):** Migración `v7 -> v8` idempotente en `src/orders/schema.py` con `sqlite_connection` y `BEGIN IMMEDIATE`.
- [x] **Principio II (IAM / SoD):** `require_exact_roles` en los nuevos endpoints RMA; flujo 1-clic exclusivo de `operador`; inspección RMA exclusiva de `administrador`; pestañas móviles filtradas por rol.
- [x] **Principio III (Composición Pura):** Módulos cohesivos `src/core/order_partial_tx.py`, `src/orders/rma_repo.py`, `src/ui/dialogs/dlg_rma_inspeccion.py`, `stockagent_mobile/lib/models/oms_models.dart`, `api_oms_extension.dart`, `oms_order_detail_section.dart` y `oms_alerts_sheet.dart`. Sin `try/except: pass` en backend/core/orders.
- [x] **Principio IV (Aislamiento Prod/QA):** Pruebas herméticas en `tmp_path` sin tocar `data/` ni `Descuentos/`.
- [x] **Principio V (Offline / Flutter):** Compatibilidad 100% con colas FIFO offline y `OrderDispatch` existente; nuevos widgets consumen `/api/v1/despacho/...` sobre `ApiService`.
- [x] **Principio VI (Calidad y SOP):** Suite de pruebas automatizadas, refactorización SRP y actualización de manuales PDF.

---

## 2. Arquitectura y Diseño por Pilar

1. **Pilar 1 — Backorder 1-Clic en Carga (`src/core/order_partial_tx.py` + `pedidos_crear_modales.py` / `pedidos_crear.py`):**
   - `planificar_armado_parcial_y_backorder(descuentos_simulados, product_store)` calcula `disponibles`, `faltantes` y `lineas_totales` respetando stock disponible neto (`Físico - Reservado`).
   - `ejecutar_armado_parcial_y_backorder_atomico(...)` ejecuta descuento exacto de `disponibles`, registra pedido en `OrderStore` (con compensación automática ante fallo), crea **Envío #1** (`pedido_envios`) por lo disponible y registra cada faltante en `pedido_backorders`.
   - `pedidos_crear_modales.py` agrega acción 1-clic **"Armar disponible + Backorder faltante"** dentro de `_mostrar_alerta_preventiva_quiebre` cuando hay callback parcial configurado.
2. **Pilar 2 — Inspección RMA por Línea (`v8` + `src/orders/rma_repo.py` + API v1 + `dlg_rma_inspeccion.py`):**
   - `src/orders/schema.py`: `ORDERS_SCHEMA_VERSION = 8`, `MigrationStep(8, ...)` creando `pedido_devoluciones_rma` e índice `idx_pedido_devoluciones_rma_pedido`.
   - `src/orders/rma_repo.py`: `RmaRepository` (`registrar_inspeccion_rma`, `listar_inspecciones_rma`), compuesto en `OrderStore` vía `DelegadoAtributo`.
   - Reingreso físico: `vendible` → `StockManager.registrar_ingreso_fabrica` o `ProductStore.update_stocks` + movimiento `RMA_VENDIBLE`; `cuarentena` → `ProductStore.asignar_ubicacion_producto(..., ubicacion="CUARENTENA", tipo_zona="cuarentena")` + movimiento `RMA_CUARENTENA` sin incrementar stock vendible; `merma` → movimiento informativo `RMA_MERMA`. Fallos en reingreso vendible se encolan en `tx_compensaciones_pendientes`.
   - `src/api/schemas.py` + `src/api/v1/despacho.py`: `POST` y `GET /api/v1/despacho/pedidos/{pedido_id}/rma-inspeccion`.
   - `src/ui/dialogs/dlg_rma_inspeccion.py` (`< 240` líneas) enlazado desde `historial_detalle.py`.
3. **Pilar 3 — Alineación App Móvil Flutter (`stockagent_mobile/`):**
   - `lib/models/order_dispatch.dart`: agrega `estadoCiclo` (fallback a `estadoDespacho`).
   - `lib/models/oms_models.dart`: modelos inmutables tipados (`PartialShipment`, `PartialShipmentItem`, `OrderTimelineEvent`, `BackorderItem`, `StaleOrderAlert`, `RmaInspectionRecord`).
   - `lib/services/api_oms_extension.dart`: extensión de `ApiService` (`part of 'api_service.dart'`).
   - `lib/widgets/oms_order_detail_section.dart`: integrado al detalle de pedido en `dispatch_tab.dart`.
   - `lib/widgets/oms_alerts_sheet.dart`: pestañas **Estancados (> 48h)** y **Backorders FIFO** por rol, abierto desde `home_screen.dart` y `dispatch_tab.dart`.
   - `test/oms_models_test.dart`: pruebas unitarias Dart de serialización y reglas SoD.

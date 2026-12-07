# Plan Técnico: 007 - Envíos Parciales (Split Shipments), Cancelación Parcial por Línea y Backorders FIFO

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed` *(Draft | Approved | In Progress | Completed)*
- **Fecha:** `2026-12-06`
- **ADRs relacionados:** `Ninguno`

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** Migración idempotente `PRAGMA user_version` (`v6 -> v7`) en `src/orders/schema.py` usando exclusivamente `sqlite_connection` (`src/core/sqlite_utils.py`). Transacciones `BEGIN IMMEDIATE` para envíos parciales, cancelación por línea y asignación FIFO de backorders, registrando eventos y auditoría en la misma transacción.
- [x] **Principio II (IAM / SoD / Seguridad):** Controles SoD aplicados en repositorios y endpoints REST v1: `master` aislado de mutaciones operativas; `despachador` solo avanza envíos; `operador` y `administrador` cancelan líneas no despachadas con motivo obligatorio; prioridad de backorders y disparo FIFO manual exclusivos de `administrador`; `/backorders` en chatbot habilitado para `administrador`, `operador`, `picker` y `consulta`.
- [x] **Principio III (Composición Pura):** Nuevos módulos cohesivos `src/orders/fulfillment_repo.py`, `src/orders/backorder_repo.py` y `src/core/backorder_allocator.py` ensamblados en `OrderStore` vía `DelegadoAtributo`. Sin `try/except: pass` en backend/core/datos (`S110`/`S112`). Diálogos Flet `< 300` líneas.
- [x] **Principio IV (Aislamiento Prod/QA):** Todas las alertas SLA de backorders usan `get_data_dir()`. Pruebas herméticas en `tmp_path`.
- [x] **Principio V (Offline / PWA / Flutter):** Contratos existentes de `/api/v1/despacho` y `estado_despacho` (`armado | despachado | entregado`) preservados 100% para el cliente móvil Flutter.
- [x] **Principio VI (Calidad y SOP):** Pruebas herméticas cubriendo los 5 escenarios Given/When/Then + regresión CI + actualización de `README.md`, `src/README.md`, `MEMORY.md` y manuales por rol.

---

## 2. Resumen de Diseño Técnico

1. **Esquema SQLite `v6 -> v7` (`src/orders/schema.py`):**
   - `pedido_items`: agrega `cantidad_solicitada`, `cantidad_asignada`, `cantidad_despachada`, `cantidad_cancelada`, `estado_linea` con *backfill* idempotente para filas existentes.
   - `pedido_envios` + `pedido_envio_items`: entidades físicas de despacho (*fulfillments*) independientes del pedido comercial.
   - `pedido_backorders`: cola de faltantes por línea con prioridad (`normal | alta | urgente`), `eta_estimada`, `cantidad_pendiente`, `cantidad_asignada` y estado (`pendiente | parcialmente_asignado | asignado | cumplido | cancelado`).
   - Índices: `idx_pedido_envios_pedido`, `idx_pedido_envio_items_envio`, `idx_pedido_backorders_fifo (product_code, estado, created_at ASC)`, `idx_pedido_backorders_pedido`.
2. **Máquina de Estados Extendida (`src/orders/state_machine.py`):**
   - Agrega `en_backorder` y `parcialmente_despachado` a `ESTADOS_CICLO_OMS`.
   - Transiciones válidas:
     - `reservado | armado | en_backorder -> parcialmente_despachado | despachado | anulado`
     - `en_backorder -> armado` (cuando se cubre el faltante)
     - `armado | reservado -> en_backorder` (al registrar backorder pendiente)
     - `parcialmente_despachado -> despachado | devuelto` (bloquea anulación total porque ya hay mercadería salida).
3. **Envíos Parciales y Cancelación Parcial por Línea (`src/orders/fulfillment_repo.py`):**
   - `obtener_lineas_pedido(pedido_id)`: devuelve lista estructurada con `id`, `codigo`, `descripcion`, `cantidad_solicitada`, `cantidad_asignada`, `cantidad_despachada`, `cantidad_cancelada`, `estado_linea`.
   - `crear_envio_parcial(pedido_id, items_cantidades, bultos=1, logistica="", numero_guia="", usuario="Sistema", rol="")`: valida saldo disponible por línea, crea `pedido_envios` (`numero_envio` secuencial por pedido) + `pedido_envio_items`, actualiza `cantidad_asignada` y `estado_linea`, y registra evento `ENVIO_PARCIAL_CREADO` + auditoría en la misma tx.
   - `listar_envios_pedido(pedido_id)`: devuelve envíos con sus ítems.
   - `avanzar_estado_envio(envio_id, nuevo_estado, usuario="Sistema", rol="")`: transiciona `pendiente -> armado -> despachado -> entregado`, incrementa `cantidad_despachada` al despachar y recalcula automáticamente el `estado_ciclo` del pedido (`parcialmente_despachado` / `despachado` / `entregado`) con evento atómico.
   - `cancelar_linea_pedido(pedido_id, pedido_item_id, cantidad_cancelar, motivo, usuario, rol="", product_store=None, stock_mgr=None)`:
     - Exige `rol in ("operador", "administrador")` y `motivo` no vacío.
     - Valida que `cantidad_cancelar <= (cantidad_solicitada - cantidad_despachada - cantidad_cancelada)`.
     - Bloquea cancelar unidades ya despachadas.
     - Si la línea tenía backorder pendiente, reduce/cancela el backorder; si tenía reserva activa en `product_store`, la libera; si ya había descontado stock en `stock_mgr`, restituye exactamente `cantidad_cancelar` (con registro en `tx_compensaciones_pendientes` si falla la restitución).
     - Recalcula `articulos_descontados`, `resumen_items` y `estado_ciclo` (`anulado` si 100% cancelado sin envíos despachados; `despachado` si lo único pendiente era cancelado y ya había envíos despachados).
     - Registra `CANCELACION_PARCIAL` en `pedido_eventos` + `logs_auditoria`.
4. **Cola de Backorders y Asignador FIFO (`src/orders/backorder_repo.py` + `src/core/backorder_allocator.py`):**
   - `BackorderRepository` (en `OrderStore`):
     - `registrar_backorder(pedido_id, pedido_item_id, cantidad, prioridad="normal", eta_estimada="", usuario="Sistema", rol="")`
     - `listar_backorders(estado=None, product_code=None, solo_activos=True, limit=100)`
     - `listar_backorders_demorados(horas_sla=72, limit=100, ahora=None)`
     - `actualizar_backorder(backorder_id, prioridad=None, eta_estimada=None, usuario="Sistema", rol="administrador")`
     - `cancelar_backorder(backorder_id, motivo, usuario, rol="")`
     - `aplicar_asignacion_fifo_en_db(sku, cantidad_entrante, usuario="Sistema")`: ordena `ORDER BY CASE prioridad WHEN 'urgente' THEN 1 WHEN 'alta' THEN 2 ELSE 3 END, created_at ASC, id ASC`, asigna total o parcialmente, crea el `pedido_envios` pendiente y registra evento `BACKORDER_ASIGNADO_FIFO`.
   - `src/core/backorder_allocator.py` (`asignar_backorders_fifo_por_ingreso`):
     - Coordina `order_store` + `product_store` opcional (creando reserva activa `referencia_tipo='pedido'` por las unidades asignadas para evitar que otro pedido consuma ese stock) + aviso automático en Chat de Equipo mencionando `#NOTA_PEDIDO`.
     - Enganchado automáticamente tras ingresos de mercadería (cierre parcial/final de fábrica e ingreso rápido).
5. **Alertas SLA Backorders (`72h` configurable), API REST v1, Chatbot `/backorders` y UI Modular:**
   - `email_sender.py`: agrega `"horas_sla_backorders": 72`.
   - `alertas_programadas.py`: agrega sección `BACKORDERS DEMORADOS (> 72h)` al resumen QA-safe.
   - `src/api/v1/despacho.py` + `src/api/schemas.py`: endpoints de envíos parciales, cancelación de línea, listado de backorders y asignación FIFO manual.
   - `src/chat/`: intención `/backorders` (`administrador`, `operador`, `picker`, `consulta`) + `formatear_backorders`.
   - `src/ui/dialogs/dlg_backorders.py` (`< 240` líneas) + `src/ui/dialogs/historial_envios_widget.py` (`< 160` líneas) integrado en `historial_detalle.py` y botón `"Backorders"` en `historial_vista.py`.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Dominio Pedidos | `src/orders/schema.py`, `state_machine.py` | Modificar | Migración `v6 -> v7` + estados `en_backorder` y `parcialmente_despachado` (`RF-01`, `RF-06`) |
| Dominio Pedidos | `src/orders/fulfillment_repo.py` | Nuevo | Envíos parciales (`pedido_envios`), cancelación parcial por línea y recálculo de estado (`RF-01`, `RF-02`, `RF-03`) |
| Dominio Pedidos | `src/orders/backorder_repo.py` | Nuevo | Cola `pedido_backorders`, prioridades, SLA 72h y asignación FIFO atómica (`RF-04`, `RF-05`, `RF-06`) |
| Dominio Pedidos | `src/orders/order_core_repo.py`, `store.py`, `__init__.py` | Modificar | Composición vía `DelegadoAtributo`, inicialización de líneas y cancelación en cascada al anular (`RF-01..RF-04`, `RF-09`) |
| Core Tx | `src/core/backorder_allocator.py` | Nuevo | Orquestador FIFO cross-DB (reserva automática + envío pendiente + aviso Chat Equipo) (`RF-05`) |
| Alertas | `src/alertas_programadas.py`, `src/integrations/email_sender.py` | Modificar | Alerta SLA de backorders demorados (`72h` configurable) QA-safe (`RF-06`) |
| API REST v1 | `src/api/schemas.py`, `src/api/v1/despacho.py` | Modificar | Endpoints de envíos, cancelación de línea y backorders con SoD (`RF-07`) |
| Chatbot | `src/chat/intent_registry.py`, `intent_rules.py`, `formatters.py`, `__init__.py`, `floating_chat_handlers.py`, `floating_chat.py` | Modificar | Comando `/backorders` y chip rápido según SoD (`RF-08`) |
| UI Flet | `src/ui/dialogs/dlg_backorders.py`, `historial_envios_widget.py`, `historial_detalle.py`, `historial_vista.py`, `src/ui/dialogs/movimientos_rapidos_ops.py` | Nuevo / Modificar | Panel `dlg_backorders.py` (`< 250` líneas), envíos/cancelación en detalle de pedido y enganche FIFO en ingresos (`RF-05`, `RF-08`) |
| Documentación | `README.md`, `src/README.md`, `MEMORY.md`, `Documentacion/procedimientos/rol_*.py` | Modificar | Actualizar arquitectura OMS v7, split shipments, cancelación parcial y backorders FIFO (`Principio VI`) |
| Pruebas | `tests/test_oms_split_backorders.py`, `tests/test_orders_db_indexes_migration.py` | Nuevo / Modificar | Cobertura integral de los 5 escenarios + regresión `v7` (`RF-01..RF-09`) |

---

## 4. Modelo de Datos y Migraciones SQLite

- **Base afectada:** `pedidos.sqlite3` (`OrderStore`)
- **Versión `PRAGMA user_version`:** `v6 -> v7` (`ORDERS_SCHEMA_VERSION = 7`)
- **Cambios idempotentes en `MigrationStep(7, ...)`:**
  - `ALTER TABLE pedido_items ADD COLUMN ...` (solo si faltan): `cantidad_solicitada`, `cantidad_asignada`, `cantidad_despachada`, `cantidad_cancelada`, `estado_linea`.
  - `CREATE TABLE IF NOT EXISTS pedido_envios (...)` y `pedido_envio_items (...)`.
  - `CREATE TABLE IF NOT EXISTS pedido_backorders (...)`.
  - 4 índices dedicados (`idx_pedido_envios_pedido`, `idx_pedido_envio_items_envio`, `idx_pedido_backorders_fifo`, `idx_pedido_backorders_pedido`).

---

## 5. Contratos e Interfaces

- **`OrderStore` (vía `DelegadoAtributo`):**
  - `obtener_lineas_pedido`, `crear_envio_parcial`, `listar_envios_pedido`, `avanzar_estado_envio`, `cancelar_linea_pedido`
  - `registrar_backorder`, `listar_backorders`, `listar_backorders_demorados`, `actualizar_backorder`, `cancelar_backorder`, `aplicar_asignacion_fifo_backorders`
- **API REST `/api/v1/despacho`:**
  - `GET /api/v1/despacho/pedidos/{pedido_id}/envios`
  - `POST /api/v1/despacho/pedidos/{pedido_id}/envios`
  - `POST /api/v1/despacho/envios/{envio_id}/estado`
  - `POST /api/v1/despacho/pedidos/{pedido_id}/lineas/{item_id}/cancelar`
  - `GET /api/v1/despacho/backorders`
  - `POST /api/v1/despacho/backorders/asignar-fifo`

---

## 6. Seguridad, Concurrencia y Resiliencia

- **Concurrencia FIFO:** `BEGIN IMMEDIATE` en `aplicar_asignacion_fifo_backorders` y en `crear_envio_parcial` / `cancelar_linea_pedido`, impidiendo sobre-asignación o doble restitución.
- **Control SoD:** validado en backend/repositorios y API REST (`require_roles(...)`).
- **Compensación cross-DB:** si falla la restitución al cancelar una línea descontada, el fallo se persiste en `tx_compensaciones_pendientes`.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo de test objetivo |
| :--- | :--- | :--- |
| Escenario 1 (`RF-01`, `RF-02`, `RF-06` Split shipments + `parcialmente_despachado` -> `despachado`) | Integración | `tests/test_oms_split_backorders.py` |
| Escenario 2 (`RF-03` Cancelación parcial por línea + restitución exacta + bloqueo post-despacho) | Integración / Seguridad | `tests/test_oms_split_backorders.py` |
| Escenario 3 (`RF-04`, `RF-05` Backorders + asignación FIFO automática + reserva + aviso chat sin vencimiento) | Integración | `tests/test_oms_split_backorders.py` |
| Escenario 4 (`RF-06`, `RF-08` Alerta SLA 72h QA-safe + `/backorders` SoD) | Integración / Seguridad | `tests/test_oms_split_backorders.py` |
| Escenario 5 (`RF-07`, `RF-08`, `RF-09` API REST v1 SoD + UI `dlg_backorders.py` + `historial_envios_widget.py`) | Integración / UI | `tests/test_oms_split_backorders.py` |
| Migración SQLite `v7` + cierre determinista + gobernanza SDD | Regresión CI | `tests/test_orders_db_indexes_migration.py`, `tests/test_sqlite_closing.py`, `tests/test_sdd_governance.py` |

**Comandos de verificación requeridos:**
- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests Documentacion`
- `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`

---

## 8. Riesgos y Plan de Rollback

- **Riesgos identificados y mitigación:**
  - *Compatibilidad de `obtener_items_pedido` (`list[tuple[str, str, int]]`):* preservamos intacta la firma y tupla de 3 elementos en `obtener_items_pedido`, agregando el nuevo método `obtener_lineas_pedido` con diccionarios completos.
  - *Límite `< 300` líneas en diálogos Flet:* el nuevo diálogo `dlg_backorders.py` y el widget `historial_envios_widget.py` se diseñan modulares (`< 240` y `< 160` líneas respectivamente).
- **Plan de rollback:** La migración `v7` es puramente aditiva (`ALTER TABLE ADD COLUMN` + `CREATE TABLE IF NOT EXISTS`). Revertir el código no corrompe pedidos ni inventario existente.

# Desglose de Tareas: 007 - Envíos Parciales (Split Shipments), Cancelación Parcial por Línea y Backorders FIFO

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Completed` *(Pending | In Progress | Completed)*

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Esquema SQLite v7 y Máquina de Estados Extendida

- [x] **T-01** `[RF-01, RF-06]` Extender `src/orders/state_machine.py` con estados `en_backorder` y `parcialmente_despachado` y sus reglas de transición/SoD
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q src/orders/state_machine.py`
- [x] **T-02** `[RF-01..RF-04]` Agregar migración idempotente `v6 -> v7` en `src/orders/schema.py` (columnas de trazabilidad en `pedido_items` con backfill, tablas `pedido_envios`, `pedido_envio_items`, `pedido_backorders` e índices)
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sqlite_closing.py -q -p no:cacheprovider`

## Fase B · Repositorios de Envíos Parciales, Cancelación de Línea, Backorders y Asignador FIFO

- [x] **T-03** `[RF-01, RF-02, RF-03]` Implementar `src/orders/fulfillment_repo.py` (`obtener_lineas_pedido`, `crear_envio_parcial`, `listar_envios_pedido`, `avanzar_estado_envio`, `cancelar_linea_pedido` con restitución exacta y recálculo automático del estado OMS del pedido)
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/orders/fulfillment_repo.py`
- [x] **T-04** `[RF-04, RF-05, RF-06]` Implementar `src/orders/backorder_repo.py` (`registrar_backorder`, `listar_backorders`, `listar_backorders_demorados`, `actualizar_backorder`, `cancelar_backorder`, `aplicar_asignacion_fifo_backorders`) y componer ambos repos en `src/orders/store.py`, `src/orders/order_core_repo.py` y `src/orders/__init__.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/orders`
- [x] **T-05** `[RF-05, RF-06]` Crear `src/core/backorder_allocator.py` (orquestador cross-DB FIFO: reserva stock entrante + crea envío pendiente + avisa en Chat de Equipo), engancharlo en ingresos de mercadería y agregar alerta SLA de backorders (`72h` configurable) en `src/alertas_programadas.py` y `src/integrations/email_sender.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/core/backorder_allocator.py src/alertas_programadas.py src/integrations/email_sender.py`

## Fase C · API REST v1, Chatbot `/backorders` e Interfaz Flet Modular

- [x] **T-06** `[RF-07]` Exponer endpoints de envíos parciales, cancelación por línea y backorders/asignación FIFO con control SoD en `src/api/v1/despacho.py` y `src/api/schemas.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/api/v1/despacho.py src/api/schemas.py`
- [x] **T-07** `[RF-08]` Agregar intención `/backorders` (`administrador`, `operador`, `picker`, `consulta`) en `src/chat/intent_registry.py`, `intent_rules.py`, `formatters.py`, `__init__.py`, `src/ui/components/floating_chat.py` y `floating_chat_handlers.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_chatbot_flow_v2.py -q -p no:cacheprovider`
- [x] **T-08** `[RF-08]` Crear `src/ui/dialogs/dlg_backorders.py` (`< 250` líneas) y `src/ui/dialogs/historial_envios_widget.py` (`< 160` líneas), integrándolos en `historial_detalle.py` y `historial_vista.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/ui/dialogs/dlg_backorders.py src/ui/dialogs/historial_envios_widget.py src/ui/dialogs/historial_detalle.py src/ui/dialogs/historial_vista.py`

## Fase D · Pruebas Automatizadas

- [x] **T-09** `[RF-01..RF-09]` Crear `tests/test_oms_split_backorders.py` cubriendo los 5 escenarios Given/When/Then (split shipments + recálculo `parcialmente_despachado` -> `despachado`, cancelación parcial por línea + restitución exacta + bloqueo post-despacho, backorders + asignación FIFO automática sin vencimiento + aviso chat, alertas SLA 72h QA-safe + `/backorders` SoD, API REST v1 SoD + UI `dlg_backorders`) y actualizar `tests/test_orders_db_indexes_migration.py` para `v7`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_oms_split_backorders.py tests/test_orders_db_indexes_migration.py -v -p no:cacheprovider`

## Fase E · Refactorización Modular, Documentación y Cierre de Calidad

- [x] **T-10** Pase obligatorio de refactorización modular (SRP / composición pura / límites `< 300` líneas en `dlg_*.py` y componentes UI / cero `try/except: pass` en backend/core/datos)
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sdd_governance.py tests/test_sqlite_closing.py -q -p no:cacheprovider`
- [x] **T-11** Actualizar `README.md`, `src/README.md`, `MEMORY.md` y manuales por rol impactados (`rol_administrador.py`, `rol_operador.py`, `rol_picker.py` + PDFs)
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q Documentacion`
- [x] **T-12** Ejecutar puertas de CI completas (`ruff check src tests`, `compileall -q src tests Documentacion`, `pytest tests/ --ignore=tests/test_auto_updater.py -q -p no:cacheprovider`)
  - **Verificación:** 0 errores de lint/compilación y suite completa en verde
- [x] **T-13** Ejecutar auditoría `sdd-verify`, marcar `tasks.md` y `plan.md` como `Completed` y actualizar `spec.md` y `specs/features/README.md` a `Implemented`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sdd_governance.py -q -p no:cacheprovider`

---

## Registro de Desviaciones o Notas de Implementación

- Durante `T-10` se extrajo `src/orders/fulfillment_helpers.py` (recálculo puro de estados de líneas/pedidos y restitución cross-DB unificada con `stock_mgr`/`product_store` + cola de compensación) para mantener `fulfillment_repo.py` cohesivo y sin duplicación.
- En `src/api/deps.py` se incorporó `require_exact_roles` (allow-list SoD estricta sin bypass implícito para `master`) aplicada a los nuevos endpoints operativos de Feature `007` en `src/api/v1/despacho.py`, garantizando aislamiento total de `master` sin alterar endpoints heredados.

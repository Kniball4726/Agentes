# Desglose de Tareas: 006 - Blindaje Transaccional OMS, Máquina de Estados, Eventos Atómicos y Alertas SLA

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Completed` *(Pending | In Progress | Completed)*

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Fundamentos, Esquema SQLite v6 y Máquina de Estados

- [x] **T-01** `[RF-01]` Crear `src/orders/state_machine.py` con estados OMS (`reservado`, `armado`, `despachado`, `entregado`, `anulado`, `devuelto`), matriz de transiciones válidas, validación SoD y motivo obligatorio para excepciones
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q src/orders/state_machine.py`
- [x] **T-02** `[RF-01..RF-06]` Agregar migración idempotente `v5 -> v6` en `src/orders/schema.py` (`estado_ciclo` con backfill, tablas `pedido_eventos` y `tx_compensaciones_pendientes`, e índices dedicados) y campo `estado_ciclo` en `Pedido` (`src/orders/models.py`)
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sqlite_closing.py -q -p no:cacheprovider`
- [x] **T-03** `[RF-02, RF-04, RF-06]` Crear `src/orders/order_events_repo.py` (helpers en-tx de eventos/auditoría, línea de tiempo y consulta de pedidos estancados SLA) y `src/orders/compensation_repo.py` (cola de compensaciones cross-DB y reintento idempotente)
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/orders/order_events_repo.py src/orders/compensation_repo.py`

## Fase B · Integración de Dominio, Concurrencia y Alertas QA-Safe

- [x] **T-04** `[RF-01, RF-02, RF-03, RF-07]` Integrar máquina de estados y registro atómico de eventos+auditoría dentro de la misma tx en `order_core_repo.py` y `dispatch_repo.py`, extender TTL de idempotencia a 7 días (`168 h`) en `concurrency_repo.py` y componer los repositorios en `store.py` y `__init__.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_rol_despachador.py tests/test_sqlite_closing.py -q -p no:cacheprovider`
- [x] **T-05** `[RF-01, RF-04]` Actualizar `src/core/stock_order_tx.py` para registrar pedidos reservados en `estado_ciclo='reservado'`, transicionar a `'armado'` al consolidar reserva, y persistir fallos de compensación en `tx_compensaciones_pendientes`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/core/stock_order_tx.py`
- [x] **T-06** `[RF-05, RF-06]` Corregir aislamiento Prod/QA (`get_data_dir()`) e incorporar sección SLA de pedidos estancados (`horas_sla_estancados = 48` por defecto, configurable) en `src/alertas_programadas.py` y `src/integrations/email_sender.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/alertas_programadas.py src/integrations/email_sender.py`

## Fase C · API REST v1, Chatbot `/estancados` e Interfaz Flet

- [x] **T-07** `[RF-01, RF-02, RF-04, RF-06]` Exponer endpoints de línea de tiempo (`/pedidos/{id}/eventos`), estancados (`/estancados`), devolución RMA (`/pedidos/{id}/devolucion`, solo `administrador`) y compensaciones (`/compensaciones`, solo `administrador`/`master`) en `src/api/v1/despacho.py` y `src/api/schemas.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/api/v1/despacho.py src/api/schemas.py`
- [x] **T-08** `[RF-06]` Agregar intención `/estancados` (`administrador`, `operador`, `despachador`) en `src/chat/intent_registry.py`, `intent_rules.py`, `formatters.py` y `src/ui/components/floating_chat_handlers.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_chatbot_flow_v2.py -q -p no:cacheprovider`
- [x] **T-09** `[RF-02, RF-04]` Crear `src/ui/dialogs/historial_timeline_widget.py` (integrado en `historial_detalle.py`) y `src/ui/dialogs/compensaciones_actions.py` (vista/resolución de compensaciones pendientes para `administrador` y `master`, manteniendo diálogos `< 300` líneas)
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/ui/dialogs/historial_timeline_widget.py src/ui/dialogs/historial_detalle.py src/ui/dialogs/compensaciones_actions.py`

## Fase D · Pruebas Automatizadas

- [x] **T-10** `[RF-01..RF-07]` Crear `tests/test_oms_state_machine_sla.py` cubriendo los 5 escenarios Given/When/Then (máquina de estados y bloqueo post-despacho, RMA `devuelto`, eventos atómicos y `reservado -> armado`, TTL idempotencia 7 días, cola de compensaciones + reintento idempotente, aislamiento QA en alertas + SLA 48h + `/estancados` + endpoints REST v1 SoD) y actualizar `tests/test_orders_db_indexes_migration.py` para `v6`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_oms_state_machine_sla.py tests/test_orders_db_indexes_migration.py -v -p no:cacheprovider`

## Fase E · Refactorización Modular, Documentación y Cierre de Calidad

- [x] **T-11** Pase obligatorio de refactorización modular (SRP / composición pura / límites `< 300` líneas en diálogos UI / cero `try/except: pass` en backend/core/datos)
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sdd_governance.py tests/test_sqlite_closing.py -q -p no:cacheprovider`
- [x] **T-12** Actualizar `README.md`, `src/README.md`, `MEMORY.md` y manuales impactados (`Documentacion/procedimientos/rol_administrador.py`, `rol_operador.py`, `rol_despachador.py` + PDFs)
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q Documentacion`
- [x] **T-13** Ejecutar puertas de CI completas (`ruff check src tests`, `compileall -q src tests Documentacion`, `pytest tests/ -q -p no:cacheprovider`)
  - **Verificación:** 0 errores de lint/compilación y suite verificada
- [x] **T-14** Ejecutar auditoría `sdd-verify`, marcar `tasks.md` y `plan.md` como `Completed` y actualizar `spec.md` y `specs/features/README.md` a `Implemented`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sdd_governance.py -q -p no:cacheprovider`

---

## Registro de Desviaciones o Notas de Implementación

- Se conservó `application_root` re-exportado en `src/alertas_programadas.py` para compatibilidad con patches en `tests/test_nuevas_funcionalidades.py`, manteniendo `get_data_dir()` como resolvedor activo Prod/QA.

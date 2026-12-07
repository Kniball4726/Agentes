# Plan Técnico: 006 - Blindaje Transaccional OMS, Máquina de Estados, Eventos Atómicos y Alertas SLA

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed` *(Draft | Approved | In Progress | Completed)*
- **Fecha:** `2026-12-06`
- **ADRs relacionados:** `Ninguno`

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** Todas las nuevas tablas (`pedido_eventos`, `tx_compensaciones_pendientes`) e índices se crean mediante migración idempotente `PRAGMA user_version` (`v5 -> v6`) en `src/orders/schema.py`, usando exclusivamente `sqlite_connection` (`src/core/sqlite_utils.py`) y transacciones `BEGIN IMMEDIATE` que escriben cambio de estado + evento + auditoría en un solo commit.
- [x] **Principio II (IAM / SoD / Seguridad):** Validación estricta de rol en dominio (`OrderStateMachine`, `OrderStore`) y API REST v1: `operador` bloqueado para anular pedidos `despachado`/`entregado`; `devuelto` (RMA) y retrocesos restringidos a `administrador` con motivo obligatorio; cola de compensaciones restringida a `administrador` y `master`; `/estancados` alineado a `intent_registry.py` (`administrador`, `operador`, `despachador`).
- [x] **Principio III (Composición Pura):** Nuevos módulos cohesivos `src/orders/state_machine.py`, `src/orders/order_events_repo.py` y `src/orders/compensation_repo.py` compuestos en `OrderStore` mediante `DelegadoAtributo`. Sin `try/except: pass` en backend/core/datos (`S110`/`S112`). Contratos públicos retrocompatibles preservados.
- [x] **Principio IV (Aislamiento Prod/QA):** `src/alertas_programadas.py` reemplaza `application_root() / "data"` por `get_data_dir()` (`src/core/environment.py`). Todos los tests operan exclusivamente sobre `tmp_path`.
- [x] **Principio V (Offline / PWA / Flutter):** TTL de `transacciones_procesadas` extendido de 1 hora a 7 días (`168 h`) para soportar sincronizaciones tardías de colas FIFO offline sin duplicación. Contratos existentes de `/api/v1/despacho` 100% preservados.
- [x] **Principio VI (Calidad y SOP):** Suite hermética cubriendo los 5 escenarios Given/When/Then + regresión CI (`ruff`, `compileall`, `pytest`) + actualización de `README.md`, `src/README.md`, `MEMORY.md` y manuales impactados.

---

## 2. Resumen de Diseño Técnico

1. **Máquina de Estados Formal (`src/orders/state_machine.py`):**
   - Estados de ciclo OMS: `reservado`, `armado`, `despachado`, `entregado`, `anulado`, `devuelto`.
   - `ESTADOS_DESPACHO` mantiene `("armado", "despachado", "entregado")` y se complementa con `ESTADOS_CICLO_OMS = ("reservado", "armado", "despachado", "entregado", "anulado", "devuelto")` para **100% retrocompatibilidad** con la app móvil y API v1.
   - `Pedido` incorpora `estado_ciclo: str = ""` (derivado automáticamente de `estado` + `estado_despacho` si un registro heredado no lo tiene poblado: `anulado -> "anulado"`, si no `estado_despacho`).
   - Transiciones validadas:
     - `reservado -> armado | anulado`
     - `armado -> despachado | anulado`
     - `despachado -> entregado | devuelto` (y retroceso a `armado` solo para `administrador` con motivo)
     - `entregado -> devuelto` (y retroceso a `despachado` solo para `administrador` con motivo)
     - `anulado` y `devuelto`: estados terminales.
   - Regla explícita: `anular_pedido` rechaza anular si el estado vigente es `despachado`, `entregado` o `devuelto` (lanzando `OrderValidationError`). Nueva operación `registrar_devolucion_pedido(pedido_id, motivo, usuario, rol)` exige `rol == "administrador"` y `motivo` no vacío.
2. **Eventos Atómicos por Pedido (`src/orders/order_events_repo.py`):**
   - Helpers transaccionales `registrar_evento_pedido_en_tx(connection, ...)` y `registrar_auditoria_en_tx(connection, ...)` invocados **dentro de la misma transacción `with self._connect() as connection, connection:`** al crear pedido (`CARGAR_PEDIDO` / `RESERVAR_PEDIDO`), consolidar reserva (`reservado -> armado`), avanzar/retroceder despacho, anular, devolver o modificar datos.
   - Métodos expuestos en `OrderStore`: `listar_eventos_pedido(pedido_id)`, `listar_pedidos_estancados(horas_sla=48, limit=100)`, `consolidar_estado_pedido_reservado(pedido_id, usuario, motivo)`, `registrar_devolucion_pedido(pedido_id, motivo, usuario, rol)`.
3. **Idempotencia Durable (7 días) + Cola de Compensaciones Cross-DB (`src/orders/concurrency_repo.py`, `src/orders/compensation_repo.py`, `src/core/stock_order_tx.py`):**
   - `ConcurrencyRepository`: `DEFAULT_IDEMPOTENCY_TTL_HOURS = 168` (7 días) parametrizable (`expiracion_horas: int = 168`).
   - `CompensationRepository` (`tx_compensaciones_pendientes`):
     - `registrar_compensacion_pendiente(tx_id, tipo_operacion, nota_pedido, items_json, error_detalle, usuario)`
     - `listar_compensaciones_pendientes(estado="pendiente", limit=100)`
     - `marcar_compensacion_resuelta(comp_id, usuario, nota_resolucion="")` (idempotente: rechaza si ya está resuelta para evitar doble devolución de stock)
     - `reintentar_compensacion_pendiente(comp_id, stock_mgr, usuario)` (re-aplica ingreso/egreso compensatorio y marca resuelta con auditoría).
   - En `src/core/stock_order_tx.py`: si falla `_compensar_descuento_stock` (en `ejecutar_descuento_y_registro_atomico`) o `revertir_restitucion_fn` (en `ejecutar_baja_pedido_con_restitucion`), se registra automáticamente en `order_store.registrar_compensacion_pendiente(...)`.
   - En `ejecutar_reserva_y_registro_atomico`: registra el pedido con `estado_ciclo="reservado"`, y al consolidar la reserva (`consolidar_reserva_pedido_si_existe`) transiciona atómicamente `reservado -> armado`.
4. **Alertas Programadas QA-Safe + Monitor SLA 48h (`src/alertas_programadas.py`, `src/integrations/email_sender.py`):**
   - `email_sender.py`: agregar `"horas_sla_estancados": 48` a `alertas` por defecto.
   - `alertas_programadas.py`: usar `get_data_dir()` en lugar de `application_root() / "data"`, incluir sección `PEDIDOS ESTANCADOS (> Nh)` usando `pedidos.listar_pedidos_estancados(horas_sla=...)` y sumar las alertas de estancamiento al contador.
5. **Superficies API, Chatbot y UI Modular:**
   - **API REST v1 (`src/api/v1/despacho.py`, `src/api/schemas.py`):**
     - `GET /api/v1/despacho/pedidos/{pedido_id}/eventos` (línea de tiempo del pedido; roles: `administrador`, `operador`, `despachador`, `consulta`).
     - `GET /api/v1/despacho/estancados?horas=48` (roles: `administrador`, `operador`, `despachador`, `consulta`).
     - `POST /api/v1/despacho/pedidos/{pedido_id}/devolucion` (RMA exclusivo `administrador`, exige `motivo`).
     - `GET /api/v1/despacho/compensaciones` (exclusivo `administrador` y `master`).
   - **Chatbot Interno (`src/chat/intent_registry.py`, `intent_rules.py`, `formatters.py`, `floating_chat_handlers.py`):**
     - Nueva intención `/estancados` autorizada para `administrador`, `operador` y `despachador` (con `formatear_pedidos_estancados`).
   - **UI Flet (`< 300` líneas por módulo):**
     - `src/ui/dialogs/historial_timeline_widget.py` integrado en `historial_detalle.py` mostrando cronología de eventos del pedido.
     - `src/ui/dialogs/compensaciones_actions.py` con diálogo compacto para listar y resolver/reintentar compensaciones pendientes (accesible para `administrador` y `master`).

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Dominio Pedidos | `src/orders/state_machine.py` | Nuevo | Matriz formal de transiciones OMS y validación SoD (`RF-01`) |
| Dominio Pedidos | `src/orders/order_events_repo.py` | Nuevo | Eventos atómicos, línea de tiempo y consulta SLA estancados (`RF-02`, `RF-06`) |
| Dominio Pedidos | `src/orders/compensation_repo.py` | Nuevo | Cola persistente de compensaciones cross-DB + reintento idempotente (`RF-04`) |
| Dominio Pedidos | `src/orders/schema.py` | Modificar | Migración idempotente `v5 -> v6` (`estado_ciclo`, `pedido_eventos`, `tx_compensaciones_pendientes`, índices) (`RF-01..RF-06`) |
| Dominio Pedidos | `src/orders/models.py`, `order_core_repo.py`, `dispatch_repo.py`, `concurrency_repo.py`, `store.py`, `__init__.py` | Modificar | Integración de máquina de estados, eventos en la misma tx, devolución RMA y TTL 7 días (`RF-01..RF-04`, `RF-07`) |
| Core Tx | `src/core/stock_order_tx.py` | Modificar | `estado_ciclo='reservado'`, consolidación a `'armado'` y registro en cola ante fallo compensatorio (`RF-01`, `RF-04`) |
| Alertas | `src/alertas_programadas.py`, `src/integrations/email_sender.py` | Modificar | `get_data_dir()` (aislamiento Prod/QA) + alertas SLA 48h configurable (`RF-05`, `RF-06`) |
| API REST v1 | `src/api/schemas.py`, `src/api/v1/despacho.py` | Modificar | Endpoints de línea de tiempo, estancados, devolución RMA y compensaciones (`RF-01`, `RF-02`, `RF-04`, `RF-06`) |
| Chatbot | `src/chat/intent_registry.py`, `intent_rules.py`, `formatters.py`, `src/ui/components/floating_chat_handlers.py` | Modificar | Comando `/estancados` con matriz SoD (`administrador`, `operador`, `despachador`) (`RF-06`) |
| UI Flet | `src/ui/dialogs/historial_timeline_widget.py`, `historial_detalle.py`, `compensaciones_actions.py` | Nuevo / Modificar | Línea de tiempo en detalle del pedido y diálogo de compensaciones pendientes (`RF-02`, `RF-04`) |
| Documentación | `README.md`, `src/README.md`, `MEMORY.md`, `Documentacion/procedimientos/rol_*.py` | Modificar | Actualizar arquitectura OMS v6, RMA, SLA 48h y `/estancados` (`Principio VI`) |
| Pruebas | `tests/test_oms_state_machine_sla.py`, `tests/test_orders_db_indexes_migration.py` | Nuevo / Modificar | Cobertura integral de los 5 escenarios + regresión `v6` (`RF-01..RF-07`) |

---

## 4. Modelo de Datos y Migraciones SQLite

- **Base afectada:** `pedidos.sqlite3` (`OrderStore`)
- **Versión `PRAGMA user_version`:** `v5 -> v6` (`ORDERS_SCHEMA_VERSION = 6`)
- **Cambios idempotentes en `MigrationStep(6, ...)`:**
  1. Columna `estado_ciclo TEXT NOT NULL DEFAULT ''` en `pedidos` (backfill automático: `'anulado'` si `estado = 'anulado'`, si no `LOWER(COALESCE(estado_despacho, 'armado'))`).
  2. Tabla `pedido_eventos`:
     ```sql
     CREATE TABLE IF NOT EXISTS pedido_eventos (
         id INTEGER PRIMARY KEY AUTOINCREMENT,
         pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
         nota_pedido TEXT NOT NULL DEFAULT '',
         tipo_evento TEXT NOT NULL,
         estado_anterior TEXT NOT NULL DEFAULT '',
         estado_nuevo TEXT NOT NULL,
         usuario TEXT NOT NULL DEFAULT 'Sistema',
         rol TEXT NOT NULL DEFAULT '',
         motivo TEXT NOT NULL DEFAULT '',
         created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
     );
     ```
  3. Tabla `tx_compensaciones_pendientes`:
     ```sql
     CREATE TABLE IF NOT EXISTS tx_compensaciones_pendientes (
         id INTEGER PRIMARY KEY AUTOINCREMENT,
         tx_id TEXT NOT NULL DEFAULT '',
         tipo_operacion TEXT NOT NULL,
         nota_pedido TEXT NOT NULL DEFAULT '',
         items_json TEXT NOT NULL DEFAULT '{}',
         error_detalle TEXT NOT NULL DEFAULT '',
         usuario TEXT NOT NULL DEFAULT 'Sistema',
         estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'resuelta')),
         resuelto_por TEXT NOT NULL DEFAULT '',
         nota_resolucion TEXT NOT NULL DEFAULT '',
         created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
         resolved_at TEXT NOT NULL DEFAULT ''
     );
     ```
  4. Índices:
     - `idx_pedido_eventos_pedido ON pedido_eventos(pedido_id, id ASC)`
     - `idx_pedidos_sla_estancados ON pedidos(estado_ciclo, created_at ASC)`
     - `idx_tx_compensaciones_estado ON tx_compensaciones_pendientes(estado, id DESC)`

---

## 5. Contratos e Interfaces

- **`OrderStore` (vía `DelegadoAtributo`):**
  - `listar_eventos_pedido(pedido_id: int, limit: int = 100) -> list[dict[str, Any]]`
  - `listar_pedidos_estancados(horas_sla: int = 48, limit: int = 100) -> list[dict[str, Any]]`
  - `consolidar_estado_pedido_reservado(pedido_id: int, usuario: str = "Sistema", rol: str = "", motivo: str = "") -> Pedido`
  - `registrar_devolucion_pedido(pedido_id: int, motivo: str, usuario: str, rol: str = "administrador") -> Pedido`
  - `registrar_compensacion_pendiente(...) -> int`
  - `listar_compensaciones_pendientes(estado: str | None = "pendiente", limit: int = 100) -> list[dict[str, Any]]`
  - `marcar_compensacion_resuelta(comp_id: int, usuario: str, nota_resolucion: str = "") -> dict[str, Any]`
  - `reintentar_compensacion_pendiente(comp_id: int, stock_mgr: Any, usuario: str) -> dict[str, Any]`
- **API REST `/api/v1/despacho`:**
  - `GET /api/v1/despacho/pedidos/{pedido_id}/eventos`
  - `GET /api/v1/despacho/estancados?horas=48`
  - `POST /api/v1/despacho/pedidos/{pedido_id}/devolucion`
  - `GET /api/v1/despacho/compensaciones`

---

## 6. Seguridad, Concurrencia y Resiliencia

- **Transacciones atómicas:** Toda mutación de estado usa `BEGIN IMMEDIATE` y escribe `UPDATE pedidos` + `INSERT INTO pedido_eventos` + `INSERT INTO logs_auditoria` dentro de la misma conexión y commit.
- **Control SoD estricto:** `registrar_devolucion_pedido` exige `rol == "administrador"` y `motivo.strip() != ""`; `anular_pedido` bloquea estados post-despacho (`despachado`, `entregado`, `devuelto`); `/api/v1/despacho/compensaciones` exige `require_roles("administrador", "master")`.
- **Reintento idempotente de compensaciones:** `marcar_compensacion_resuelta` y `reintentar_compensacion_pendiente` operan dentro de `BEGIN IMMEDIATE` validando `estado == 'pendiente'` para impedir doble reingreso de stock.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo de test objetivo |
| :--- | :--- | :--- |
| Escenario 1 (`RF-01` máquina estados, bloqueo anulación post-despacho, RMA `devuelto`) | Unitario / Seguridad | `tests/test_oms_state_machine_sla.py` |
| Escenario 2 (`RF-01`, `RF-02` `reservado -> armado -> despachado -> entregado` + eventos atómicos) | Integración | `tests/test_oms_state_machine_sla.py` |
| Escenario 3 (`RF-03` idempotencia durable 7 días) | Regresión / Offline | `tests/test_oms_state_machine_sla.py` |
| Escenario 4 (`RF-04` cola compensaciones cross-DB + reintento idempotente + API SoD) | Integración / Seguridad | `tests/test_oms_state_machine_sla.py` |
| Escenario 5 (`RF-05`, `RF-06` aislamiento QA en alertas + SLA 48h + `/estancados` SoD) | Integración / Seguridad | `tests/test_oms_state_machine_sla.py` |
| Migración SQLite `v6` + cierre determinista + gobernanza SDD | Regresión CI | `tests/test_orders_db_indexes_migration.py`, `tests/test_sqlite_closing.py`, `tests/test_sdd_governance.py` |

**Comandos de verificación requeridos:**
- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests Documentacion`
- `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`

---

## 8. Riesgos y Plan de Rollback

- **Riesgos identificados y mitigación:**
  - *Tests existentes que anulan pedidos o validan `ORDERS_SCHEMA_VERSION == 5`:* se mantiene `anular_pedido` retrocompatible para pedidos `armado`/`reservado` (el 100% de los casos operativos previos) y se actualiza `tests/test_orders_db_indexes_migration.py` para `v6`.
  - *Compatibilidad de `estado_despacho` en app móvil Flutter:* `estado_despacho` conserva exactamente los valores `armado | despachado | entregado`; los estados adicionales (`reservado`, `devuelto`, `anulado`) se modelan en `estado_ciclo` (y `estado`) sin romper el cliente móvil.
- **Plan de rollback:** La migración `v6` es puramente aditiva (`ALTER TABLE ADD COLUMN` + `CREATE TABLE IF NOT EXISTS`). Revertir el código mantiene intactos todos los pedidos, ítems y saldos de inventario.

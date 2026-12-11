# Desglose de Tareas: 019 - Entrega Confiable de Webhooks (Outbox, Reintentos y Dead-Letter)

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Pending`

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Esquema y Configuración

- [ ] **T-01** `[RF-01, RF-02, RF-03, RF-07, RF-16, RF-17]` *(Migración aditiva v12: tablas `webhook_eventos` y `webhook_entregas`, estados, locks, unicidad e índices)* — Archivo(s): `src/orders/schema.py`
  - **Verificación:** `MigrationStep(12, ...)` crea tablas e índices con `IF NOT EXISTS`; `UNIQUE(evento_id, webhook_id)` y el índice parcial de `clave_idempotencia` existen; aplicar dos veces no falla.

- [ ] **T-02** `[RF-04, RF-06, RF-13]` *(Configuración de reintentos, backoff y retención con defaults y lectura tolerante)* — Archivo(s): `src/webhook_outbox_config.py`
  - **Verificación:** archivo ausente o JSON inválido → defaults (`max_intentos=5`, `espera_base=60`, `espera_max=86400`, retención 30/90 días); la ruta se resuelve por ambiente y los tests pueden inyectar `tmp_path`.

## Fase B · Outbox, Worker, Integración y API

- [ ] **T-03** `[RF-01, RF-02, RF-03, RF-05, RF-06, RF-07, RF-09, RF-10, RF-11, RF-12, RF-13, RF-14, RF-15]` *(Núcleo de outbox: encolar, clasificar, reclamar, marcar resultado, listar, salud, reintento manual, pausa/reanudación, huérfanas y purga)* — Archivo(s): `src/webhook_outbox.py`
  - **Verificación:** `encolar_evento` crea un evento con UUID y una entrega por webhook destino; `clasificar_resultado` distingue 2xx/4xx/408-429/5xx; `reclamar_lote` asigna `lock_token`/`lock_hasta` de forma atómica; `purgar` solo elimina `enviado`/`agotado` vencidos; `reintentar_manual` rechaza `enviado` y reinicia `agotado`; el módulo no importa `flet` ni `src.ui`.

- [ ] **T-04** `[RF-04, RF-06, RF-08, RF-16, RF-17]` *(Worker periódico: recuperación de locks vencidos, reclamo de lote, envío, backoff y respeto de pausa)* — Archivo(s): `src/webhook_outbox_worker.py`
  - **Verificación:** `iniciar_worker_outbox`/`detener_worker_outbox` controlan el hilo; un `en_curso` con lock vencido vuelve a `pendiente`; `enviado` no se reenvía; dos workers no reclaman la misma fila; el intervalo y el lock salen de la configuración.

- [ ] **T-05** `[RF-08, RF-09, RF-14, RF-15, RF-18]` *(Integración de `webhook_manager`: encolado con `event_id`, resultado HTTP detallado, pausa/reanudación/huérfanas al guardar/eliminar y fallback directo)* — Archivo(s): `src/webhook_manager.py`
  - **Verificación:** `despachar_evento_webhook` encola antes de cualquier HTTP (la persistencia termina antes de responder) y despierta al worker sin bloquear la transacción de negocio; `_enviar_http` conserva la tupla `(bool, str)`; `_enviar_http_detallado` devuelve código, mensaje y `Retry-After`; `guardar_webhook`/`eliminar_webhook` actualizan la outbox; si la persistencia falla, se registra y se usa el despacho directo; `EVENTOS_DISPONIBLES` no cambia.

- [ ] **T-06** `[RF-04, RF-13]` *(Arranque del worker y bloque de dead-letter en el resumen diario)* — Archivo(s): `src/server_app/flet_patch.py`, `src/alertas_programadas.py`
  - **Verificación:** `iniciar_worker_outbox()` se invoca junto al planificador y no rompe el arranque si falla; el resumen informa la cantidad de entregas `agotado` sin alterar el resto de los bloques.

- [ ] **T-07** `[RF-10, RF-11, RF-12]` *(Endpoints de salud, listado y reintento manual con rol `administrador`)* — Archivo(s): `src/api/v1/oms.py`, `src/api/v1/router.py`, `src/api/schemas.py`
  - **Verificación:** `GET /api/v1/webhooks/salud`, `GET /api/v1/webhooks/entregas` y `POST /api/v1/webhooks/entregas/{id}/reintentar` responden con los filtros y roles correctos; un rol no autorizado recibe `403`; el reintento audita `WEBHOOK_REINTENTO_MANUAL`.

## Fase C · Interfaz Flet

- [ ] **T-08** `[RF-10, RF-11, RF-12]` *(Panel de salud y dead-letter: tarjetas por webhook, filtros por estado/fecha, detalle del último error y reintento manual)* — Archivo(s): `src/ui/dialogs/dlg_webhook_outbox.py`
  - **Verificación:** muestra último éxito, fallos consecutivos, pendientes, agotados y edad del pendiente más antiguo; filtrar por webhook/estado/fecha; el detalle del error no expone secretos; el reintento pide confirmación y refresca la fila.

- [ ] **T-09** `[RF-10, RF-11]` *(Exponer la cola en el coordinador, la fachada y el menú de `administrador`)* — Archivo(s): `src/ui/dialogs/__init__.py`, `src/ui/controllers/dialog_coordinator.py`, `src/flet_gui.py`, `src/ui/components/sidebar_sections.py`
  - **Verificación:** `mostrar_cola_webhooks` queda reexportado y accesible solo para `administrador`; `master`, `operador`, `picker`, `despachador` y `consulta` no ven la entrada.

## Fase D · Pruebas Automatizadas

- [ ] **T-10** `[RF-01, RF-02, RF-03, RF-04, RF-05, RF-06, RF-07]` *(Tests de encolado, clasificación, backoff, deduplicación y dead-letter)* — Archivo(s): `tests/test_webhook_outbox.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_webhook_outbox.py -v`

- [ ] **T-11** `[RF-08, RF-09, RF-13, RF-14, RF-16, RF-17]` *(Tests de concurrencia, reinicio, pausa/reanudación, huérfanas, purga y SSRF/payload)* — Archivo(s): `tests/test_webhook_outbox.py`
  - **Verificación:** idem T-10; sin HTTP real y con `db_path` en `tmp_path`.

- [ ] **T-12** `[RF-10, RF-11, RF-12]` *(Tests de salud, reintento manual, auditoría y roles/API)* — Archivo(s): `tests/test_webhook_outbox.py`
  - **Verificación:** idem T-10; reintentar `enviado` se rechaza; reintentar `agotado` vuelve a `pendiente` y audita.

- [ ] **T-13** *(Actualizar el test existente para aislar la outbox en `tmp_path` y verificar el encolado)* — Archivo(s): `tests/test_webhook_manager.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_webhook_manager.py -v`; el test no escribe en `data/` y sigue verificando la llamada HTTP con fake.

## Fase E · Refactorización, Documentación y Cierre de Calidad

- [ ] **T-14** *(Refactorización modular anti-monolito: separar persistencia, worker, configuración e integración; mantener `dlg_webhook_outbox.py` `< 300` líneas y sin ciclos)*
  - **Verificación:** revisión manual + `ruff check` sin hallazgos nuevos.

- [ ] **T-15** *(Actualizar `README.md` y la ficha `Documentacion/procedimientos/rol_administrador.py`; regenerar el PDF)* — Archivo(s): `README.md`, `Documentacion/procedimientos/rol_administrador.py`
  - **Verificación:** se describen cola, reintentos, dead-letter y retención; `compileall -q Documentacion` sin errores.

- [ ] **T-16** *(Puertas de CI de Python)*
  - **Verificación:** `ruff check src tests` y `compileall -q src tests` limpios; `pytest tests/ -q -p no:cacheprovider` en verde.

- [ ] **T-17** *(Auditoría `sdd-verify` y actualización de estados: `tasks.md` → `Completed`, `plan.md` → `Completed`, `spec.md`/catálogo → `Implemented`)*
  - **Verificación:** checklist 1:1 entre `RF-01`…`RF-18`, los 11 escenarios, los tests y el código, sin faltantes.

---

## Registro de Desviaciones o Notas de Implementación

> Registrar aquí cualquier ajuste menor respecto a `plan.md` descubierto durante la ejecución (si cambia el alcance funcional, actualizar primero `spec.md`).

- *(Sin desviaciones)*

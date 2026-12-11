# Desglose de Tareas: 018 - Evidencia de Entrega (POD) y Discrepancias de Bultos

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Pending`

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Dominio Puro y Esquema

- [ ] **T-01** `[RF-01, RF-02, RF-03, RF-04, RF-05, RF-06, RF-16]` *(Validación y sanitización de evidencia POD: receptor, documento, bultos, observación, diferencia y regla de observación obligatoria)* — Archivo(s): `src/orders/pod_helpers.py`
  - **Verificación:** `validar_evidencia` rechaza receptor vacío/corto, bultos negativos o no enteros y documento/observación fuera de límite; exige observación si hay diferencia o 0 bultos; `sanitizar_texto_evidencia` elimina caracteres de control y neutraliza fórmulas; el módulo no importa Flet ni SQLite.

- [ ] **T-02** `[RF-01, RF-04, RF-07, RF-11, RF-13]` *(Migración aditiva v13: columnas POD en `pedido_envios`, tabla `pedido_envio_discrepancias` e índices)* — Archivo(s): `src/orders/schema.py`
  - **Verificación:** `MigrationStep(13, ...)` agrega `receptor`, `receptor_documento`, `bultos_recibidos` (nullable), `observacion_entrega`, `evidencia_registrada_at`; crea la tabla con `UNIQUE(envio_id)` y `CHECK` de estado; aplicar dos veces no falla; filas heredadas quedan con `bultos_recibidos IS NULL`.

## Fase B · Persistencia, API y Alertas

- [ ] **T-03** `[RF-01, RF-04, RF-05, RF-07, RF-08, RF-09, RF-11, RF-13, RF-14, RF-15]` *(Transacción única de entrega con evidencia, alta de discrepancia, listado y resolución exclusiva del administrador)* — Archivo(s): `src/orders/fulfillment_repo.py`, `src/orders/store.py`
  - **Verificación:** `registrar_entrega_con_evidencia` corre en `BEGIN IMMEDIATE`; exige envío `despachado`; rechaza segunda entrega; actualiza evidencia y estado; inserta discrepancia si la diferencia es distinta de 0; registra `ENTREGA_CON_EVIDENCIA` y auditoría; `resolver_discrepancia` exige `administrador`, rechaza doble resolución e informa quién/cuándo; `listar_discrepancias` filtra por estado/cliente/fechas; métodos delegados desde `OrderStore`.

- [ ] **T-04** `[RF-08, RF-09, RF-12, RF-15]` *(Endpoints de entrega con evidencia, bandeja y resolución, con esquemas Pydantic y roles exactos)* — Archivo(s): `src/api/v1/despacho.py`, `src/api/schemas.py`
  - **Verificación:** `POST /api/v1/despacho/envios/{id}/entrega` valida receptor/bultos/observación; `GET /despacho/discrepancias` acepta filtros; `POST /despacho/discrepancias/{id}/resolver` solo `administrador`; `POST /envios/{id}/estado` con `entregado` sin evidencia responde `422`; `EnvioParcialResponse` expone los campos POD.

- [ ] **T-05** `[RF-10]` *(Conteo de discrepancias pendientes en el resumen diario)* — Archivo(s): `src/alertas_programadas.py`
  - **Verificación:** el resumen incluye "Discrepancias de entrega pendientes: N"; sin casos muestra 0 o mensaje explícito; si la tabla no existe (despliegue previo a 018) no rompe el resumen.

## Fase C · Interfaz de Usuario (Flet y Flutter)

- [ ] **T-06** `[RF-01, RF-02, RF-03, RF-04, RF-05, RF-06]` *(Formulario de entrega con evidencia: bultos declarados visibles, comparación en vivo, teclado numérico y errores asociados)* — Archivo(s): `src/ui/dialogs/dlg_entrega_evidencia.py`
  - **Verificación:** muestra bultos declarados; exige receptor y bultos; resalta observación cuando hay diferencia o 0; bloquea confirmar con datos inválidos; al confirmar llama al repositorio y muestra la discrepancia creada.

- [ ] **T-07** `[RF-08, RF-09]` *(Bandeja de discrepancias del administrador con filtros, detalle y resolución)* — Archivo(s): `src/ui/dialogs/dlg_discrepancias.py`
  - **Verificación:** lista pendientes con cliente, pedido, envío y diferencia; filtra por estado/fecha/cliente; solo `administrador` ve el botón resolver; la resolución pide tipo y comentario y no permite reabrir.

- [ ] **T-08** `[RF-11]` *(Mostrar evidencia y estado de discrepancia en el detalle de envío/pedido y abrir el formulario desde envíos despachados)* — Archivo(s): `src/ui/dialogs/historial_envios_widget.py`, `src/ui/dialogs/historial_detalle.py`, `src/ui/dialogs/__init__.py`, `src/ui/controllers/dialog_coordinator.py`, `src/flet_gui.py`, `src/ui/components/sidebar_sections.py`, `src/ui/components/admin_operations_bar.py`
  - **Verificación:** un envío con evidencia muestra receptor, documento, bultos y observación; uno heredado muestra "sin evidencia registrada"; la entrada de discrepancias aparece solo para `administrador`; con `STOCKAGENT_UI_POD=0` los formularios nuevos no aparecen.

- [ ] **T-09** `[RF-11, RF-12]` *(Modelo móvil `PartialShipment` con evidencia y estado de discrepancia)* — Archivo(s): `stockagent_mobile/lib/models/oms_models.dart`
  - **Verificación:** `PartialShipment.fromJson` parsea receptor, documento, bultos recibidos, observación, fecha de evidencia y estado de discrepancia; los campos ausentes quedan vacíos/`null` sin lanzar.

- [ ] **T-10** `[RF-01, RF-02, RF-06, RF-12]` *(Registro de entrega con evidencia desde la app: servicio API, formulario con 48 dp y teclado numérico)* — Archivo(s): `stockagent_mobile/lib/services/api_oms_extension.dart`, `stockagent_mobile/lib/screens/tabs/dispatch_tab.dart`
  - **Verificación:** `registrarEntregaConEvidencia` llama a `/api/v1/despacho/envios/{id}/entrega`; el formulario exige receptor y bultos, muestra comparación con declarados y respeta objetivos táctiles; `flutter analyze` sin errores nuevos.

## Fase D · Pruebas Automatizadas

- [ ] **T-11** `[RF-01, RF-03, RF-04, RF-05, RF-06, RF-07, RF-13]` *(Tests de dominio y transacción: entrega sin/con discrepancia, cero bultos, envío no despachado y entrega duplicada)* — Archivo(s): `tests/test_oms_pod_discrepancias.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_oms_pod_discrepancias.py -v`

- [ ] **T-12** `[RF-08, RF-09, RF-14, RF-15]` *(Tests de bandeja, resolución única, doble resolución, rol no autorizado y vínculo RMA)* — Archivo(s): `tests/test_oms_pod_discrepancias.py`
  - **Verificación:** idem T-11.

- [ ] **T-13** `[RF-08, RF-09, RF-12, RF-15]` *(Tests de API: contrato de entrega, `422` sin evidencia, filtros y roles)* — Archivo(s): `tests/test_api_pod.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_api_pod.py -v`

- [ ] **T-14** `[RF-06, RF-11, RF-13, RF-16]` *(Tests de sanitización, datos heredados y regresión de entregas existentes)* — Archivo(s): `tests/test_oms_pod_discrepancias.py`, `tests/test_oms_split_backorders.py`, `tests/test_api_v1.py`
  - **Verificación:** idem T-11/T-13; `=SUM(A1)` y `<script>` se guardan como texto; envíos heredados no se confunden con 0 bultos.

- [ ] **T-15** `[RF-11, RF-12]` *(Tests Flutter del modelo y del servicio de entrega con evidencia)* — Archivo(s): `stockagent_mobile/test/oms_pod_test.dart`
  - **Verificación:** `cd stockagent_mobile && flutter test`

## Fase E · Refactorización, Documentación y Cierre de Calidad

- [ ] **T-16** *(Refactorización modular anti-monolito: separar validación POD, transacción y UI; mantener `dlg_entrega_evidencia.py` y `dlg_discrepancias.py` `< 300` líneas y sin ciclos)*
  - **Verificación:** revisión manual + `ruff check` sin hallazgos nuevos.

- [ ] **T-17** *(Actualizar `README.md` y las fichas `Documentacion/procedimientos/rol_administrador.py`, `rol_operador.py` y `rol_despachador.py`; regenerar los PDF)* — Archivo(s): `README.md`, `Documentacion/procedimientos/rol_administrador.py`, `Documentacion/procedimientos/rol_operador.py`, `Documentacion/procedimientos/rol_despachador.py`
  - **Verificación:** se documentan evidencia de entrega y resolución de discrepancias; `compileall -q Documentacion` sin errores.

- [ ] **T-18** *(Puertas de CI completas: Python y Flutter)*
  - **Verificación:** `ruff check src tests` y `compileall -q src tests` limpios; `pytest tests/ -q -p no:cacheprovider` en verde; `flutter analyze --no-fatal-infos --no-fatal-warnings` y `flutter test` en verde desde `stockagent_mobile/`.

- [ ] **T-19** *(Auditoría `sdd-verify` y actualización de estados: `tasks.md` → `Completed`, `plan.md` → `Completed`, `spec.md`/catálogo → `Implemented`)*
  - **Verificación:** checklist 1:1 entre `RF-01`…`RF-16`, los 11 escenarios, los tests (Python y Flutter) y el código, sin faltantes.

---

## Registro de Desviaciones o Notas de Implementación

> Registrar aquí cualquier ajuste menor respecto a `plan.md` descubierto durante la ejecución (si cambia el alcance funcional, actualizar primero `spec.md`).

- *(Sin desviaciones)*

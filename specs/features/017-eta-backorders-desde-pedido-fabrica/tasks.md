# Desglose de Tareas: 017 - ETA de Backorders Alimentada por el Pedido a Fábrica

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Pending`

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Dominio Puro, Configuración y Esquema

- [ ] **T-01** `[RF-01, RF-02, RF-03, RF-08, RF-09]` *(Cálculo puro de ETA: validación de plazo, resolución global/por SKU, días corridos/hábiles y decisión de no empeorar)* — Archivo(s): `src/orders/replenishment_eta.py`
  - **Verificación:** `validar_plazo(0)`, `validar_plazo(366)` y `validar_plazo("x")` lanzan `PazoInvalido`; `resolver_plazo("SKU", config)` prioriza el override; `calcular_eta(viernes, 1, dias_habiles=True)` → lunes; `decidir_eta("2026-12-20", date(2026,12,15))` conserva y marca `marcada_revisar`; el módulo no importa Flet ni SQLite.

- [ ] **T-02** `[RF-01, RF-02]` *(Persistencia de plazos en `data/oms_config.json` con defaults, lectura tolerante y guardado atómico)* — Archivo(s): `src/orders/eta_config.py`
  - **Verificación:** archivo ausente o JSON corrupto → `PlazoConfig(15, {}, False)`; `guardar_config_eta` escribe con temporal + `os.replace`; la ruta se resuelve con `resolver_data_dir_para_raiz(application_root())`; los tests pueden inyectar `tmp_path`.

- [ ] **T-03** `[RF-11, RF-13]` *(Migración aditiva v11: origen, última actualización y cobertura de ETA en `pedido_backorders`)* — Archivo(s): `src/orders/schema.py`
  - **Verificación:** `MigrationStep(11, ...)` agrega `eta_origen`, `eta_actualizada_at` y `eta_cobertura` verificando `PRAGMA table_info`; aplicar dos veces no falla; filas históricas quedan con `''`.

## Fase B · Persistencia, Orquestación y Generación

- [ ] **T-04** `[RF-06, RF-07, RF-08, RF-10, RF-11, RF-14, RF-15]` *(Repositorio de backorders: listar abiertos por SKU, actualización masiva transaccional, omisión de cerrados, marca de cobertura y mapeo de origen)* — Archivo(s): `src/orders/backorder_repo.py`, `src/orders/store.py`
  - **Verificación:** `listar_backorders_abiertos_por_skus` solo devuelve `pendiente`/`parcialmente_asignado`; `actualizar_eta_masiva` corre en `BEGIN IMMEDIATE`, exige `administrador`, registra ETA anterior→nueva, omite cerrados y devuelve `{actualizados, conservados, revisar, omitidos, por_pedido}`; `_map_row` expone los campos nuevos; métodos delegados desde `OrderStore`.

- [ ] **T-05** `[RF-04, RF-05, RF-06, RF-07, RF-10, RF-12, RF-15, RF-16]` *(Servicio de impacto y aplicación de ETA, agrupación de borradores y compensación)* — Archivo(s): `src/orders/eta_backorders_service.py`
  - **Verificación:** `previsualizar_impacto_eta` cuenta backorders/clientes y devuelve la fecha calculada sin escribir; `aplicar_eta_backorders` solo toca SKU con cantidad > 0, marca `eta_cobertura='parcial'` cuando la cantidad pedida no cubre el pendiente, agrupa borradores por pedido y expone `compensar()` que restaura las ETAs previas.

- [ ] **T-06** `[RF-05, RF-16]` *(Enganche de la actualización de ETA en la confirmación del pedido a fábrica, con compensación ante fallo posterior)* — Archivo(s): `src/stock/pedido_fabrica_generacion.py`
  - **Verificación:** con `aplicar_eta=None` el comportamiento es idéntico al actual; con callback, la ETA se aplica después del Excel temporal; si falla `registrar_auditoria` o `os.replace`, se invoca `compensar()`, no queda temporal y se propaga el error; si falla la generación del Excel, no se invoca `aplicar_eta`.

- [ ] **T-07** `[RF-13]` *(Exponer origen, última actualización y cobertura de ETA en el contrato de backorders)* — Archivo(s): `src/api/schemas.py`, `src/api/v1/despacho.py`
  - **Verificación:** `BackorderResponse` incluye `eta_origen`, `eta_actualizada_at` y `eta_cobertura` con defaults; la respuesta de listado mantiene compatibilidad y no falla con filas heredadas.

## Fase C · Interfaz Flet

- [ ] **T-08** `[RF-04, RF-05, RF-12]` *(Panel de impacto ETA en la vista previa del pedido: backorders/clientes afectados, fecha resultante y checkbox de actualización)* — Archivo(s): `src/ui/dialogs/pedido_fabrica_revision.py`, `src/ui/dialogs/dlg_pedido_fabrica.py`
  - **Verificación:** al abrir la revisión se calcula el impacto sin escribir; el checkbox viene activado por defecto; desactivarlo genera la planilla sin tocar ETAs; al confirmar se muestran los borradores agrupados sin enviarlos; con `STOCKAGENT_UI_ETA_BACKORDERS=0` el panel no aparece y `aplicar_eta` es `None`.

- [ ] **T-09** `[RF-01, RF-02]` *(Diálogo de configuración de plazos: global, overrides por SKU y modo días hábiles con validación)* — Archivo(s): `src/ui/dialogs/dlg_eta_config.py`
  - **Verificación:** solo `administrador`; valores inválidos bloquean el guardado y conservan la configuración; guardar registra `CONFIG_ETA_ACTUALIZADA`; reabrir muestra los valores persistidos.

- [ ] **T-10** `[RF-13]` *(Mostrar origen y fecha de última ETA en la cola y el detalle de backorders, con acceso a configuración para admin)* — Archivo(s): `src/ui/dialogs/dlg_backorders.py`, `src/ui/dialogs/historial_envios_widget.py`
  - **Verificación:** una ETA manual y una de pedido a fábrica se distinguen por texto; se muestra la fecha del último cambio; el botón de plazos solo aparece para `administrador`.

## Fase D · Pruebas Automatizadas

- [ ] **T-11** `[RF-01, RF-02, RF-03, RF-08, RF-09]` *(Tests de dominio y configuración: plazos, días hábiles, overrides y decisión de no empeorar)* — Archivo(s): `tests/test_oms_eta_backorders.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_oms_eta_backorders.py -v`

- [ ] **T-12** `[RF-06, RF-07, RF-10, RF-11, RF-14, RF-15]` *(Tests de repositorio y servicio: actualización masiva, excluidos, cobertura parcial, omitidos y borradores)* — Archivo(s): `tests/test_oms_eta_backorders.py`
  - **Verificación:** idem T-11; dos confirmaciones con la misma fecha no duplican cambios ni avisos.

- [ ] **T-13** `[RF-05, RF-16]` *(Tests de atomicidad: fallo de generación no toca ETA; fallo posterior compensa y audita)* — Archivo(s): `tests/test_oms_eta_backorders.py`
  - **Verificación:** idem T-11; no quedan archivos `*_tmp_*` ni ETAs a medio aplicar.

- [ ] **T-14** `[RF-04, RF-12, RF-17]` *(Tests de API/SoD y composición UI: rol no autorizado, vista previa, checkbox y borradores)* — Archivo(s): `tests/test_oms_eta_backorders.py`
  - **Verificación:** idem T-11; `operador`/`despachador` no configuran plazos ni disparan actualización.

## Fase E · Refactorización, Documentación y Cierre de Calidad

- [ ] **T-15** *(Refactorización modular anti-monolito: separar cálculo/configuración/orquestación, mantener `dlg_eta_config.py` y el panel de revisión `< 300` líneas)*
  - **Verificación:** revisión manual + `ruff check` sin hallazgos nuevos.

- [ ] **T-16** *(Actualizar `README.md` y las fichas `Documentacion/procedimientos/rol_administrador.py` y `rol_operador.py`; regenerar los PDF correspondientes)* — Archivo(s): `README.md`, `Documentacion/procedimientos/rol_administrador.py`, `Documentacion/procedimientos/rol_operador.py`
  - **Verificación:** se documentan plazos, overrides, impacto en backorders y aviso manual; `compileall -q Documentacion` sin errores.

- [ ] **T-17** *(Puertas de CI de Python)*
  - **Verificación:** `ruff check src tests` y `compileall -q src tests` limpios; `pytest tests/ -q -p no:cacheprovider` en verde.

- [ ] **T-18** *(Auditoría `sdd-verify` y actualización de estados: `tasks.md` → `Completed`, `plan.md` → `Completed`, `spec.md`/catálogo → `Implemented`)*
  - **Verificación:** checklist 1:1 entre `RF-01`…`RF-17`, los 10 escenarios, los tests y el código, sin faltantes.

---

## Registro de Desviaciones o Notas de Implementación

> Registrar aquí cualquier ajuste menor respecto a `plan.md` descubierto durante la ejecución (si cambia el alcance funcional, actualizar primero `spec.md`).

- *(Sin desviaciones)*

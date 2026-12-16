# Desglose de Tareas: 022 - Barra Buscadora de Pedidos en el Panel Principal del Operador

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Completed`

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Fundamentos y Dominio Puro

- [x] **T-01** `[RF-02, RF-08, RF-09, RF-12]` Crear módulo de dominio puro `src/orders/order_search.py` con `ResultadoBusquedaPedidos`, `normalizar_termino_busqueda`, `escapar_like_sqlite`, `extraer_fecha_iso_desde_termino` y `validar_rol_busqueda_panel_operador` (sin Flet ni SQLite). — Archivo(s): `src/orders/order_search.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/orders/order_search.py`

## Fase B · Persistencia SQLite y Fachada OrderStore

- [x] **T-02** `[RF-02, RF-03, RF-08, RF-09, RF-12]` Implementar `OrderCoreRepository.buscar_pedidos(...)` con consulta SQLite parametrizada (`LIKE ? ESCAPE '\'`), soporte de fecha local `DD/MM/AAAA`, filtro `solo_turno_actual`, control de rol segregado (`AuthorizationError`), `COUNT(*)` + `LIMIT`, y exponerlo en `OrderStore` mediante `DelegadoAtributo` y en `src/orders/__init__.py`. — Archivo(s): `src/orders/order_core_repo.py`, `src/orders/store.py`, `src/orders/__init__.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/orders` y `.\.venv\Scripts\python.exe -m pytest tests/test_sqlite_closing.py -q -p no:cacheprovider`

## Fase C · Interfaz de Usuario Flet y Ayuda Interactiva

- [x] **T-03** `[RF-06, RF-07, RF-08, RF-09, RF-11]` Crear el módulo de presentación de resultados `src/ui/dashboard/busqueda_operador_view.py` (tarjetas Syncfusion con estado de ciclo/despacho, insignia `Turno actual`, insignia `ANULADO` sin acciones inválidas, clic a detalle, editar, ajuste express de bultos en turno y rótulos QR, más estado vacío con acción de limpiar/ampliar alcance) y reexportar en `src/ui/dashboard/__init__.py`. — Archivo(s): `src/ui/dashboard/busqueda_operador_view.py`, `src/ui/dashboard/__init__.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/ui/dashboard`
- [x] **T-04** `[RF-01, RF-03, RF-04, RF-05, RF-08, RF-10, RF-11]` Crear el componente modular `src/ui/components/operador_order_search.py` con la barra buscadora (`TextField`, `Debouncer(0.25)` + `ejecutar_en_loop_ui`, `Enter` inmediato, botón `×`, selector `Todos` / `Turno actual`, botón **Abrir en Historial**), estado persistente vinculado al `username`, kill switch `STOCKAGENT_UI_BUSCADOR_PEDIDOS_OPERADOR` y alternancia limpia con las dos tarjetas. — Archivo(s): `src/ui/components/operador_order_search.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/ui/components/operador_order_search.py`
- [x] **T-05** `[RF-01, RF-05, RF-08, RF-10, RF-11]` Integrar el buscador encima de las dos tarjetas en `src/ui/components/panels.py` (ajustando `altura_tarjetas_actividad_desktop` para `operador`), refrescar resultados activos en `src/ui/dashboard_presenter.py`, aceptar `termino_inicial: str = ""` retrocompatible en `mostrar_historial_pedidos` (`src/ui/dialogs/historial_vista.py`, `src/ui/controllers/dialog_coordinator.py`) y agregar ficha en `src/ui/help/catalog_entries.py`. — Archivo(s): `src/ui/components/panels.py`, `src/ui/dashboard_presenter.py`, `src/ui/dialogs/historial_vista.py`, `src/ui/controllers/dialog_coordinator.py`, `src/ui/help/catalog_entries.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/ui`

## Fase D · Pruebas Automatizadas

- [x] **T-06** `[RF-01..RF-12]` Escribir suite integral `tests/test_operador_order_search.py` cubriendo los 10 escenarios Given/When/Then: dominio puro, fechas `DD/MM/AAAA`, escape `%`/`_`/`\`, alcance `Todos` vs `Turno actual`, límite 50 + total real, acciones rápidas y restricciones `ANULADO`, refresco conservando búsqueda, `mostrar_historial_pedidos(termino_inicial=...)`, SoD de los 6 roles, aislamiento Prod/QA, reinicio al cambiar usuario y kill switch `=0`. — Archivo(s): `tests/test_operador_order_search.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_operador_order_search.py -v -p no:cacheprovider`

## Fase E · Refactorización Modular, Documentación y Cierre de Calidad

- [x] **T-07** Pase obligatorio de refactorización modular (SRP / composición pura): revisar todos los archivos nuevos y modificados, verificar tamaños cohesivos (`< 300` líneas), ausencia de ciclos y preservación de contratos públicos.
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_operador_order_search.py tests/test_sdd_governance.py -q -p no:cacheprovider`
- [x] **T-08** Actualizar documentación operativa: `README.md`, `Documentacion/procedimientos/rol_operador.py`, regenerar `Documentacion/Manual_Operador.pdf` y verificar `.\.venv\Scripts\python.exe -m compileall -q Documentacion`.
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q Documentacion` y verificación de `Documentacion/Manual_Operador.pdf` generado.
- [x] **T-09** Ejecutar puertas de CI completas: `ruff check src tests`, `compileall -q src tests` y `pytest tests/ -q -p no:cacheprovider`.
  - **Verificación:** 0 errores en lint, compilación y suite completa.
- [x] **T-10** Ejecutar auditoría final `sdd-verify`, marcar `spec.md` como `Implemented`, `plan.md` y `tasks.md` como `Completed`, actualizar `specs/features/README.md` y `MEMORY.md`.
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sdd_governance.py -q -p no:cacheprovider`

---

## Registro de Desviaciones o Notas de Implementación

- Se utilizó `OrderValidationError` (`src/core/exceptions.py`, `campo="rol"`) en lugar de una clase separada `AuthorizationError` para mantener coherencia con las validaciones SoD vigentes en `src/orders/`.

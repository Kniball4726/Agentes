# Desglose de Tareas: 008 - Backorder 1-Clic en Carga de Pedidos, Inspección RMA y Alineación App Móvil OMS

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Completed` *(Pending | In Progress | Completed)*

---

## Fase A · Pilar 1 — Flujo 1-Clic Armar Disponible + Backorder

- [x] **T-01** `[RF-01, RF-02]` Crear `src/core/order_partial_tx.py` (`planificar_armado_parcial_y_backorder`, `ejecutar_armado_parcial_y_backorder_atomico` con rollback compensatorio y cola de compensación)
- [x] **T-02** `[RF-02]` Integrar acción 1-clic **"Armar disponible + Backorder faltante"** en `src/ui/dialogs/pedidos_crear_modales.py` y `src/ui/dialogs/pedidos_crear.py`

## Fase B · Pilar 2 — Inspección RMA (Vendible vs. Cuarentena / Merma)

- [x] **T-03** `[RF-03]` Agregar migración idempotente `v7 -> v8` en `src/orders/schema.py` (`pedido_devoluciones_rma` + `idx_pedido_devoluciones_rma_pedido`)
- [x] **T-04** `[RF-04]` Crear `src/orders/rma_repo.py` (`RmaRepository`) y componerlo en `src/orders/store.py` y `src/orders/__init__.py`
- [x] **T-05** `[RF-05]` Exponer `POST`/`GET /api/v1/despacho/pedidos/{pedido_id}/rma-inspeccion` con `require_exact_roles` en `src/api/schemas.py` y `src/api/v1/despacho.py`
- [x] **T-06** `[RF-05]` Crear `src/ui/dialogs/dlg_rma_inspeccion.py` (`< 250` líneas) e integrarlo en `src/ui/dialogs/historial_detalle.py`

## Fase C · Pilar 3 — Alineación App Móvil Flutter (`stockagent_mobile/`)

- [x] **T-07** `[RF-06]` Crear `stockagent_mobile/lib/models/oms_models.dart`, actualizar `order_dispatch.dart` (`estadoCiclo`) y crear `lib/services/api_oms_extension.dart` + registro `part` en `api_service.dart`
- [x] **T-08** `[RF-07, RF-08]` Crear `lib/widgets/oms_order_detail_section.dart` y `lib/widgets/oms_alerts_sheet.dart`, integrándolos en `dispatch_tab.dart` y `home_screen.dart`, y añadir `stockagent_mobile/test/oms_models_test.dart`

## Fase D · Pruebas, Refactorización, Documentación y CI

- [x] **T-09** `[RF-01..RF-08]` Crear `tests/test_oms_backorder_rma_mobile.py` (escenarios 1–4 + validación estática de contrato JSON FastAPI <-> Dart) y actualizar `tests/test_orders_db_indexes_migration.py` para `v8`
- [x] **T-10** Pase obligatorio de refactorización modular SRP y verificación de límites `< 300` líneas en `dlg_*.py`
- [x] **T-11** Actualizar `README.md`, `src/README.md`, `MEMORY.md`, `stockagent_mobile/DESACOPLAMIENTO.md` y manuales PDF (`Administrador`, `Operador`, `Despachador`, `Picker`)
- [x] **T-12** Ejecutar CI completo (`ruff`, `compileall`, `pytest`, `test_sdd_governance.py`) y marcar Feature `008` como `Implemented`

---

## Registro de Desviaciones o Notas de Implementación

- En `T-10` se extrajo el helper compartido `_resolver_sm_y_simulacion_comprobante` en `src/ui/dialogs/pedidos_crear_modales.py` y `_encolar_compensacion_rma` en `src/orders/rma_repo.py` para eliminar duplicación.
- El entorno Windows local no dispone del SDK `flutter` instalado en `PATH`/rutas estándar, por lo que `flutter analyze` y `flutter test` quedan listos para ejecutarse al compilar APK con `stockagent_mobile/compilar_apk.bat`; se validaron contratos JSON 1:1 FastAPI <-> Dart vía `tests/test_oms_backorder_rma_mobile.py`.

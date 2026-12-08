# Tasks · Feature 012 · Inteligencia de SLA y Reposición con Backorders

- **Estado:** `Completed`
- **Plan:** [plan.md](./plan.md)

## Lista de Tareas

- [x] **T-01 (`RF-01`):** Actualizar `ESTADOS_ESTANCABLES_SLA` en `src/orders/state_machine.py` y extender `src/orders/order_events_repo.py` (+ `src/orders/store.py`) con `nivel_sla` y `listar_envios_pendientes_estancados`.
- [x] **T-02 (`RF-02`):** Crear `src/alertas_canales.py` e integrar respaldo Telegram + Chat de Equipo y niveles 24h/48h + envíos pendientes en `src/alertas_programadas.py`.
- [x] **T-03 (`RF-03`):** Agregar `obtener_demanda_backorders_por_sku` en `src/orders/backorder_repo.py` (+ `OrderStore`), `enriquecer_analisis_con_backorders` + columna `EN BACKORDER` en `src/stock/replenishment.py` y conexión automática en `src/inventory/manager.py`.
- [x] **T-04 (Tests):** Crear `tests/test_oms_sla_y_reposicion.py` y verificar compatibilidad con `tests/test_stock_manager.py` y tests de alertas.
- [x] **T-05 (Refactor y Verificación):** Revisión modular, lint (`ruff`), `compileall` y auditoría `sdd-verify`.

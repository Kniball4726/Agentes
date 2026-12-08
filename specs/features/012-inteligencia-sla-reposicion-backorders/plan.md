# Plan Técnico · Feature 012 · Inteligencia de SLA y Reposición con Backorders

- **Estado:** `Completed`
- **Spec:** [spec.md](./spec.md)

## 1. Validación contra `specs/constitution.md`

- **SQLite-First:** Sin migraciones de esquema adicionales requeridas; consultas sobre tablas existentes (`pedidos`, `pedido_envios`, `pedido_backorders`) vía `sqlite_connection`.
- **Aislamiento Prod/QA:** Todas las lecturas y publicaciones al Chat de Equipo o Telegram usan `get_data_dir()` o rutas inyectadas explícitamente; nunca se muta `data/` desde tests.
- **Retrocompatibilidad:** Preservar `DEFAULT_SLA_ESTANCADOS_HORAS = 48` (crítico) incorporando `DEFAULT_SLA_ALERTA_TEMPRANA_HORAS = 24`, y mantener exactamente las columnas 1..7 del Excel de `replenishment.py` agregando `EN BACKORDER` en la columna 8 (`H`).

## 2. Arquitectura y Módulos Impactados

1. **SLA sin puntos ciegos y niveles 24h/48h (`RF-01`):**
   - `src/orders/state_machine.py`: Incluir `"parcialmente_despachado"` en `ESTADOS_ESTANCABLES_SLA`.
   - `src/orders/order_events_repo.py` (+ `OrderStore`):
     - Agregar `DEFAULT_SLA_ALERTA_TEMPRANA_HORAS = 24`.
     - En `listar_pedidos_estancados(...)`, adjuntar `nivel_sla` (`"critico"` si `horas_espera >= horas_critico`, `"alerta"` en caso contrario).
     - Agregar `listar_envios_pendientes_estancados(horas_sla=24, limit=100, ahora=None)` para detectar `pedido_envios` en `('pendiente', 'armado')` demorados.
2. **Alertas Multicanal QA-safe (`RF-02`):**
   - `src/alertas_canales.py` (nuevo módulo cohesivo): Respaldo desacoplado hacia Telegram (`enviar_mensaje_telegram`, solo si `activo=True` y credenciales válidas) y Chat de Equipo (`OrderStore.enviar_mensaje_chat`), con manejo seguro de excepciones sin `try/except: pass`.
   - `src/alertas_programadas.py`: Integrar nivel 24h/48h + `envios_pendientes` en `construir_resumen(...)` e invocar respaldo multicanal cuando SMTP no está configurado o falla y hay alertas activas.
3. **Reposición a Fábrica con Demanda de Backorders (`RF-03`):**
   - `src/orders/backorder_repo.py` (+ `OrderStore`): Agregar `obtener_demanda_backorders_por_sku() -> dict[str, int]`.
   - `src/stock/replenishment.py`: Agregar `enriquecer_analisis_con_backorders(analisis, backorders_por_sku, catalogo_extra=None)` y columna 8 (`EN BACKORDER`) en `generar_pedido_sugerido_fabrica_excel`.
   - `src/inventory/manager.py`: En `generar_pedido_sugerido_fabrica(...)`, aceptar `backorders_por_sku: dict[str, int] | None = None` opcional y, si es `None`, cargar automáticamente demanda de `pedidos.sqlite3` del mismo directorio de datos (solo si existe).

## 3. Estrategia de Pruebas

- `tests/test_oms_sla_y_reposicion.py`: Pruebas para `parcialmente_despachado`, `listar_envios_pendientes_estancados`, clasificación `alerta`/`critico`, respaldo multicanal Telegram + Chat Equipo sin SMTP, y cálculo + Excel `EN BACKORDER` preservando columnas 1..7.

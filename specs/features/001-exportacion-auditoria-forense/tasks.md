# Desglose de Tareas: 001 - Exportación Filtrada de Auditoría Forense

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Contrato API:** [`./contracts/api-v1-auditoria-exportar.md`](./contracts/api-v1-auditoria-exportar.md)
- **Estado:** `Completed` *(Pending | In Progress | Completed)*

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Persistencia y Filtros de Repositorio

- [x] **T-01** `[RF-01]` Extender `AuditRepository.listar_auditoria(...)` con los parámetros opcionales retrocompatibles `fecha_desde: str | None = None` y `fecha_hasta: str | None = None`, reutilizando `self._filtro_fechas("created_at", fecha_desde, fecha_hasta)` y respetando `self._connect()` (`sqlite_connection`).
  - **Archivo(s):** `src/orders/audit_repo.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sqlite_closing.py -v` (4 passed)

## Fase B · Servicio de Exportación Forense y API REST v1

- [x] **T-02** `[RF-01, RF-02, RF-03, RF-04, RF-06]` Crear el servicio de dominio `src/orders/audit_exporter.py` (y `src/orders/audit_formatters.py` tras T-07) con:
  - Dataclasses `FiltroAuditoria` y `ResultadoExportacionAuditoria`.
  - `validar_filtros_auditoria(...)` con validación estricta `YYYY-MM-DD`, rango coherente, `formato in {"csv", "json"}` y `1 <= limite <= 10_000` lanzando `OrderValidationError`.
  - `exportar_auditoria_forense(...)` con detección exacta de `truncado` (`limite + 1`), serialización CSV UTF-8 BOM sanitizada con `sanitizar_fila_excel`, serialización JSON con metadatos y `sha256_eventos`, y registro posterior de `EXPORTAR_AUDITORIA`.
  - `guardar_exportacion_auditoria_local(...)` confinado a `get_data_dir() / "auditoria_exports"` (nunca `data/informes/`).
  - **Archivo(s):** `src/orders/audit_exporter.py`, `src/orders/audit_formatters.py`, `src/orders/__init__.py`
  - **Verificación:** Importación limpia y tests unitarios de dominio (`T-06`).

- [x] **T-03** `[RF-01, RF-02, RF-03, RF-04, RF-05, RF-06]` Implementar el router `src/api/v1/auditoria.py` con `GET /api/v1/auditoria/exportar` protegido por `Depends(require_roles("master"))`, devolviendo `Response` en memoria con `Content-Disposition: attachment`, `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Audit-Total`, `X-Audit-Truncated`, `X-Audit-SHA256`, y mapeo de `OrderValidationError` a HTTP `400`. Registrar `auditoria_router` en `src/api/v1/router.py`.
  - **Archivo(s):** `src/api/v1/auditoria.py`, `src/api/v1/router.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_audit_export.py tests/test_api_v1.py -v`

## Fase C · Interfaz Visual Consola Master (Flet)

- [x] **T-04** `[RF-05, RF-07]` Crear el helper cohesivo `src/ui/dialogs/auditoria_export_actions.py` para construir los controles de filtro de fecha (`Desde` / `Hasta`), los botones **Exportar CSV** / **Exportar JSON** y el handler con revalidación `interfaz.exigir_roles("master")` y feedback visual de éxito/error.
  - **Archivo(s):** `src/ui/dialogs/auditoria_export_actions.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/ui/dialogs/auditoria_export_actions.py`

- [x] **T-05** `[RF-07]` Integrar los filtros `Desde`/`Hasta` y los botones de exportación en `mostrar_registro_auditoria(...)` dentro de `src/ui/dialogs/analytics_auditoria_notif.py`, verificando que el archivo se mantenga estrictamente `< 300` líneas (`258` líneas).
  - **Archivo(s):** `src/ui/dialogs/analytics_auditoria_notif.py`
  - **Verificación:** Conteo de líneas `258 < 300` y `.\.venv\Scripts\python.exe -m ruff check src/ui/dialogs/analytics_auditoria_notif.py`

## Fase D · Pruebas Automatizadas

- [x] **T-06** `[RF-01, RF-02, RF-03, RF-04, RF-05, RF-06, RF-07]` Crear la suite hermética `tests/test_audit_export.py` (usando `tmp_path`, sin tocar `data/`) cubriendo los 6 escenarios de `spec.md`.
  - **Archivo(s):** `tests/test_audit_export.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_audit_export.py -v -p no:cacheprovider` (7 passed)

## Fase E · Refactorización Modular, Documentación SOP y Cierre de Calidad

- [x] **T-07** Revisar y refactorizar todo el código nuevo y modificado aplicando modularidad estricta (SRP / composición pura): extraída serialización pura CSV/JSON y cálculo SHA-256 a `src/orders/audit_formatters.py` (78 líneas), consolidado `_notificar_si_posible` en `src/ui/dialogs/auditoria_export_actions.py` (121 líneas) y mantenido `analytics_auditoria_notif.py` en `258` líneas (`< 300`).
  - **Archivo(s):** `src/orders/audit_formatters.py`, `src/orders/audit_exporter.py`, `src/api/v1/auditoria.py`, `src/ui/dialogs/auditoria_export_actions.py`, `src/ui/dialogs/analytics_auditoria_notif.py`
  - **Verificación:** `ruff check src tests` (0 errores) y `pytest tests/test_audit_export.py` (7 passed).

- [x] **T-08** `[RF-07]` Actualizar la documentación operativa del rol Master describiendo los filtros de fecha y exportación CSV/JSON con sanitización y trazabilidad `EXPORTAR_AUDITORIA`.
  - **Archivo(s):** `README.md`, `Documentacion/procedimientos/rol_master.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q Documentacion` (exit 0)

- [x] **T-09** Ejecutar todas las puertas de CI de Python en verde:
  - `.\.venv\Scripts\python.exe -m ruff check src tests` (All checks passed!)
  - `.\.venv\Scripts\python.exe -m compileall -q src tests` (exit 0)
  - `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider` (`687 passed, 23 subtests passed, 0 failed`)

- [x] **T-10** Ejecutar la auditoría final **`sdd-verify`** (matriz 1:1 `RF-01..RF-07` <-> código <-> tests <-> `specs/constitution.md`) y actualizar estados a `Implemented` / `Completed` en `spec.md`, `plan.md`, `tasks.md` y `specs/features/README.md`.

---

## Registro de Desviaciones o Notas de Implementación

- **Excepción nativa del dominio:** En lugar de crear una clase genérica `ValidationError`, se reutilizó la excepción tipada existente `OrderValidationError` (`src/core/exceptions.py`), manteniendo consistencia con el dominio `src/orders/`.
- **Extracción modular (T-07):** Durante el pase de refactorización modular se separó la serialización pura (CSV UTF-8 BOM, JSON con metadatos y huella SHA-256) en `src/orders/audit_formatters.py` (78 líneas), manteniendo 100% de las exportaciones públicas en `src/orders/__init__.py`.

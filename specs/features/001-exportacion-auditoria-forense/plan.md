# Plan Técnico: 001 - Exportación Filtrada de Auditoría Forense

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed` *(Draft | Approved | In Progress | Completed)*
- **Fecha:** `2026-12-04`
- **ADRs relacionados:** `Ninguno (100% alineado con specs/constitution.md sin excepciones)`
- **Contratos asociados:** [`./contracts/api-v1-auditoria-exportar.md`](./contracts/api-v1-auditoria-exportar.md)

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** Reutiliza `self._connect()` (`sqlite_connection` con cierre determinista y WAL) dentro de `AuditRepository`. **No requiere migración de esquema** porque `logs_auditoria` y sus índices (`idx_logs_auditoria_accion`, `idx_logs_auditoria_usuario`, `idx_logs_auditoria_created`) ya existen en `ORDERS_SCHEMA_VERSION = 4` (`src/orders/schema.py`).
- [x] **Principio II (IAM / SoD / Seguridad):** Exige `Depends(require_roles("master"))` en el endpoint FastAPI y `interfaz.exigir_roles("master")` en la UI Flet. Sanitiza todas las celdas CSV con `sanitizar_fila_excel()` (`src/core/sanitize_utils.py`). La API sirve el archivo en memoria con `Cache-Control: no-store` y `X-Content-Type-Options: nosniff`; las exportaciones locales de escritorio se guardan en `get_data_dir() / "auditoria_exports"` (fuera de `_directorios_documentos_permitidos` de `src/api/v1/documentos.py`) para impedir que otros roles accedan por `/api/v1/documentos`.
- [x] **Principio III (Composición Pura):** Mantiene el grafo acíclico. Agrega un módulo de dominio cohesivo `src/orders/audit_exporter.py` sin engordar `OrderStore` ni `analytics_auditoria_notif.py` (que permanece < 300 líneas). Usa `ValidationError` de `src/core/exceptions.py` para errores de parámetros.
- [x] **Principio IV (Aislamiento Prod/QA):** Resuelve el directorio de exportación local únicamente mediante `get_data_dir()` (`src/core/environment.py`) y la base de auditoría desde el `OrderStore` inyectado del ambiente activo (`data/` vs. `data_qa/`).
- [x] **Principio V (Offline / PWA / Flutter):** Fuera de alcance móvil (`stockagent_mobile/` no se modifica). Los controles Flet respetan los tokens del tema y diseño responsive existentes.
- [x] **Principio VI (Calidad y SOP):** Define cobertura automatizada para los 6 escenarios de `spec.md`, trazabilidad forense (`EXPORTAR_AUDITORIA`) y actualización de `README.md` y `Documentacion/procedimientos/rol_master.py`.

---

## 2. Resumen de Diseño Técnico

La solución se organiza en cuatro capas desacopladas respetando la arquitectura modular actual:

1. **Extensión retrocompatible de `AuditRepository` (`src/orders/audit_repo.py`):**
   - Extender `listar_auditoria(...)` con parámetros opcionales `fecha_desde: str | None = None` y `fecha_hasta: str | None = None`, reutilizando `self._filtro_fechas("created_at", fecha_desde, fecha_hasta)`.
   - Al mantenerse los argumentos previos con sus valores por defecto, `OrderStore.listar_auditoria` (delegado vía `DelegadoAtributo`) preserva 100% la retrocompatibilidad sin cambios en firmas existentes.
2. **Servicio puro de exportación forense (`src/orders/audit_exporter.py`):**
   - Dataclasses inmutables `FiltroAuditoria` y `ResultadoExportacionAuditoria` (`contenido: bytes`, `formato`, `nombre_archivo`, `media_type`, `total_registros`, `truncado`, `sha256_eventos`).
   - Validador `validar_filtros_auditoria(...)` que verifica formato ISO estricto `YYYY-MM-DD` (con `datetime.strptime`), coherencia `fecha_desde <= fecha_hasta`, formato en `{"csv", "json"}` y `1 <= limite <= 10_000`, lanzando `ValidationError` tipado (`src/core/exceptions.py`).
   - Función `exportar_auditoria_forense(order_store, *, exportado_por, formato, fecha_desde, fecha_hasta, usuario, accion, texto, limite, registrar_evento=True)`:
     - Consulta `order_store.listar_auditoria(limit=limite + 1, ...)` para determinar `truncado = len(filas) > limite` y recorta a `filas[:limite]`.
     - Calcula `sha256_eventos` sobre la serialización JSON canónica (`sort_keys=True`, `separators=(",", ":")`) de la lista de eventos.
     - Serializa en **CSV** (UTF-8 con BOM `\ufeff`, `csv.writer`, `sanitizar_fila_excel` en cada fila) o en **JSON** (UTF-8 con bloque de metadatos + `eventos`).
     - Registra `order_store.registrar_auditoria(exportado_por, "EXPORTAR_AUDITORIA", detalle_resumen)` **después** de construir el snapshot para evitar autorreferencia circular.
   - Helper `guardar_exportacion_auditoria_local(resultado, data_dir=None) -> Path` que escribe de forma atómica en `get_data_dir() / "auditoria_exports"` (nunca en `data/informes/`).
3. **Endpoint REST v1 exclusivo Master (`src/api/v1/auditoria.py` + `src/api/v1/router.py`):**
   - Nuevo router `APIRouter(prefix="/auditoria", tags=["Auditoría"])` montado en `api_v1_router`.
   - `GET /api/v1/auditoria/exportar` protegido con `Depends(require_roles("master"))`, usando `Depends(get_order_store)`.
   - Devuelve `Response(content=..., media_type=..., headers={"Content-Disposition": ..., "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "X-Audit-Total": ..., "X-Audit-Truncated": ..., "X-Audit-SHA256": ...})`.
   - Convierte `ValidationError` en `HTTPException(status_code=400, detail=...)`.
4. **Controles UI en Consola Master (`src/ui/dialogs/analytics_auditoria_notif.py` + `src/ui/dialogs/auditoria_export_actions.py`):**
   - Extraer la lógica de construcción de botones de exportación y manejo de descarga/guardado en `src/ui/dialogs/auditoria_export_actions.py` para mantener `analytics_auditoria_notif.py` por debajo del objetivo `< 300` líneas.
   - Agregar en `mostrar_registro_auditoria(...)` campos opcionales `Desde` / `Hasta` (`AAAA-MM-DD`) y botones `Exportar CSV` y `Exportar JSON`, manteniendo la guarda inicial `if not interfaz.exigir_roles("master"): return`.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Persistencia / Repos | `src/orders/audit_repo.py` | Modificar | Agregar `fecha_desde`/`fecha_hasta` a `listar_auditoria` (`RF-01`) |
| Dominio Exportación | `src/orders/audit_exporter.py` | Nuevo | Validación (`RF-02`), CSV sanitizado (`RF-03`), JSON+SHA-256 (`RF-04`), trazabilidad `EXPORTAR_AUDITORIA` (`RF-06`), guardado local aislado (`RF-05`) |
| Exportaciones paquete | `src/orders/__init__.py` | Modificar | Re-exportar `exportar_auditoria_forense`, `ResultadoExportacionAuditoria` |
| API REST v1 | `src/api/v1/auditoria.py` | Nuevo | Endpoint `GET /api/v1/auditoria/exportar` con `require_roles("master")` (`RF-01..RF-06`) |
| Router API v1 | `src/api/v1/router.py` | Modificar | Registrar `auditoria_router` en `api_v1_router` (`RF-05`) |
| UI Flet (Master) | `src/ui/dialogs/auditoria_export_actions.py` | Nuevo | Helpers de exportación CSV/JSON y feedback visual en UI Master (`RF-07`) |
| UI Flet (Master) | `src/ui/dialogs/analytics_auditoria_notif.py` | Modificar | Filtros `Desde`/`Hasta` y botones de exportación en `mostrar_registro_auditoria` manteniendo `< 300` líneas (`RF-07`) |
| Documentación SOP | `README.md`, `Documentacion/procedimientos/rol_master.py` | Modificar | Documentar exportación filtrada CSV/JSON en consola Master |
| Pruebas | `tests/test_audit_export.py` | Nuevo | Pruebas unitarias, integración API v1, SoD 6 roles, CSV anti-fórmulas, SHA-256, QA isolation y UI (`RF-01..RF-07`) |

---

## 4. Modelo de Datos y Migraciones SQLite

**Sin cambios en esquemas SQLite (`ORDERS_SCHEMA_VERSION = 4` sin alteraciones).**

- Tabla consultada: `logs_auditoria(id, usuario, accion, detalle, created_at)` en `pedidos.sqlite3`.
- Índices existentes aprovechados:
  - `idx_logs_auditoria_accion ON logs_auditoria(accion, id DESC)`
  - `idx_logs_auditoria_usuario ON logs_auditoria(usuario, id DESC)`
  - `idx_logs_auditoria_created ON logs_auditoria(created_at DESC)`
- Nota de consulta: para `filtro_usuario` insensible a mayúsculas/minúsculas en SQLite, `LIKE` ya es case-insensitive para ASCII; para rangos de fecha se usa `self._filtro_fechas("created_at", fecha_desde, fecha_hasta)` consistente con el resto de `AuditRepository`.

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

El contrato HTTP detallado está en [`./contracts/api-v1-auditoria-exportar.md`](./contracts/api-v1-auditoria-exportar.md). Resumen:

- **Endpoint:** `GET /api/v1/auditoria/exportar`
- **Query params:** `formato` (`csv` | `json`, default `csv`), `fecha_desde` (`YYYY-MM-DD`), `fecha_hasta` (`YYYY-MM-DD`), `usuario`, `accion`, `texto`, `limite` (`1..10000`, default `1000`).
- **Códigos de error (`src/core/exceptions.py` -> HTTP):**
  - `ValidationError` (`code="VALIDATION_ERROR"`, `status_code=400`) -> HTTP `400 Bad Request`
  - Sin credenciales -> HTTP `401 Unauthorized`
  - Rol distinto de `master` -> HTTP `403 Forbidden`
- **Evento de auditoría generado (`RF-06`):**
  - `accion = "EXPORTAR_AUDITORIA"`
  - `usuario = exportado_por` (username del usuario Master o `api:<client_name>`)
  - `detalle = "Exportación forense <CSV|JSON> (<N> registros, truncado=<si|no>, filtros: ...)"`

---

## 6. Seguridad, Concurrencia y Resiliencia

- **Control de acceso (SoD):**
  - En API: `Depends(require_roles("master"))` valida en el servidor tanto sesiones Bearer/`X-Auth-Token` como `X-API-Key`. Ningún rol operativo ni `administrador` puede pasar.
  - En UI: `mostrar_registro_auditoria` ya ejecuta `if not interfaz.exigir_roles("master"): return`, y el botón/handler de exportación revalida el rol antes de ejecutar.
  - En disco: `guardar_exportacion_auditoria_local` confina la salida a `get_data_dir() / "auditoria_exports"` usando nombres generados por el servidor (`auditoria_forense_YYYYMMDD_HHMMSS.<ext>`), sin interpolar input de usuario ni escribir en `data/informes/` (evitando exposición por `src/api/v1/documentos.py`).
- **Anti-inyección y anti-DoS:**
  - `sanitizar_fila_excel` neutraliza payloads `=`, `+`, `-`, `@`, `\t`, `\r` en CSV.
  - Tope estricto `MAX_LIMITE_EXPORTACION = 10_000` evita respuestas gigantes en memoria.
  - Cabecera `Content-Disposition` construida solo con timestamp del servidor y extensión validada (`csv`/`json`).
- **Concurrencia:** Lectura SQLite en modo WAL (no bloquea escrituras operativas concurrentes de pedidos/stock) y registro final de `EXPORTAR_AUDITORIA` en su propia transacción corta.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo de test objetivo |
| :--- | :--- | :--- |
| Escenario 1 (`RF-01`, `RF-03`, `RF-05`, `RF-06`) — CSV filtrado + anti-fórmulas + auditoría | Unitario + Integración FastAPI | `tests/test_audit_export.py` |
| Escenario 2 (`RF-01`, `RF-04`, `RF-06`) — JSON con metadatos, `truncado=true` y SHA-256 | Unitario + Integración FastAPI | `tests/test_audit_export.py` |
| Escenario 3 (`RF-05`) — Bloqueo 401 sin token y 403 para `administrador`, `operador`, `picker`, `despachador`, `consulta` | Seguridad / SoD | `tests/test_audit_export.py` |
| Escenario 4 (`RF-02`) — Fechas inválidas, rango invertido, formato no permitido, límite fuera de rango | Validación | `tests/test_audit_export.py` |
| Escenario 5 (`RF-01`, `RF-03`, `RF-04`, `RF-06`) — Resultado vacío (0 registros) | Caso borde | `tests/test_audit_export.py` |
| Escenario 6 (`RF-05`, `RF-07`) — Aislamiento Prod vs. QA y exclusión de `data/informes/` + UI Master | Aislamiento + UI | `tests/test_audit_export.py` |
| Regresión cierre SQLite y arquitectura | Regresión | `tests/test_sqlite_closing.py`, `tests/test_api_v1.py`, suite completa |

**Comandos de verificación requeridos:**
- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests`
- `.\.venv\Scripts\python.exe -m pytest tests/test_audit_export.py -v`
- `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`

---

## 8. Riesgos y Plan de Rollback

- **Riesgo 1 — Fuga accidental de auditoría hacia otros roles:** Mitigado evitando escribir en `data/informes/` y sirviendo descargas API en memoria bajo `require_roles("master")` + `Cache-Control: no-store`.
- **Riesgo 2 — Superar el umbral de 300 líneas en `analytics_auditoria_notif.py`:** Mitigado extrayendo helpers UI a `src/ui/dialogs/auditoria_export_actions.py`.
- **Riesgo 3 — Uso de `limite` alto bajo carga LAN:** Mitigado con tope duro `10_000`, índices existentes en `logs_auditoria` y `GZipMiddleware` activo en FastAPI.
- **Plan de rollback:** Como no hay cambios de esquema SQLite ni migraciones destructivas, el rollback consiste simplemente en revertir el commit (desmontar `auditoria_router`, eliminar `audit_exporter.py` / `auditoria.py` / `auditoria_export_actions.py` y restaurar `audit_repo.py` y `analytics_auditoria_notif.py`) con riesgo cero sobre datos existentes.

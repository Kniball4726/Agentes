# Plan Técnico: [NNN - Nombre de la Funcionalidad]

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Draft` *(Draft | Approved | In Progress | Completed)*
- **Fecha:** `YYYY-MM-DD`
- **ADRs relacionados:** *(ej. `Ninguno` o `specs/adrs/ADR-0001-...md`)*

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

Marcar cada principio antes de continuar. Si alguno requiere excepción, crear un ADR primero.

- [ ] **Principio I (SQLite-First / Transaccionalidad):** Usa `sqlite_connection`, migración `PRAGMA user_version` idempotente (si aplica) y consistencia con `Productos.xlsx`.
- [ ] **Principio II (IAM / SoD / Seguridad):** Valida roles en servidor, protege rutas/tokens, cifra secretos y sanitiza entradas.
- [ ] **Principio III (Composición Pura):** Respeta módulos acíclicos, contratos `Protocol`, `DelegadoAtributo` y jerarquía `StockAgentError`.
- [ ] **Principio IV (Aislamiento Prod/QA):** Resuelve rutas mediante `src/core/environment.py` y `src/paths.py`.
- [ ] **Principio V (Offline / PWA / Flutter):** Mantiene TOFU/HTTPS, almacenamiento seguro, colas FIFO y diseño responsive WCAG AA (si aplica).
- [ ] **Principio VI (Calidad y SOP):** Define tests automatizados, auditoría forense y actualización documental (si aplica).

---

## 2. Resumen de Diseño Técnico

> Explicar la solución arquitectónica elegida y por qué encaja con la estructura modular existente de StockAgent.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Core / Excepciones | `src/core/...` | *(Nuevo / Modificar)* | `RF-XX` |
| Persistencia / Repos | `src/products/...` / `src/orders/...` / `src/auth/...` | | |
| Inventario / Stock | `src/inventory/...` / `src/stock/...` | | |
| API REST v1 | `src/api/v1/...`, `src/api/schemas.py` | | |
| UI Flet / PWA | `src/ui/...`, `assets/...` | | |
| Móvil Flutter | `stockagent_mobile/lib/...` | | |
| Documentación SOP | `README.md`, `Documentacion/procedimientos/...` | | |
| Pruebas | `tests/test_...py` | | |

---

## 4. Modelo de Datos y Migraciones SQLite

> Si no hay cambios de esquema, indicar **"Sin cambios en esquemas SQLite"**.

- **Base afectada:** `productos.sqlite3` | `pedidos.sqlite3` | `usuarios.sqlite3`
- **Versión `PRAGMA user_version`:** `vX -> vY`
- **Tablas / Columnas / Índices / Vistas:** ...
- **Idempotencia y compatibilidad hacia atrás:** ...

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

> Detallar nuevos endpoints `/api/v1/...`, esquemas Pydantic, métodos en `protocols.py`, eventos de auditoría o contratos con `stockagent_mobile`. Para contratos extensos, ubicar archivos dedicados en `./contracts/`.

- **Endpoints / Métodos:** ...
- **Códigos de error (`StockAgentError`):** ...
- **Eventos de auditoría:** ...

---

## 6. Seguridad, Concurrencia y Resiliencia

- **Control de acceso (SoD):** Cómo se verifica el rol tanto en UI como en backend/API.
- **Concurrencia / Idempotencia:** Locks, transacciones `BEGIN IMMEDIATE`, prevención de condiciones de carrera.
- **Manejo de errores y modo offline:** Comportamiento ante fallos de red o entradas inválidas.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo de test objetivo |
| :--- | :--- | :--- |
| Escenario 1 (`RF-01`) | Unitario / Integración | `tests/test_...py` |
| Escenario 2 (`SoD`) | Seguridad / Permisos | `tests/test_...py` |
| Escenario 3 (`Borde`) | Regresión / Concurrencia | `tests/test_...py` |

**Comandos de verificación requeridos:**
- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests`
- `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`
- *(Opcional si aplica PWA)* `npx --yes -p typescript tsc --noEmit -p tsconfig.json` y `tsconfig.sw.json`
- *(Opcional si aplica Flutter)* `flutter analyze --no-fatal-infos --no-fatal-warnings` y `flutter test`

---

## 8. Riesgos y Plan de Rollback

- **Riesgos identificados y mitigación:** ...
- **Plan de rollback:** Cómo revertir sin pérdida de datos ni corrupción de inventario.

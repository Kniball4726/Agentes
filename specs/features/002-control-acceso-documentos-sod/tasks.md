# Desglose de Tareas: 002 - Control Granular de Acceso por Rol (SoD) y Aislamiento de Ambiente en Documentos

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Contrato HTTP:** [`./contracts/api-v1-documentos-acl.md`](./contracts/api-v1-documentos-acl.md)
- **Estado:** `Completed` *(Pending | In Progress | Completed)*

---

## Fase A · Motor de Política ACL y Aislamiento de Ambiente

- [x] **T-01** `[RF-01, RF-04, RF-05, RF-06]` Crear `src/api/v1/documentos_acl.py` con clasificación determinista de documentos, matriz SoD por rol (*fail-closed*), resolución de directorios por ambiente activo (`directorios_documentos_por_ambiente`) y helper `exigir_acceso_documento_por_rol` con logging de denegaciones.
  - **Archivo(s):** `src/api/v1/documentos_acl.py` (200 líneas)
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/api/v1/documentos_acl.py`

## Fase B · Integración en Endpoints Documentales y Tokens `?dt=`

- [x] **T-02** `[RF-02, RF-04, RF-05, RF-06]` Integrar `documentos_acl` en `src/api/v1/documentos.py`: agregar `"auditoria_exports"` a `PARTES_PROHIBIDAS`, delegar `_directorios_documentos_permitidos` al ambiente activo, validar `exigir_acceso_documento_por_rol` en `ver_documento` y añadir `X-Content-Type-Options: nosniff`.
  - **Archivo(s):** `src/api/v1/documentos.py` (189 líneas)
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/api/v1/documentos.py`

- [x] **T-03** `[RF-03, RF-04, RF-05, RF-06]` Integrar `exigir_acceso_documento_por_rol` (evaluado antes de comprobar existencia en disco en `_serve_doc_pdf`) y `X-Content-Type-Options: nosniff` en `/documentacion/*`, `/docs/*`, `/descargas/informes/*` y `/api/v1/informes/descargar/*` dentro de `src/server_app/protected_docs_routes.py`.
  - **Archivo(s):** `src/server_app/protected_docs_routes.py` (166 líneas)
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/server_app/protected_docs_routes.py`

- [x] **T-04** `[RF-07]` Actualizar `validar_token_documento` en `src/api/tokens.py` para sincronizar `role`, `username`, `nombre` y `email` vigentes desde SQLite al validar un token `?dt=`.
  - **Archivo(s):** `src/api/tokens.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/api/tokens.py`

## Fase C · Pruebas Automatizadas Herméticas

- [x] **T-05** `[RF-01..RF-07]` Crear `tests/test_documentos_acl_sod.py` cubriendo los 5 escenarios de `spec.md` y hermetizar `tests/test_documentos_visor.py` para usar `tmpdir` + `STOCKAGENT_ENV=production` sin tocar `data/`.
  - **Archivo(s):** `tests/test_documentos_acl_sod.py`, `tests/test_documentos_visor.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_documentos_visor.py tests/test_documentos_acl_sod.py -v -p no:cacheprovider` (16 passed)

## Fase D · Refactorización Modular, Documentación y Cierre de Calidad

- [x] **T-06** Pase obligatorio de refactorización modular anti-monolito: lógica ACL centralizada en `documentos_acl.py` (`200` líneas, pura y sin ciclos), `documentos.py` reducido de `203` a `189` líneas, `protected_docs_routes.py` en `166` líneas y contratos públicos preservados.
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src tests`

- [x] **T-07** Actualizar documentación (`README.md` y `src/README.md`) reflejando la política granular de acceso documental por rol (SoD) y el aislamiento Prod/QA.

- [x] **T-08** Ejecutar todas las puertas de CI de Python (`ruff check src tests` -> All checks passed; `compileall -q src tests` -> Exit 0; `pytest tests/ -q -p no:cacheprovider` -> `693 passed, 23 subtests passed, 0 failed`).

- [x] **T-09** Ejecutar auditoría final **`sdd-verify`** y cerrar estados a `Implemented` / `Completed` en `spec.md`, `plan.md`, `tasks.md`, `specs/features/README.md` y `MEMORY.md`.

---

## Registro de Desviaciones o Notas de Implementación

- **Hermetización de `tests/test_documentos_visor.py`:** Al activar el aislamiento estricto Prod vs. QA (`RF-05`), se descubrió que el test preexistente `tests/test_documentos_visor.py` escribía directamente en la carpeta real `data/informes/` del workspace mientras `.env_active` estaba en `qa`. Se hermetizó usando `TemporaryDirectory` + `STOCKAGENT_ENV=production` en cumplimiento del Principio IV de `specs/constitution.md`.
- **Prevención de enumeración en `/documentacion/*`:** En `_serve_doc_pdf` se colocó `exigir_acceso_documento_por_rol` antes de la comprobación `archivo_pdf.is_file()` para devolver `403` sin revelar si existe un manual restringido.

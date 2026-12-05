# Desglose de Tareas: 003 - Auditoría Forense Persistente de Denegaciones Documentales

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Completed` *(Pending | In Progress | Completed)*

---

## Fase A · Contrato Protocol y Registro Resiliente

- [x] **T-01** `[RF-01, RF-03]` Agregar `AuditRecorderProtocol`, `ACCION_ACCESO_DOCUMENTO_DENEGADO` y registro forense resiliente (`_registrar_denegacion_auditoria`) en `src/api/v1/documentos_acl.py`.
- [x] **T-02** `[RF-04]` Agregar `resolver_order_store_opcional(request)` en `src/api/deps.py` respetando `dependency_overrides` y evitando abrir `data/pedidos.sqlite3` en tests parciales aislados.

## Fase B · Integración en Rutas Documentales

- [x] **T-03** `[RF-02]` Conectar `resolver_order_store_opcional(request)` en `src/api/v1/documentos.py` y `src/server_app/protected_docs_routes.py`.

## Fase C · Pruebas E2E, Refactorización Modular y Verificación

- [x] **T-04** `[RF-01..RF-05]` Crear `tests/test_auditoria_denegaciones_docs.py` validando Escenarios 1 a 4 y exportación forense vía `GET /api/v1/auditoria/exportar?accion=ACCESO_DOCUMENTO_DENEGADO`.
- [x] **T-05** Pase de refactorización modular anti-monolito sobre los archivos modificados (`documentos_acl.py`, `deps.py`, `documentos.py`, `protected_docs_routes.py`).
- [x] **T-06** Ejecutar puertas de CI (`ruff`, `compileall`, `pytest`) y auditoría `sdd-verify`, cerrando estados a `Implemented` / `Completed`.

---

## Registro de Desviaciones o Notas de Implementación

- *(Sin desviaciones)*

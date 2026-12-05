# Plan Técnico: 003 - Auditoría Forense Persistente de Denegaciones Documentales

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed` *(Draft | Approved | In Progress | Completed)*
- **Fecha:** `2026-12-04`
- **ADRs relacionados:** `Ninguno (extensión natural de features 001 y 002 bajo specs/constitution.md)`

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** Reutiliza `OrderStore.registrar_auditoria` (`sqlite_connection` + WAL) sin cambios de esquema (`ORDERS_SCHEMA_VERSION = 4` ya indexa `logs_auditoria(accion, id DESC)`).
- [x] **Principio II (IAM / SoD / Seguridad):** Fail-closed ante errores de auditoría, sin exponer rutas absolutas del servidor en el detalle del log, y consulta/exportación restringida a `master`.
- [x] **Principio III (Composición Pura):** Inyección vía `Protocol` (`AuditRecorderProtocol`) en `src/api/v1/documentos_acl.py` evitando dependencia circular hacia `OrderStore`.
- [x] **Principio IV (Aislamiento Prod/QA):** `resolver_order_store_opcional(request)` respeta `dependency_overrides` y evita abrir `data/pedidos.sqlite3` en tests parciales que solo inyectan `get_user_store`.
- [x] **Principio V (Offline / PWA / Flutter):** Sin impacto móvil/PWA.
- [x] **Principio VI (Calidad y SOP):** Suite hermética `tests/test_auditoria_denegaciones_docs.py` validando la integración de punta a punta `002 -> logs_auditoria -> 001`.

---

## 2. Impacto por Capa y Archivos

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Política ACL | `src/api/v1/documentos_acl.py` | Modificar | Agregar `AuditRecorderProtocol`, `ACCION_ACCESO_DOCUMENTO_DENEGADO` y registro resiliente en `exigir_acceso_documento_por_rol` (`RF-01`, `RF-03`) |
| Dependencias API | `src/api/deps.py` | Modificar | Agregar `resolver_order_store_opcional(request)` segura para Prod/QA y tests parciales (`RF-04`) |
| API Documentos | `src/api/v1/documentos.py` | Modificar | Pasar `order_store=resolver_order_store_opcional(request)` en `ver_documento` (`RF-02`) |
| Rutas Protegidas | `src/server_app/protected_docs_routes.py` | Modificar | Pasar `order_store=resolver_order_store_opcional(request)` en `_serve_doc_pdf` y `_serve_informe_descarga` (`RF-02`) |
| Pruebas | `tests/test_auditoria_denegaciones_docs.py` | Nuevo | Cubrir Escenarios 1 a 4 e integración E2E con `/api/v1/auditoria/exportar` (`RF-01..RF-05`) |

# Plan Técnico: 002 - Control Granular de Acceso por Rol (SoD) y Aislamiento de Ambiente en Documentos

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed` *(Draft | Approved | In Progress | Completed)*
- **Fecha:** `2026-12-04`
- **ADRs relacionados:** `Ninguno (100% alineado con Principios II, III y IV de specs/constitution.md)`
- **Contratos asociados:** [`./contracts/api-v1-documentos-acl.md`](./contracts/api-v1-documentos-acl.md)

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** Sin cambios de esquema SQLite; la sincronización de rol en `validar_token_documento` usa el `user_store.get_user(uid)` existente con `sqlite_connection`.
- [x] **Principio II (IAM / SoD / Seguridad):** Aplica denegación por defecto (*fail-closed*), separa `master` de documentos operativos, restringe `Manual_Master.pdf` exclusivamente a `master`, bloquea `auditoria_exports` y añade `X-Content-Type-Options: nosniff` + logging de denegaciones.
- [x] **Principio III (Composición Pura):** Extrae el motor puro de clasificación y autorización a un módulo dedicado `src/api/v1/documentos_acl.py` reutilizado por `src/api/v1/documentos.py` y `src/server_app/protected_docs_routes.py`, manteniendo acoplamiento mínimo y grafo acíclico.
- [x] **Principio IV (Aislamiento Prod/QA):** `_directorios_documentos_permitidos` y la validación de rutas consultan `is_qa_environment()` (`src/core/environment.py`) para prohibir explícitamente cruces entre `data/`/`Descuentos/` y `data_qa/`/`Descuentos_QA/`.
- [x] **Principio V (Offline / PWA / Flutter):** Sin ruptura de contratos móviles ni PWA; las rutas mantienen sus URLs y cabeceras `Content-Disposition` / `no-store`.
- [x] **Principio VI (Calidad y SOP):** Suite hermética `tests/test_documentos_acl_sod.py` cubriendo los 6 roles, ambos ambientes, tokens `?dt=` y todas las rutas de descarga + actualización de `README.md`.

---

## 2. Resumen de Diseño Técnico

1. **Motor puro de política ACL (`src/api/v1/documentos_acl.py`):**
   - `directorios_documentos_por_ambiente(app_root: Path, es_qa: bool) -> list[Path]`: retorna únicamente las carpetas del ambiente activo (`data_qa/` + `Descuentos_QA/` en QA; `data/` + `Descuentos/` en Producción) más `Documentacion/`, `Fabrica/` y `StockFisico/`.
   - `es_ruta_de_otro_ambiente(archivo: Path, app_root: Path, *, es_qa: bool) -> bool`: detecta intentos explícitos de cruce Prod <-> QA.
   - `clasificar_documento(archivo: Path, app_root: Path, *, es_qa: bool) -> str`: determina la categoría canónica (`manual_master`, `manual_rol:<rol>`, `manual_general`, `documentacion_comercial`, `pedidos_archivos`, `informes_operativos`, `rotulos_despacho`, `catalogo_maestro_excel`, `fabrica`, `stock_fisico`, `restringido`) evaluando primero recursos prohibidos y cruce de ambiente, luego subárboles específicos (`Rotulos`, `Fabrica`, `StockFisico`, `Productos*.xlsx` en raíz de descuentos, `Documentacion`, `pedidos_archivos`, `informes`).
   - `rol_autorizado_para_documento(role: str, archivo: Path, app_root: Path, *, es_qa: bool) -> tuple[bool, str]`: evalúa la matriz SoD (*fail-closed* para roles desconocidos o categoría `restringido`).
   - `exigir_acceso_documento_por_rol(user: Mapping[str, Any], archivo: Path, app_root: Path, *, es_qa: bool) -> str`: invoca `rol_autorizado_para_documento`, registra `logger.warning(...)` con usuario, rol, categoría y nombre de archivo si se rechaza, y lanza `HTTPException(status_code=403, detail=...)`.
2. **Integración en `src/api/v1/documentos.py`:**
   - Añadir `"auditoria_exports"` a `PARTES_PROHIBIDAS`.
   - Actualizar `_directorios_documentos_permitidos(app_root)` para delegar en `directorios_documentos_por_ambiente(app_root, is_qa_environment())` (preservando la firma `def _directorios_documentos_permitidos(app_root: Path) -> list[Path]`).
   - En `ver_documento(...)`: llamar a `exigir_acceso_documento_por_rol(_user, archivo, Path(application_root()).resolve(), es_qa=is_qa_environment())` y añadir cabecera `"X-Content-Type-Options": "nosniff"`.
3. **Integración en `src/server_app/protected_docs_routes.py`:**
   - En `_serve_doc_pdf`: validar `exigir_acceso_documento_por_rol(_user, archivo_pdf, base_app, es_qa=is_qa_environment())` y agregar `"X-Content-Type-Options": "nosniff"`.
   - En `_serve_informe_descarga`: validar `exigir_acceso_documento_por_rol(_user, archivo_encontrado, base_app, es_qa=is_qa_environment())` y agregar `"X-Content-Type-Options": "nosniff"`.
   - En `_buscar_informe_seguro`: resolver `base_desc = get_descuentos_dir().resolve()` (ya respeta Prod/QA) y garantizar que las búsquedas nunca crucen a la carpeta de descuentos del ambiente inactivo.
4. **Sincronización de rol en `src/api/tokens.py`:**
   - En `validar_token_documento`: cuando `db_user` existe y está activo, actualizar `entry["role"] = db_user.role`, `entry["username"] = db_user.username` antes de devolver `dict(entry)`.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Política ACL Documental | `src/api/v1/documentos_acl.py` | Nuevo | Clasificación, matriz SoD 6 roles y aislamiento Prod/QA (`RF-01..RF-06`) |
| API REST v1 | `src/api/v1/documentos.py` | Modificar | Bloqueo `auditoria_exports`, directorios por ambiente, enforcement ACL y `nosniff` (`RF-02`, `RF-04`, `RF-05`, `RF-06`) |
| Rutas Web Protegidas | `src/server_app/protected_docs_routes.py` | Modificar | Enforcement ACL y `nosniff` en `/documentacion/*` y `/descargas/informes/*` (`RF-03`, `RF-04`, `RF-05`, `RF-06`) |
| Tokens de Documento | `src/api/tokens.py` | Modificar | Sincronizar `role` vigente desde SQLite al validar `?dt=` (`RF-07`) |
| Documentación | `README.md`, `src/README.md` | Modificar | Documentar matriz ACL documental SoD y aislamiento Prod/QA |
| Pruebas | `tests/test_documentos_acl_sod.py` | Nuevo | Cobertura de los 5 escenarios, 6 roles, ambos ambientes, rutas protegidas y `?dt=` (`RF-01..RF-07`) |

---

## 4. Modelo de Datos y Migraciones SQLite

**Sin cambios en esquemas SQLite.**

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

Contrato detallado en [`./contracts/api-v1-documentos-acl.md`](./contracts/api-v1-documentos-acl.md). Resumen:
- Todas las URLs existentes se mantienen retrocompatibles.
- Accesos no autorizados por rol o cruce de ambiente responden **`403 Forbidden`** con mensaje claro (`"Acceso denegado: tu rol '<rol>' no tiene permiso para visualizar documentos de categoría '<categoria>'."` o `"Acceso denegado: carpeta no autorizada para documentos."`).
- Todas las respuestas `200 OK` incluyen `X-Content-Type-Options: nosniff` y `Cache-Control: no-cache, no-store, must-revalidate`.

---

## 6. Seguridad, Concurrencia y Resiliencia

- **Fail-closed:** Cualquier rol desconocido, archivo en carpeta prohibida o archivo fuera del ambiente activo devuelve `403`.
- **Sin fuga de existencia de archivos prohibidos:** Las rutas de otro ambiente o de `PARTES_PROHIBIDAS` fallan con `403` antes de comprobar existencia en disco.
- **Revocación / degradación inmediata en `?dt=`:** `validar_token_documento` refresca el rol desde SQLite en cada petición.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo de test objetivo |
| :--- | :--- | :--- |
| Escenario 1 (`master` y `Manual_Master.pdf`) | Integración FastAPI | `tests/test_documentos_acl_sod.py` |
| Escenario 2 (Matriz operativa 6 roles en `/api/v1/documentos/ver` y `/descargas/informes/`) | Seguridad / SoD | `tests/test_documentos_acl_sod.py` |
| Escenario 3 (Aislamiento Prod vs. QA Sandbox) | Aislamiento | `tests/test_documentos_acl_sod.py` |
| Escenario 4 (`auditoria_exports/`, `Propuesta_Corporativa`, manual ajeno) | Seguridad | `tests/test_documentos_acl_sod.py` |
| Escenario 5 (Degradación de rol en token `?dt=` vigente) | Seguridad / Tokens | `tests/test_documentos_acl_sod.py` |
| Regresión existente | Regresión | `tests/test_security_hardening.py`, `tests/test_audit_export.py`, suite completa |

---

## 8. Riesgos y Plan de Rollback

- **Riesgo:** Algún test heredado podría probar descarga de un informe en `data/informes` usando `master` o probar `data_qa/` sin activar `STOCKAGENT_ENV=qa`. Mitigación: ejecutar la suite completa de 688+ tests y verificar compatibilidad.
- **Plan de rollback:** Revertir el módulo `documentos_acl.py` y las llamadas en `documentos.py`, `protected_docs_routes.py` y `tokens.py` sin impacto sobre bases de datos.

# Especificación Funcional: 003 - Auditoría Forense Persistente de Denegaciones Documentales

- **ID:** `003-auditoria-denegaciones-documentos`
- **Estado:** `Implemented` *(Draft | Approved | Planned | In Progress | Implemented | Superseded)*
- **Autor:** `Equipo StockAgent`
- **Fecha:** `2026-12-04`
- **Módulos / Superficies estimadas:** `Backend Seguridad Documental / Auditoría Forense / API REST v1 / Rutas Web Protegidas`

---

## 1. Resumen y Problema a Resolver

La feature `002-control-acceso-documentos-sod` bloquea con `403 Forbidden` todo acceso documental no autorizado por rol (SoD) o cruce de ambiente y registra una advertencia en el archivo de log del servidor (`stockagent.log`). Sin embargo, esos intentos denegados no quedan persistidos en la bitácora forense estructurada (`logs_auditoria`), por lo que el rol **Master (`Auditoria`)** no puede filtrarlos ni exportarlos en CSV/JSON mediante la feature `001-exportacion-auditoria-forense`.

Esta funcionalidad conecta `002` con `001`: cada denegación SoD o de ambiente en las rutas documentales queda asentada automáticamente como evento inmutable `ACCESO_DOCUMENTO_DENEGADO` en la bitácora forense, listo para inspección y exportación filtrada por el rol `master`.

## 2. Alcance

### Incluido (In Scope)
- Registro automático del evento `ACCESO_DOCUMENTO_DENEGADO` en la bitácora forense ante cualquier rechazo `403 Forbidden` emitido por la política ACL documental en:
  - `/api/v1/documentos/ver`, `/visor`, `/ver/{path}` y alias `/documentos/*`.
  - `/documentacion/{archivo}`, `/docs/{archivo}`.
  - `/descargas/informes/{archivo}`, `/descargas/informe/{archivo}`, `/api/v1/informes/descargar/{archivo}`.
- Detalle estructurado y seguro del evento: rol del solicitante, categoría documental denegada, nombre base del archivo solicitado (sin rutas absolutas del sistema operativo) y ambiente (`production` / `qa`).
- Resiliencia fail-closed: si falla la escritura en la bitácora forense por un problema transitorio de almacenamiento, el servidor **sigue devolviendo `403 Forbidden`** y conserva el registro en el log de texto del servidor.
- Integración verificada de extremo a extremo con `GET /api/v1/auditoria/exportar?accion=ACCESO_DOCUMENTO_DENEGADO` (feature `001`).

### Excluido explícitamente (Out of Scope)
- Cambios de esquema SQLite (reutiliza `logs_auditoria` y su índice `idx_logs_auditoria_accion`).
- Alertas por Telegram o correo electrónico por cada `403`.
- Registro en `logs_auditoria` de errores `401` anónimos (sin usuario autenticado).

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Comportamiento en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | Consulta y exporta los eventos `ACCESO_DOCUMENTO_DENEGADO` desde la consola Master y `/api/v1/auditoria/exportar`; sus propios intentos bloqueados sobre documentos operativos también quedan auditados. | Ningún usuario puede borrar o alterar estos registros. |
| `administrador`, `operador`, `picker`, `despachador`, `consulta` | Cualquier acceso documental denegado (`403`) deja rastro inmutable en `logs_auditoria`; no pueden consultar ni exportar dichos eventos. | Mantiene segregación estricta de auditoría forense exclusiva de `master`. |

---

## 4. Requisitos Funcionales

- **RF-01 (Persistencia de denegaciones SoD):** Cada rechazo `403 Forbidden` emitido por la política ACL documental debe registrar un evento en la bitácora forense con `usuario = <username>`, `accion = "ACCESO_DOCUMENTO_DENEGADO"` y `detalle` incluyendo `rol`, `categoria`, `archivo` (solo nombre base) y `ambiente`.
- **RF-02 (Cobertura unificada de rutas):** El registro forense debe activarse tanto en `/api/v1/documentos/*` (`/documentos/*`) como en `/documentacion/*` y `/descargas/informes/*`.
- **RF-03 (Fail-closed y resiliencia):** Un error al escribir en la bitácora de auditoría jamás debe convertir un `403 Forbidden` en `200 OK` ni en `500 Internal Server Error`; debe registrarse una advertencia en logs y continuar devolviendo `403`.
- **RF-04 (Aislamiento en pruebas y ambientes):** La resolución del almacén de auditoría debe respetar el ambiente activo (`data/` vs. `data_qa/`) y nunca escribir en bases reales del workspace durante pruebas unitarias parciales que no inyecten `OrderStore`.
- **RF-05 (Exportabilidad inmediata vía Feature 001):** Los eventos `ACCESO_DOCUMENTO_DENEGADO` deben poder consultarse y exportarse en CSV y JSON por el rol `master` filtrando por `accion=ACCESO_DOCUMENTO_DENEGADO`.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Denegación SoD persistida y exportada por Master (`RF-01`, `RF-02`, `RF-05`)
- **Dado (Given):** Un usuario `operador` intenta abrir `Documentacion/Manual_Master.pdf` por `/documentacion/Manual_Master.pdf` y `Descuentos/Productos.xlsx` por `/api/v1/documentos/ver`.
- **Cuando (When):** Ambos intentos son rechazados con `403 Forbidden`, y luego `master` invoca `GET /api/v1/auditoria/exportar?formato=json&accion=ACCESO_DOCUMENTO_DENEGADO`.
- **Entonces (Then):**
  - El JSON exportado contiene exactamente 2 eventos `ACCESO_DOCUMENTO_DENEGADO` atribuidos al usuario `operador` con categoría (`manual_master`, `catalogo_maestro_excel`), nombre de archivo y ambiente, sin rutas absolutas del disco.

### Escenario 2: Denegación de `master` sobre documentos operativos también se audita (`RF-01`, `RF-02`)
- **Dado (Given):** El usuario `master` solicita `data/pedidos_archivos/Remito_001.pdf` por `/api/v1/documentos/ver` o `Cierre_Turno.pdf` por `/descargas/informes/Cierre_Turno.pdf`.
- **Cuando (When):** La política SoD responde `403 Forbidden`.
- **Entonces (Then):** Se persiste el evento `ACCESO_DOCUMENTO_DENEGADO` con `usuario="Auditoria"`, `rol=master` y la categoría denegada.

### Escenario 3: Resiliencia fail-closed ante fallo del repositorio de auditoría (`RF-03`)
- **Dado (Given):** El almacén de auditoría lanza un error de base de datos al intentar registrar el evento.
- **Cuando (When):** Un usuario no autorizado intenta acceder a un documento restringido.
- **Entonces (Then):** El servidor sigue respondiendo `403 Forbidden` (no `500` ni `200`) y emite advertencia en logs.

### Escenario 4: Accesos permitidos (`200 OK`) no generan ruido en auditoría (`RF-01`)
- **Dado (Given):** Un usuario `administrador` accede a `Descuentos/Productos.xlsx` (permitido).
- **Cuando (When):** Obtiene `200 OK`.
- **Entonces (Then):** No se registra ningún evento `ACCESO_DOCUMENTO_DENEGADO`.

---

## 6. Criterio de Definición de Hecho (DoD)

- [x] Todos los escenarios de aceptación (1 a 4) verificados con pruebas automatizadas.
- [x] Cumplimiento validado contra `specs/constitution.md`.
- [x] Controles de CI en verde (`ruff check src tests`, `compileall`, `pytest tests/ -q -p no:cacheprovider`).

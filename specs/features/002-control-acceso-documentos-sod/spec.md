# Especificación Funcional: 002 - Control Granular de Acceso por Rol (SoD) y Aislamiento de Ambiente en Documentos

- **ID:** `002-control-acceso-documentos-sod`
- **Estado:** `Implemented` *(Draft | Approved | Planned | In Progress | Implemented | Superseded)*
- **Autor:** `Equipo StockAgent`
- **Fecha:** `2026-12-04`
- **Módulos / Superficies estimadas:** `Backend Seguridad Documental / API REST v1 (/api/v1/documentos) / Rutas Web Protegidas (/documentacion, /descargas/informes) / Tokens efímeros ?dt= / Documentación SOP`

---

## 1. Resumen y Problema a Resolver

Actualmente, los endpoints de visualización y descarga de documentos (`/api/v1/documentos/ver`, `/documentos/ver`, `/documentacion/{archivo}` y `/descargas/informes/{archivo}`) verifican que exista una sesión autenticada o un token efímero `?dt=`, pero **no distinguen permisos por rol (SoD) según la categoría del documento** ni **aíslan las carpetas del ambiente activo (Producción vs. QA Sandbox)**.

Como consecuencia:
- Cualquier usuario autenticado (por ejemplo `consulta`, `picker` o `despachador`) podría solicitar por URL directa manuales privilegiados (`Manual_Master.pdf`), propuestas corporativas, la planilla maestra `Productos.xlsx` o comparativas de stock físico fuera de su competencia.
- El usuario `master` podría acceder vía URL directa a comprobantes operativos de pedidos o stock, debilitando la segregación de funciones (SoD).
- Un servidor operando en ambiente QA Sandbox podría servir documentos de carpetas de Producción (y viceversa) si se conoce la subruta relativa.

Esta funcionalidad implementa un **control granular de acceso documental basado en roles (SoD)** y **confinamiento estricto por ambiente activo** en todas las rutas web y API de visualización y descarga de documentos.

## 2. Alcance

### Incluido (In Scope)
- Clasificación determinista de documentos por categoría según su ubicación y tipo de archivo.
- Enforcement en servidor de una matriz estricta de permisos por rol (6 roles oficiales de StockAgent) en todas las rutas de visualización y descarga:
  - `/api/v1/documentos/ver`, `/api/v1/documentos/visor`, `/api/v1/documentos/ver/{nombre_archivo}` y sus alias directos `/documentos/*`.
  - `/documentacion/{nombre_archivo}` y `/docs/{nombre_archivo}`.
  - `/descargas/informes/{nombre_archivo}`, `/descargas/informe/{nombre_archivo}` y `/api/v1/informes/descargar/{nombre_archivo}`.
- Segregación estricta de `master`: acceso exclusivo a documentación institucional/técnica (`Documentacion/`), bloqueado (`403 Forbidden`) en documentos operativos (pedidos, informes comerciales, rótulos, catálogo Excel, fábrica, stock físico).
- Protección exclusiva de `Manual_Master.pdf` para el rol `master`, y confinamiento de manuales de rol para los perfiles operativos.
- Aislamiento estricto por ambiente activo (`STOCKAGENT_ENV`): en Producción se bloquea acceso a carpetas QA (`data_qa/`, `Descuentos_QA/`); en QA se bloquea acceso a carpetas de Producción (`data/`, `Descuentos/`).
- Prohibición explícita de servir exportaciones privadas de auditoría (`auditoria_exports/`) desde el visor documental general.
- Sincronización inmediata del rol vigente del usuario al validar tokens efímeros `?dt=`, evitando que un cambio o degradación de rol mantenga permisos previos durante la ventana de vigencia del token.
- Registro en log de seguridad ante cada denegación de acceso documental por SoD o cruce de ambiente.

### Excluido explícitamente (Out of Scope)
- Permisos por usuario individual (ACL por ID de usuario o dueño de pedido); el control es por rol oficial (`UserRole`).
- Cambios en la app móvil Flutter (`stockagent_mobile/`) o PWA (`assets/`).
- Modificación de esquemas SQLite.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Categoría Documental | `master` | `administrador` | `operador` | `picker` | `despachador` | `consulta` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Manual Master** (`Manual_Master.pdf`) | Permitido | Denegado | Denegado | Denegado | Denegado | Denegado |
| **Manuales de rol** (`Manual_<Rol>.pdf`) | Permitido *(todos)* | Permitido *(propio y operativos)* | Solo `Manual_Operador.pdf` | Solo `Manual_Picker.pdf` | Solo `Manual_Despachador.pdf` | Solo `Manual_Consulta.pdf` |
| **Documentación general** (`Manual_General`, `Manual_de_Uso`, `Presentacion_*`, etc.) | Permitido | Permitido | Permitido | Permitido | Permitido | Permitido |
| **Documentación comercial/corporativa** (`Propuesta_Corporativa_*`) | Permitido | Permitido | Denegado | Denegado | Denegado | Denegado |
| **Comprobantes de pedidos** (`pedidos_archivos`) | Denegado *(SoD)* | Permitido | Permitido | Denegado | Permitido | Permitido |
| **Informes operativos / cierres / hojas de ruta** (`informes`, `descuentos`, `descontados`) | Denegado *(SoD)* | Permitido | Permitido | Permitido | Permitido | Permitido |
| **Rótulos de despacho** (`Rotulos`) | Denegado *(SoD)* | Permitido | Permitido | Permitido | Permitido | Denegado |
| **Catálogo maestro Excel** (`Productos.xlsx`) | Denegado *(SoD)* | Permitido | Denegado | Denegado | Denegado | Denegado |
| **Documentos de Fábrica** (`Fabrica`, `Pedidos_Sugeridos`) | Denegado *(SoD)* | Permitido | Permitido | Permitido | Denegado | Denegado |
| **Stock Físico y Comparativas** (`StockFisico`, `Comparativas`) | Denegado *(SoD)* | Permitido | Permitido | Permitido | Denegado | Denegado |
| **Recursos restringidos / otro ambiente** (`auditoria_exports`, `certs`, `backups`, `logs`, datos del ambiente inactivo) | Denegado | Denegado | Denegado | Denegado | Denegado | Denegado |

---

## 4. Requisitos Funcionales

- **RF-01 (Clasificación determinista de documentos):** El sistema debe clasificar todo archivo candidato en una categoría documental inequívoca (`manual_master`, `manual_rol`, `manual_general`, `documentacion_comercial`, `pedidos_archivos`, `informes_operativos`, `rotulos_despacho`, `catalogo_maestro_excel`, `fabrica`, `stock_fisico` o `restringido`) usando rutas normalizadas y resueltas sin vulnerabilidad a `..` ni diferencias de mayúsculas/minúsculas.
- **RF-02 (Control estricto por rol SoD en visor de documentos):** Al solicitar cualquier documento por `/api/v1/documentos/ver`, `/visor` o `/ver/{path}` (y alias `/documentos/*`), el servidor debe validar que el rol del usuario autenticado (sesión, API Key o token `?dt=`) esté autorizado para la categoría del archivo; en caso contrario debe responder `403 Forbidden` sin filtrar el contenido del archivo.
- **RF-03 (Control estricto por rol SoD en rutas protegidas de manuales e informes):** Los endpoints `/documentacion/{archivo}`, `/docs/{archivo}`, `/descargas/informes/{archivo}`, `/descargas/informe/{archivo}` y `/api/v1/informes/descargar/{archivo}` deben aplicar exactamente la misma política SoD por categoría y rol que el visor principal, devolviendo `403 Forbidden` ante accesos no autorizados.
- **RF-04 (Segregación estricta de `master` y exclusividad de `Manual_Master.pdf`):** El rol `master` solo puede visualizar archivos de `Documentacion/` y recibe `403 Forbidden` para documentos operativos; recíprocamente, `Manual_Master.pdf` solo puede ser abierto por `master` y devuelve `403 Forbidden` para los otros 5 roles.
- **RF-05 (Aislamiento estricto Producción vs. QA Sandbox):** Las carpetas documentales autorizadas deben depender del ambiente activo (`STOCKAGENT_ENV`): en Producción se bloquea (`403`) cualquier ruta dentro de `data_qa/` o `Descuentos_QA/`, y en QA se bloquea (`403`) cualquier ruta dentro de `data/` o `Descuentos/`.
- **RF-06 (Bloqueo de `auditoria_exports` y cabeceras seguras):** La carpeta `auditoria_exports` debe quedar explícitamente bloqueada (`403`) en el visor documental general para todos los roles (incluyendo `master`), y toda respuesta documental exitosa debe incluir `X-Content-Type-Options: nosniff` junto con cabeceras `no-store`.
- **RF-07 (Vigencia de rol en tokens efímeros `?dt=` y registro de denegaciones):** Al validar un token `?dt=`, el sistema debe reflejar el rol vigente del usuario en la base de datos (para que una degradación de rol tenga efecto inmediato) y registrar en el log del servidor cada acceso denegado por política SoD.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Segregación estricta de `master` y exclusividad de `Manual_Master.pdf` (`RF-01`, `RF-02`, `RF-03`, `RF-04`)
- **Dado (Given):** Existen `Documentacion/Manual_Master.pdf`, `Documentacion/Manual_Operador.pdf` y `data/pedidos_archivos/Remito_001.pdf`.
- **Cuando (When):** `master` solicita `Manual_Master.pdf` y `Remito_001.pdf`, y `administrador` / `operador` solicitan `Manual_Master.pdf`.
- **Entonces (Then):**
  - `master` obtiene `200 OK` para `Manual_Master.pdf` y `403 Forbidden` para `Remito_001.pdf`.
  - `administrador` y `operador` obtienen `403 Forbidden` para `Manual_Master.pdf` tanto por `/api/v1/documentos/ver` como por `/documentacion/Manual_Master.pdf`.

### Escenario 2: Segregación operativa por categoría (`Productos.xlsx`, `Fabrica`, `StockFisico`, `Rotulos`, `pedidos_archivos`) (`RF-01`, `RF-02`, `RF-03`)
- **Dado (Given):** Existen archivos en `Descuentos/Productos.xlsx`, `Descuentos/Rotulos/rotulo.pdf`, `Fabrica/Pedidos_Sugeridos/pedido.xlsx`, `StockFisico/Comparativas/comp.xlsx` y `data/pedidos_archivos/remito.pdf`.
- **Cuando (When):** Distintos roles (`administrador`, `operador`, `picker`, `despachador`, `consulta`) intentan visualizarlos o descargarlos por `/api/v1/documentos/ver` y `/descargas/informes/`.
- **Entonces (Then):**
  - Solo `administrador` obtiene `200 OK` en `Descuentos/Productos.xlsx`; el resto recibe `403 Forbidden`.
  - `despachador` obtiene `200 OK` en `Rotulos/` y `pedidos_archivos/`, pero `403 Forbidden` en `Fabrica/` y `StockFisico/`.
  - `picker` obtiene `200 OK` en `Fabrica/`, `StockFisico/` y `Rotulos/`, pero `403 Forbidden` en `pedidos_archivos/`.
  - `consulta` obtiene `200 OK` en `pedidos_archivos/` e `informes/`, pero `403 Forbidden` en `Rotulos/`, `Fabrica/`, `StockFisico/` y `Productos.xlsx`.

### Escenario 3: Aislamiento estricto Producción vs. QA Sandbox (`RF-05`)
- **Dado (Given):** Existen `data/informes/inf_prod.pdf` y `data_qa/informes/inf_qa.pdf` (así como `Descuentos/doc_prod.pdf` y `Descuentos_QA/doc_qa.pdf`).
- **Cuando (When):** El servidor corre en Producción (`STOCKAGENT_ENV=production`) y un `administrador` solicita `data_qa/informes/inf_qa.pdf`, y luego corre en QA (`STOCKAGENT_ENV=qa`) y solicita `data/informes/inf_prod.pdf`.
- **Entonces (Then):**
  - En Producción, `inf_prod.pdf` devuelve `200 OK` y `inf_qa.pdf` devuelve `403 Forbidden`.
  - En QA, `inf_qa.pdf` devuelve `200 OK` y `inf_prod.pdf` devuelve `403 Forbidden`.

### Escenario 4: Bloqueo de `auditoria_exports/` y manuales ajenos (`RF-04`, `RF-06`)
- **Dado (Given):** Existe `data/auditoria_exports/auditoria_forense_20261204.csv` y `Documentacion/Propuesta_Corporativa_StockAgent_ARS.pdf`.
- **Cuando (When):** `master` intenta acceder a `data/auditoria_exports/...` vía `/api/v1/documentos/ver`, y `operador` intenta abrir `Propuesta_Corporativa_StockAgent_ARS.pdf` o `Manual_Administrador.pdf`.
- **Entonces (Then):**
  - Todos esos intentos reciben `403 Forbidden`.

### Escenario 5: Degradación de rol inmediata en tokens efímeros `?dt=` (`RF-07`)
- **Dado (Given):** Un usuario `administrador` emite un token `?dt=` para `Descuentos/Productos.xlsx` y antes de que expire el token su rol es degradado a `consulta` en la base de datos.
- **Cuando (When):** Intenta usar ese token `?dt=` para abrir `Descuentos/Productos.xlsx`.
- **Entonces (Then):**
  - El servidor sincroniza el rol vigente (`consulta`) y rechaza la descarga con `403 Forbidden`.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Modularidad y cero duplicación:** Centralizar toda la lógica de clasificación y política ACL en un módulo puro reutilizado tanto por `src/api/v1/documentos.py` como por `src/server_app/protected_docs_routes.py`.
- **Retrocompatibilidad:** Preservar las firmas públicas existentes (`resolver_ruta_documento`, `_directorios_documentos_permitidos`) y mantener en verde las suites existentes (`test_security_hardening.py`, `test_api_v1.py`).
- **Documentación SOP:** **Sí** — documentar la política granular de acceso documental por rol y el aislamiento Prod/QA en `README.md`.

---

## 7. Casos Borde y Reglas de Negocio

- **Búsqueda por nombre simple (`?p=archivo.pdf` sin subruta):** Al buscar únicamente en los directorios del ambiente activo, nunca resuelve un archivo homónimo de `data_qa/` estando en Producción ni viceversa.
- **Case-insensitivity en Windows:** Todas las comparaciones de nombres de manuales, extensiones y segmentos de ruta deben normalizarse a minúsculas (`.lower()`).
- **Rol desconocido o vacío:** Por principio de denegación por defecto (*fail-closed*), cualquier rol no reconocido recibe `403 Forbidden`.

---

## 8. Preguntas Abiertas y Supuestos

- Todas las decisiones funcionales fueron confirmadas por el usuario antes de redactar la especificación (sin `[NEEDS CLARIFICATION]` pendientes).

---

## 9. Criterio de Definición de Hecho (DoD)

- [x] Todos los escenarios de aceptación (1 a 5) verificados con pruebas automatizadas.
- [x] Cumplimiento validado contra `specs/constitution.md`.
- [x] Controles de CI en verde (`ruff check src tests`, `compileall`, `pytest tests/ -q -p no:cacheprovider`).
- [x] Documentación operativa (`README.md`) actualizada.

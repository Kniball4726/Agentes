# Especificación Funcional: 001 - Exportación Filtrada de Auditoría Forense

- **ID:** `001-exportacion-auditoria-forense`
- **Estado:** `Implemented` *(Draft | Approved | Planned | In Progress | Implemented | Superseded)*
- **Autor:** `Equipo StockAgent`
- **Fecha:** `2026-12-04`
- **Módulos / Superficies estimadas:** `Backend (Auditoría y Exportación) / API REST v1 / UI Flet (Consola Master) / Documentación SOP`

---

## 1. Resumen y Problema a Resolver

Actualmente, el usuario **Master (`Auditoria`)** puede consultar el registro de auditoría forense únicamente en pantalla, con un límite fijo de eventos recientes y búsqueda libre por texto. Cuando se requiere realizar una revisión externa, entregar evidencia de control interno (ISO/IEC 27001), investigar un incidente de seguridad en una ventana de fechas específica o archivar evidencia de auditoría, el auditor no cuenta con una forma estructurada, filtrable y segura de exportar esos registros.

Esta funcionalidad habilita la **exportación filtrada de la bitácora de auditoría forense** en formatos **CSV** y **JSON**, exclusivamente para el rol **Master**, tanto desde la API REST como desde la consola visual de auditoría, garantizando protección contra inyección de fórmulas en hojas de cálculo, trazabilidad de cada exportación realizada y estricto aislamiento de permisos (SoD).

## 2. Alcance

### Incluido (In Scope)
- Consulta y exportación de eventos de auditoría forense aplicando filtros combinables:
  - Rango de fechas (`fecha_desde` y `fecha_hasta`, en formato `AAAA-MM-DD`, hora local).
  - Usuario (coincidencia parcial insensible a mayúsculas/minúsculas).
  - Acción (coincidencia exacta o filtro por tipo de evento).
  - Texto libre (búsqueda en usuario, acción o detalle).
  - Límite máximo configurable acotado para evitar agotamiento de memoria.
- Exportación en dos formatos estándar:
  - **CSV** (UTF-8 con BOM para apertura limpia en Microsoft Excel en español, separador estándar `,`, cabeceras claras y sanitización anti-inyección de fórmulas en todas las celdas de texto).
  - **JSON** (UTF-8 estructurado con metadatos de exportación: fecha/hora de generación, actor solicitante, filtros aplicados, total de registros exportados, indicador de truncado y huella SHA-256 del conjunto exportado).
- Registro automático e inmutable en la propia bitácora de auditoría cada vez que se ejecuta una exportación (quién exportó, formato, filtros aplicados y cantidad de registros entregados).
- Acceso exclusivo al rol **Master** desde la API REST y desde la ventana **Registro de Auditoría y Trazabilidad** de la interfaz Flet.
- Soporte completo tanto en ambiente **Producción** como en **QA Sandbox** sin mezcla de datos.

### Excluido explícitamente (Out of Scope)
- Exportación en PDF firmado digitalmente con certificado X.509 (evaluar en una spec futura).
- Envío programado/automático de exportaciones de auditoría por correo electrónico o Telegram.
- Acceso desde la app móvil Flutter (`stockagent_mobile/`), ya que la auditoría forense es exclusiva de consola técnica Master.
- Borrado, edición o purga de registros de auditoría (la bitácora sigue siendo estrictamente de solo lectura / inmutable).

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Permitido** (consultar filtros y exportar en CSV/JSON vía UI y API) | Toda exportación queda registrada automáticamente en la bitácora forense (`EXPORTAR_AUDITORIA`). Los archivos generados no se exponen en carpetas compartidas con otros roles. |
| `administrador` | **Denegado** | Principio SoD: el auditado no puede leer ni exportar la auditoría forense. La UI no muestra acceso y el servidor rechaza con `403 Forbidden`. |
| `operador` | **Denegado** | Rechazado en servidor (`403 Forbidden`) y sin acceso en UI. |
| `picker` | **Denegado** | Rechazado en servidor (`403 Forbidden`) y sin acceso en UI. |
| `despachador` | **Denegado** | Rechazado en servidor (`403 Forbidden`) y sin acceso en UI. |
| `consulta` | **Denegado** | Rechazado en servidor (`403 Forbidden`) y sin acceso en UI. |

---

## 4. Requisitos Funcionales

- **RF-01 (Filtrado multicriterio de auditoría):** El sistema debe permitir filtrar eventos de auditoría por `fecha_desde`, `fecha_hasta` (`AAAA-MM-DD`), `usuario`, `accion`, `texto` libre y `limite` (por defecto `1000`, mínimo `1`, máximo `10000`), ordenados cronológicamente de más reciente a más antiguo.
- **RF-02 (Validación de parámetros de filtro):** El sistema debe rechazar con error de validación claro cualquier formato de fecha inválido, rangos invertidos (`fecha_desde > fecha_hasta`), formatos de exportación distintos de `csv` o `json`, o límites fuera del rango `[1, 10000]`.
- **RF-03 (Exportación segura en CSV):** Al solicitar formato `csv`, el sistema debe entregar un archivo UTF-8 con BOM, cabeceras (`id`, `fecha_hora`, `usuario`, `accion`, `detalle`) y neutralización anti-inyección de fórmulas de hoja de cálculo en cualquier valor de texto que comience con `=`, `+`, `-`, `@`, tabulación o retorno de carro (preservando el placeholder `-` aislado).
- **RF-04 (Exportación estructurada en JSON con integridad):** Al solicitar formato `json`, el sistema debe entregar un documento JSON válido en UTF-8 que contenga un bloque de metadatos (`generado_en`, `exportado_por`, `ambiente`, `filtros`, `total_registros`, `truncado`, `sha256_eventos`) y la lista ordenada de `eventos`.
- **RF-05 (Control estricto de acceso SoD):** Solo sesiones autenticadas o claves de API con rol `master` pueden invocar la exportación. Cualquier petición sin autenticación debe recibir `401 Unauthorized` y cualquier rol distinto de `master` debe recibir `403 Forbidden`. Los archivos exportados nunca deben quedar almacenados en directorios de informes accesibles a otros roles.
- **RF-06 (Trazabilidad de la propia exportación):** Toda exportación completada exitosamente debe registrar un nuevo evento inmutable en la bitácora de auditoría con acción `EXPORTAR_AUDITORIA`, indicando usuario solicitante, formato, filtros aplicados y cantidad de registros exportados. El archivo exportado no debe incluir ese evento recién creado de forma circular ni fallar si el resultado tiene `0` registros.
- **RF-07 (Controles de filtro y exportación en la consola Master):** La ventana **Registro de Auditoría y Trazabilidad** del rol `master` debe incorporar campos opcionales de `Desde` / `Hasta` (`AAAA-MM-DD`) junto al buscador existente y botones directos para **Exportar CSV** y **Exportar JSON**, mostrando confirmación clara del resultado (cantidad de registros y ruta/descarga) o mensaje de error si los filtros son inválidos.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Exportación CSV filtrada exitosa por Master (`RF-01`, `RF-03`, `RF-05`, `RF-06`)
- **Dado (Given):** Existen eventos de auditoría de distintos usuarios y fechas, incluyendo un detalle con contenido potencialmente peligroso como `=CMD|' /C calc'!A0`, y el solicitante está autenticado como `master`.
- **Cuando (When):** Solicita la exportación en formato `csv` filtrando por `fecha_desde`, `fecha_hasta` y `usuario`.
- **Entonces (Then):**
  - El sistema responde `200 OK` con tipo de contenido CSV UTF-8 y cabecera de descarga (`attachment`).
  - Solo se incluyen los eventos que cumplen todos los filtros, ordenados del más reciente al más antiguo.
  - La celda peligrosa queda neutralizada con prefijo de escape (`'=CMD...`).
  - Se registra un nuevo evento `EXPORTAR_AUDITORIA` en la bitácora con el detalle de la exportación.

### Escenario 2: Exportación JSON con metadatos e integridad SHA-256 (`RF-01`, `RF-04`, `RF-06`)
- **Dado (Given):** Existen 3 eventos coincidentes con una acción específica y el solicitante está autenticado como `master`.
- **Cuando (When):** Solicita la exportación en formato `json` filtrando por esa `accion` y `limite=2`.
- **Entonces (Then):**
  - El sistema responde `200 OK` con un JSON que incluye exactamente 2 eventos, `total_registros: 2`, `truncado: true`, los filtros aplicados y un hash `sha256_eventos` verificable de 64 caracteres hexadecimales.
  - Se registra el evento `EXPORTAR_AUDITORIA` en la bitácora.

### Escenario 3: Bloqueo estricto por Segregación de Funciones (SoD) (`RF-05`)
- **Dado (Given):** Un usuario autenticado con rol `administrador`, `operador`, `picker`, `despachador` o `consulta` (o sin token).
- **Cuando (When):** Intenta invocar la exportación de auditoría forense por API o desde la interfaz.
- **Entonces (Then):**
  - El servidor rechaza la petición con `403 Forbidden` (o `401 Unauthorized` si no hay credenciales).
  - No se devuelve ningún evento de auditoría ni se genera archivo en disco.

### Escenario 4: Validación de filtros inválidos (`RF-02`)
- **Dado (Given):** Un usuario `master` autenticado.
- **Cuando (When):** Solicita exportar con `fecha_desde="2026-12-10"` y `fecha_hasta="2026-12-01"`, o con `fecha_desde="10/12/2026"`, o con `formato="xml"`, o con `limite=50000`.
- **Entonces (Then):**
  - El sistema rechaza la solicitud con `400 Bad Request` / `422 Unprocessable Entity` (y mensaje inline/aviso claro en UI).
  - No se escribe archivo ni se registra evento `EXPORTAR_AUDITORIA`.

### Escenario 5: Exportación sin coincidencias (`RF-01`, `RF-03`, `RF-04`, `RF-06`)
- **Dado (Given):** Un usuario `master` aplica filtros que no coinciden con ningún evento registrado.
- **Cuando (When):** Solicita la exportación en `csv` o `json`.
- **Entonces (Then):**
  - En `csv` se devuelve un archivo válido solo con la fila de encabezados.
  - En `json` se devuelve `eventos: []`, `total_registros: 0`, `truncado: false`.
  - Se registra el evento `EXPORTAR_AUDITORIA` indicando `0` registros exportados.

### Escenario 6: Aislamiento de ambientes Producción vs. QA Sandbox (`RF-05`, `RF-07`)
- **Dado (Given):** StockAgent está operando en modo QA Sandbox (`STOCKAGENT_ENV=qa`).
- **Cuando (When):** El usuario `master` exporta la auditoría desde la consola UI o API.
- **Entonces (Then):**
  - Solo se consultan los eventos de la base de datos QA y, cuando se persiste copia local desde escritorio, se guarda dentro del directorio exclusivo del ambiente QA sin escribir en directorios de producción ni en carpetas compartidas de informes.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia y rendimiento:** Aprovechar los índices existentes sobre fecha, usuario y acción para consultar hasta `10000` registros sin escaneos innecesarios ni sobrecarga de memoria.
- **Seguridad HTTP:** Las respuestas de exportación de la API deben incluir `Cache-Control: no-store` y `X-Content-Type-Options: nosniff` para evitar cacheo en navegadores o proxies LAN.
- **Aislamiento de almacenamiento local:** Cuando la interfaz de escritorio guarde un archivo exportado en disco, debe hacerlo en un subdirectorio privado dedicado a auditoría dentro del directorio de datos del ambiente activo, fuera de la lista blanca de visualización documental general.
- **Modularidad UI:** Mantener el módulo del diálogo de auditoría por debajo de 300 líneas, delegando la lógica de exportación y armado de acciones a helpers cohesivos.
- **Documentación SOP:** **Sí** — actualizar la ficha de *Registro de Auditoría* en el Manual Master (`Documentacion/procedimientos/rol_master.py`) y mencionar la capacidad en `README.md`.

---

## 7. Casos Borde y Reglas de Negocio

- **Truncado determinista:** Para calcular `truncado` con exactitud sin una segunda consulta costosa, basta con consultar `limite + 1` registros y recortar a `limite`.
- **Caracteres especiales en CSV:** Saltos de línea, comillas dobles y comas dentro del campo `detalle` deben escaparse según RFC 4180 para no romper filas en Excel.
- **Valores nulos o vacíos:** Campos de filtro vacíos o solo espacios se tratan como "sin filtro".
- **Nombre de archivo determinista y seguro:** El nombre sugerido de descarga sigue el patrón `auditoria_forense_YYYYMMDD_HHMMSS.<csv|json>` sin incluir texto ingresado por el usuario para evitar inyección en cabeceras `Content-Disposition`.

---

## 8. Preguntas Abiertas y Supuestos

- **Supuesto asumido para el piloto (sin bloqueantes):** El tope por exportación es `10000` registros (por defecto `1000`), y el formato de fechas de filtro sigue el estándar ISO `AAAA-MM-DD` ya utilizado en los reportes de dashboard de StockAgent. *(Si querés ajustar estos límites antes de implementar, se actualiza en `RF-01`.)*

---

## 9. Criterio de Definición de Hecho (DoD)

- [x] Todos los escenarios de aceptación (1 a 6) verificados con pruebas automatizadas.
- [x] Cumplimiento validado contra `specs/constitution.md`.
- [x] Controles de CI en verde (`ruff check src tests`, `compileall`, `pytest tests/ -q -p no:cacheprovider`).
- [x] Documentación operativa (`README.md` y ficha SOP de `rol_master.py`) actualizada.

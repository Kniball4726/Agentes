# Plan Técnico: 021 - Etiquetado por Remito con Trazabilidad de Lotes

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed`
- **Fecha:** `2026-12-13`
- **ADRs relacionados:** `Ninguno`; no se modifican contratos REST ni esquemas persistentes.

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** No se agregan escrituras ni migraciones SQLite. El proceso lee y valida un comprobante, genera un PDF y utiliza la auditoría existente. No descuenta ni reserva stock ni modifica `Productos.xlsx`.
- [x] **Principio II (IAM / SoD / Seguridad):** Se mantienen los roles permitidos `administrador` y `operador`, con validación en el dominio de etiquetas además de la UI. La carga reutiliza el servicio de archivos y parsers seguros; los campos libres de lote se sanitizan antes de renderizar/codificar.
- [x] **Principio III (Composición Pura):** Las asignaciones y sus reglas de cantidad/lote/vencimiento se validan en el dominio de etiquetas. La UI presenta y transforma las selecciones; el render PDF permanece en su módulo. No se agregan dependencias de API, móvil o persistencia.
- [x] **Principio IV (Aislamiento Prod/QA):** El comprobante se guarda mediante el servicio de transferencia en el directorio de datos activo; el PDF usa la carpeta de rótulos del ambiente de la interfaz. Las pruebas usan `tmp_path`.
- [x] **Principio V (Offline / PWA / Flutter):** No aplica a clientes PWA o Flutter. La UI Flet conserva su presentación adaptable y muestra errores de carga/validación sin fallback silencioso.
- [x] **Principio VI (Calidad y SOP):** Cada RF queda asociado a pruebas de validación, parser, QR, PDF, permisos y no mutación de pedidos/stock. Se actualizan README, ayuda interactiva y manuales de Operador y Administrador en la fase de implementación.

**Resultado:** sin excepciones constitucionales ni necesidad de ADR.

---

## 2. Resumen de Diseño Técnico

Se incorpora un flujo explícito de **“Etiquetar desde remito”** dentro del creador actual, separado del modo de descripciones manuales. Un componente Flet adjunta un comprobante mediante `subir_archivos_desde_pc`, lo procesa con el dispatcher de parseo existente y presenta sus líneas para asignarlas a cajas. No se reutiliza el controlador completo de adjuntos del flujo de pedidos: además de seleccionar y parsear, dicho controlador valida duplicados y puede iniciar el alta de productos, acciones que no corresponden a una emisión de etiquetas.

Las líneas extraídas se conservan como fuente de cantidades disponibles. El dominio recibe las líneas y las asignaciones por caja, valida que cada asignación refiera a una línea válida, que la suma no supere la cantidad extraída y que cada asignación tenga lote y fecha válida. Se permiten líneas repetidas para separar lotes; se permite dejar cantidades sin asignar.

El modelo de solicitud de etiquetas se extiende de forma opcional para que las solicitudes manuales actuales sigan usando sus textos por caja sin cambios. En modo remito, el render A4/térmico imprime las filas asignadas con lote y vencimiento y el QR incluye la trazabilidad compacta de esa caja. Se mantienen los campos QR de remito y bulto que reconoce el escáner de despacho. Los metadatos de trazabilidad nuevos son adicionales y no reemplazan esos campos.

No se persisten asignaciones ni se crea un pedido. La auditoría mantiene la acción existente de emisión de etiqueta manual.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Dominio de etiquetas | `src/labels/manual_labels.py`, `src/labels/__init__.py` | Modificar | Agregar tipos opcionales para líneas de remito y asignaciones por caja; validar lote, fecha, referencia de línea y cantidad acumulada; serializar metadatos de trazabilidad al QR sin alterar el contrato manual existente. `RF-04` a `RF-08`. |
| Render PDF | `src/labels/manual_labels_render.py` | Modificar | Renderizar filas de producto/cantidad/lote/vencimiento únicamente para cajas con asignaciones de remito, preservando el diseño y los textos del modo manual. `RF-06`, `RF-07`. |
| UI Flet | `src/ui/dialogs/dlg_creador_etiquetas.py`, `src/ui/dialogs/creador_etiquetas_componentes.py`, `src/ui/dialogs/etiquetas_remito.py` (nuevo) | Modificar / Crear | Agregar selección de modo, carga del comprobante, líneas asignables, edición de cantidades por caja y campos obligatorios de lote/vencimiento; conservar el modo manual. El adaptador de carga presenta errores del parser y no ejecuta deduplicación ni alta de productos. `RF-02` a `RF-07`. |
| Parseo de comprobantes | `src/ui/dialogs/pedidos_crear_modales.py` | Reutilizar, sin cambiar el procesamiento de pedidos | Reutilizar `parsear_comprobante_pedido` para mantener el dispatch PDF/Excel/DOCX ya existente; pasar la interfaz cuando el parser requiera catálogo. Errores de parseo se muestran explícitamente en el flujo de etiquetas. `RF-02`. |
| Escaneo QR | `src/orders/dispatch_qr.py` | Sin cambio funcional previsto; verificar compatibilidad | El formato nuevo conserva `REMITO` y `BULTO`; los campos adicionales deben ser ignorados por el parser actual sin impedir el flujo de despacho. Si la prueba de compatibilidad revela lo contrario, ajustar solo el parseo aditivo y probar que sus respuestas previas permanezcan iguales. `RF-06`. |
| Persistencia / API / Móvil | — | Sin cambio | No se guardan lotes/asignaciones en bases de datos, no se crean endpoints y no se modifica Flutter. `RF-08`. |
| Documentación SOP | `README.md`, `src/ui/help/catalog_entries.py`, `Documentacion/procedimientos/rol_operador.py`, `Documentacion/procedimientos/rol_administrador.py` y PDFs correspondientes | Modificar en implementación | Explicar ambos modos y la obligatoriedad por asignación en el flujo de remito. |
| Pruebas | `tests/test_manual_label_traceability.py` (nuevo), `tests/test_manual_labels.py`, `tests/test_remito_upload_resilience.py` | Crear / Modificar | Verificar validación de dominio, render, QR, carga de archivo y regresión del flujo manual y del file picker. |

---

## 4. Modelo de Datos y Migraciones SQLite

**Sin cambios en esquemas SQLite.**

- **Base afectada:** Ninguna.
- **Versión `PRAGMA user_version`:** Sin cambio.
- **Tablas / Columnas / Índices / Vistas:** Ninguno.
- **Idempotencia y compatibilidad hacia atrás:** Las solicitudes de etiquetas sin datos estructurados de remito conservan el comportamiento actual. Las asignaciones existen solo durante la operación que genera el PDF.

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

- **Tipos de dominio:** Añadir tipos inmutables para la línea de producto extraída y la asignación de esa línea a una caja. Una asignación incluye identificador de línea de origen, cantidad, lote y fecha de vencimiento; la solicitud incluye las líneas de origen y las asignaciones agrupadas por caja.
- **Validación:** La solicitud en modo remito debe rechazar líneas de origen inexistentes, cantidades no positivas, suma asignada superior a la cantidad fuente, lote vacío y fecha inválida. Una fecha pasada es válida. En modo manual no se exige ninguno de estos campos.
- **Archivo de entrada:** Usar el contrato existente de carga de archivos (`subir_archivos_desde_pc`) y el dispatcher `parsear_comprobante_pedido`; no invocar el flujo de alta de productos ni el chequeo de duplicado de pedidos.
- **Payload QR:** Mantener `REMITO`, `BULTO` y el resto de campos legados; añadir un segmento de trazabilidad versionado y compacto para las asignaciones de la caja. Sanitizar separadores y controlar longitud/tamaño para que la información obligatoria no se trunque silenciosamente. Si excede el límite legible definido durante implementación, informar el error y no generar QR incompleto.
- **Escáner:** `extraer_datos_qr_despacho` debe seguir obteniendo exactamente el remito, índice y total de bultos de los payloads manuales existentes. Los nuevos datos son aditivos; no se altera el contrato de despacho ni se convierten las etiquetas manuales en una operación de despacho.
- **Eventos de auditoría:** Mantener `CREAR_ETIQUETA_MANUAL` y el registro existente de usuario, formato, remito, bultos y archivo. No registrar el texto completo del QR en la auditoría.
- **Endpoints / Protocols / contratos móviles:** Ninguno.
- **Códigos de error (`StockAgentError`):** Mantener el rechazo de rol existente. Las entradas estructuradas inválidas se exponen como errores de validación que la UI muestra por caja/línea, sin crear una etiqueta.

---

## 6. Seguridad, Concurrencia y Resiliencia

- **Control de acceso (SoD):** Conservar el acceso UI solo para `administrador` y `operador`; la generación de dominio sigue rechazando todos los demás roles.
- **Archivos:** Aceptar únicamente extensiones ya admitidas por el flujo de comprobantes, almacenar usando el servicio de transferencia en el directorio activo y reutilizar las validaciones/límites de los parsers. No leer rutas arbitrarias proporcionadas como texto por el usuario.
- **Sanitización:** Escapar lote, descripción y nombre de producto al renderizar ReportLab; limpiar controles y delimitadores antes de codificar el QR.
- **Concurrencia / Idempotencia:** No hay estado compartido ni operación transaccional. Archivos de entrada y salida siguen sus rutas ambientales existentes; cada emisión crea un PDF independiente y registra su auditoría.
- **Manejo de errores:** Mostrar error de carga/parseo, asignación excedida, lote faltante, fecha inválida o payload QR demasiado grande. No convertir fallos de lectura en una lista vacía presentada como remito procesado.
- **Modo offline:** La carga requiere el servicio disponible. Ante fallo o cancelación, mantener el formulario y los datos ya ingresados; no generar etiquetas a partir de un archivo fallido.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo de test objetivo |
| :--- | :--- | :--- |
| Escenario 1 (`RF-02`, `RF-03`, `RF-05`, `RF-06`) | UI + integración de solicitud, PDF y extracción del QR; verificar productos por caja, lote y vencimiento. | `tests/test_manual_label_traceability.py` |
| Escenario 2 (`RF-03`, `RF-04`) | Dominio: asignación parcial y producto repetido con distintos lotes en cajas; PDF contiene solo unidades asignadas. | `tests/test_manual_label_traceability.py` |
| Escenario 3 (`RF-04`) | Dominio: rechazar suma superior a la cantidad del renglón fuente, incluyendo suma entre cajas. | `tests/test_manual_label_traceability.py` |
| Escenario 4 (`RF-05`) | Dominio/UI: lote vacío y fecha inválida bloquean; fecha pasada válida se acepta. | `tests/test_manual_label_traceability.py` |
| Escenario 5 (`RF-02`) | File picker/parsers: archivo cancelado, extensión no admitida, parser fallido y remito sin líneas utilizables presentan error explícito; sin onboarding ni registro de pedido. | `tests/test_remito_upload_resilience.py` |
| Escenario 6 (`RF-07`) | Regresión de PDF A4/térmico y formulario manual sin lote/vencimiento obligatorio. | `tests/test_manual_labels.py` |
| Escenario 7 (`RF-01`, `RF-08`) | Permisos, auditoría, aislamiento de salida y no mutación de pedidos/stock. | `tests/test_manual_labels.py`, `tests/test_manual_label_traceability.py` |
| Compatibilidad QR (`RF-06`) | Comparar extracción de payload nuevo y legado con `extraer_datos_qr_despacho`; confirmar remito y numeración de bulto intactos. | `tests/test_manual_label_traceability.py`, `tests/test_manual_labels.py` |

**Comandos de verificación requeridos:**

- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests`
- `.\.venv\Scripts\python.exe -m pytest tests/test_manual_label_traceability.py tests/test_manual_labels.py tests/test_remito_upload_resilience.py tests/test_remito_parser.py -q -p no:cacheprovider`
- Antes de completar la feature, ejecutar la suite aplicable del repositorio: `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`

---

## 8. Riesgos y Plan de Rollback

- **Tamaño y legibilidad del QR:** El número de asignaciones y lotes puede aumentar la densidad del código. Mitigar con un segmento estructurado compacto, límites verificados para el tamaño físico actual del QR y rechazo explícito si no se puede codificar toda la trazabilidad; nunca truncar lote o vencimiento.
- **Líneas repetidas o parser incompleto:** Varias líneas del mismo producto y parsers que no extraen todos los artículos pueden confundir el límite de asignación. Cada asignación referencia una línea fuente concreta y la UI muestra las cantidades extraídas; advertir fallos de parseo en lugar de inventar líneas.
- **Desbordamiento visual:** Etiquetas con muchos productos pueden exceder el espacio disponible. Validar la salida para A4 y térmica con múltiples filas y limitar o ajustar la presentación sin ocultar campos obligatorios.
- **Regresión del modo manual o del despacho:** Mantener solicitudes legacy y campos QR existentes; añadir pruebas de regresión antes de cambiar el render o el payload.
- **Plan de rollback:** Revertir los cambios de UI, dominio, render y parser de QR de esta feature. No hay migraciones ni estado persistido que requiera restauración; el modo manual actual y sus PDFs emitidos continúan utilizables.

---

**Estado de revisión:** aprobado por el usuario el `2026-12-13`. La implementación requiere aprobación posterior de las tareas.

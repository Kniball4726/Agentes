# Plan Técnico: 010 - Módulo Creador de Etiquetas Manuales con Contenido por Caja y QR Grande

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed`
- **Fecha:** `2026-12-08`
- **ADRs relacionados:** `Ninguno`

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** Sin cambios en esquemas SQLite (`ORDERS_SCHEMA_VERSION = 8`, `PRODUCTS_SCHEMA_VERSION = 4`). No muta stock ni crea pedidos contables; solo consulta `OrderStore` (autocompletado de clientes y búsqueda opcional de remito) y registra auditoría vía `OrderStore.registrar_auditoria(...)` usando `sqlite_connection`.
- [x] **Principio II (IAM / SoD / Seguridad):** Validación obligatoria de rol (`administrador` / `operador`) tanto en UI (`DialogCoordinator` + sidebar/paleta) como en la capa de dominio (`src/labels/manual_labels.py` -> `InvalidRoleError` para `master`, `picker`, `despachador`, `consulta`). Escape XML/HTML (`html.escape`) y sanitización de caracteres de control + tope anti-DoS de `100` bultos por emisión. PDF servido por visor protegido `?dt=` bajo ACL `rotulos_despacho`.
- [x] **Principio III (Composición Pura):**
  - Dominio y generación PDF desacoplados en `src/labels/manual_labels.py` (con modelos `SolicitudEtiquetaManual`, validación SoD, payload QR compatible con `dispatch_qr.py`, render A4 2-por-hoja con QR `5.2 cm` y Térmica 100×150 mm con QR `4.8 cm`).
  - UI modular `< 300` líneas dividida en `src/ui/dialogs/dlg_creador_etiquetas.py` y `src/ui/dialogs/creador_etiquetas_componentes.py`.
  - Integrado mediante `DialogCoordinator.mostrar_creador_etiquetas`, `_Delegado` en `InterfazFlet`, `sidebar_sections.py`, `command_registry.py` y `help/catalog_entries.py`.
- [x] **Principio IV (Aislamiento Prod/QA):** Guarda los PDFs estrictamente en `interfaz.menu.carpeta_descuentos / "Rotulos"` (o `get_descuentos_dir() / "Rotulos"`), aislando `Descuentos_QA/Rotulos` de `Descuentos/Rotulos`.
- [x] **Principio V (Offline / PWA / Flutter):** Diálogo Flet responsive con `ancho_adaptable` y tokens de `src/ui/design/`. Impresión térmica directa opcional con fallback transparente al visor protegido del navegador.
- [x] **Principio VI (Calidad y SOP):** Pruebas automatizadas en `tests/test_manual_labels.py` cubriendo los 5 escenarios (A4, Térmica, QR compatible con `extraer_datos_qr_despacho`, SoD, sanitización, QA isolation y UI), actualización de `README.md`, Centro de Ayuda Interactiva y regeneración de `Manual_Operador.pdf` y `Manual_Administrador.pdf`.

---

## 2. Resumen de Diseño Técnico

1. **Motor de Etiquetas Manuales (`src/labels/manual_labels.py`):**
   - `ROLES_AUTORIZADOS_ETIQUETAS_MANUALES = frozenset({"administrador", "operador"})`
   - `MAX_BULTOS_ETIQUETA_MANUAL = 100`
   - `SolicitudEtiquetaManual`: dataclass con `cliente`, `direccion`, `numero_remito`, `cantidad_bultos`, `contenidos_por_caja: list[str]`, `logistica`, `fecha_retiro`, `observaciones`, `formato: Literal["a4", "termica"]`.
   - `construir_payload_qr_manual(solicitud, bulto_idx)`: genera `REMITO:<remito>|CLIENTE:<cliente>|BULTO:<i>/<N>|LOGISTICA:<log>|CONTENIDO:<resumen>` (con `CONTENIDO` truncado a máx. 80 caracteres y limpieza de `|` / saltos de línea para preservar el formato del parser `dispatch_qr.py` y mantener módulos QR grandes y nítidos).
   - **Formato A4 (`formato="a4"`):** **2 etiquetas grandes por hoja A4** (`19.2 cm × 13.6 cm` cada una, separadas por línea de corte sutil). Columna izquierda (`13.2 cm`) con cabecera roja/oscura, Cliente destacado (`22 pt`), Dirección opcional, Remito (`16 pt`), banner **CAJA i / N**, logística/fecha y recuadro grande **"CONTENIDO DE ESTA CAJA"** con multilínea clara; columna derecha (`5.8 cm`) con **código QR vectorizado grande de `5.2 cm × 5.2 cm`** con amplio margen blanco (zona silenciosa) y leyenda `"Escaneá QR · Caja i/N"`.
   - **Formato Térmica 100×150 mm (`formato="termica"`):** 1 etiqueta por página (`10 cm × 15 cm`) con Cliente, Remito, banner rojo **CAJA i / N**, recuadro **"CONTENIDO DE ESTA CAJA"** (compacto multilínea) y **código QR vectorizado grande de `4.8 cm × 4.8 cm`** centrado con zona silenciosa blanca.
   - `generar_etiquetas_manuales_pdf(solicitud, *, rol_usuario, usuario, carpeta_destino, order_store=None) -> Path`: valida SoD + entradas, genera el PDF en `carpeta_destino` con nombre seguro (`Etiqueta_Manual_<remito>_<formato>_<ts>.pdf`) y registra auditoría `CREAR_ETIQUETA_MANUAL` en `order_store` sin tocar stock ni pedidos.

2. **UI Flet Modular (`src/ui/dialogs/dlg_creador_etiquetas.py` + `creador_etiquetas_componentes.py`):**
   - **Sección Cliente & Remito:**
     - Buscador reactivo de cliente (reutilizando clientes de `order_store.listar_clientes()`, autocompleta nombre + dirección pero permite texto libre) + campo Dirección opcional.
     - Campo **Número de Remito \*** con botón lupa **"Buscar pedido"** para precargar automáticamente cliente, bultos, logística e ítems del pedido si ya existiera en `order_store`!
     - Logística (opcional) y Fecha (opcional).
   - **Sección Bultos y Contenido por Caja:**
     - Selector `Cantidad de bultos *` con botones `−` / `+` y campo numérico (`1..100`).
     - Barra rápida **"Descripción general"** + botón **"Aplicar a todas las cajas"** para llenar todos los bultos en 1 clic si llevan lo mismo.
     - Lista dinámica con 1 campo multilínea por cada caja (`Caja 1/N`, `Caja 2/N`, ..., `Caja N/N`) donde el usuario puede detallar exactamente qué hay dentro de cada caja (conservando lo escrito al sumar/restar bultos).
   - **Acciones:**
     - Selector visual de formato (**Hoja A4 · 2 etiquetas grandes** / **Térmica 100×150 mm**) y botones **"Generar PDF A4"** / **"Generar Térmica"** (con soporte de impresión directa al spooler si el usuario la tiene configurada en preferencias, o apertura segura en visor `?dt=`).

3. **Integración en Navegación y Ayuda:**
   - `sidebar_sections.py`: agregar `("Crear Etiqueta QR", ft.Icons.QR_CODE_2, interfaz.mostrar_creador_etiquetas)` en **PREPARACIÓN Y DESPACHO** para `operador` y en **SUPERVISIÓN** para `administrador`.
   - `command_registry.py`: agregar comando `"Crear Etiqueta QR"` para `operador` y `administrador` (nunca para `master`, `picker`, `despachador` ni `consulta`).
   - `dialog_coordinator.py` + `flet_gui.py` + `protocols.py`: registrar `mostrar_creador_etiquetas` con `roles=("operador", "administrador")`.
   - `help/catalog_entries.py`: agregar ficha de ayuda interactiva `"Crear Etiqueta QR"`.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Dominio / Labels | `src/labels/manual_labels.py`, `src/labels/__init__.py` | Nuevo / Modificar | Validación SoD (`RF-01`), sanitización (`RF-06`), payload QR compatible (`RF-04`), PDF A4 (2/hoja, QR `5.2 cm`) y Térmica 100×150 mm (QR `4.8 cm`) (`RF-05`), auditoría (`RF-08`). |
| UI Flet (Modal) | `src/ui/dialogs/dlg_creador_etiquetas.py`, `src/ui/dialogs/creador_etiquetas_componentes.py`, `src/ui/dialogs/__init__.py` | Nuevo / Modificar | Formulario interactivo `< 300` líneas con cliente, remito (y precarga opcional), bultos, contenido por caja + "Aplicar a todas" y generación A4/Térmica (`RF-02`, `RF-03`, `RF-05`, `RF-07`). |
| UI Flet (Navegación) | `src/ui/controllers/dialog_coordinator.py`, `src/flet_gui.py`, `src/ui/protocols.py`, `src/ui/components/sidebar_sections.py`, `src/ui/commands/command_registry.py`, `src/ui/help/catalog_entries.py` | Modificar | Exponer `"Crear Etiqueta QR"` estrictamente para `administrador` y `operador` (`RF-01`). |
| Documentación SOP | `README.md`, `Documentacion/procedimientos/rol_operador.py`, `Documentacion/procedimientos/rol_administrador.py` + PDFs | Modificar | Documentar módulo y regenerar `Manual_Operador.pdf` y `Manual_Administrador.pdf`. |
| Pruebas | `tests/test_manual_labels.py` | Nuevo | Cubrir escenarios 1–5 (`RF-01..RF-08`): PDFs A4/Térmica, compatibilidad QR con `dispatch_qr`, SoD 4 roles bloqueados, sanitización, QA isolation y UI modal. |

---

## 4. Modelo de Datos y Migraciones SQLite

**Sin cambios en esquemas SQLite.**

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

- **Función principal:** `generar_etiquetas_manuales_pdf(solicitud, *, rol_usuario, usuario, carpeta_destino, order_store=None) -> Path`
- **Payload QR:** `REMITO:<remito>|CLIENTE:<cliente>|BULTO:<i>/<N>|LOGISTICA:<log>|CONTENIDO:<resumen>` (parseable 100% por `src.orders.dispatch_qr.extraer_datos_qr_despacho`).
- **Excepción SoD:** `InvalidRoleError` (`codigo="ROL_NO_AUTORIZADO_ETIQUETA_MANUAL"`).
- **Auditoría:** `CREAR_ETIQUETA_MANUAL` en `logs_auditoria`.

---

## 6. Seguridad, Concurrencia y Resiliencia

- **SoD:** `roles=("operador", "administrador")` en `DialogCoordinator` + validación obligatoria en `generar_etiquetas_manuales_pdf`.
- **Sanitización / Anti-DoS:** `html.escape` sobre todos los campos renderizados por ReportLab, limpieza de caracteres de control, truncamiento seguro por caja (`<= 400` caracteres visibles, `<= 80` en QR) y límite `1..100` bultos.
- **Sin efecto sobre stock:** No instancia `StockManager` ni escribe en `productos.sqlite3` ni `pedidos`.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo de test objetivo |
| :--- | :--- | :--- |
| Escenario 1 (`RF-01..RF-05, RF-08`) | Integración generación PDF A4 + Térmica + auditoría | `tests/test_manual_labels.py` |
| Escenario 2 (`RF-01` SoD) | Seguridad / Permisos (`master`, `picker`, `despachador`, `consulta`) + visibilidad sidebar/comandos | `tests/test_manual_labels.py` |
| Escenario 3 (`RF-03, RF-06`) | Validación campos obligatorios, límite bultos y escape XML/HTML | `tests/test_manual_labels.py` |
| Escenario 4 (`RF-07` QA) | Aislamiento Prod vs. QA | `tests/test_manual_labels.py` |
| Escenario 5 (`RF-03..RF-05`) | Contenido distinto por caja, "Aplicar a todas", QR compatible con `extraer_datos_qr_despacho` y flujo UI modal | `tests/test_manual_labels.py` |

**Comandos de verificación requeridos:**
- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests Documentacion`
- `.\.venv\Scripts\python.exe -m pytest tests/test_manual_labels.py tests/test_sqlite_closing.py tests/test_sdd_governance.py tests/test_flet_gui.py -q -p no:cacheprovider`

---

## 8. Riesgos y Plan de Rollback

- **Riesgos:** Textos extremadamente largos en una caja que desborden la altura fija de la tabla A4 o Térmica -> mitigado limitando/recortando elegantemente con `...` y usando `Paragraph` con `leading` calibrado dentro de un recuadro con altura reservada dedicada al contenido y separada físicamente de la columna/bloque del QR.
- **Plan de rollback:** Módulo puramente aditivo sin migraciones SQLite; revertir elimina el acceso del menú sin impactar pedidos, stock ni rótulos existentes.

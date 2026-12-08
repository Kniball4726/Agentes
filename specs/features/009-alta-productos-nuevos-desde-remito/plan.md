# Plan Técnico: 009 - Alta Guiada de Productos Nuevos desde Remito de Pedido

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed`
- **Fecha:** `2026-12-08`
- **ADRs relacionados:** `Ninguno` (se mantiene 100% dentro de la constitución técnica existente sin cambios de esquema SQLite)

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** Todas las lecturas/escrituras sobre `productos.sqlite3` y `pedidos.sqlite3` pasan por `ProductStore` / `OrderStore` usando `sqlite_connection` (`PRAGMA foreign_keys = ON`, WAL, `BEGIN IMMEDIATE`). Sin cambios de esquema SQLite (`PRODUCTS_SCHEMA_VERSION = 4`, `ORDERS_SCHEMA_VERSION = 8`). Sincronización segura hacia `Productos.xlsx` respetando el orden del catálogo y sin invocar `sync_active_status_with_codes` (que podría desactivar recién creados si el Excel estaba rezagado).
- [x] **Principio II (IAM / SoD / Seguridad):** Validación obligatoria de rol (`operador` / `administrador`) en la capa de dominio (`src/inventory/remito_catalog_onboarding.py`) lanzando `InvalidRoleError` para `master`, `picker`, `despachador` y `consulta`. Sanitización de código y descripción (`sanitizar_celda_excel` + trim/control chars) y registro forense obligatorio + alerta a `administrador`.
- [x] **Principio III (Composición Pura):** Arquitectura acíclica y modular:
  - Capa de persistencia: `add_product_at_end` en `src/products/catalog_write_repo.py` y fachada en `src/products/store.py` (para el caso borde de catálogo vacío).
  - Servicio de dominio cohesivo: `src/inventory/remito_catalog_onboarding.py` (detección consolidada de códigos faltantes/inactivos, validación SoD/sanitización, alta en posición o reactivación atómica, auditoría y notificación al admin).
  - Modal UI Flet desacoplado (`< 300` líneas): `src/ui/dialogs/dlg_remito_alta_productos.py` con soporte responsive y buscador de producto de referencia, invocado limpiamente desde `src/ui/dialogs/pedidos_crear_componentes.py`.
- [x] **Principio IV (Aislamiento Prod/QA):** Resuelve siempre `ProductStore` / `OrderStore` y `ruta_excel_base` del ambiente activo (`interfaz.menu.ruta_excel_base` y `get_data_dir()`), sin tocar nunca `data/` ni `Descuentos/` desde QA o tests.
- [x] **Principio V (Offline / PWA / Flutter):** El modal Flet usa tokens del sistema de diseño (`colores_de`, `ancho_adaptable`, `ROJO`, botones semánticos) para escritorio y móvil/tablet. No afecta cliente Flutter ni Service Worker.
- [x] **Principio VI (Calidad y SOP):** Suite de pruebas unitarias e integración cubriendo los 8 escenarios de `spec.md`, auditoría forense (`ALTA_PRODUCTO_REMITO` y `REACTIVACION_PRODUCTO_REMITO`), notificación a `administrador` y actualización de `README.md` + `Documentacion/procedimientos/rol_operador.py` y `rol_administrador.py` + regeneración de manuales PDF.

---

## 2. Resumen de Diseño Técnico

La solución se organiza en **tres capas desacopladas** sin inflar `pedidos_crear.py` ni `pedidos_crear_componentes.py`:

1. **Detección y Consolidación (`src/inventory/remito_catalog_onboarding.py`):**
   - `detectar_productos_no_catalogados(datos_doc, product_store)`: recorre los ítems parseados del comprobante (PDF o Excel), normaliza cada código (`normalizar_codigo`), consolida cantidades repetidas del mismo código en el remito y consulta `product_store.get_product(cod)` para clasificar cada hallazgo como:
     - `estado = "nuevo"`: código inexistente en `products`.
     - `estado = "inactivo"`: código existente en `products` con `active = 0` (conserva `stock_actual_db` y `nombre_actual_db`).
   - Códigos ya activos (`active = 1`) se ignoran.

2. **Alta en Posición y Reactivación Transaccional (`src/inventory/remito_catalog_onboarding.py` + `src/products/catalog_write_repo.py`):**
   - `procesar_alta_productos_desde_remito(...)` exige `rol in {"operador", "administrador"}` (SoD en dominio -> `InvalidRoleError` para otros roles).
   - Para cada ítem confirmado (`SolicitudProductoRemito`):
     - Sanitiza y valida código, nombre obligatorio (rechaza vacío, aplica `sanitizar_celda_excel`), y `stock_inicial >= 0`.
     - **Concurrencia/Idempotencia (`RF-06`):** vuelve a consultar `product_store.get_product(cod)` antes de escribir. Si otro usuario ya lo creó y está activo (`active == 1`), no falla ni sobrescribe: lo informa en `resultado.ya_existentes`.
     - **Si es `"nuevo"`:**
       - Si el catálogo activo tiene productos, exige `codigo_referencia` válido (existente en `product_catalog_rows`).
       - Inserta primero vía `stock_manager.agregar_producto_en_posicion(...)` si `Productos.xlsx` contiene el código de referencia; si `Productos.xlsx` no existe o está desactualizado/vacío y no tiene esa fila, inserta transaccionalmente en SQLite vía `product_store.add_product_after(...)` (o `add_product_at_end(...)` si el catálogo está completamente vacío) y exporta el catálogo actualizado a `Productos.xlsx` vía `stock_manager.exportar_catalogo_a_excel()` (evitando `sincronizar_catalogo_completo_excel` que desactivaría códigos ausentes en el Excel viejo).
       - Registra `ALTA_PRODUCTO_REMITO` en `order_store.registrar_auditoria(...)` y movimiento inicial si `stock_inicial > 0`.
     - **Si es `"inactivo"`:**
       - Reactiva vía `product_store.set_product_active(cod, True)`.
       - Si el operario editó el nombre o ingresó un stock distinto al actual, actualiza de forma controlada (`update_stocks` + `record_stock_movement` si cambió el stock; actualización de nombre si difiere) y sincroniza `Productos.xlsx` vía `exportar_catalogo_a_excel()`.
       - Registra `REACTIVACION_PRODUCTO_REMITO` en `order_store.registrar_auditoria(...)`.
   - Si hubo al menos un alta o reactivación exitosa, crea una **notificación administrativa** (`product_store.create_admin_notification(..., notification_type="alta_producto_remito")`) resumiendo códigos, descripciones, posiciones, stock inicial, operario y remito origen.

3. **Modal Interactivo Flet (`src/ui/dialogs/dlg_remito_alta_productos.py`):**
   - Se dispara automáticamente desde `SelectorComprobantePedido.seleccionar_comprobante()` (después de descartar duplicado por hash y parsear PDF/Excel) únicamente si `detectar_productos_no_catalogados(...)` devuelve al menos 1 ítem.
   - Muestra cada producto detectado en una tarjeta compacta con:
     - Checkbox de selección (marcado por defecto) + badge visual **NUEVO** (azul/ámbar) o **INACTIVO** (naranja con stock previo visible).
     - Código SKU + cantidad total en el remito.
     - Campo editable de **Descripción** (precargado del remito).
     - Campo numérico **Stock inicial** (sugerido `0` para nuevos; stock actual para inactivos, editable `>= 0`).
     - Para productos **NUEVOS** (cuando el catálogo no está vacío): selector con buscador rápido para elegir **después de qué producto existente insertarlo** (igual que el criterio de posición del administrador), con validación visual si queda vacío.
   - Acciones:
     - **Confirmar seleccionados** (ejecuta el servicio de dominio, muestra resumen en snackbar/aviso, refresca estado y deja el diálogo de "Cargar Pedido" listo para continuar).
     - **Omitir por ahora** (cierra solo el modal de alta y deja intacto el formulario de carga de pedido).

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Persistencia / Productos | `src/products/catalog_write_repo.py`, `src/products/store.py` | Modificar | Agregar `add_product_at_end(...)` transaccional (`BEGIN IMMEDIATE`) para el caso borde de catálogo vacío (`RF-04`). |
| Dominio / Inventario | `src/inventory/remito_catalog_onboarding.py` | Nuevo | Detección consolidada (`RF-01`, `RF-06`, `RF-07`), validación SoD (`RF-09`), sanitización (`RF-03`), alta en posición/reactivación atómica (`RF-04`), auditoría y notificación al admin (`RF-08`). |
| UI Flet (Modal) | `src/ui/dialogs/dlg_remito_alta_productos.py` | Nuevo | Diálogo interactivo `< 300` líneas con selección individual, edición de descripción/stock, buscador de producto de referencia, badge Nuevo/Inactivo y omisión segura (`RF-02`, `RF-03`, `RF-05`, `RF-07`). |
| UI Flet (Integración) | `src/ui/dialogs/pedidos_crear_componentes.py` | Modificar | Invocar detección tras parsear PDF/Excel (no DOCX ni duplicados) y abrir modal de alta guiada si existen códigos faltantes/inactivos (`RF-01`, `RF-05`). |
| Documentación SOP | `README.md`, `Documentacion/procedimientos/rol_operador.py`, `Documentacion/procedimientos/rol_administrador.py` + regeneración PDFs | Modificar | Documentar el flujo de alta/reactivación desde remito para `operador` y las alertas de revisión para `administrador`. |
| Pruebas | `tests/test_remito_catalog_onboarding.py` | Nuevo | Pruebas unitarias e integración para los 8 escenarios de `spec.md` (detección, alta en posición, reactivación, concurrencia/duplicados, SoD, QA isolation, sanitización y UI modal). |

---

## 4. Modelo de Datos y Migraciones SQLite

**Sin cambios en esquemas SQLite.**
- Se reutilizan las tablas existentes en `productos.sqlite3` (`v4`: `products`, `product_catalog_rows`, `stock_movements`, `admin_notifications`) y en `pedidos.sqlite3` (`v8`: `logs_auditoria`).
- Todas las operaciones utilizan `sqlite_connection` / `self._connect()` con `BEGIN IMMEDIATE` y cierre determinista.

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

- **Dataclasses y servicios en `src/inventory/remito_catalog_onboarding.py`:**
  - `ProductoDetectadoRemito(codigo, descripcion_remito, cantidad_remito, estado, nombre_actual, stock_actual)` (`estado: Literal["nuevo", "inactivo"]`)
  - `SolicitudProductoRemito(codigo, nombre, stock_inicial, estado, codigo_referencia="")`
  - `ResultadoAltaRemito(creados, reactivados, ya_existentes, errores)`
  - `detectar_productos_no_catalogados(datos_doc, product_store) -> list[ProductoDetectadoRemito]`
  - `procesar_alta_productos_desde_remito(*, solicitudes, rol_usuario, usuario, remito_origen, stock_manager, order_store=None) -> ResultadoAltaRemito`
- **Excepciones (`src/core/exceptions.py`):**
  - `InvalidRoleError` cuando `rol_usuario` no está en `{"operador", "administrador"}`.
  - `StockError` / `ValueError` ante validaciones de entrada fallidas.
- **Eventos de auditoría (`logs_auditoria`):**
  - `ALTA_PRODUCTO_REMITO`: detalla código, nombre sanitizado, stock inicial, producto de referencia y remito origen.
  - `REACTIVACION_PRODUCTO_REMITO`: detalla código, nombre, stock previo -> nuevo y remito origen.
- **Notificación administrativa (`admin_notifications`):**
  - `notification_type = "alta_producto_remito"` con título, mensaje resumen, `operator_username` y detalle de códigos para revisión gerencial.

---

## 6. Seguridad, Concurrencia y Resiliencia

- **Control de acceso (SoD):** Verificación doble: en UI (el diálogo de crear pedido ya exige `operador`) y obligatoriamente en dominio (`procesar_alta_productos_desde_remito` exige `rol_usuario in {"operador", "administrador"}`). El operario **no** puede modificar productos activos existentes (si ya existe activo, se omite sin sobrescribir).
- **Sanitización:** `normalizar_codigo()` para códigos y `sanitizar_celda_excel()` + limpieza de saltos de línea/control para nombres antes de guardar en SQLite o exportar a Excel.
- **Concurrencia e Idempotencia:** Cada alta/reactivación corre dentro de `BEGIN IMMEDIATE` y verifica existencia en tiempo de escritura; códigos duplicados dentro del mismo remito se consolidan en una sola fila; fallos al exportar a `Productos.xlsx` (ej. bloqueado por Excel abierto) se registran en log sin perder el alta persistida en SQLite.
- **Aislamiento Prod vs. QA:** Usa exclusivamente `interfaz.menu.ruta_excel_base` y `ProductStore` / `OrderStore` resueltos para el ambiente activo.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo de test objetivo |
| :--- | :--- | :--- |
| Escenario 1 (`RF-01`, `RF-02`, `RF-03`, `RF-04`, `RF-08`) | Integración dominio + pedido posterior | `tests/test_remito_catalog_onboarding.py` |
| Escenario 2 (`RF-02`, `RF-05`) | Unitario / UI Modal (selección parcial y omisión) | `tests/test_remito_catalog_onboarding.py` |
| Escenario 3 (`RF-06`) | Consolidación duplicados + carrera concurrencia | `tests/test_remito_catalog_onboarding.py` |
| Escenario 4 (`RF-09` SoD) | Seguridad / Permisos (`master`, `picker`, `despachador`, `consulta`) | `tests/test_remito_catalog_onboarding.py` |
| Escenario 5 (`RF-04` QA Isolation) | Aislamiento Prod vs. QA Sandbox | `tests/test_remito_catalog_onboarding.py` |
| Escenario 6 (`RF-03`) | Validación de entradas y sanitización anti-fórmulas | `tests/test_remito_catalog_onboarding.py` |
| Escenario 7 (`RF-07`, `RF-08`) | Reactivación de producto inactivo + auditoría + notif admin | `tests/test_remito_catalog_onboarding.py` |
| Escenario 8 (`RF-03`, `RF-04`) | Inserción en posición exacta (debajo de referencia) | `tests/test_remito_catalog_onboarding.py` |

**Comandos de verificación requeridos:**
- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests`
- `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`

---

## 8. Riesgos y Plan de Rollback

- **Riesgos identificados y mitigación:**
  - *Desincronización con `Productos.xlsx` vacío o bloqueado:* Mitigado evitando `sincronizar_catalogo_completo_excel` (que desactiva códigos ausentes en Excel) y haciendo fallback a SQLite + `exportar_catalogo_a_excel()` con captura segura de `OSError`/`PermissionError`.
  - *Bloqueo del modal de "Cargar Pedido" al abrir un diálogo encima en Flet 1.0:* En Flet 1.0 `page.show_dialog()` apila diálogos en `page._dialogs.controls` y `page.pop_dialog()` cierra solo el diálogo superior, manteniendo intacto el modal inferior de "Cargar Pedido". Se verificará explícitamente en pruebas.
  - *Límite de 300 líneas en módulos de diálogo UI:* El nuevo modal vive en `src/ui/dialogs/dlg_remito_alta_productos.py` (`< 300` líneas), manteniendo `pedidos_crear.py` y `pedidos_crear_componentes.py` livianos.
- **Plan de rollback:** Como no hay migración de esquema SQLite ni cambios de contratos existentes, revertir el commit desactiva el modal de alta guiada sin afectar datos ni pedidos existentes; cualquier producto ya creado sigue siendo un producto estándar válido en `products`.

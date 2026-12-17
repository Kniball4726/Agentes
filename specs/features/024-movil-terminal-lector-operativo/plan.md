# Plan Técnico: 024 - Rediseño de StockAgent Móvil como Terminal Lector Operativo

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `In Progress`
- **Fecha:** `2026-12-17`
- **ADRs relacionados:** `Ninguno` (extensión aditiva en `/api/v1/escaner` preservando retrocompatibilidad total y simplificación modular en `stockagent_mobile/`)

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** Sin cambios de esquema (`PRODUCTS_SCHEMA_VERSION = 4` y `ORDERS_SCHEMA_VERSION = 11` permanecen intactas). Todas las operaciones utilizan `sqlite_connection` vía `ProductStore` y `OrderStore`, idempotencia por `client_tx_id` (`registrar_transaccion_idempotente`) y sincronización diferida a `Productos.xlsx` vía `StockManager.programar_sincronizacion_excel()`.
- [x] **Principio II (IAM / SoD / Seguridad):** Los endpoints `/api/v1/escaner/*` aplican `require_exact_roles("administrador", "operador", "picker")`; asociación de barcode reutiliza `PUT /api/v1/productos/{codigo}/codigo-barras` (`operador`, `administrador`); Despacho QR reutiliza `POST /api/v1/despacho/escanear` y `/escanear-lote` (`operador`, `administrador`, `despachador`); Ver Stock reutiliza `GET /api/v1/productos/{codigo_o_barcode}` excluyendo a `master` en el terminal móvil. Sanitización de observaciones con `sanitizar_celda_excel`, topes Pydantic anti-DoS y auditoría forense completa.
- [x] **Principio III (Composición Pura):** Lógica compartida extraída al servicio puro/modular `src/inventory/mobile_scanner_ops.py` (sin Flet ni FastAPI), inyectado en `src/api/v1/escaner.py`. Se preservan 100% los endpoints `/api/v1/despacho`, `/api/v1/inventario` y `/api/v1/productos`. En Flutter, arquitectura modular limpia (`scanner_models.dart`, `scanner_session_controller.dart`, `api_scanner_extension.dart`, `scanner_home_screen.dart`, `scanner_session_screen.dart`, `dispatch_qr_screen.dart`, `stock_lookup_screen.dart`).
- [x] **Principio IV (Aislamiento Prod/QA):** Resolución exclusiva de stores mediante `src/api/deps.py` (`src/core/environment.py` y `src/paths.py`). Pruebas aisladas en `tmp_path` sin mutar `data/` ni `Descuentos/`.
- [x] **Principio V (Offline / PWA / Flutter):** Conserva al 100% `TlsPinningService` (HTTPS/TOFU), `StorageService` con `AndroidKeyStore`, `UpdateService` (OTA SHA-256), aislamiento offline por `username`, objetivos táctiles `>= 48dp`, gestión explícita de `FocusNode` para lectores láser HID y colas FIFO persistentes con auto-sync al reconectar. No altera `assets/`.
- [x] **Principio VI (Calidad y SOP):** Pruebas automatizadas Python (`pytest`) y Flutter (`flutter analyze` + `flutter test`), trazabilidad forense completa y actualización de `README.md`, `stockagent_mobile/DESACOPLAMIENTO.md` y manuales SOP por rol.

**Resultado:** Cumple los 6 principios constitucionales sin excepciones ni necesidad de ADR.

---

## 2. Resumen de Diseño Técnico

La solución coordina **backend aditivo** (cero cambios destructivos) y **cliente Flutter enfocado 100% en lectura/escaneo**:

```text
[Flutter Móvil · stockagent_mobile/]
  LoginScreen (sin cambios · HTTPS/TOFU + AndroidKeyStore)
       │
       ▼
  ScannerHomeScreen (Hub filtrado por rol SoD)
       │  • Indicador ONLINE/OFFLINE + Badge Cola Offline Pendiente
       │  • Modos visibles según AuthUser:
       │      1. Carga de Productos (+ Stock + asociar barcode) [admin, operador, picker]
       │      2. Mercado Libre (- Stock, advierte <=0, permite)  [admin, operador, picker]
       │      3. Mercado Full (- Stock, advierte <=0, permite)   [admin, operador, picker]
       │      4. Entrada Rápida (+ Stock + motivo obligatorio)   [admin, operador, picker]
       │      5. Salida Rápida (- Stock + motivo obligatorio)    [admin, operador, picker]
       │      6. Despacho QR (lector muelle bulto a bulto)       [despachador, operador, admin]
       │      7. Ver Stock (solo lectura por escaneo)            [todos excepto master]
       │  • Si rol == master: pantalla informativa SoD (sin acciones operativas)
       │  • Menú superior: Tema, Modo Lector Láser, Sync Cola, OTA, Config, Logout
       │
       ├──► ScannerSessionScreen + ScannerSessionController (Modos 1–5)
       │       • Cabecera fija con color del modo activo
       │       • BarcodeScanField (cámara + HID + cola ráfagas)
       │       • Atajos lote (+1/+12/+24/+36/+48/+60) + botón "Asociar Barcode" (Modo 1)
       │       • Selector de motivos + switch "Pistoleo continuo" (Modos 4–5)
       │       • Alerta visual no bloqueante de quiebre <= 0 (Modos 2, 3, 5)
       │       • Cola offline FIFO `scanner_offline_queue_<username>` con UUID `client_tx_id`
       │
       ├──► DispatchQrScreen (Modo 6 · reutiliza POST /api/v1/despacho/escanear y /escanear-lote)
       │       • Lector QR dedicado + cola offline FIFO de despacho existente
       │       • Sin gestión manual de envíos parciales, RMA ni reversión de estados
       │
       └──► StockLookupScreen (Modo 7 · reutiliza GET /api/v1/productos/{codigo_o_barcode})
               • Escaneo rápido solo lectura: SKU, nombre, stock físico/disponible y ubicación
```

**Backend Python (`src/inventory/mobile_scanner_ops.py` + `src/api/v1/escaner.py`):**
- Reutiliza `ProductStore`, `StockManager`, `OrderStore` y `asignar_stock_a_backorders_fifo` (en `Carga de Productos`).
- Reutiliza `MotivoIngresoRapido` y `MotivoSalidaRapida` como única fuente de verdad entre Web y Móvil (servidos dinámicamente en `GET /api/v1/escaner/motivos`).
- Aplica idempotencia atómica con `OrderStore.registrar_transaccion_idempotente(f"MOVSCAN_{client_tx_id}", ...)` antes de mutar stock, liberando el `tx_id` ante fallo real.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Dominio Inventario | `src/inventory/mobile_scanner_ops.py` | Nuevo | Enums canónicos (`MotivoIngresoRapido`, `MotivoSalidaRapida`), resolución de barcode/SKU y servicios atómicos para los 5 modos con auditoría, webhook, sync Excel y trigger FIFO (`RF-02`..`RF-08`, `RF-11`, `RF-12`) |
| API REST v1 | `src/api/v1/escaner.py`, `src/api/v1/router.py`, `src/api/schemas.py` | Nuevo / Modificar | Router `/api/v1/escaner` (`motivos`, `carga-productos`, `mercado-libre`, `mercado-full`, `entrada`, `salida`), esquemas Pydantic con límites anti-DoS, `require_exact_roles` SoD e idempotencia (`RF-02`..`RF-08`, `RF-11`, `RF-12`) |
| UI Web (reuso enums) | `src/ui/dialogs/dlg_movimientos_rapidos.py` | Modificar (mínimo) | Reexportar `MotivoIngresoRapido` y `MotivoSalidaRapida` desde `src/inventory/mobile_scanner_ops.py` (`RF-07`, `RF-08`) |
| Flutter · Modelos y API | `stockagent_mobile/lib/models/scanner_models.dart`, `stockagent_mobile/lib/models/auth_user.dart`, `stockagent_mobile/lib/services/api_scanner_extension.dart`, `stockagent_mobile/lib/services/storage_service.dart` | Nuevo / Modificar | Enum `ScannerMode`, modelos de lote/motivos/respuesta, permisos SoD (`canUseStockScanner`, `canUseDispatchQr`, `canAssociateBarcode`, `canLookupStock`), cliente `/api/v1/escaner/*` y cola offline FIFO por usuario (`RF-01`..`RF-12`) |
| Flutter · Controlador y Pantallas | `stockagent_mobile/lib/controllers/scanner_session_controller.dart`, `stockagent_mobile/lib/screens/scanner_home_screen.dart`, `stockagent_mobile/lib/screens/scanner_session_screen.dart`, `stockagent_mobile/lib/screens/dispatch_qr_screen.dart`, `stockagent_mobile/lib/screens/stock_lookup_screen.dart`, `stockagent_mobile/lib/widgets/scanner_offline_sheet.dart`, `stockagent_mobile/lib/main.dart`, `stockagent_mobile/lib/screens/login_screen.dart` | Nuevo / Modificar | Hub filtrado por rol, sesión de escaneo para modos 1–5 (con lotes, asociación barcode, motivos, modo continuo y advertencias de quiebre), lector Despacho QR dedicado, consulta Ver Stock solo lectura y aviso SoD para `master` (`RF-01`, `RF-03`..`RF-12`) |
| Flutter · Limpieza | Retiro de `home_screen.dart`, `tabs/{inventory,dispatch,catalog}_tab.dart`, `controllers/inventory_controller.dart`, `widgets/{oms_*,warehouse_*,product_warehouse_sheet}.dart`, `services/api_{oms,warehouse}_extension.dart` | Eliminar | Simplificación a terminal lector eliminando pantallas OMS/Inventario/FEFO obsoletas en móvil (`RF-01`) |
| Documentación SOP | `README.md`, `stockagent_mobile/DESACOPLAMIENTO.md`, `Documentacion/procedimientos/rol_{operador,picker,administrador,despachador,consulta}.py` (+ PDFs) | Modificar | Documentar los nuevos modos del terminal lector móvil por rol |
| Pruebas | `tests/test_api_escaner_movil.py`, `stockagent_mobile/test/scanner_session_test.dart` | Nuevo | Cobertura de los 8 escenarios Given/When/Then en backend Python y cliente Flutter (`RF-01`..`RF-12`) |

---

## 4. Modelo de Datos y Migraciones SQLite

**Sin cambios en esquemas SQLite.** (`PRODUCTS_SCHEMA_VERSION = 4` y `ORDERS_SCHEMA_VERSION = 11` intactas).

- **Tablas existentes reutilizadas:**
  - `productos.sqlite3` → `products`, `stock_movements` (`ingreso_fabrica`, `mercado_libre`, `mercado_full`, `ingreso_rapido`, `salida_rapida`), `stock_reservations`.
  - `pedidos.sqlite3` → `tx_idempotencia` (`MOVSCAN_<client_tx_id>`), `logs_auditoria` (`MOVIL_CARGA_PRODUCTOS`, `MOVIL_MERCADO_LIBRE`, `MOVIL_MERCADO_FULL`, `MOVIL_ENTRADA_RAPIDA`, `MOVIL_SALIDA_RAPIDA`), `pedido_backorders` (trigger FIFO en `carga-productos`).
- **Almacenamiento local móvil (`StorageService`):**
  - `scanner_offline_queue_<username>`: cola FIFO JSON de operaciones de stock pendientes con `client_tx_id`.
  - Se conserva la clave existente de cola offline de Despacho QR por `username`.

---

## 5. Contratos e Interfaces (API REST v1)

### Nuevos endpoints bajo `/api/v1/escaner`

| Método y Ruta | Roles exactos | Payload principal | Respuesta |
| :--- | :--- | :--- | :--- |
| `GET /api/v1/escaner/motivos` | `administrador`, `operador`, `picker` | — | `{ "motivos_entrada": [...], "motivos_salida": [...], "lotes_rapidos": [1, 12, 24, 36, 48, 60] }` |
| `POST /api/v1/escaner/carga-productos` | `administrador`, `operador`, `picker` | `{ "client_tx_id": "uuid", "items": [{"codigo": "A01", "cantidad": 24}], "observacion": "" }` | `{ "ok": true, "ya_procesado": false, "total_unidades": 24, "backorders_asignados": 1, "resultados": [...] }` |
| `POST /api/v1/escaner/mercado-libre` | `administrador`, `operador`, `picker` | `{ "client_tx_id": "uuid", "items": [{"codigo": "A01", "cantidad": 2}], "observacion": "" }` | `{ "ok": true, "ya_procesado": false, "total_unidades": 2, "alertas_quiebre": [...], "resultados": [...] }` |
| `POST /api/v1/escaner/mercado-full` | `administrador`, `operador`, `picker` | `{ "client_tx_id": "uuid", "items": [{"codigo": "A01", "cantidad": 6}], "observacion": "" }` | `{ "ok": true, "ya_procesado": false, "total_unidades": 6, "alertas_quiebre": [...], "resultados": [...] }` |
| `POST /api/v1/escaner/entrada` | `administrador`, `operador`, `picker` | `{ "client_tx_id": "uuid", "codigo": "A01", "cantidad": 5, "motivo": "Devolución de Cliente", "observacion": "" }` | `{ "ok": true, "ya_procesado": false, "codigo": "A01", "stock_anterior": 10, "stock_nuevo": 15 }` |
| `POST /api/v1/escaner/salida` | `administrador`, `operador`, `picker` | `{ "client_tx_id": "uuid", "codigo": "A01", "cantidad": 3, "motivo": "Rotura / Merma / Dañado", "observacion": "" }` | `{ "ok": true, "ya_procesado": false, "codigo": "A01", "stock_anterior": 15, "stock_nuevo": 12, "quiebre": false }` |

### Endpoints existentes reutilizados sin cambios de contrato
- `GET /api/v1/productos/{codigo_o_barcode}` → resolución instantánea en todos los modos y en **Ver Stock**.
- `PUT /api/v1/productos/{codigo}/codigo-barras` (`operador`, `administrador`) → asociación rápida de barcode en **Carga de Productos**.
- `POST /api/v1/despacho/escanear` y `POST /api/v1/despacho/escanear-lote` (`operador`, `administrador`, `despachador`) → **Despacho QR** en muelle.

### Validaciones Pydantic y límites anti-DoS
- `client_tx_id`: obligatorio, 8–80 caracteres (`^[A-Za-z0-9_-]{8,80}$`).
- `items`: mínimo 1 ítem, máximo `500` líneas por lote; `cantidad` entera `1 <= cantidad <= 100_000`.
- `motivo` en `entrada` / `salida`: validado contra `MotivoIngresoRapido` / `MotivoSalidaRapida` (`422` si falta o no coincide).
- `observacion`: opcional, máx. `240` caracteres, sanitizada con `sanitizar_celda_excel`.

---

## 6. Seguridad, Concurrencia y Resiliencia

- **Control de acceso (SoD):** `require_exact_roles` en `/api/v1/escaner/*`, `require_roles` en los endpoints reutilizados y verificación explícita en `AuthUser` en Flutter (bloqueo total para `master` en terminal móvil).
- **Concurrencia e idempotencia:** Registro atómico de `MOVSCAN_<client_tx_id>` antes de mutar stock; si ya fue procesado devuelve `200 OK` con `ya_procesado=True` sin duplicar cambios; si ocurre un fallo al aplicar el movimiento, se libera `tx_id` para permitir reintento.
- **Modo offline y ráfagas HID:** Cola de lectura en memoria en `ScannerSessionController` para ráfagas láser sin pérdida de foco; ante fallos de red, persistencia FIFO por usuario en `StorageService` con auto-sync al volver el heartbeat `ONLINE`; ante `401`, detiene sync y vuelve a `LoginScreen` conservando pendientes del usuario.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo de test objetivo |
| :--- | :--- | :--- |
| Escenario 1 (Hub filtrado por los 6 roles, `RF-01`, `RF-02`) | Widget test Flutter | `stockagent_mobile/test/scanner_session_test.dart` |
| Escenario 2 (Carga de Productos + FIFO + asociación barcode, `RF-03`, `RF-04`) | Integración API + SQLite | `tests/test_api_escaner_movil.py` |
| Escenario 3 (ML y Full con advertencia no bloqueante <= 0, `RF-05`, `RF-06`) | Integración API + Widget Flutter | `tests/test_api_escaner_movil.py`, `stockagent_mobile/test/scanner_session_test.dart` |
| Escenario 4 (Entrada/Salida con motivo obligatorio y alerta quiebre, `RF-07`, `RF-08`) | Integración API + Validación | `tests/test_api_escaner_movil.py` |
| Escenario 5 (Despacho QR en muelle para despachador, `RF-09`) | Integración API + Widget Flutter | `tests/test_api_escaner_movil.py`, `stockagent_mobile/test/scanner_session_test.dart` |
| Escenario 6 (Ver Stock solo lectura para consulta + 403 escritura, `RF-10`, `RF-02`) | Seguridad / Widget Flutter | `tests/test_api_escaner_movil.py`, `stockagent_mobile/test/scanner_session_test.dart` |
| Escenario 7 (Cola offline FIFO + idempotencia `client_tx_id`, `RF-11`) | Integración API + Unit Flutter | `tests/test_api_escaner_movil.py`, `stockagent_mobile/test/scanner_session_test.dart` |
| Escenario 8 (SoD `master`/roles, ráfaga HID, retrocompatibilidad y QA, `RF-02`, `RF-12`) | Seguridad / Regresión / QA | `tests/test_api_escaner_movil.py`, `stockagent_mobile/test/scanner_session_test.dart` |

**Comandos de verificación requeridos:**
- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests Documentacion`
- `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`
- Desde `stockagent_mobile/`: `flutter analyze --no-fatal-infos --no-fatal-warnings` y `flutter test`

---

## 8. Riesgos y Plan de Rollback

- **Riesgos identificados y mitigación:**
  1. *Confusión de modo al escanear (sumar en vez de restar):* Cabecera con color fijo de alto contraste, etiqueta `(+ STOCK)` / `(- STOCK)` / `(DESPACHO QR)` / `(SOLO LECTURA)` y confirmación explícita en lotes.
  2. *Duplicación ante cortes de Wi-Fi:* Idempotencia obligatoria con UUID `client_tx_id` en `tx_idempotencia`.
  3. *Desfasaje de motivos entre Web y Móvil:* `MotivoIngresoRapido` y `MotivoSalidaRapida` centralizados en `src/inventory/mobile_scanner_ops.py` y consumidos vía `GET /api/v1/escaner/motivos`.
  4. *Quiebre involuntario en ML/Full:* Banner amarillo/rojo destacando las líneas que quedan en `<= 0` dentro del diálogo de confirmación (sin bloquear la operación física).
- **Plan de rollback:**
  - **Servidor:** Endpoints `/api/v1/escaner/*` puramente aditivos y sin migración SQLite; `git revert` limpio sin afectar bases ni clientes existentes.
  - **Móvil:** Republicar el APK previo en `dist_movil/`; todos los endpoints anteriores de `/api/v1/` siguen activos y compatibles.

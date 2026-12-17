# Desglose de Tareas: 024 - Rediseño de StockAgent Móvil como Terminal Lector Operativo

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `In Progress`

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Dominio Compartido y Esquemas API

- [x] **T-01** `[RF-02, RF-03, RF-04, RF-05, RF-06, RF-07, RF-08, RF-11, RF-12]` Crear servicio modular `src/inventory/mobile_scanner_ops.py` (sin Flet ni FastAPI) con:
  - enums canónicos `MotivoIngresoRapido`, `MotivoSalidaRapida` y constante `LOTES_RAPIDOS_CARGA = (1, 12, 24, 36, 48, 60)`;
  - resolución normalizada por SKU/barcode usando `src/products/barcode_utils.py`;
  - funciones atómicas e idempotentes (`client_tx_id` vía `OrderStore.registrar_transaccion_idempotente` con liberación ante error): `ejecutar_carga_productos_movil` (con trigger FIFO de backorders), `ejecutar_descuento_ml_movil` (con lista `alertas_quiebre` no bloqueante), `ejecutar_descuento_full_movil` (con lista `alertas_quiebre` no bloqueante), `ejecutar_entrada_rapida_movil` y `ejecutar_salida_rapida_movil`;
  - auditoría forense (`MOVIL_*`), `stock_movements`, sanitización de observación (`sanitizar_celda_excel`), webhooks y `programar_sincronizacion_excel()`.
  - Reexportar `MotivoIngresoRapido` y `MotivoSalidaRapida` en `src/ui/dialogs/dlg_movimientos_rapidos.py` para mantener única fuente de verdad.
  - **Archivo(s):** `src/inventory/mobile_scanner_ops.py`, `src/ui/dialogs/dlg_movimientos_rapidos.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/inventory/mobile_scanner_ops.py src/ui/dialogs/dlg_movimientos_rapidos.py`

## Fase B · Endpoints REST `/api/v1/escaner` y Control SoD

- [x] **T-02** `[RF-02, RF-04, RF-05, RF-06, RF-07, RF-08, RF-11, RF-12]` Definir esquemas Pydantic con validación estricta y límites anti-DoS (`client_tx_id`, máx. 500 ítems, cantidades `1..100_000`, `observacion <= 240`), implementar router `src/api/v1/escaner.py` (`GET /motivos`, `POST /carga-productos`, `POST /mercado-libre`, `POST /mercado-full`, `POST /entrada`, `POST /salida`) protegido con `require_exact_roles("administrador", "operador", "picker")`, y registrarlo en `src/api/v1/router.py`.
  - **Archivo(s):** `src/api/schemas.py`, `src/api/v1/escaner.py`, `src/api/v1/router.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/api` y `.\.venv\Scripts\python.exe -m pytest tests/test_api_v1.py -q -p no:cacheprovider`

## Fase C · Cliente Móvil Flutter (`stockagent_mobile/`)

- [ ] **T-03** `[RF-01, RF-02, RF-03, RF-11, RF-12]` Crear modelos y capa de servicios móviles:
  - `lib/models/scanner_models.dart` (`ScannerMode`, `ScannerBatchItem`, `ScannerOfflineJob`, `ScannerBatchResult`, `ScannerMotivosConfig`);
  - actualizar `lib/models/auth_user.dart` con getters SoD estrictos (`canUseStockScanner`, `canUseDispatchQr`, `canAssociateBarcode`, `canLookupStock`, `isBlockedFromMobileTerminal`);
  - crear `lib/services/api_scanner_extension.dart` para consumir `/api/v1/escaner/*`, `/api/v1/productos/{code}`, `/api/v1/productos/{code}/codigo-barras` y `/api/v1/despacho/escanear*`;
  - extender `lib/services/storage_service.dart` con cola offline FIFO aislada por `username` (`scanner_offline_queue_<username>`).
  - **Archivo(s):** `stockagent_mobile/lib/models/scanner_models.dart`, `stockagent_mobile/lib/models/auth_user.dart`, `stockagent_mobile/lib/services/api_scanner_extension.dart`, `stockagent_mobile/lib/services/storage_service.dart`
  - **Verificación:** `flutter analyze --no-fatal-infos --no-fatal-warnings` (en `stockagent_mobile/`)

- [ ] **T-04** `[RF-03, RF-04, RF-05, RF-06, RF-07, RF-08, RF-11, RF-12]` Crear controlador `lib/controllers/scanner_session_controller.dart` (gestión de ráfagas HID sin perder lecturas, acumulación por SKU, generación UUID `client_tx_id`, encolado offline FIFO y auto-sync al reconectar) y pantalla `lib/screens/scanner_session_screen.dart` + `lib/widgets/scanner_offline_sheet.dart` para los 5 modos de stock (cabecera de color por modo, atajos lote + asociación barcode en Carga, advertencia visual no bloqueante `<= 0` en ML/Full/Salida, motivos obligatorios y pistoleo continuo en Entrada/Salida).
  - **Archivo(s):** `stockagent_mobile/lib/controllers/scanner_session_controller.dart`, `stockagent_mobile/lib/screens/scanner_session_screen.dart`, `stockagent_mobile/lib/widgets/scanner_offline_sheet.dart`
  - **Verificación:** `flutter analyze --no-fatal-infos --no-fatal-warnings`

- [ ] **T-05** `[RF-01, RF-09, RF-10, RF-12]` Crear `lib/screens/scanner_home_screen.dart` (Hub filtrado por rol + aviso SoD para `master` + badge cola offline + menú de tema/láser/OTA/config/logout), `lib/screens/dispatch_qr_screen.dart` (lector dedicado Despacho QR con cola offline, sin pantallas OMS/RMA) y `lib/screens/stock_lookup_screen.dart` (Ver Stock solo lectura por escaneo); conectar en `lib/main.dart` y `lib/screens/login_screen.dart`, y retirar las vistas/servicios móviles obsoletos (`home_screen.dart`, `tabs/*`, `controllers/inventory_controller.dart`, `widgets/oms_*`, `widgets/warehouse_*`, `widgets/product_warehouse_sheet.dart`, `services/api_{oms,warehouse}_extension.dart`).
  - **Archivo(s):** `stockagent_mobile/lib/screens/scanner_home_screen.dart`, `stockagent_mobile/lib/screens/dispatch_qr_screen.dart`, `stockagent_mobile/lib/screens/stock_lookup_screen.dart`, `stockagent_mobile/lib/main.dart`, `stockagent_mobile/lib/screens/login_screen.dart` (+ limpieza de archivos retirados)
  - **Verificación:** `flutter analyze --no-fatal-infos --no-fatal-warnings`

## Fase D · Pruebas Automatizadas (Python + Flutter)

- [x] **T-06** `[RF-02..RF-09, RF-11, RF-12]` Crear suite `tests/test_api_escaner_movil.py` cubriendo todos los escenarios backend: Carga de Productos + FIFO backorders, Mercado Libre y Mercado Full (incluyendo confirmación con stock `<= 0` + `alertas_quiebre`), Entrada y Salida Rápida con validación de motivos y sanitización, idempotencia `client_tx_id` sin doble movimiento, SoD (`403` para `master`, `despachador`, `consulta`), Despacho QR + asociación barcode y aislamiento Prod/QA.
  - **Archivo(s):** `tests/test_api_escaner_movil.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_api_escaner_movil.py -v -p no:cacheprovider`

- [ ] **T-12** `[RF-13]` Extender el Terminal Lector con paridad `picker` de escritorio (**Control Guiado Mercado Full** y **Control de Ingreso de Fábrica**):
  - Backend: `src/inventory/mobile_plan_ops.py` + `src/api/v1/escaner_planes.py` (`/api/v1/escaner/planes/{tipo}`: listar, detalle, escanear por barcode/SKU, ajustar cantidad y cierre parcial/final aplicando delta exacto de stock + FIFO backorders en fábrica), protegidos con `require_exact_roles("administrador", "operador", "picker")`.
  - Flutter: agregar `ScannerMode.controlFull` y `ScannerMode.controlFabrica`, métodos en `api_scanner_extension.dart`, pantalla modular `lib/screens/guided_plan_screen.dart` y accesos en `scanner_home_screen.dart`.
  - Pruebas: ampliar `tests/test_api_escaner_movil.py` y `stockagent_mobile/test/scanner_session_test.dart`, y actualizar `README.md`, `DESACOPLAMIENTO.md` y `rol_picker.py`.
  - **Archivo(s):** `src/inventory/mobile_plan_ops.py`, `src/api/v1/escaner_planes.py`, `src/api/v1/router.py`, `src/api/schemas.py`, `stockagent_mobile/lib/models/scanner_models.dart`, `stockagent_mobile/lib/services/api_scanner_extension.dart`, `stockagent_mobile/lib/screens/guided_plan_screen.dart`, `stockagent_mobile/lib/screens/scanner_home_screen.dart`, `tests/test_api_escaner_movil.py`, `stockagent_mobile/test/scanner_session_test.dart`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src tests` y `.\.venv\Scripts\python.exe -m pytest tests/test_api_escaner_movil.py -v -p no:cacheprovider`

- [ ] **T-07** `[RF-01..RF-12]` Crear suite Flutter `stockagent_mobile/test/scanner_session_test.dart` cubriendo: Hub filtrado para los 6 roles (`operador`, `administrador`, `picker`, `despachador`, `consulta`, `master`), acumulación en lote y advertencia no bloqueante en ML/Full, validación de motivo obligatorio en Entrada/Salida, modo lector láser con código inexistente + válido, Ver Stock solo lectura y cola offline FIFO por usuario con auto-sync.
  - **Archivo(s):** `stockagent_mobile/test/scanner_session_test.dart`
  - **Verificación:** `flutter test` (desde `stockagent_mobile/`)

## Fase E · Refactorización Modular, Documentación y Cierre de Calidad

- [x] **T-08** Pase obligatorio de refactorización modular (SRP / composición pura) en Python y Flutter: revisar archivos nuevos y modificados, confirmar cohesión, ausencia de ciclos, respeto de `< 300` líneas en diálogos Flet y preservación de contratos públicos.
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_api_escaner_movil.py tests/test_sdd_governance.py tests/test_sqlite_closing.py -q -p no:cacheprovider`

- [x] **T-09** Actualizar documentación operativa y técnica: `README.md`, `stockagent_mobile/DESACOPLAMIENTO.md`, fichas en `Documentacion/procedimientos/rol_{operador,picker,administrador,despachador,consulta}.py` y regenerar los `Documentacion/Manual_<Rol>.pdf` correspondientes.
  - **Archivo(s):** `README.md`, `stockagent_mobile/DESACOPLAMIENTO.md`, `Documentacion/procedimientos/rol_*.py`, `Documentacion/Manual_*.pdf`
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q Documentacion` y verificación de los PDFs regenerados.

- [ ] **T-10** Ejecutar puertas de CI completas: `ruff check src tests`, `compileall -q src tests Documentacion`, `pytest tests/ -q -p no:cacheprovider`, `flutter analyze --no-fatal-infos --no-fatal-warnings` y `flutter test`.
  - **Verificación:** 0 errores en lint, compilación, pruebas Python y pruebas Flutter.

- [ ] **T-11** Ejecutar auditoría final `sdd-verify`, marcar `spec.md` como `Implemented`, `plan.md` y `tasks.md` como `Completed`, y actualizar `specs/features/README.md` y `MEMORY.md`.
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sdd_governance.py -q -p no:cacheprovider`

---

## Registro de Desviaciones o Notas de Implementación

> Registrar aquí cualquier ajuste menor respecto a `plan.md` descubierto durante la ejecución (si cambia el alcance funcional, actualizar primero `spec.md`).

- Se conservaron los modelos/extensiones de datos móviles (`oms_models.dart`, `warehouse_fefo.dart`, `inventory_controller.dart`, `dispatch_controller.dart`, `api_oms_extension.dart`, `api_warehouse_extension.dart`) para mantener 100% retrocompatibilidad con los tests existentes de `stockagent_mobile/test/` y reutilizar `DispatchController` dentro de `DispatchQrScreen`, retirando únicamente las pantallas/tabs UI obsoletas (`home_screen.dart`, `tabs/*`, `widgets/oms_*`, `widgets/warehouse_*`, `widgets/product_warehouse_sheet.dart`).
- **Pendiente de verificación Flutter SDK (`T-03`, `T-04`, `T-05`, `T-07`, `T-10`, `T-11`):** Todo el código Dart y los tests `stockagent_mobile/test/scanner_session_test.dart` están implementados y verificados estáticamente desde Python (`tests/test_fase4_mobile_security_ux.py`, `tests/test_oms_backorder_rma_mobile.py`), pero `flutter` no está instalado en este equipo. Se mantienen en `[ ]` y la feature en `In Progress` hasta correr `flutter analyze --no-fatal-infos --no-fatal-warnings` y `flutter test` en un entorno con Flutter SDK o en GitHub Actions CI.

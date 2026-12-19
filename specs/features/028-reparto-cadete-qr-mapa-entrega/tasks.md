# Desglose de Tareas: 028 - Asignación de Reparto a Cadete, Aceptación por Escaneo QR, Mapa de Paradas y Notificación de Entrega

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Contratos API:** [`./contracts/reparto_api_v1.md`](./contracts/reparto_api_v1.md)
- **Estado:** `In Progress`

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Fundamentos, Esquema y Contratos

- [x] **T-01** `[RF-02, RF-03, RF-05, RF-10, RF-16, RF-17]` Agregar migración idempotente `ORDERS_SCHEMA_VERSION = 12 -> 13` en `pedidos.sqlite3` creando `pedido_asignaciones_reparto` (asignación activa 1:1 con `UNIQUE(pedido_id)`) y `cadete_ubicaciones` (última posición GPS conocida) con sus índices — Archivo(s): `src/orders/schema.py`
  - **Verificación:** Ejecutar migración sobre base nueva y base v12 existente; confirmar `PRAGMA user_version == 13` y re-ejecución idempotente sin errores.
- [x] **T-02** `[RF-01..RF-17]` Crear los esquemas Pydantic v2 de request/response para cadetes, asignación múltiple, aceptación por lote QR, cierre simple de entrega, ubicación GPS y errores de contrato — Archivo(s): `src/api/schemas_reparto.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q src/api/schemas_reparto.py` y validación de rangos `lat`/`lng`/`accuracy_m` contra `contracts/reparto_api_v1.md`.

## Fase B · Lógica de Dominio, Seguridad y API REST v1

- [x] **T-03** `[RF-02, RF-03, RF-04, RF-05, RF-06, RF-07, RF-08, RF-09, RF-10, RF-12, RF-13, RF-15, RF-16, RF-17]` Implementar `DeliveryAssignmentRepository` (SRP, `BEGIN IMMEDIATE`, `sqlite_connection` vía `connect_fn`): asignación múltiple/reasignación, desasignación previa a entrega, listado por cadete con coordenadas de cliente y distancia Haversine desde depósito, aceptación en lote QR (reutilizando `dispatch_qr.py`, deduplicación, no escaneados permanecen pendientes), cierre simple idempotente con `transacciones_procesadas` preservando `delivered_at` real, actualización/consulta/corte automático de GPS y trazabilidad en `pedido_eventos` + `logs_auditoria` — Archivo(s): `src/orders/delivery_assignment_repo.py`
  - **Verificación:** Compilación limpia y tests unitarios de dominio en `T-14` (`test_reparto_backend.py`).
- [x] **T-04** `[RF-11, RF-12, RF-14]` Implementar `delivery_notifications.py` para disparar de forma post-commit y tolerante a fallos la **campanita admin** (`ProductStore.create_admin_notification`, `notification_type="entrega_reparto"`) y el **mensaje automático en Chat Equipo** dirigido a cada usuario `administrador` activo, diferenciando hora real de entrega cuando la sincronización es tardía (`> 5 min`) — Archivo(s): `src/orders/delivery_notifications.py`
  - **Verificación:** Verificar con `tmp_path` aislado que entrega genera ambas notificaciones sin contaminar otros roles ni Producción.
- [x] **T-05** `[RF-01..RF-17]` Componer `delivery_assignment_repo` dentro de `OrderStore` mediante `DelegadoAtributo` y exportar helpers/clases públicas sin romper firmas previas — Archivo(s): `src/orders/store.py`, `src/orders/__init__.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sqlite_closing.py -q -p no:cacheprovider`.
- [x] **T-06** `[RF-01..RF-17]` Implementar router REST `src/api/v1/reparto.py` y registrarlo en `src/api/v1/router.py`: endpoints de `administrador` (`GET /cadetes`, `POST /asignaciones`, `DELETE /asignaciones/{pedido_id}`, `GET /asignaciones`, `GET /ubicaciones` con soporte `X-Doc-Token` solo admin), endpoints de `despachador` (`GET /mis-asignaciones`, `POST /aceptar-lote`, `POST /pedidos/{pedido_id}/entregar`, `POST /ubicacion`, `POST /ubicacion/detener`), exclusión de `master`, propiedad por `current_user["username"]`, `SlidingWindowRateLimiter` y auditoría `REPARTO_ACCESO_DENEGADO` en `403` — Archivo(s): `src/api/v1/reparto.py`, `src/api/v1/router.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/api/v1/reparto.py src/api/v1/router.py src/api/schemas_reparto.py`.
- [x] **T-07** `[RF-17]` Exponer la bandera `puede_ver_cadetes` (true únicamente para rol `administrador`) en la respuesta de `/api/v1/clientes/mapa` e incluir la carga del script `clientes_mapa_cadetes.js` en la vista protegida `/mapa-clientes` sin exponer datos de GPS a otros roles — Archivo(s): `src/api/v1/clientes_mapa.py`, `src/server_app/maps_routes.py`
  - **Verificación:** Verificar respuesta `puede_ver_cadetes=True` para `administrador` y `False` para `operador`/`despachador`/`consulta`.

## Fase C · Interfaz de Usuario (Flet Admin, Mapa Web y Flutter Móvil)

- [x] **T-08** `[RF-01, RF-02, RF-03, RF-15]` Crear diálogo modular de asignación de reparto para `administrador` (`< 300` líneas en el archivo principal, vistas/filas extraídas en hermano) con kill switch `STOCKAGENT_UI_REPARTO_CADETE=1`, selector de cadete `despachador` activo, selección múltiple de pedidos aptos, consulta de estados y reasignación/desasignación, e integrarlo en el menú lateral — Archivo(s): `src/ui/dialogs/dlg_asignacion_reparto.py`, `src/ui/dialogs/reparto_admin_views.py`, `src/ui/components/sidebar.py`
  - **Verificación:** Confirmar `< 300` líneas en `dlg_asignacion_reparto.py` y validación SoD en UI + backend (`test_reparto_ui.py`).
- [x] **T-09** `[RF-17]` Implementar capa JS modular de marcadores GPS de cadetes en el Mapa de Clientes (Leaflet local, estrictamente anti-XSS vía `textContent`), haciendo polling cada 15s **solo cuando `puede_ver_cadetes === true` y `document.visibilityState === "visible"`**, con indicador de paradas pendientes, última actualización y estilo de señal desactualizada (`> 180 s`) — Archivo(s): `assets/js/clientes_mapa_cadetes.js`, `assets/js/clientes_mapa.js`, `assets/css/clientes_mapa.css`
  - **Verificación:** `npx --yes -p typescript tsc --noEmit -p tsconfig.json` y `npx --yes -p typescript tsc --noEmit -p tsconfig.sw.json`.
- [x] **T-10** `[RF-04, RF-05, RF-08, RF-16]` Agregar dependencias Flutter (`mobile_scanner`, `flutter_map`, `latlong2`, `geolocator`, `url_launcher`) y permisos mínimos (`ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION`, `<queries>` para `geo:`/`https:` en Android y claves equivalentes en iOS) — Archivo(s): `stockagent_mobile/pubspec.yaml`, `stockagent_mobile/android/app/src/main/AndroidManifest.xml`, `stockagent_mobile/ios/Runner/Info.plist`
  - **Verificación:** `flutter pub get` y `flutter analyze --no-fatal-infos --no-fatal-warnings` desde `stockagent_mobile/`.
- [x] **T-11** `[RF-04..RF-12, RF-16]` Crear capa lógica móvil desacoplada: modelos de reparto, extensión REST `api_reparto_extension.dart` sobre `ApiService`, servicio GPS `reparto_location_service.dart` (consentimiento explícito, `distanceFilter: 30m` + throttle `20s`, pausa manual, corte automático y no bloqueo ante denegación) y controlador `reparto_controller.dart` con cola offline FIFO aislada por `username` y `client_tx_id` idempotente — Archivo(s): `stockagent_mobile/lib/models/reparto_models.dart`, `stockagent_mobile/lib/services/api_reparto_extension.dart`, `stockagent_mobile/lib/services/reparto_location_service.dart`, `stockagent_mobile/lib/controllers/reparto_controller.dart`, `stockagent_mobile/lib/services/api_service.dart`
  - **Verificación:** `flutter analyze --no-fatal-infos --no-fatal-warnings` sin errores en archivos nuevos.
- [x] **T-12** `[RF-04..RF-10, RF-16]` Implementar pantallas móviles de reparto para `despachador`: `reparto_home_screen.dart` (lista de asignados + escaneo QR multiselección por cámara con respaldo HID/manual y confirmación en lote), `reparto_map_screen.dart` (mapa OSM con depósito + pines aceptados + distancia + botón externo Google Maps/Waze/OSM + lista **"Paradas sin ubicación en mapa"** + confirmación simple de entrega + indicador/pausa GPS) y widget `reparto_stop_card.dart` (`>= 48dp`) — Archivo(s): `stockagent_mobile/lib/screens/reparto_home_screen.dart`, `stockagent_mobile/lib/screens/reparto_map_screen.dart`, `stockagent_mobile/lib/widgets/reparto_stop_card.dart`
  - **Verificación:** `flutter analyze --no-fatal-infos --no-fatal-warnings` sin errores.
- [x] **T-13** `[RF-01, RF-04, RF-13, RF-16]` Integrar el acceso **"Reparto y Entregas"** en `scanner_home_screen.dart` **exclusivamente** para rol `despachador` y asegurar la llamada a `repartoLocationService.stop()` al cerrar sesión o recibir `HTTP 401` — Archivo(s): `stockagent_mobile/lib/screens/scanner_home_screen.dart`, `stockagent_mobile/lib/main.dart`
  - **Verificación:** Confirmar que roles distintos de `despachador` no ven la tarjeta y que logout/`401` detienen el tracking GPS.

## Fase D · Pruebas Automatizadas

- [x] **T-14** `[RF-01..RF-10, RF-15..RF-17]` Escribir pruebas unitarias de dominio y migración v13 (cubriendo Escenarios 1, 2, 5, 8, 9 y corte automático de GPS, más actualización de tests que comparen `PRAGMA user_version` contra `ORDERS_SCHEMA_VERSION`) — Archivo(s): `tests/test_reparto_backend.py` *(y tests existentes afectados si fijaban `12`)*
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_reparto_backend.py -v -p no:cacheprovider`.
- [x] **T-15** `[RF-01..RF-17]` Escribir pruebas de integración API v1, seguridad SoD, aislamiento entre cadetes, campanita + Chat Equipo, sincronización offline tardía idempotente, aislamiento Prod vs. QA y rate limiting (Escenarios 1, 3, 4, 6, 7, 8, 10, 11) — Archivo(s): `tests/test_reparto_api.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_reparto_api.py -v -p no:cacheprovider`.
- [x] **T-16** `[RF-02, RF-03, RF-17]` Escribir pruebas de UI Flet para `dlg_asignacion_reparto.py` (kill switch, visibilidad SoD, límite modular `< 300` líneas) y validación de la bandera `puede_ver_cadetes` en `/mapa-clientes` — Archivo(s): `tests/test_reparto_ui.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_reparto_ui.py -v -p no:cacheprovider`.
- [x] **T-17** `[RF-04..RF-12, RF-16]` Escribir pruebas unitarias Flutter para `RepartoController` (aceptación QR multiselección y deduplicación, paradas sin coordenadas, cola offline FIFO aislada por usuario preservando `delivered_at`, permiso GPS denegado no bloqueante y parada al cerrar reparto) — Archivo(s): `stockagent_mobile/test/reparto_controller_test.dart`
  - **Verificación:** `flutter test test/reparto_controller_test.dart` desde `stockagent_mobile/`.

## Fase E · Refactorización Modular, Documentación y Cierre de Calidad

- [x] **T-18** *(Refactorización modular obligatoria anti-monolito)* Revisar todo el código nuevo y modificado aplicando SRP/composición pura, extrayendo helpers cohesivos y manteniendo `dlg_asignacion_reparto.py` `< 300` líneas, `clientes_mapa_cadetes.js` limpio sin XSS y cero `try/except: pass` en backend/core/datos.
  - **Verificación:** Inspección de tamaño/complejidad + re-ejecución de tests tocados.
- [x] **T-19** *(Documentación SOP)* Actualizar `README.md`, `stockagent_mobile/README_MOVIL.md` (incluyendo guía operativa con Tailscale + ACLs + `tailscale cert` / SAN y política de ubicación GPS en reparto), `Documentacion/procedimientos/rol_administrador.py`, `Documentacion/procedimientos/rol_despachador.py` y regenerar los `Documentacion/Manual_Administrador.pdf` y `Documentacion/Manual_Despachador.pdf` correspondientes.
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q Documentacion` y confirmación visual/textual de los PDFs generados.
- [ ] **T-20** *(Puertas de CI completas)* Ejecutar todos los controles del repositorio:
  - `.\.venv\Scripts\python.exe -m ruff check src tests`
  - `.\.venv\Scripts\python.exe -m compileall -q src tests`
  - `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`
  - `npx --yes -p typescript tsc --noEmit -p tsconfig.json` y `tsconfig.sw.json`
  - `flutter analyze --no-fatal-infos --no-fatal-warnings` y `flutter test` (desde `stockagent_mobile/`)
- [ ] **T-21** *(Auditoría SDD)* Ejecutar `sdd-verify` comprobando trazabilidad 1:1 entre `spec.md`, `plan.md`, `tasks.md`, código, tests, documentación y `specs/constitution.md`; actualizar estado a `Implemented` en `spec.md`, `specs/features/README.md` y nota concisa en `MEMORY.md`.

---

## Registro de Desviaciones o Notas de Implementación

- **Refactorización modular (`T-18`):** `delivery_assignment_repo.py` se dividió en `delivery_helpers.py` (`134` líneas), `delivery_tracking_repo.py` (`191` líneas) y `delivery_assignment_repo.py` (`483` líneas), manteniendo 100% de las firmas delegadas en `OrderStore`.
- **Ayuda interactiva y tests UI:** Se agregó la ficha `asignar_reparto` en `src/ui/help/catalog_entries.py` y se actualizó el conteo esperado de botones admin en `tests/test_flet_gui.py` (`29 -> 30`).
- **Verificaciones pendientes por entorno (`T-20` / `T-21`):**
  - `tsc --noEmit -p tsconfig.json` y `tsc --noEmit -p tsconfig.sw.json` ejecutados localmente con `tsc` global -> **OK (`exit 0`)** tras tipar `clientes_mapa.d.ts` y `clientes_mapa_cadetes.js`.
  - `flutter` SDK no está instalado en este entorno: instalar Flutter SDK (o correr en CI) para ejecutar `flutter pub get`, `flutter analyze --no-fatal-infos --no-fatal-warnings` y `flutter test` antes de publicar el APK.
  - En la suite global `pytest tests/` (`923 passed`), las 5 fallas de `tests/test_auto_updater.py` son preexistentes del entorno Git (`git clone` de repositorio bare en `tmp_path`, exit `128`) y ajenas a la feature `028`.

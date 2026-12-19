# Plan Técnico: 028 - Asignación de Reparto a Cadete, Aceptación por Escaneo QR, Mapa de Paradas y Notificación de Entrega

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Draft`
- **Fecha:** `2026-12-18`
- **ADRs relacionados:** Ninguno (cumple los 6 principios de `specs/constitution.md` sin excepciones)
- **Contratos API:** [`./contracts/reparto_api_v1.md`](./contracts/reparto_api_v1.md)

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** Todas las operaciones de `pedidos.sqlite3` usan `sqlite_connection` vía `OrderStore._connect()`, migración idempotente `ORDERS_SCHEMA_VERSION = 12 -> 13` (`PRAGMA user_version`) y transacciones `BEGIN IMMEDIATE` para asignaciones, aceptaciones en lote y cierres. No se modifica stock ni `Productos.xlsx`.
- [x] **Principio II (IAM / SoD / Seguridad):** Endpoints con `require_exact_roles("administrador")` y `require_exact_roles("despachador")`. `master` queda excluido de operación y solo audita `logs_auditoria`. `despachador` queda confinado estrictamente a sus propios pedidos. GPS en vivo protegido para `administrador`, con consentimiento explícito, indicador visible y corte automático. Todo texto libre sanitizado; rate limiting con `SlidingWindowRateLimiter`.
- [x] **Principio III (Composición Pura):** Nuevo repositorio `DeliveryAssignmentRepository` compuesto en `OrderStore` mediante `DelegadoAtributo`, helper independiente `delivery_notifications.py`, router aislado `src/api/v1/reparto.py`, diálogos Flet `< 300` líneas, JS modular anti-XSS (`textContent`), y extensión Dart declarativa `api_reparto_extension.dart`. Sin ciclos ni `try/except: pass` en backend.
- [x] **Principio IV (Aislamiento Prod/QA):** Rutas y bases resueltas siempre por `get_data_dir()` / `src/core/environment.py` y `AppDependencies`. Las notificaciones a campanita y Chat Equipo usan los stores del ambiente activo; las pruebas usan `tmp_path`.
- [x] **Principio V (Offline / PWA / Flutter):** App Flutter comunica exclusivamente vía `/api/v1/reparto/*` sobre HTTPS/TOFU (compatible con Tailscale), almacenamiento/colas FIFO aisladas por `username`, `client_tx_id` idempotente, permisos Android/iOS mínimos, objetivos táctiles `>= 48dp` y parada automática de GPS al cerrar sesión o `401`.
- [x] **Principio VI (Calidad y SOP):** Estrategia de tests cubriendo los 12 escenarios Given/When/Then, gates de CI (`ruff`, `compileall`, `pytest`, `tsc`, `flutter analyze`, `flutter test`) y actualización explícita de `README.md`, `stockagent_mobile/README_MOVIL.md` y manuales de `administrador` y `despachador`.

---

## 2. Resumen de Diseño Técnico

La solución extiende de manera minimalista y aditiva los subsistemas ya existentes de StockAgent:

1. **Persistencia (`pedidos.sqlite3` v13):** dos nuevas tablas idempotentes (`pedido_asignaciones_reparto` para la asignación activa 1:1 con cada pedido y `cadete_ubicaciones` para la **última posición GPS conocida** de cada cadete con reparto activo). El historial inmutable de cambios vive en `pedido_eventos` y `logs_auditoria`.
2. **Backend de Dominio (`src/orders/`):**
   - `delivery_assignment_repo.py` implementa asignación múltiple, reasignación/desasignación, aceptación en lote (reutilizando `extract_remito_de_codigo` / `dispatch_qr.py`), cierre de entrega simple idempotente (`transacciones_procesadas`), y actualización/consulta/corte automático de GPS.
   - `delivery_notifications.py` despacha la notificación inmediata por los dos canales aprobados: **campanita interna del admin** (`product_store.create_admin_notification` con `notification_type="entrega_reparto"`) y **mensaje directo en Chat Equipo** a cada usuario `administrador` activo (evitando ruido a otros roles).
3. **API REST v1 (`src/api/v1/reparto.py`):** separa estrictamente rutas de `administrador` y `despachador`, con `SlidingWindowRateLimiter`, auditoría `REPARTO_ACCESO_DENEGADO` en `403`, y soporte de `X-Doc-Token` en `GET /api/v1/reparto/ubicaciones` solo cuando el token pertenece a `administrador` y al recurso `mapa-clientes`.
4. **UI Admin (Flet + Mapa Leaflet existente):**
   - Diálogo modular `dlg_asignacion_reparto.py` + `reparto_admin_views.py` para asignar 1..N pedidos a un `despachador` activo, ver estado y reasignar/desasignar, protegido con kill switch `STOCKAGENT_UI_REPARTO_CADETE=1`.
   - Capa opcional `assets/js/clientes_mapa_cadetes.js` que se activa **solo para `administrador`** en `/mapa-clientes` y consulta `/api/v1/reparto/ubicaciones` cada 15 segundos mientras la pestaña está visible, pintando marcadores diferenciados con nombre, paradas pendientes, última actualización e indicador de señal desactualizada (`> 180 s`).
5. **App Móvil Flutter (`stockagent_mobile/`):**
   - Añade `mobile_scanner` (escaneo QR por cámara, complementando lector láser HID), `flutter_map` + `latlong2` (tiles OSM gratuitos sin API key), `geolocator` (GPS con permiso explícito y tolerancia a denegación) y `url_launcher` (botón para abrir Google Maps / Waze / OpenStreetMap).
   - Agrega modo **"Reparto y Entregas"** exclusivo para rol `despachador` en `scanner_home_screen.dart` con flujo en dos pantallas: aceptación por escaneo QR multiselección → mapa de paradas aceptadas + lista de paradas sin ubicación + cierre simple + indicador/pausa de GPS + cola offline FIFO por usuario.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Migración SQLite | `src/orders/schema.py` | Modificar | Subir `ORDERS_SCHEMA_VERSION = 12 -> 13`, agregar `pedido_asignaciones_reparto` y `cadete_ubicaciones` (`RF-02`, `RF-03`, `RF-05`, `RF-10`, `RF-16`, `RF-17`). |
| Dominio / Repos | `src/orders/delivery_assignment_repo.py` | Nuevo | CRUD de asignaciones, aceptación en lote, cierre idempotente, tracking GPS y corte automático (`RF-02`..`RF-10`, `RF-12`, `RF-15`..`RF-17`). |
| Dominio / Notif | `src/orders/delivery_notifications.py` | Nuevo | Disparo inmediato a campanita admin (`ProductStore`) + Chat Equipo dirigido a admins activos; formato de hora real vs. tardía (`RF-11`, `RF-12`, `RF-14`). |
| Dominio / Fachada | `src/orders/store.py`, `src/orders/__init__.py` | Modificar | Componer `delivery_assignment_repo` y delegar métodos con `DelegadoAtributo`. |
| Esquemas Pydantic | `src/api/schemas_reparto.py` | Nuevo | DTOs de request/response para reparto, lote QR, entrega y GPS. |
| API REST v1 | `src/api/v1/reparto.py`, `src/api/v1/router.py` | Nuevo / Modificar | Endpoints SoD, rate limiting, auditoría `REPARTO_ACCESO_DENEGADO` (`RF-01`..`RF-17`). |
| API Mapa / Vista Web | `src/api/v1/clientes_mapa.py`, `src/server_app/maps_routes.py` | Modificar | Exponer bandera `puede_ver_cadetes` (true solo para `administrador`) e incluir script `clientes_mapa_cadetes.js`. |
| UI Admin (Flet) | `src/ui/dialogs/dlg_asignacion_reparto.py`, `src/ui/dialogs/reparto_admin_views.py`, `src/ui/components/sidebar.py` | Nuevo / Modificar | Diálogo `< 300` líneas para asignar/reasignar/desasignar lotes a cadetes + botón en sidebar admin con kill switch `STOCKAGENT_UI_REPARTO_CADETE` (`RF-01`..`RF-03`). |
| Mapa Web JS | `assets/js/clientes_mapa_cadetes.js`, `assets/js/clientes_mapa.js`, `assets/css/clientes_mapa.css` | Nuevo / Modificar | Polling cada 15s (solo admin + pestaña visible), marcadores GPS diferenciados, popup DOM seguro (`textContent`), badge de señal desactualizada (`RF-17`). |
| Móvil Flutter · Deps/Perms | `stockagent_mobile/pubspec.yaml`, `android/app/src/main/AndroidManifest.xml`, `ios/Runner/Info.plist` | Modificar | `mobile_scanner`, `flutter_map`, `latlong2`, `geolocator`, `url_launcher` y permisos de ubicación + `<queries>` para mapas externos. |
| Móvil Flutter · Lógica | `lib/models/reparto_models.dart`, `lib/services/api_reparto_extension.dart`, `lib/services/reparto_location_service.dart`, `lib/controllers/reparto_controller.dart` | Nuevo | Modelos, API REST, GPS con consentimiento/pausa/corte automático y cola offline FIFO por usuario con `client_tx_id` (`RF-04`..`RF-12`, `RF-16`). |
| Móvil Flutter · UI | `lib/screens/reparto_home_screen.dart`, `lib/screens/reparto_map_screen.dart`, `lib/widgets/reparto_stop_card.dart`, `lib/screens/scanner_home_screen.dart`, `lib/main.dart` | Nuevo / Modificar | Pantalla de asignaciones + QR multiselección, mapa OSM + paradas sin coords + cierre simple + botón externo + parada GPS en logout/`401` (`RF-04`..`RF-10`, `RF-16`). |
| Documentación SOP | `README.md`, `stockagent_mobile/README_MOVIL.md`, `Documentacion/procedimientos/rol_administrador.py`, `Documentacion/procedimientos/rol_despachador.py` | Modificar | Documentar asignación, escaneo en lote, mapa móvil, política de GPS/privacidad y guía Tailscale. |
| Pruebas | `tests/test_reparto_backend.py`, `tests/test_reparto_api.py`, `tests/test_reparto_ui.py`, `stockagent_mobile/test/reparto_controller_test.dart` | Nuevo | Cobertura de los 12 escenarios Given/When/Then + regresión de migración v13. |

---

## 4. Modelo de Datos y Migraciones SQLite

- **Base afectada:** `pedidos.sqlite3` (`productos.sqlite3` y `usuarios.sqlite3` **sin cambios de esquema**).
- **Versión `PRAGMA user_version`:** `12 -> 13` (`ORDERS_SCHEMA_VERSION = 13`).
- **Tablas nuevas (idempotentes con `CREATE TABLE IF NOT EXISTS`):**

```sql
CREATE TABLE IF NOT EXISTS pedido_asignaciones_reparto (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL UNIQUE REFERENCES pedidos(id) ON DELETE CASCADE,
    cadete_username TEXT NOT NULL COLLATE NOCASE,
    asignado_por TEXT NOT NULL DEFAULT '',
    nota TEXT NOT NULL DEFAULT '',
    estado_asignacion TEXT NOT NULL DEFAULT 'pendiente_aceptacion' CHECK (
        estado_asignacion IN ('pendiente_aceptacion', 'aceptado', 'entregado')
    ),
    asignado_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime')),
    aceptado_at TEXT NOT NULL DEFAULT '',
    entregado_at TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_reparto_cadete_estado
    ON pedido_asignaciones_reparto(cadete_username, estado_asignacion, id DESC);

CREATE TABLE IF NOT EXISTS cadete_ubicaciones (
    username TEXT PRIMARY KEY COLLATE NOCASE,
    lat REAL NOT NULL CHECK (lat BETWEEN -90.0 AND 90.0),
    lng REAL NOT NULL CHECK (lng BETWEEN -180.0 AND 180.0),
    accuracy_m REAL DEFAULT NULL,
    reported_at TEXT NOT NULL DEFAULT '',
    pedidos_en_reparto INTEGER NOT NULL DEFAULT 0,
    activo INTEGER NOT NULL DEFAULT 0 CHECK (activo IN (0, 1)),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_cadete_ubicaciones_activo
    ON cadete_ubicaciones(activo, updated_at DESC);
```

- **Compatibilidad hacia atrás:** No se altera ninguna tabla existente (`pedidos`, `pedido_envios`, `clientes`). El flujo actual de despacho por QR en muelle sigue funcionando sin cambios para pedidos sin asignación de cadete. Actualizar los tests de regresión que comparen `PRAGMA user_version` contra `ORDERS_SCHEMA_VERSION`.

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

El contrato REST completo está en [`./contracts/reparto_api_v1.md`](./contracts/reparto_api_v1.md).

- **Resumen de endpoints (`/api/v1/reparto`):**
  - `administrador`: `GET /cadetes`, `POST /asignaciones`, `DELETE /asignaciones/{pedido_id}`, `GET /asignaciones`, `GET /ubicaciones`.
  - `despachador`: `GET /mis-asignaciones`, `POST /aceptar-lote`, `POST /pedidos/{pedido_id}/entregar`, `POST /ubicacion`, `POST /ubicacion/detener`.
- **Excepciones tipadas (`src/core/exceptions.py`):** reutilizar `OrderStoreError` / `OrderValidationError` (`400`/`409`) y `PermissionError` / `HTTPException(403)` para denegaciones SoD.
- **Eventos en `logs_auditoria` y `pedido_eventos`:**
  - `REPARTO_ASIGNADO`, `REPARTO_REASIGNADO`, `REPARTO_DESASIGNADO`, `REPARTO_ACEPTADO`, `REPARTO_ENTREGADO`, `REPARTO_ACCESO_DENEGADO`.
- **Notificaciones al entregar (`delivery_notifications.py`):**
  - Campanita admin (`ProductStore.create_admin_notification`, `notification_type="entrega_reparto"`).
  - Chat Equipo (`OrderStore.enviar_mensaje_chat`, emisor `"Sistema Reparto"`, destinatario cada `administrador` activo).
- **Resolución de QR en aceptación:** reutiliza `DispatchRepository.extraer_remito_de_codigo` / `dispatch_qr.py` para aceptar tanto QR de rótulo (`REMITO:...|CLIENTE:...`), QR por envío (`ENVIO:...`) como remito plano.

---

## 6. Seguridad, Concurrencia y Resiliencia

- **Control de acceso (SoD):**
  - `require_exact_roles("administrador")` / `require_exact_roles("despachador")` en backend. `master` rechazado con `403` en todo endpoint operativo.
  - Propiedad verificada por `LOWER(cadete_username) = LOWER(current_user["username"])` en SQL. Nunca confiar en un `cadete_username` enviado por el cliente.
  - `GET /api/v1/reparto/ubicaciones` exige rol `administrador` incluso con `X-Doc-Token` (`mapa-clientes`). El cliente JS no ejecuta polling si `puede_ver_cadetes` es `false`.
- **Privacidad GPS:**
  - Consentimiento explícito en la app móvil mediante diálogo/permiso del SO (`geolocator`).
  - Solo se guarda la **última posición conocida** (no se almacena traza histórica ilimitada).
  - Corte automático en servidor (`activo = 0` si `pedidos_en_reparto == 0`) y en app (al completar la última parada, pausar manualmente o cerrar sesión / `401`).
  - Frecuencia moderada (`distanceFilter: 30m` + throttle mínimo `20s`) para cuidar batería y plan de datos.
- **Concurrencia e idempotencia:**
  - Transacciones `BEGIN IMMEDIATE` en asignación, reasignación, aceptación en lote y entrega.
  - `UNIQUE(pedido_id)` impide doble asignación activa.
  - `client_tx_id` persistido en `transacciones_procesadas` garantiza idempotencia de reintentos y sincronización offline.
- **Offline y resiliencia:**
  - Cola FIFO en `SharedPreferences` cifrada/aislada por `username` (`reparto_offline_queue_<user>`), almacenando únicamente fallos de conectividad (`0`, `408`, `>= 502`) y preservando `delivered_at` real.
  - Fallos de entrega de notificación (ej. si falla `product_store` o `chat_repo`) se registran con `logger.warning` sin revertir una entrega ya confirmada en SQLite.
  - Sanitización de `nota` y textos mostrados en Leaflet (`textContent` estricto) y Flet.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo objetivo |
| :--- | :--- | :--- |
| Escenario 1 · Asignación múltiple (`RF-01`, `RF-02`, `RF-15`) | Unitario / API | `tests/test_reparto_backend.py`, `tests/test_reparto_api.py` |
| Escenario 2 · Aceptación QR en lote (`RF-04`, `RF-05`, `RF-08`) | Unitario / API / Flutter | `tests/test_reparto_backend.py`, `reparto_controller_test.dart` |
| Escenario 3 · Pedido no asignado o duplicado (`RF-06`, `RF-13`) | API / Seguridad | `tests/test_reparto_api.py` |
| Escenario 4 · Cierre + campanita + Chat Equipo (`RF-10`, `RF-11`, `RF-15`) | Integración | `tests/test_reparto_api.py` |
| Escenario 5 · Paradas sin coordenadas (`RF-08`, `RF-09`, `RF-10`) | Backend / Flutter | `tests/test_reparto_backend.py`, `reparto_controller_test.dart` |
| Escenario 6 · SoD y aislamiento entre cadetes (`RF-02`, `RF-13`) | Seguridad | `tests/test_reparto_api.py` |
| Escenario 7 · Cierre offline + hora real + idempotencia (`RF-12`, `RF-11`) | API / Flutter | `tests/test_reparto_api.py`, `reparto_controller_test.dart` |
| Escenario 8 · Reasignación previa a entrega (`RF-03`, `RF-06`) | Unitario / API | `tests/test_reparto_backend.py`, `tests/test_reparto_api.py` |
| Escenario 9 · Aceptación parcial (`RF-07`, `RF-08`) | Unitario | `tests/test_reparto_backend.py` |
| Escenario 10 · Aislamiento Prod vs. QA (`RF-14`) | Integración | `tests/test_reparto_api.py` |
| Escenario 11 · GPS en vivo y corte automático (`RF-16`, `RF-17`, `RF-13`) | API / Seguridad | `tests/test_reparto_api.py`, `tests/test_reparto_ui.py` |
| Escenario 12 · Permiso GPS denegado sin bloqueo (`RF-16`, `RF-17`, `RF-10`) | Flutter | `reparto_controller_test.dart` |

**Comandos de verificación requeridos:**
- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests`
- `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`
- `npx --yes -p typescript tsc --noEmit -p tsconfig.json` y `tsconfig.sw.json` *(por cambios en `assets/js/`)*
- `flutter analyze --no-fatal-infos --no-fatal-warnings` y `flutter test` *(desde `stockagent_mobile/`)*

---

## 8. Riesgos y Plan de Rollback

- **Riesgos identificados y mitigación:**
  1. **Compatibilidad Gradle/AGP en Flutter al sumar plugins nativos (`mobile_scanner`, `geolocator`, `url_launcher`):** validar `flutter build apk` / `flutter analyze` en CI antes de desplegar; mantener `BarcodeScanField` (HID/manual) como respaldo si falla la cámara.
  2. **Certificado HTTPS y Tailscale en móviles:** TOFU valida coincidencia estricta de host; documentar `tailscale cert` o regeneración del certificado con IP `100.x.y.z` en SAN.
  3. **Consumo de batería/datos por GPS continuo:** aplicar `distanceFilter` + throttle de 20s y corte automático al llegar a 0 pedidos en reparto.
  4. **Sobrecarga de polling en `/mapa-clientes`:** polling solo cuando la pestaña está visible (`visibilityState === "visible"`), intervalo de 15s y exclusivo para `administrador`.
  5. **Test `test_sqlite_closing.py` / `test_sdd_governance.py`:** usar exclusivamente `sqlite_connection` (`OrderStore._connect()`) y mantener `dlg_asignacion_reparto.py < 300` líneas.
- **Plan de rollback:**
  - Kill switch inmediato de UI admin: `STOCKAGENT_UI_REPARTO_CADETE=0`.
  - Las tablas nuevas (`pedido_asignaciones_reparto`, `cadete_ubicaciones`) son 100% aditivas: si se revierte el código, las bases `pedidos.sqlite3` v13 siguen siendo completamente operables por el flujo normal de pedidos y despacho sin pérdida de datos ni corrupción de inventario.

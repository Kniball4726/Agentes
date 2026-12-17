# Plan Técnico: 025 - Mapa Interactivo de Clientes con Geolocalización (OpenStreetMap / Leaflet)

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed`
- **Fecha:** `2026-12-17`
- **ADRs relacionados:** `Ninguno` (migración aditiva idempotente en `pedidos.sqlite3` v11 → v12, Leaflet local sin CDN y CSP acotada exclusivamente a `/mapa-clientes` para mosaicos OSM)

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** Migración versionada idempotente `ORDERS_SCHEMA_VERSION: 11 -> 12` en `src/orders/schema.py` usando `MigrationStep` y `sqlite_connection` (`PRAGMA foreign_keys = ON`, WAL). Agrega columnas geográficas opcionales a `clientes` sin afectar registros previos ni `Productos.xlsx`.
- [x] **Principio II (IAM / SoD / Seguridad):**
  - Endpoints `/api/v1/clientes/mapa*` protegidos con `require_exact_roles(...)` diferenciado por acción (lectura: `administrador`, `operador`, `despachador`, `consulta`; geocodificación/ajuste manual: `administrador`, `operador`; configuración global: `administrador`, `master`).
  - Ruta HTML `GET /mapa-clientes` protegida por `require_document_access` (sesión o `?dt=` HMAC firmado) con **CSP exclusiva** que solo agrega `img-src 'self' data: https://*.tile.openstreetmap.org` (Leaflet JS/CSS servidos 100% desde `assets/vendor/leaflet/`, cero scripts CDN externos!).
  - Llamadas salientes exclusivamente a `https://nominatim.openstreetmap.org/search` vía `crear_contexto_tls_estricto()`, `NoRedirectHandler`, `validar_url_externa_segura` (`src/core/network_security.py`), `User-Agent` identificatorio y timeout de `8 s`.
  - Anti-XSS en `assets/js/clientes_mapa.js` usando exclusivamente nodos DOM seguros (`document.createElement` + `textContent`, nunca `innerHTML` con datos de usuario).
- [x] **Principio III (Composición Pura):** Arquitectura modular y acíclica:
  - Servicio puro/integración `src/integrations/osm_geocoder_service.py` con `GeocoderProtocol`, `MapsConfigStore` y `NominatimGeocoder` (inyectable para tests 100% offline).
  - Repositorio `ClientRepository` (`src/orders/client_repo.py`) con invalidación automática al cambiar `direccion` y consultas enriquecidas con conteo de pedidos activos/listos, delegado vía `OrderStore`.
  - Router dedicado `src/api/v1/clientes_mapa.py` + ruta HTML aislada `src/server_app/maps_routes.py`.
  - Diálogo Flet modular `< 280` líneas (`src/ui/dialogs/dlg_mapa_clientes.py` + `mapa_clientes_views.py`).
- [x] **Principio IV (Aislamiento Prod/QA):** Configuración en `get_data_dir() / "maps_config.json"` (resuelto por `src/paths.py` según ambiente activo `data/` vs. `data_qa/`) y base `pedidos.sqlite3` vía `OrderStore` del ambiente activo. Pruebas aisladas en `tmp_path` sin llamadas reales a Internet.
- [x] **Principio V (Offline / PWA / Flutter):** UI Flet responsive WCAG AA y vista web responsive en `assets/js/clientes_mapa.js` validada por `npx --yes -p typescript tsc --noEmit -p tsconfig.json`. No altera `stockagent_mobile/`.
- [x] **Principio VI (Calidad y SOP):** Suite `tests/test_mapa_clientes.py` cubriendo los 6 escenarios Given/When/Then, migración v11→v12, SoD de los 6 roles, CSP, XSS, auditoría forense (`MAPS_CONFIG_ACTUALIZADA`, `CLIENTES_GEOCODIFICADOS`, `CLIENTE_UBICACION_MANUAL`) y actualización de `README.md`, ayuda interactiva y manuales por rol.

**Resultado:** Cumple los 6 principios constitucionales sin excepciones ni necesidad de ADR.

---

## 2. Resumen de Diseño Técnico

```text
[UI Flet · dlg_mapa_clientes.py (< 280 líneas)]
  • Accesible desde Sidebar y Paleta F2/Ctrl+K (admin, operador, despachador, consulta)
  • Muestra KPIs: Ubicados / Pendientes / Sin dirección / Error
  • Botón "Abrir Mapa Interactivo" → abre /mapa-clientes?dt=<token_hmac>
  • Bandeja "Sin ubicar" (admin/operador): editar dirección + "Geocodificar" + "Coordenadas manuales"
  • Botón "Geocodificar pendientes" (lote <= 25 con rate-limit 1 req/s)
  • Botón "Configurar Mapa" (solo admin/master): región por defecto ("Buenos Aires, Argentina") + habilitado
       │
       ▼
[Vista Web Protegida · GET /mapa-clientes (src/server_app/maps_routes.py)]
  • Protegida por require_document_access (sesión o ?dt=)
  • CSP exclusiva: scripts 'self' (assets/vendor/leaflet/), tiles https://*.tile.openstreetmap.org
  • Carga assets/js/clientes_mapa.js (fetch /api/v1/clientes/mapa, filtros, buscador y popups seguros)
       │
       ▼
[API REST v1 · src/api/v1/clientes_mapa.py]
  • GET  /api/v1/clientes/mapa              (admin, operador, despachador, consulta)
  • POST /api/v1/clientes/{id}/geocodificar (admin, operador)
  • POST /api/v1/clientes/geocodificar-lote (admin, operador; tope 25/ejecución)
  • PUT  /api/v1/clientes/{id}/coordenadas  (admin, operador; ajuste manual lat/lng)
  • GET/PUT /api/v1/clientes/mapa/config    (admin, master)
       │
       ├──► [Integración · src/integrations/osm_geocoder_service.py]
       │       • MapsConfigStore (default: region="Buenos Aires, Argentina", country_code="ar", habilitado=True)
       │       • NominatimGeocoder (GeocoderProtocol + TLS estricto + NoRedirectHandler + rate-limit 1.1s)
       │
       └──► [Persistencia SQLite · pedidos.sqlite3 v12 (src/orders/client_repo.py)]
               • Tabla `clientes`: lat, lng, direccion_normalizada, geocode_estado, geocode_fuente, geocoded_at
               • `actualizar_cliente` detecta cambio de dirección → resetea geocode_estado='pendiente'
```

**Decisiones clave de arquitectura:**
1. **Leaflet 100% local en `assets/vendor/leaflet/` (sin CDN de scripts):** Igual que se hizo con Three.js en Feature `014`, los scripts y hojas de estilo de Leaflet viven en `assets/vendor/leaflet/` para no relajar `script-src` ni depender de CDNs externos; únicamente los mosaicos PNG de OpenStreetMap (`https://*.tile.openstreetmap.org`) se habilitan en `img-src` de la ruta `/mapa-clientes`.
2. **Respeto estricto a la política de uso de Nominatim:** `User-Agent: StockAgent-Deposito/2.0 (geocoding-clientes)`, límite `MAX_LOTE_GEOCODIFICACION = 25`, pausa `>= 1.0 s` entre peticiones consecutivas (inyectable en `0.0 s` para tests) y caché permanente en SQLite para no repetir direcciones ya resueltas.
3. **Enlace "Cómo llegar" sin costo ni API Key:** Usa URL estándar de navegación (`https://www.openstreetmap.org/directions?to=<lat>,<lng>` y/o `https://www.google.com/maps/dir/?api=1&destination=<lat>,<lng>`) que no requiere API Key ni facturación.
4. **Kill switch operativo:** `STOCKAGENT_UI_MAPA_CLIENTES=0` oculta el módulo en caliente sin revertir la migración SQLite.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Persistencia / Esquema | `src/orders/schema.py`, `src/orders/models.py`, `src/orders/client_repo.py`, `src/orders/store.py` | Modificar | Migración idempotente `v11 -> v12` en `clientes` (`lat`, `lng`, `direccion_normalizada`, `geocode_estado`, `geocode_fuente`, `geocoded_at`), dataclass `Cliente`, invalidación al cambiar dirección y consultas para mapa/filtros (`RF-03`, `RF-05`, `RF-07`, `RF-09`) |
| Integración OSM / Nominatim | `src/integrations/osm_geocoder_service.py` | Nuevo | `GeocoderProtocol`, `MapsConfigStore` (default `"Buenos Aires, Argentina"`), `NominatimGeocoder` con TLS estricto + anti-SSRF + rate-limit y validación de coordenadas (`RF-02`, `RF-04`, `RF-10`, `RF-11`) |
| API REST v1 | `src/api/v1/clientes_mapa.py`, `src/api/v1/router.py`, `src/api/schemas.py` | Nuevo / Modificar | Endpoints `/api/v1/clientes/mapa*`, esquemas Pydantic, `require_exact_roles` SoD y auditoría (`RF-01`, `RF-02`, `RF-04`, `RF-07`..`RF-11`) |
| Servidor Web / CSP | `src/server_app/maps_routes.py`, `src/server_app/flet_patch.py`, `src/server_app/middleware.py` | Nuevo / Modificar | Ruta protegida `GET /mapa-clientes` (`require_document_access`) y CSP específica solo para `/mapa-clientes` (`RF-01`, `RF-06`, `RF-11`) |
| Frontend JS / Vendor | `assets/vendor/leaflet/*`, `assets/js/clientes_mapa.js` | Nuevo | Leaflet local (sin CDN), renderizado de pines y agrupación visual, filtros (Todos / Turno / Listos despacho), buscador, popup anti-XSS (`textContent`) y botón "Cómo llegar" (`RF-06`, `RF-07`, `RF-08`) |
| UI Flet | `src/ui/dialogs/dlg_mapa_clientes.py`, `src/ui/dialogs/mapa_clientes_views.py`, `src/ui/controllers/dialog_coordinator.py`, `src/ui/components/sidebar_config.py`, `src/ui/help/catalog_entries.py` | Nuevo / Modificar | Panel Flet modular (`< 280` líneas) con KPIs, lanzador autenticado (`/mapa-clientes?dt=`), bandeja de direcciones pendientes, ajuste manual y diálogo de configuración (`RF-01`, `RF-02`, `RF-06`, `RF-09`, `RF-10`) |
| Documentación SOP | `README.md`, `Documentacion/procedimientos/rol_{administrador,operador,despachador,consulta}.py` (+ PDFs) | Modificar | Documentar el módulo Mapa de Clientes (OpenStreetMap/Leaflet) |
| Pruebas | `tests/test_mapa_clientes.py` | Nuevo | Migración v11→v12 idempotente, caché e invalidación por dirección, Nominatim mockeado, anti-SSRF, API SoD 6 roles, CSP confinada, anti-XSS y aislamiento QA (`RF-01`..`RF-11`) |

---

## 4. Modelo de Datos y Migraciones SQLite

- **Base afectada:** `pedidos.sqlite3`
- **Versión `PRAGMA user_version`:** `11 -> 12` (`ORDERS_SCHEMA_VERSION = 12`)
- **Columnas agregadas a `clientes` (verificando `PRAGMA table_info(clientes)` para idempotencia):**
  - `lat REAL DEFAULT NULL`
  - `lng REAL DEFAULT NULL`
  - `direccion_normalizada TEXT NOT NULL DEFAULT ''`
  - `geocode_estado TEXT NOT NULL DEFAULT 'pendiente'`
  - `geocode_fuente TEXT NOT NULL DEFAULT ''`
  - `geocoded_at TEXT NOT NULL DEFAULT ''`
- **Índice nuevo:** `CREATE INDEX IF NOT EXISTS idx_clientes_geocode_estado ON clientes(geocode_estado);`
- **Compatibilidad hacia atrás:** 100% aditiva; los clientes existentes quedan en `geocode_estado='pendiente'` con `lat=NULL`, `lng=NULL` sin afectar operaciones previas.

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

### Endpoints `/api/v1/clientes`
- `GET /api/v1/clientes/mapa?filtro=todos|turno|despacho&q=` (`administrador`, `operador`, `despachador`, `consulta`): devuelve resumen de conteos (`ubicados`, `pendientes`, `sin_direccion`, `sin_resultados`, `error`), lista de pines ubicados (con `lat`, `lng`, `direccion`, `direccion_normalizada`, `pedidos_turno`, `pedidos_listos_despacho`) y lista de no ubicados.
- `POST /api/v1/clientes/{cliente_id}/geocodificar` (`administrador`, `operador`): geocodifica con Nominatim (`forzar=false` por defecto, respetando caché).
- `POST /api/v1/clientes/geocodificar-lote` (`administrador`, `operador`): geocodifica hasta `limite` (`1..25`) clientes con dirección y `geocode_estado IN ('pendiente', 'error')`.
- `PUT /api/v1/clientes/{cliente_id}/coordenadas` (`administrador`, `operador`): fija manualmente `lat`, `lng` (validando rango y excluyendo `(0, 0)`), marcando `geocode_estado='manual'`, `geocode_fuente='manual'`.
- `GET /api/v1/clientes/mapa/config` / `PUT /api/v1/clientes/mapa/config` (`administrador`, `master`): lee/actualiza `habilitado`, `region_defecto` (default `"Buenos Aires, Argentina"`) y `country_code` (default `"ar"`).

### Eventos de auditoría (`logs_auditoria`)
- `MAPS_CONFIG_ACTUALIZADA`: cambio de región por defecto o habilitación.
- `CLIENTES_GEOCODIFICADOS`: resumen de lote geocodificado (`ok`, `sin_resultados`, `errores`, usuario).
- `CLIENTE_UBICACION_MANUAL`: ajuste manual de coordenadas de un cliente.

---

## 6. Seguridad, Concurrencia y Resiliencia

- **Anti-SSRF y TLS:** Destino fijo `https://nominatim.openstreetmap.org/search` validado con `validar_url_externa_segura`, TLS 1.2+ (`crear_contexto_tls_estricto`) y `NoRedirectHandler`, timeout `8 s`.
- **CSP confinada:** Solo `/mapa-clientes` agrega `https://*.tile.openstreetmap.org` en `img-src`; `script-src` permanece en `'self'` (Leaflet local en `assets/vendor/leaflet/`).
- **Anti-XSS:** Todo texto de cliente en `assets/js/clientes_mapa.js` se inyecta con `.textContent`, nunca `innerHTML`.
- **Resiliencia offline:** Ante timeout/error de red, el cliente se marca en `geocode_estado='error'` sin lanzar 500 no controlado, y los clientes previamente cacheados siguen visibles en el mapa y resúmenes.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo de test objetivo |
| :--- | :--- | :--- |
| Escenario 1 (Migración v11→v12 + Nominatim mockeado + caché, `RF-02`..`RF-04`) | Integración SQLite + Mock | `tests/test_mapa_clientes.py` |
| Escenario 2 (Filtros Todos / Turno / Despacho + datos pin, `RF-06`..`RF-08`) | Integración API | `tests/test_mapa_clientes.py` |
| Escenario 3 (Invalidación automática al cambiar dirección, `RF-05`) | Integración SQLite | `tests/test_mapa_clientes.py` |
| Escenario 4 (`sin_resultados` + ajuste manual + validación rango, `RF-09`) | Unitario + API | `tests/test_mapa_clientes.py` |
| Escenario 5 (Matriz SoD de los 6 roles en mapa y config, `RF-01`, `RF-02`) | Seguridad / Permisos | `tests/test_mapa_clientes.py` |
| Escenario 6 (Error de red/timeout, CSP confinada, anti-XSS y QA, `RF-10`, `RF-11`) | Seguridad / Resiliencia | `tests/test_mapa_clientes.py` |

**Comandos de verificación requeridos:**
- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests Documentacion`
- `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`
- `npx --yes -p typescript tsc --noEmit -p tsconfig.json`

---

## 8. Riesgos y Plan de Rollback

- **Riesgos identificados y mitigación:**
  1. *Bloqueo temporal por tasa en Nominatim (429):* Mitigado con pausa `>= 1.0 s`, tope de `25` por lote, `User-Agent` propio y caché permanente en SQLite.
  2. *Direcciones incompletas en remitos:* Mitigado con sesgo automático `"Buenos Aires, Argentina"`, `countrycodes=ar`, bandeja *Sin ubicar* y ajuste manual de coordenadas.
  3. *Relajación indebida de CSP global:* Mitigado cargando Leaflet local (`'self'`) y habilitando `tile.openstreetmap.org` únicamente en `img-src` de `/mapa-clientes`.
- **Plan de rollback:**
  - **Inmediato:** Deshabilitar desde configuración o con `STOCKAGENT_UI_MAPA_CLIENTES=0`.
  - **Código:** `git revert` limpio; las columnas nuevas en `clientes` son aditivas con `DEFAULT` y compatibles hacia atrás.

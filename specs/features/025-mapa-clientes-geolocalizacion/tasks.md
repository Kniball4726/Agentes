# Desglose de Tareas: 025 - Mapa Interactivo de Clientes con Geolocalización (OpenStreetMap / Leaflet)

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Completed`

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Esquema SQLite (v11 → v12), Modelo y Repositorio de Clientes

- [x] **T-01** `[RF-03, RF-05, RF-07, RF-09]` Agregar migración idempotente `v11 -> v12` en `src/orders/schema.py` (`ORDERS_SCHEMA_VERSION = 12`) añadiendo `lat`, `lng`, `direccion_normalizada`, `geocode_estado`, `geocode_fuente`, `geocoded_at` e índice `idx_clientes_geocode_estado` a `clientes`. Actualizar dataclass `Cliente` (`src/orders/models.py`) y `ClientRepository` (`src/orders/client_repo.py`, delegado en `OrderStore`) con:
  - invalidación automática a `geocode_estado='pendiente'` y `lat=NULL, lng=NULL` al cambiar la dirección en `actualizar_cliente` / `obtener_o_crear_cliente`;
  - `actualizar_geolocalizacion_cliente(...)` y `fijar_coordenadas_manuales_cliente(...)` (con auditoría `CLIENTE_UBICACION_MANUAL`);
  - `listar_clientes_para_mapa(filtro="todos", busqueda="")` enriquecido con `pedidos_turno` y `pedidos_listos_despacho`, más `contar_estados_geocodificacion_clientes()`.
  - **Archivo(s):** `src/orders/schema.py`, `src/orders/models.py`, `src/orders/client_repo.py`, `src/orders/store.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/orders` y `.\.venv\Scripts\python.exe -m pytest tests/test_sqlite_closing.py tests/test_client_code_and_order_fields.py -q -p no:cacheprovider`

## Fase B · Servicio OSM / Nominatim y API REST v1

- [x] **T-02** `[RF-02, RF-04, RF-10, RF-11]` Crear `src/integrations/osm_geocoder_service.py` con:
  - `GeocoderProtocol` y `ResultadoGeocodificacion`;
  - `MapsConfigStore` persistiendo en `get_data_dir() / "maps_config.json"` con valores por defecto `habilitado=True`, `region_defecto="Buenos Aires, Argentina"`, `country_code="ar"`;
  - `validar_coordenadas_geograficas(lat, lng)` (rango `[-90, 90]`, `[-180, 180]`, no `NaN`/`Inf`, no `(0, 0)`);
  - `NominatimGeocoder` usando exclusivamente `https://nominatim.openstreetmap.org/search`, `crear_contexto_tls_estricto()`, `NoRedirectHandler`, `validar_url_externa_segura`, `User-Agent` identificatorio y sesgo geográfico automático;
  - `geocodificar_cliente_individual(...)` y `geocodificar_lote_clientes(...)` (tope `25`, pausa respetuosa configurable, caché SQLite y auditoría `CLIENTES_GEOCODIFICADOS`).
  - **Archivo(s):** `src/integrations/osm_geocoder_service.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/integrations/osm_geocoder_service.py`

- [x] **T-03** `[RF-01, RF-02, RF-04, RF-07, RF-08, RF-09, RF-10, RF-11]` Crear esquemas Pydantic en `src/api/schemas.py`, implementar router `src/api/v1/clientes_mapa.py` (`GET /mapa`, `POST /{id}/geocodificar`, `POST /geocodificar-lote`, `PUT /{id}/coordenadas`, `GET/PUT /mapa/config`) con `require_exact_roles` SoD estricto (`administrador`/`operador`/`despachador`/`consulta` en lectura; `administrador`/`operador` en escritura/geocodificación; `administrador`/`master` en config) y registrarlo en `src/api/v1/router.py`.
  - **Archivo(s):** `src/api/schemas.py`, `src/api/v1/clientes_mapa.py`, `src/api/v1/router.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/api` y `.\.venv\Scripts\python.exe -m pytest tests/test_api_v1.py -q -p no:cacheprovider`

## Fase C · Vista Web Protegida (`/mapa-clientes`), Leaflet Local y Panel Flet

- [x] **T-04** `[RF-01, RF-06, RF-07, RF-08, RF-11]` Incorporar Leaflet local en `assets/vendor/leaflet/` (sin CDN de scripts), crear `assets/js/clientes_mapa.js` (mapa interactivo, pines diferenciados por pedidos listos, agrupación visual, filtros `Todos`/`Turno`/`Despacho`, buscador, popup 100% seguro con `textContent` anti-XSS y enlace "Cómo llegar"), crear ruta protegida `GET /mapa-clientes` en `src/server_app/maps_routes.py` (`require_document_access`), registrarla en `src/server_app/flet_patch.py` y aplicar CSP confinada a `/mapa-clientes` en `src/server_app/middleware.py`.
  - **Archivo(s):** `assets/vendor/leaflet/*`, `assets/js/clientes_mapa.js`, `src/server_app/maps_routes.py`, `src/server_app/flet_patch.py`, `src/server_app/middleware.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/server_app` y `npx --yes -p typescript tsc --noEmit -p tsconfig.json`

- [x] **T-05** `[RF-01, RF-02, RF-06, RF-09, RF-10]` Crear diálogo modular Flet `src/ui/dialogs/dlg_mapa_clientes.py` (`< 280` líneas) + `src/ui/dialogs/mapa_clientes_views.py` con KPIs (*Ubicados*, *Pendientes*, *Sin dirección*), botón **Abrir Mapa Interactivo** (generando token `?dt=` seguro), bandeja de clientes sin ubicar con edición de dirección / re-geocodificación / ajuste manual de coordenadas (`administrador`/`operador`), botón **Configurar Mapa** (`administrador`/`master`) y kill switch `STOCKAGENT_UI_MAPA_CLIENTES=0`. Integrar en `dialog_coordinator.py`, `sidebar_config.py` (para `administrador`, `operador`, `despachador`, `consulta`) y ficha en `src/ui/help/catalog_entries.py`.
  - **Archivo(s):** `src/ui/dialogs/dlg_mapa_clientes.py`, `src/ui/dialogs/mapa_clientes_views.py`, `src/ui/controllers/dialog_coordinator.py`, `src/ui/components/sidebar_config.py`, `src/ui/help/catalog_entries.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/ui` y `.\.venv\Scripts\python.exe -m pytest tests/test_sdd_governance.py -q -p no:cacheprovider`

## Fase D · Pruebas Automatizadas

- [x] **T-06** `[RF-01..RF-11]` Crear suite integral `tests/test_mapa_clientes.py` cubriendo los 6 escenarios Given/When/Then:
  - migración `v11 -> v12` idempotente y preservación de clientes existentes;
  - geocodificación Nominatim mockeada con sesgo `"Buenos Aires, Argentina"`, caché SQLite (0 re-llamadas) y tope de lote;
  - invalidación automática al cambiar dirección;
  - manejo de `sin_resultados`, error de red/timeout y ajuste manual de coordenadas (validando rango y rechazando `(0, 0)`);
  - filtros `todos` / `turno` / `despacho` + búsqueda;
  - matriz SoD de los 6 roles en lectura, escritura/geocodificación y configuración + `401` sin sesión;
  - ruta `/mapa-clientes` protegida con `?dt=`, CSP confinada solo a `/mapa-clientes`, verificación anti-XSS en `assets/js/clientes_mapa.js` y aislamiento QA Sandbox.
  - **Archivo(s):** `tests/test_mapa_clientes.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_mapa_clientes.py -v -p no:cacheprovider`

## Fase E · Refactorización Modular, Documentación y Cierre de Calidad

- [x] **T-07** Pase obligatorio de refactorización modular (SRP / composición pura): revisar archivos nuevos y modificados, verificar diálogos `< 300` líneas, ausencia de ciclos y preservación de contratos públicos.
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_mapa_clientes.py tests/test_sdd_governance.py tests/test_sqlite_closing.py -q -p no:cacheprovider`

- [x] **T-08** Actualizar documentación operativa: `README.md`, `Documentacion/procedimientos/rol_{administrador,operador,despachador,consulta}.py`, regenerar los 4 `Documentacion/Manual_<Rol>.pdf` afectados y validar `compileall -q Documentacion`.
  - **Archivo(s):** `README.md`, `Documentacion/procedimientos/rol_*.py`, `Documentacion/Manual_*.pdf`
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q Documentacion`

- [x] **T-09** Ejecutar puertas de CI completas: `ruff check src tests`, `compileall -q src tests Documentacion`, `pytest tests/ -q -p no:cacheprovider` y `npx --yes -p typescript tsc --noEmit -p tsconfig.json`.
  - **Verificación:** 0 errores en lint, compilación, suite completa y checkJs.

- [x] **T-10** Ejecutar auditoría final `sdd-verify`, marcar `spec.md` como `Implemented`, `plan.md` y `tasks.md` como `Completed`, y actualizar `specs/features/README.md` y `MEMORY.md`.
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sdd_governance.py -q -p no:cacheprovider`

---

## Registro de Desviaciones o Notas de Implementación

> Registrar aquí cualquier ajuste menor respecto a `plan.md` descubierto durante la ejecución (si cambia el alcance funcional, actualizar primero `spec.md`).

- **Verificación TypeScript (`checkJs`):** Ejecutado con Node `v26.15.1` (`npx --yes -p typescript tsc --noEmit -p tsconfig.json` y `tsconfig.sw.json`) con **0 errores** sobre `assets/js/clientes_mapa.js` y `assets/types/clientes_mapa.d.ts`.
- **Mejora de trazabilidad en UI/Sidebar:** Se agregó entrada dedicada `"Mapa de Clientes (Config)"` en `INTEGRACIONES` para el rol `master` (y su ficha en `src/ui/help/catalog_entries.py`), manteniendo el bloqueo SoD total sobre datos operativos de clientes/pedidos.

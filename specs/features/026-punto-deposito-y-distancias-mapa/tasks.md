# Desglose de Tareas: 026 - Punto del Depósito (Pasteur 731), Distancias y Ruta por Calles en el Mapa de Clientes

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Completed`

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Configuración del Depósito y Dominio de Distancias / Ruteo

- [x] **T-01** `[RF-01, RF-11]` Extender `MapsConfig` y `MapsConfigStore` en `src/integrations/maps_config_store.py` con `deposito_nombre`, `deposito_direccion`, `deposito_lat`, `deposito_lng` (defaults: `"Depósito Pasteur"`, `"Pasteur 731, Buenos Aires, Argentina"`, `-34.60069`, `-58.40195`), carga 100% retrocompatible y validación de coordenadas. — Archivo(s): `src/integrations/maps_config_store.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/integrations/maps_config_store.py`
- [x] **T-02** `[RF-03, RF-07, RF-09, RF-11]` Crear módulo `src/integrations/osm_routing_service.py` con `haversine_km`, `ResultadoRutaMapa`, `RouteProviderProtocol`, `OsrmRouteService` (HTTPS estricto + `validar_url_externa_segura` + `NoRedirectHandler` + caché TTL thread-safe + invalidación) y `calcular_ruta_deposito_a_cliente` con degradación a `modo="linea_recta"`. — Archivo(s): `src/integrations/osm_routing_service.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/integrations/osm_routing_service.py`

## Fase B · Contratos API REST v1 y Control SoD

- [x] **T-03** `[RF-01, RF-03, RF-07, RF-09, RF-10]` Extender esquemas Pydantic en `src/api/schemas.py` (`DepositoMapaResponse`, `RutaClienteMapaResponse`, `distancia_deposito_km` en `ClienteMapaItemResponse`, `deposito` en `ClientesMapaResponse`, campos del depósito en `MapsConfig*`) e implementar en `src/api/v1/clientes_mapa.py`: `deposito` + `distancia_deposito_km` en `GET /clientes/mapa`, `GET /clientes/{cliente_id}/ruta` con `_require_mapa_read_access` y `get_route_service`, y actualización/geocodificación/invalidación de caché del depósito en `PUT /clientes/mapa/config` con auditoría. — Archivo(s): `src/api/schemas.py`, `src/api/v1/clientes_mapa.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/api`

## Fase C · Interfaz Web Leaflet y Diálogo Flet

- [x] **T-04** `[RF-02, RF-04, RF-05, RF-06, RF-08, RF-09, RF-11]` Actualizar `src/server_app/maps_routes.py`, `assets/types/clientes_mapa.d.ts` y `assets/js/clientes_mapa.js` (con módulo auxiliar cohesivo `assets/js/clientes_mapa_geo.js` si aplica para evitar monolito JS) para: marcador fijo del depósito Pasteur 731, botón **Centrar en Depósito**, selector de orden (**Alfabético** / **Más cercanos**), distancia Haversine en tarjeta y popup, **Cómo llegar (OSM)** desde el depósito, botón **Ver ruta por calles**, dibujo de polilínea real/punteada y botón **Limpiar ruta** (100% anti-XSS con `textContent`). — Archivo(s): `src/server_app/maps_routes.py`, `assets/types/clientes_mapa.d.ts`, `assets/js/clientes_mapa.js`, `assets/js/clientes_mapa_geo.js` *(opcional)*
  - **Verificación:** `node --check assets/js/clientes_mapa.js` y `tsc --noEmit -p tsconfig.json` + `tsc --noEmit -p tsconfig.sw.json`
- [x] **T-05** `[RF-01, RF-10]` Actualizar `construir_dialogo_config_mapa` en `src/ui/dialogs/mapa_clientes_modales.py` para editar nombre, dirección y coordenadas del depósito (con botón de geocodificación opcional, auditoría e invalidación de caché de rutas). — Archivo(s): `src/ui/dialogs/mapa_clientes_modales.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/ui/dialogs/mapa_clientes_modales.py`

## Fase D · Pruebas Automatizadas

- [x] **T-06** `[RF-01..RF-11]` Crear suite integral `tests/test_mapa_deposito_rutas.py` cubriendo los 8 escenarios Given/When/Then (defaults Pasteur 731, retrocompatibilidad JSON, Haversine, OSRM mock + caché + invalidación + fallback offline, matriz SoD de los 6 roles, `401`/`403`/`400`/`404`, auditoría de edición del depósito, aislamiento Prod/QA, CSP `connect-src 'self'` y anti-XSS JS). — Archivo(s): `tests/test_mapa_deposito_rutas.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_mapa_deposito_rutas.py tests/test_mapa_clientes.py -v -p no:cacheprovider`

## Fase E · Refactorización Modular, Documentación y Cierre de Calidad

- [x] **T-07** Pase obligatorio de refactorización modular (SRP / composición pura): revisar todo el código nuevo y modificado en Python y JS, manteniendo módulos cohesivos, sin ciclos y diálogos Flet `< 300` líneas.
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_mapa_deposito_rutas.py tests/test_mapa_clientes.py tests/test_sdd_governance.py -q -p no:cacheprovider`
- [x] **T-08** Actualizar documentación operativa (`README.md`, `src/ui/help/catalog_entries.py`, fichas en `Documentacion/procedimientos/` afectadas + regenerar PDFs correspondientes y validar `compileall -q Documentacion`).
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q Documentacion`
- [x] **T-09** Ejecutar puertas de CI completas: `ruff check src tests`, `compileall -q src tests`, `tsc --noEmit` (`tsconfig.json` y `tsconfig.sw.json`) y `pytest tests/ -q -p no:cacheprovider`.
  - **Verificación:** 0 errores en lint, compilación, TypeScript y pruebas.
- [x] **T-10** Ejecutar auditoría final `sdd-verify`, marcar `spec.md` como `Implemented`, `plan.md` y `tasks.md` como `Completed`, y actualizar `specs/features/README.md` y `MEMORY.md`.
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sdd_governance.py -q -p no:cacheprovider`

---

## Registro de Desviaciones o Notas de Implementación

- *(Sin desviaciones)*

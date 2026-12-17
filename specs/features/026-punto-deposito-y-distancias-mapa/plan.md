# Plan Técnico: 026 - Punto del Depósito (Pasteur 731), Distancias y Ruta por Calles en el Mapa de Clientes

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed`
- **Fecha:** `2026-12-17`
- **ADRs relacionados:** `Ninguno` (extensión retrocompatible de `MapsConfigStore`, dominio puro de distancias, cliente OSRM desacoplado por `Protocol` y endpoints `/api/v1/clientes/...`; sin migración SQLite ni excepciones a la constitución)

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** Sin cambios ni migraciones en esquemas SQLite (`ORDERS_SCHEMA_VERSION` permanece en `12`). Lectura de clientes mediante métodos existentes de `OrderStore` (`sqlite_connection`). La configuración del depósito persiste atómicamente (`tmp -> os.replace`) en `get_data_dir() / "maps_config.json"`.
- [x] **Principio II (IAM / SoD / Seguridad):** Control SoD estricto en servidor: lectura de mapa y cálculo de ruta (`GET /api/v1/clientes/{id}/ruta`) usan `_require_mapa_read_access` (`administrador`, `operador`, `despachador`, `consulta`; bloquea `picker` y `master` con `403`, y sin sesión/`?dt=` con `401`). Edición del depósito en `PUT /api/v1/clientes/mapa/config` exige `require_exact_roles("administrador", "master")` con auditoría `MAPS_CONFIG_ACTUALIZADA`. Cliente OSRM confinado exclusivamente a `https://router.project-osrm.org/route/v1/driving/...` con `validar_url_externa_segura`, `NoRedirectHandler`, `crear_contexto_tls_estricto()`, tope de respuesta (`512 KB`) y sin relajar `connect-src 'self'` en CSP. Frontend estrictamente anti-XSS (`textContent`).
- [x] **Principio III (Composición Pura):** Separación modular acíclica:
  - Dominio puro de distancias (`haversine_km`, `formatear_distancia_es`) y proveedor de rutas (`RouteProviderProtocol`, `OsrmRouteService` con caché TTL acotada) en nuevo módulo cohesivo `src/integrations/osm_routing_service.py`.
  - Extensión retrocompatible de `MapsConfig` / `MapsConfigStore` en `src/integrations/maps_config_store.py`.
  - Inyección de dependencias FastAPI (`get_route_service`) mockeable con `dependency_overrides` en tests (0 llamadas reales a Internet en CI).
  - Ningún diálogo UI Flet supera 300 líneas (`dlg_mapa_clientes.py` y `mapa_clientes_modales.py` se mantienen modulares).
- [x] **Principio IV (Aislamiento Prod/QA):** `MapsConfigStore` resuelve `get_data_dir() / "maps_config.json"` mediante `src/paths.py` / `src/core/environment.py`. Todas las pruebas corren en `tmp_path` con dobles de prueba inyectados.
- [x] **Principio V (Offline / PWA / Flutter):** Distancias Haversine 100% offline/locales; degradación elegante a línea guía punteada cuando OSRM no responde o no hay red. `assets/js/clientes_mapa.js` y `assets/types/clientes_mapa.d.ts` validados con `tsc --noEmit`. No toca `stockagent_mobile/`.
- [x] **Principio VI (Calidad y SOP):** Pruebas unitarias, integración API/SoD, caché/fallback OSRM, CSP/anti-XSS, `ruff`, `compileall`, `pytest`, `tsc --noEmit` y actualización de `README.md` y manuales/ayuda.

**Resultado:** Cumple los 6 principios constitucionales sin excepciones ni necesidad de ADR.

---

## 2. Resumen de Diseño Técnico

La solución extiende la Feature `025` con **tres piezas modulares desacopladas** sin tocar el esquema SQLite:

```text
[Config · get_data_dir()/maps_config.json]
   MapsConfigStore (retrocompatible):
     deposito_nombre    = "Depósito Pasteur"
     deposito_direccion = "Pasteur 731, Buenos Aires, Argentina"
     deposito_lat       = -34.60069
     deposito_lng       = -58.40195
          │
          ├──► [Dominio puro + Ruteo · src/integrations/osm_routing_service.py]
          │      • haversine_km(lat1, lng1, lat2, lng2) -> float
          │      • RouteProviderProtocol / OsrmRouteService (HTTPS + anti-SSRF + NoRedirect + TTL cache)
          │      • calcular_ruta_deposito_a_cliente(...) -> ResultadoRutaMapa (con fallback limpio)
          │
          ├──► [API v1 · src/api/v1/clientes_mapa.py + src/api/schemas.py]
          │      • GET /api/v1/clientes/mapa → agrega `deposito` y `distancia_deposito_km` en cada cliente
          │      • GET /api/v1/clientes/{id}/ruta → ruta real por calles (OSRM + caché) o fallback Haversine
          │      • GET/PUT /api/v1/clientes/mapa/config → lee/actualiza dirección/coordenadas del depósito (geocodificación opcional + auditoría)
          │
          ├──► [UI Web Leaflet · src/server_app/maps_routes.py + assets/js/clientes_mapa.js]
          │      • Marcador fijo diferenciado del Depósito Pasteur + botón "Centrar en Depósito"
          │      • Distancia Haversine en tarjeta y popup + selector "Orden: Alfabético / Más cercanos"
          │      • "Cómo llegar (OSM)" con ?route=dep_lat,dep_lng;cli_lat,cli_lng
          │      • Botón "Ver ruta por calles" → dibuja polilínea real (o punteada fallback) + botón "Limpiar ruta"
          │
          └──► [UI Flet · src/ui/dialogs/mapa_clientes_modales.py]
                 • Campos editables de Nombre, Dirección y Lat/Lng del depósito + botón "Ubicar dirección"
```

**Decisiones técnicas clave:**

1. **Defaults seguros listos offline para Pasteur 731:** Si `maps_config.json` no existe o es de Feature `025` (sin claves `deposito_*`), `MapsConfigStore.cargar()` completa automáticamente `Depósito Pasteur` · `Pasteur 731, Buenos Aires, Argentina` · `(-34.60069, -58.40195)`. Si `administrador`/`master` cambia la dirección en `PUT /api/v1/clientes/mapa/config` (o en el diálogo Flet) con `geocodificar_deposito=True` y sin coordenadas manuales explícitas, se geocodifica una sola vez vía `GeocoderProtocol` y se guarda el resultado atómicamente.
2. **Proxy backend para OSRM (cero relajación de CSP):** El navegador nunca llama directo a `router.project-osrm.org`; llama a `GET /api/v1/clientes/{id}/ruta?dt=...` (o con sesión Bearer/API Key). El backend consulta `https://router.project-osrm.org/route/v1/driving/{dep_lng},{dep_lat};{cli_lng},{cli_lat}?overview=full&geometries=geojson` pasando por `validar_url_externa_segura` + `crear_contexto_tls_estricto()` + `NoRedirectHandler`, parsea las coordenadas `[lng, lat]` → `[[lat, lng], ...]` (máx. 2000 puntos por seguridad) y las cachea en memoria por clave `(dep_lat_r, dep_lng_r, cli_lat_r, cli_lng_r)` con TTL `30 min` y límite FIFO de `256` entradas (invalidada automáticamente al cambiar el depósito).
3. **Degradación elegante sin romper la experiencia:** Si `cfg.habilitado` es `False` o OSRM falla/timeout, `GET /api/v1/clientes/{id}/ruta` devuelve `200 OK` con `modo="linea_recta"`, `distancia_km=<haversine>`, `duracion_min=None`, `geometria=[[dep_lat, dep_lng], [cli_lat, cli_lng]]` y `mensaje="No se pudo consultar la ruta por calles; se muestra distancia en línea recta."`. Así el frontend siempre puede trazar una línea punteada clara sin errores crípticos.
4. **Enlace OSM Directions origen→destino:** En `construirPopup`, cuando existe `depositoActual`, el link usa `https://www.openstreetmap.org/directions?engine=fossgis_osrm_car&route=${depLat},${depLng};${cliLat},${cliLng}` (con fallback a `?to=...` si faltaran coordenadas del depósito).
5. **Modularidad de `assets/js/clientes_mapa.js`:** Si al agregar el depósito, ordenamiento y capa de ruta `clientes_mapa.js` crece demasiado, extraer helpers puros de distancia/formato/ruta o mantener funciones cortas cohesivas pasando `tsc --noEmit` sin errores y respetando el test anti-XSS (`innerHTML`/`outerHTML` prohibidos).

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Integraciones / Config | `src/integrations/maps_config_store.py` | Modificar | Campos `deposito_nombre`, `deposito_direccion`, `deposito_lat`, `deposito_lng` con defaults `Pasteur 731`, validación de coordenadas y carga retrocompatible (`RF-01`, `RF-11`) |
| Integraciones / Ruteo | `src/integrations/osm_routing_service.py` | Nuevo | `haversine_km`, `ResultadoRutaMapa`, `RouteProviderProtocol`, `OsrmRouteService` (HTTPS estricto + anti-SSRF + caché TTL acotada), `calcular_ruta_deposito_a_cliente` e invalidación de caché (`RF-03`, `RF-07`, `RF-09`, `RF-11`) |
| API REST v1 | `src/api/schemas.py`, `src/api/v1/clientes_mapa.py` | Modificar | `DepositoMapaResponse`, `RutaClienteMapaResponse`, `distancia_deposito_km` en `ClienteMapaItemResponse`, `deposito` en `ClientesMapaResponse`, extensión de `MapsConfig*`, endpoint `GET /api/v1/clientes/{id}/ruta` con SoD (`RF-01`, `RF-03`, `RF-07`, `RF-09`, `RF-10`) |
| UI Web Mapa | `src/server_app/maps_routes.py`, `assets/js/clientes_mapa.js`, `assets/types/clientes_mapa.d.ts` | Modificar | Botón **Centrar en Depósito**, selector de orden (`Alfabético` / `Más cercanos`), botón **Limpiar ruta**, marcador fijo del depósito, distancia en tarjeta/popup, **Cómo llegar** con origen depósito y trazado de ruta real / línea guía punteada (`RF-02`, `RF-04`, `RF-05`, `RF-06`, `RF-08`, `RF-09`, `RF-11`) |
| UI Flet | `src/ui/dialogs/mapa_clientes_modales.py` | Modificar | Campos de nombre, dirección y lat/lng del depósito en **Configurar Mapa** (`administrador`/`master`) con opción de geocodificar dirección (`RF-01`, `RF-10`) |
| Documentación SOP | `README.md`, `Documentacion/procedimientos/rol_administrador.py`, `rol_operador.py`, `rol_despachador.py`, `rol_consulta.py` (+ PDFs), `src/ui/help/catalog_entries.py` | Modificar | Documentar pin del Depósito Pasteur 731, distancias y trazado de rutas por calles |
| Pruebas | `tests/test_mapa_deposito_rutas.py` (y extensión menor en `tests/test_mapa_clientes.py` si aplica) | Nuevo | Cobertura de los 8 escenarios Given/When/Then: Haversine, defaults Pasteur 731, OSRM mock + caché + fallback offline, SoD 6 roles, auditoría, aislamiento Prod/QA y anti-XSS/CSP |

**No se modifica:** `src/orders/schema.py` (sin migración SQLite), `src/inventory/`, `stockagent_mobile/`, `assets/sw.js`.

---

## 4. Modelo de Datos y Migraciones SQLite

**Sin cambios en esquemas SQLite.** (`ORDERS_SCHEMA_VERSION = 12` intacta).

- **Persistencia de configuración:** `get_data_dir() / "maps_config.json"` (aislado por ambiente: `data/maps_config.json` en Producción, `data_qa/maps_config.json` en QA):
  ```json
  {
    "habilitado": true,
    "region_defecto": "Buenos Aires, Argentina",
    "country_code": "ar",
    "deposito_nombre": "Depósito Pasteur",
    "deposito_direccion": "Pasteur 731, Buenos Aires, Argentina",
    "deposito_lat": -34.60069,
    "deposito_lng": -58.40195
  }
  ```
- **Retrocompatibilidad:** Si el archivo existente no tiene claves `deposito_*`, se completan en lectura con los defaults de `Depósito Pasteur` (`Pasteur 731, Buenos Aires, Argentina`, `-34.60069`, `-58.40195`).

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

### Dominio puro y ruteo — `src/integrations/osm_routing_service.py`

```python
OSRM_ROUTE_URL_TEMPLATE = (
    "https://router.project-osrm.org/route/v1/driving/"
    "{orig_lng:.6f},{orig_lat:.6f};{dest_lng:.6f},{dest_lat:.6f}"
    "?overview=full&geometries=geojson"
)

@dataclass(frozen=True)
class ResultadoRutaMapa:
    modo: str                    # "calles" | "linea_recta"
    distancia_km: float
    distancia_linea_recta_km: float
    duracion_min: float | None
    geometria: tuple[tuple[float, float], ...]  # pares (lat, lng)
    desde_cache: bool = False
    fuente: str = "osrm"         # "osrm" | "haversine"
    mensaje: str = ""

@runtime_checkable
class RouteProviderProtocol(Protocol):
    def calcular_ruta(
        self,
        origen_lat: float,
        origen_lng: float,
        destino_lat: float,
        destino_lng: float,
    ) -> ResultadoRutaMapa: ...

def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float: ...
```

### API REST v1 — `src/api/v1/clientes_mapa.py`

1. **`GET /api/v1/clientes/mapa`** *(extensión aditiva retrocompatible)*:
   - Agrega al response raíz:
     ```json
     "deposito": {
       "nombre": "Depósito Pasteur",
       "direccion": "Pasteur 731, Buenos Aires, Argentina",
       "lat": -34.60069,
       "lng": -58.40195
     }
     ```
   - Agrega a cada ítem de `clientes`: `"distancia_deposito_km": 3.42` (`float | None`, redondeado a 2 decimales).
2. **`GET /api/v1/clientes/{cliente_id}/ruta`** *(nuevo)*:
   - Auth: `_require_mapa_read_access` (Bearer / `X-Auth-Token` / `X-API-Key` / `?dt=` acotado a `mapa-clientes`; roles `administrador`, `operador`, `despachador`, `consulta`).
   - Respuestas:
     - `200 OK` → `RutaClienteMapaResponse` (`cliente_id`, `cliente_nombre`, `deposito`, `modo`, `distancia_km`, `distancia_linea_recta_km`, `duracion_min`, `geometria`, `desde_cache`, `fuente`, `mensaje`).
     - `400 Bad Request` si el cliente no tiene coordenadas válidas.
     - `401 Unauthorized` / `403 Forbidden` según matriz SoD.
     - `404 Not Found` si el cliente no existe o está inactivo.
3. **`GET /api/v1/clientes/mapa/config` y `PUT /api/v1/clientes/mapa/config`** *(extensión aditiva)*:
   - Incluyen `deposito_nombre`, `deposito_direccion`, `deposito_lat`, `deposito_lng` y flag opcional `geocodificar_deposito: bool = False` en `PUT`.
   - Auditoría: registra `MAPS_CONFIG_ACTUALIZADA` incluyendo dirección y coordenadas del depósito cuando se guarda.

### Contratos de tipos JS — `assets/types/clientes_mapa.d.ts`

- Extender `L.Layer` / `L.LeafletMap` con `L.polyline(...)` y `L.divIcon(...)` / `L.marker(...)` para el pin del depósito y la capa de ruta.
- Agregar `DepositoMapaDTO` y `RutaClienteMapaApiResponse`, y `distancia_deposito_km: number | null` en `ClienteMapaDTO`.

---

## 6. Seguridad, Concurrencia y Resiliencia

- **Control de acceso (SoD):** `GET /clientes/{id}/ruta` comparte exactamente `_require_mapa_read_access` (4 roles de lectura, rechazo `403` para `picker`/`master`). `PUT /clientes/mapa/config` exige `require_exact_roles("administrador", "master")`.
- **Anti-SSRF y red externa:** `OsrmRouteService` solo construye URLs hacia `https://router.project-osrm.org/route/v1/driving/...`, pasa por `validar_url_externa_segura`, usa `NoRedirectHandler`, `crear_contexto_tls_estricto()`, timeout `8s` y lectura acotada (`512 KB`). El cliente nunca inyecta URLs arbitrarias.
- **CSP confinada:** Al hacer el ruteo desde el backend, `/mapa-clientes` conserva `connect-src 'self'` y `Referrer-Policy: strict-origin-when-cross-origin`.
- **Concurrencia y caché:** Caché en memoria protegida con `threading.Lock`, TTL `1800 s`, tope `256` entradas (evicción FIFO) e invalidación inmediata al guardar una nueva ubicación del depósito.
- **Resiliencia offline:** Haversine nunca toca red; OSRM degrada a `modo="linea_recta"` con línea guía punteada y mensaje claro ante cualquier `OSError`, `URLError`, timeout, HTTP != 200 o JSON malformado.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo de test objetivo |
| :--- | :--- | :--- |
| Escenario 1 (`RF-01`, `RF-02`) · Default Pasteur 731 y marcador/botón depósito | Unitario + API + HTML/JS | `tests/test_mapa_deposito_rutas.py` |
| Escenario 2 (`RF-03`, `RF-04`, `RF-05`) · Haversine exacto, formato y orden por cercanía | Unitario + Integración API | `tests/test_mapa_deposito_rutas.py` |
| Escenario 3 (`RF-06`) · Link "Cómo llegar" origen depósito → cliente | Inspección contrato JS/HTML | `tests/test_mapa_deposito_rutas.py` |
| Escenario 4 (`RF-07`, `RF-08`) · Ruta OSRM mockeada, geometría `[lat, lng]` y caché | Unitario + Integración API | `tests/test_mapa_deposito_rutas.py` |
| Escenario 5 (`RF-09`) · Fallback offline/error OSRM → `modo="linea_recta"` | Integración / Resiliencia | `tests/test_mapa_deposito_rutas.py` |
| Escenario 6 (`RF-01`, `RF-10`) · Editar depósito + geocodificar + auditoría + invalidar caché | Integración API + Config | `tests/test_mapa_deposito_rutas.py` |
| Escenario 7 (`RF-07`, `RF-10`) · Matriz SoD 6 roles, `401`, `403`, `400` sin coords, `404` | Seguridad / Permisos | `tests/test_mapa_deposito_rutas.py` |
| Escenario 8 (`RF-11`) · Aislamiento Prod/QA, retrocompatibilidad `maps_config.json`, CSP `connect-src 'self'` y anti-XSS | Seguridad / Regresión | `tests/test_mapa_deposito_rutas.py` |

**Comandos de verificación requeridos (al implementar):**
- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests`
- `.\.venv\Scripts\python.exe -m pytest tests/test_mapa_deposito_rutas.py tests/test_mapa_clientes.py tests/test_sdd_governance.py -q -p no:cacheprovider`
- `tsc --noEmit -p tsconfig.json` y `tsc --noEmit -p tsconfig.sw.json`
- `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`

---

## 8. Riesgos y Plan de Rollback

- **Riesgos identificados y mitigación:**
  1. *Indisponibilidad o rate-limit de `router.project-osrm.org`*: Mitigado con consultas solo bajo demanda (1 cliente por clic), caché TTL 30 min y degradación automática a línea guía Haversine sin error bloqueante.
  2. *Desfase mínimo de coordenadas por defecto de Pasteur 731*: Mitigado permitiendo a `administrador`/`master` pulsar "Ubicar dirección" (Nominatim) o ajustar `lat`/`lng` exactos en *Configurar Mapa* con auditoría.
  3. *Crecimiento del archivo `assets/js/clientes_mapa.js`*: Mitigado manteniendo funciones cortas y cohesivas (o extrayendo helpers a `assets/js/clientes_mapa_rutas.js` cargado antes si supera umbral de legibilidad) y validando tipado con `tsc --noEmit`.
- **Plan de rollback:**
  - Al no haber migración SQLite y ser todos los campos nuevos aditivos con defaults en `maps_config.json`, revertir el commit vuelve limpiamente a Feature `025` sin pérdida de datos; y `STOCKAGENT_UI_MAPA_CLIENTES=0` sigue apagando todo el módulo de inmediato.

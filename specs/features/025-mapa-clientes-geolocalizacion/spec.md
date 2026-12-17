# Especificación Funcional: 025 - Mapa Interactivo de Clientes con Geolocalización (OpenStreetMap / Leaflet)

- **ID:** `025-mapa-clientes-geolocalizacion`
- **Estado:** `Implemented`
- **Autor:** Equipo StockAgent
- **Fecha:** `2026-12-17`
- **Módulos / Superficies estimadas:** `Backend` (geocodificación Nominatim con caché SQLite, configuración y API v1) · `UI Web / Flet` (apartado Mapa de Clientes y gestión de direcciones pendientes) · `Seguridad / CSP` · `Documentación SOP`

---

## 1. Resumen y Problema a Resolver

StockAgent mantiene un padrón centralizado de clientes (`nombre`, `codigo`, `direccion`) que se enriquece automáticamente al cargar remitos o editar clientes, pero hoy esa información solo puede consultarse como texto plano en listados o dentro de cada pedido.

En la operación diaria de logística, planificación de repartos, atención al cliente y supervisión comercial, visualizar **dónde está ubicado cada cliente en un mapa interactivo** permite:
- Agrupar entregas por zona geográfica y organizar recorridos de reparto propio o comisionistas.
- Identificar rápidamente qué pedidos del turno o listos para despacho pertenecen a una misma zona.
- Detectar direcciones incompletas o ambiguas antes de que salga el transporte.
- Abrir en un clic la ruta directa hacia un cliente desde sus coordenadas exactas.

Esta funcionalidad agrega un apartado **Mapa de Clientes** basado en **OpenStreetMap + Leaflet** y geocodificación con **Nominatim** (100% gratuito, sin API Key ni tarjeta de crédito), con **caché persistente de coordenadas en SQLite** (geocodificando cada dirección una sola vez con sesgo por defecto en **Buenos Aires, Argentina**) y una bandeja para corregir direcciones no ubicadas o fijar coordenadas manualmente.

---

## 2. Alcance

### Incluido (In Scope)

- **Apartado "Mapa de Clientes"** accesible desde el menú lateral y paleta rápida (`F2` / `Ctrl+K`) para los roles habilitados.
- **Geocodificación gratuita con Nominatim (OpenStreetMap) y caché persistente:** Conversión de la dirección textual de cada cliente a coordenadas (`latitud`, `longitud`) y dirección normalizada, guardando el resultado para no repetir consultas mientras la dirección no cambie y respetando el límite responsable de tasa (*rate-limit* `<= 1 req/s`).
- **Re-geocodificación automática al cambiar dirección:** Si se modifica la dirección de un cliente, sus coordenadas previas se invalidan automáticamente y vuelve a estado `pendiente`.
- **Sesgo geográfico configurable con valor por defecto `"Buenos Aires, Argentina"`:** Permite resolver direcciones de remitos que solo indican calle y altura, editable por `administrador` o `master`.
- **Visualización interactiva en mapa (Leaflet + OpenStreetMap):**
  - Un marcador por cada cliente ubicado (`estado = ok | manual`), con agrupación visual cuando hay varios pines cercanos y ajuste automático de encuadre (*bounds*).
  - Filtros operativos: **Todos los clientes ubicados**, **Con pedidos en turno actual**, **Con pedidos armados / listos para despacho** y buscador rápido por nombre, código o dirección.
  - Ficha emergente al hacer clic en un pin: nombre, código, dirección registrada y normalizada, resumen de pedidos activos/pendientes y botón **"Cómo llegar"** (abre ruta por coordenadas en nueva pestaña).
- **Bandeja de clientes sin ubicar y ajuste manual:** Listado de clientes sin dirección o no encontrados por Nominatim, permitiendo a `administrador` u `operador` corregir la dirección y re-geocodificar, o ingresar manualmente coordenadas válidas (`lat`, `lng`).
- **Configuración del módulo de mapa:** Habilitar/deshabilitar geocodificación saliente y ajustar la región por defecto (valor inicial `"Buenos Aires, Argentina"`).
- **Aislamiento total Prod vs. QA Sandbox** y operación segura sin conexión a Internet (mostrando igual todos los clientes ya cacheados).

### Excluido explícitamente (Out of Scope)

- Servicios pagos o con API Key obligatoria (Google Maps Platform, Mapbox).
- Optimización algorítmica automática de rutas multi-parada (VRP) o seguimiento GPS en vivo de vehículos.
- Integración del mapa dentro de la aplicación móvil Flutter (`stockagent_mobile/`, que opera como Terminal Lector).
- Modificación de stock, remitos o facturación desde el mapa.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Solo configuración de infraestructura del mapa (región / habilitación), sin acceso al padrón operativo de pedidos.** | Por constitución (Principio II), `master` administra seguridad e infraestructura y **no** opera pedidos ni padrón comercial en jornada. Todo cambio de configuración queda auditado. |
| `administrador` | **Acceso completo:** ver mapa, filtros, configurar región/habilitación, geocodificar en lote, corregir direcciones y fijar coordenadas manuales. | Cambios de configuración, lotes geocodificados y ajustes manuales quedan auditados con usuario y fecha/hora. |
| `operador` | **Ver mapa, filtrar clientes/pedidos, corregir direcciones, geocodificar individual/lote y fijar coordenadas manuales.** | No puede modificar la configuración global de infraestructura del mapa. |
| `despachador` | **Ver mapa en modo consulta logística (todos / turno / listos para despacho) y abrir "Cómo llegar".** | Solo lectura: no edita direcciones, no fija coordenadas ni modifica configuración. |
| `picker` | **Sin acceso.** | Por SoD, `picker` opera stock/picking y no accede al padrón geográfico de clientes. |
| `consulta` | **Ver mapa en modo estrictamente solo lectura.** | No puede editar direcciones, lanzar geocodificación ni modificar configuración. |
| Sin sesión | **Sin acceso.** | Tanto la vista del mapa como los datos geográficos y la configuración exigen sesión autenticada válida. |

**Regla SoD:** Todos los permisos se validan obligatoriamente en el servidor antes de consultar clientes, geocodificar o modificar configuración.

---

## 4. Requisitos Funcionales

- **RF-01 (Exclusividad de acceso y SoD):** El apartado **Mapa de Clientes** solo debe ser accesible para `administrador`, `operador`, `despachador` y `consulta`, bloqueando en servidor a `picker`, `master` (vista operativa) y usuarios sin sesión. La configuración global del servicio de mapas debe ser exclusiva de `administrador` y `master`.
- **RF-02 (Configuración de región por defecto y habilitación):** El sistema debe inicializar la región de sesgo geográfico en **`"Buenos Aires, Argentina"`** (editable por `administrador`/`master`) y permitir habilitar o pausar las consultas salientes de geocodificación sin requerir API Key ni credenciales pagas.
- **RF-03 (Persistencia y caché de coordenadas por cliente):** Cada cliente debe almacenar `latitud`, `longitud`, dirección normalizada, estado de geocodificación (`pendiente`, `ok`, `sin_resultados`, `error`, `manual`), fuente (`nominatim` o `manual`) y marca temporal, preservando intactos todos los clientes existentes.
- **RF-04 (Geocodificación bajo demanda y en lote respetando rate-limit):** El sistema debe permitir geocodificar un cliente individual o un lote de clientes pendientes (máximo configurable por lote, tope seguro `<= 25` por ejecución y espera respetuosa `>= 1 s` entre consultas a Nominatim), consultando únicamente direcciones no cacheadas y persistiendo cada resultado.
- **RF-05 (Invalidación automática al cambiar dirección):** Cuando se edite la dirección de un cliente y cambie el texto normalizado, el sistema debe invalidar automáticamente las coordenadas anteriores y marcarlo como `pendiente` para evitar mostrar una ubicación obsoleta.
- **RF-06 (Visualización interactiva en mapa Leaflet + OpenStreetMap):** El apartado debe mostrar un mapa interactivo con pines para todos los clientes en estado `ok` o `manual`, diferenciando visualmente clientes con pedidos listos/activos y ajustando el encuadre (*bounds*) al conjunto filtrado.
- **RF-07 (Filtros operativos y buscador en el mapa):** El usuario debe poder filtrar por:
  - **Todos los clientes ubicados**;
  - **Con pedidos activos del turno actual**;
  - **Con pedidos armados / listos para despacho**;
  - Búsqueda parcial por nombre, código o dirección.
- **RF-08 (Ficha emergente por pin y acceso "Cómo llegar"):** Al seleccionar un pin en el mapa, debe mostrarse una ficha con nombre del cliente, código, dirección registrada y normalizada, resumen de pedidos activos/listos y enlace **"Cómo llegar"** por coordenadas exactas en nueva pestaña.
- **RF-09 (Bandeja de clientes sin ubicar y ajuste manual):** El apartado debe mostrar KPIs claros (*Ubicados*, *Pendientes*, *Sin dirección / No encontrados*) y un listado de clientes no ubicados donde `administrador` y `operador` puedan corregir la dirección y re-geocodificar, o ingresar manualmente coordenadas válidas (`manual`).
- **RF-10 (Resiliencia ante falta de Internet o timeout de Nominatim):** Si no hay acceso a Internet, si Nominatim responde error/timeout o si la geocodificación está deshabilitada, el sistema debe informar claramente el estado sin bloquear el resto de StockAgent y seguir mostrando en el mapa/resumen los clientes ya cacheados.
- **RF-11 (Seguridad perimetral, auditoría forense y aislamiento Prod/QA):** Toda llamada saliente de geocodificación debe ir exclusivamente a `https://nominatim.openstreetmap.org/search` con TLS 1.2+ estricto, `User-Agent` identificatorio y protección anti-SSRF; las fichas del mapa deben prevenir XSS; los cambios de configuración, lotes y ajustes manuales deben quedar auditados; y Producción vs. QA Sandbox deben permanecer 100% aislados.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Geocodificación inicial con Nominatim y caché en SQLite (`RF-02`, `RF-03`, `RF-04`)
- **Dado (Given):** Existen 3 clientes con dirección en el padrón (`estado = pendiente`) y la región por defecto es `"Buenos Aires, Argentina"`.
- **Cuando (When):** Un `administrador` u `operador` ejecuta **Geocodificar pendientes**.
- **Entonces (Then):** Se consulta Nominatim (agregando el sesgo `"Buenos Aires, Argentina"` cuando falta localidad/país), se guardan sus coordenadas con estado `ok` y fuente `nominatim`, y re-ejecutar el lote no vuelve a consultar los clientes ya cacheados.

### Escenario 2: Visualización de pines, filtros operativos y ficha "Cómo llegar" (`RF-06`, `RF-07`, `RF-08`)
- **Dado (Given):** Existen 5 clientes ubicados, de los cuales 2 tienen pedidos armados listos para despacho.
- **Cuando (When):** Un `operador` o `despachador` abre **Mapa de Clientes**, selecciona el filtro **Listos para despacho** y toca un pin.
- **Entonces (Then):** El mapa muestra únicamente los 2 pines filtrados y la ficha exhibe nombre, código, dirección, conteo de pedidos listos y el botón **"Cómo llegar"** apuntando a las coordenadas exactas.

### Escenario 3: Cambio de dirección invalida caché automáticamente (`RF-05`)
- **Dado (Given):** Un cliente tiene coordenadas guardadas (`estado = ok`) para `"Av. Rivadavia 1500"`.
- **Cuando (When):** Un `operador` actualiza la dirección a `"Av. Corrientes 3200"`.
- **Entonces (Then):** Las coordenadas anteriores se limpian y el cliente pasa automáticamente a estado `pendiente` hasta volver a geocodificarse.

### Escenario 4: Dirección sin resultados y ajuste manual de coordenadas (`RF-09`)
- **Dado (Given):** Nominatim no encuentra resultados para una dirección incompleta de un cliente.
- **Cuando (When):** El cliente queda marcado como `sin_resultados` en la bandeja *Sin ubicar*, y luego el `operador` corrige la dirección o fija manualmente `lat = -34.6037`, `lng = -58.3816`.
- **Entonces (Then):** El sistema valida el rango de coordenadas, guarda `estado = manual` con auditoría y el cliente aparece inmediatamente en el mapa.

### Escenario 5: Control de acceso por rol (SoD) (`RF-01`, `RF-02`)
- **Dado (Given):** Usuarios con los 6 roles (`master`, `administrador`, `operador`, `picker`, `despachador`, `consulta`).
- **Cuando (When):** Intentan acceder al mapa, geocodificar, ajustar coordenadas o modificar configuración global.
- **Entonces (Then):** `picker` recibe `403` en el mapa; `despachador` y `consulta` acceden solo lectura y reciben `403` ante cualquier escritura/geocodificación/configuración; `operador` recibe `403` al intentar editar configuración global; `master` accede solo a configuración y recibe `403` en el mapa operativo.

### Escenario 6: Resiliencia offline, anti-XSS y aislamiento QA (`RF-10`, `RF-11`)
- **Dado (Given):** El servidor está en modo QA Sandbox y Nominatim devuelve error de red/timeout, y existe un cliente con caracteres especiales (`<script>alert(1)</script>`) en su nombre.
- **Cuando (When):** Se intenta geocodificar y luego se visualiza el mapa.
- **Entonces (Then):** El fallo de red marca el cliente en estado `error` sin romper la aplicación, el nombre se muestra escapado sin ejecutar scripts, y la configuración/datos de QA nunca afectan Producción.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos:** Migración SQLite idempotente (`PRAGMA user_version`) usando exclusivamente `sqlite_connection`. Los clientes existentes conservan todos sus datos intactos.
- **Seguridad:** Cero API Keys necesarias; política CSP estricta ampliada **solo** en `/mapa-clientes` para permitir imágenes de mosaicos `https://*.tile.openstreetmap.org` (cargando la librería Leaflet localmente desde `assets/vendor/` sin CDN externos); anti-SSRF + TLS 1.2+ estricto hacia `nominatim.openstreetmap.org`; escape seguro (`textContent`) anti-XSS en popups.
- **Rendimiento y uso responsable de OpenStreetMap:** Caché persistente en SQLite, carga del mapa `< 500 ms` desde datos locales, tope seguro de `<= 25` clientes por lote con pausa respetuosa `>= 1 s` entre llamadas a Nominatim.
- **Documentación SOP:** **Sí.** Actualizar `README.md`, fichas del Centro de Ayuda interactivo y manuales de `administrador`, `operador`, `despachador` y `consulta`.

---

## 7. Casos Borde y Reglas de Negocio

1. **Clientes sin dirección:** Se cuentan como *"Sin dirección"* y nunca generan consultas salientes a Nominatim.
2. **Coordenadas manuales inválidas:** Se rechazan valores fuera de `[-90, 90]` / `[-180, 180]`, `NaN`, `Infinity` y el punto nulo `(0, 0)`.
3. **Direcciones duplicadas o mismo edificio:** Se agrupan o permiten seleccionar ambos clientes sin solapamiento bloqueante.
4. **Modo escritorio vs. navegador Web:** En modo Web abre `/mapa-clientes?dt=<token>` en pestaña dedicada autenticada; en escritorio nativo abre la misma URL local HTTPS autenticada en el navegador predeterminado.

---

## 8. Decisiones Confirmadas

> **Decisiones aprobadas por el usuario (2026-12-17):**

- [x] **Decisión 1 (`1 = B`) · Proveedor:** **OpenStreetMap + Leaflet** (librería Leaflet local sin CDN + geocodificación gratuita con Nominatim cacheada en SQLite; sin API Key ni tarjeta).
- [x] **Decisión 2 (`2 = Buenos Aires, Argentina`) · Sesgo geográfico por defecto:** `"Buenos Aires, Argentina"` (configurable luego por `administrador`/`master`, con filtro `countrycodes=ar` por defecto).
- [x] **Decisión 3 (`3 = A`) · Roles habilitados:** `administrador`, `operador`, `despachador` (solo lectura logística) y `consulta` (solo lectura); `picker` sin acceso y `master` solo configuración global.

*(Sin bloqueantes `[NEEDS CLARIFICATION]` abiertos; lista para ejecución en `tasks.md`.)*

---

## 9. Criterio de Definición de Hecho (DoD)

- [ ] Todos los escenarios de aceptación verificados con pruebas automatizadas (mockeando Nominatim, sin llamadas reales a Internet).
- [ ] Cumplimiento validado contra `specs/constitution.md`.
- [ ] Controles de CI en verde (`ruff`, `compileall`, `pytest` y `tsc` para `assets/`).
- [ ] Documentación operativa (`README.md`, ayuda interactiva y manuales por rol) actualizada.

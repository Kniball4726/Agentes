# Especificación Funcional: 026 - Punto del Depósito (Pasteur 731), Distancias y Ruta por Calles en el Mapa de Clientes

- **ID:** `026-punto-deposito-y-distancias-mapa`
- **Estado:** `Implemented`
- **Autor:** Equipo StockAgent
- **Fecha:** `2026-12-17`
- **Módulos / Superficies estimadas:** `Backend` (configuración del depósito + cálculo de distancias + ruteo por calles) · `API v1` · `UI Web Mapa` · `UI Flet` · `Documentación SOP`

---

## 1. Resumen y Problema a Resolver

El **Mapa Interactivo de Clientes** (Feature `025`) permite ubicar cada cliente sobre OpenStreetMap y ver sus pedidos activos, pero hoy carece de un **punto de referencia del depósito desde donde salen los envíos** (**Depósito Pasteur · Pasteur 731, Buenos Aires, Argentina**).

Sin el pin del depósito ni la referencia de distancia:
- Los operarios, despachadores y administradores no pueden evaluar visualmente qué clientes están más cerca o más lejos del depósito al planificar repartos, comisionistas o retiros.
- No existe una forma rápida de ordenar los clientes por proximidad ni de conocer la distancia y el tiempo aproximado de traslado en vehículo desde el depósito hasta cada cliente.
- El botón **"Cómo llegar (OSM)"** solo abre el destino del cliente, obligando a cargar manualmente el origen en cada consulta.

Esta funcionalidad agrega el **marcador fijo del depósito (`Pasteur 731`)**, calcula de forma instantánea y offline la **distancia directa desde el depósito a cada cliente** (con opción de ordenar por cercanía), actualiza **"Cómo llegar"** para salir desde el depósito, e incorpora bajo demanda el **trazado de ruta real por calles** con kilómetros y minutos estimados en vehículo.

---

## 2. Alcance

### Incluido (In Scope)

- Ubicación persistente del depósito dentro de la configuración del mapa del ambiente activo, inicializada por defecto en **"Depósito Pasteur"** — **"Pasteur 731, Buenos Aires, Argentina"**, editable por `administrador` y `master` (con geocodificación automática o ajuste manual de coordenadas y auditoría).
- Marcador diferenciado y permanente del depósito en el mapa interactivo, con popup descriptivo y botón **"Centrar en Depósito"** en la barra superior.
- Cálculo instantáneo y local (sin llamadas externas) de la **distancia en línea recta** desde el depósito hasta cada cliente ubicado, visible en la tarjeta lateral y en el popup del pin (`m` cuando es menor a `1 km`, `km` a partir de `1 km`).
- Selector de ordenamiento en el mapa para alternar entre **Alfabético** y **Más cercanos al depósito** (dejando al final los clientes sin ubicación).
- Enlace **"Cómo llegar (OSM)"** pre-cargado con origen en el depósito y destino en el cliente.
- Acción bajo demanda **"Ver ruta por calles"** por cliente ubicado: consulta gratuita de ruteo vehicular a través del servidor con caché, mostrando distancia real por calles (`km`), duración estimada (`min`), polilínea trazada sobre el mapa y botón **"Limpiar ruta"**.
- Degradación elegante si no hay conexión a Internet o el servicio de ruteo no responde: aviso claro al usuario + trazado de línea guía punteada directa entre el depósito y el cliente con la distancia en línea recta.
- Actualización documental (`README.md` y manuales/ayuda de los roles que consultan o configuran el mapa).

### Excluido explícitamente (Out of Scope)

- Optimización automática multi-parada (*Travelling Salesman* / secuenciación de múltiples clientes en un solo viaje).
- Tráfico en tiempo real, peajes o servicios pagos con API Key (Google Maps, Mapbox).
- Múltiples depósitos simultáneos (se soporta un único depósito activo configurable por ambiente).
- Modificaciones en la app móvil Flutter o en el escáner PWA.
- Cambios en esquemas o migraciones de base de datos SQLite.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | Configura la dirección y coordenadas del depósito en *Configurar Mapa*. **Sin acceso** a la vista de clientes ni rutas. | Mantiene segregación SoD: no visualiza clientes ni pedidos operativos. Toda modificación de configuración queda auditada. |
| `administrador` | Configura dirección/coordenadas del depósito, visualiza pin del depósito, distancias y solicita rutas por calles. | Cambios de ubicación del depósito se registran en auditoría con usuario y valores actualizados. |
| `operador` | Visualiza pin del depósito, distancias, ordena por cercanía y consulta rutas por calles. | No puede modificar la configuración global del depósito. |
| `despachador` | Visualiza pin del depósito, distancias, ordena por cercanía y consulta rutas por calles. | Solo lectura sobre clientes y depósito; ideal para planificar expedición en muelle. |
| `consulta` | Visualiza pin del depósito, distancias, ordena por cercanía y consulta rutas por calles. | Estricto solo lectura; no edita clientes ni configuración. |
| `picker` | **Sin acceso.** | Bloqueado por SoD tanto en UI como en API (`403`). |
| Sin sesión | **Sin acceso.** | Toda consulta exige sesión válida o token efímero `?dt=` acotado al mapa (`401`). |

**Regla SoD:** La autorización se valida del lado servidor en todos los endpoints de lectura de distancias, ruteo por calles y actualización del depósito.

---

## 4. Requisitos Funcionales

- **RF-01 (Ubicación del depósito con default Pasteur 731):** El sistema debe almacenar la configuración del depósito (nombre, dirección y coordenadas válidas) aislada por ambiente, con valor inicial **"Depósito Pasteur"** en **"Pasteur 731, Buenos Aires, Argentina"**. `administrador` y `master` deben poder actualizar la dirección (geocodificándola automáticamente o ingresando coordenadas exactas), registrando cada cambio en auditoría.
- **RF-02 (Pin diferenciado del depósito y centrado rápido):** El mapa interactivo debe mostrar siempre el marcador del depósito con diseño claramente distinto al de los clientes (color e ícono propios y prioridad visual superior), con popup de nombre/dirección y un botón **"Centrar en Depósito"** en la barra superior.
- **RF-03 (Distancia directa instantánea Haversine):** Para cada cliente con coordenadas válidas, el sistema debe calcular localmente la distancia en línea recta desde el depósito (`distancia_deposito_km`) sin realizar llamadas externas ni depender de acceso a Internet. Para clientes sin coordenadas, el valor debe quedar vacío (`null`).
- **RF-04 (Visualización de distancia en lista y popup):** Tanto la tarjeta lateral de cada cliente ubicado como su popup en el mapa deben exhibir la distancia al depósito en formato claro (metros si es `< 1 km`, kilómetros con un decimal si es `>= 1 km`).
- **RF-05 (Ordenamiento por cercanía al depósito):** El mapa debe permitir alternar el orden de la lista de clientes entre **Alfabético** y **Más cercanos al depósito**, colocando primero los clientes con menor distancia y al final los que aún no están ubicados.
- **RF-06 (Cómo llegar con origen en el depósito):** El enlace **"Cómo llegar (OSM)"** en el popup de cada cliente debe incluir las coordenadas del depósito como origen y las del cliente como destino.
- **RF-07 (Ruta real por calles bajo demanda):** Cada cliente ubicado debe incluir un botón **"Ver ruta por calles"** (en la tarjeta y en el popup) que solicite al backend la ruta vehicular desde el depósito hasta ese cliente mediante servicio gratuito sin API Key, retornando distancia real (`km`), tiempo estimado (`min`) y coordenadas del trazado, con caché local para evitar consultas repetidas innecesarias.
- **RF-08 (Visualización y limpieza de ruta trazada):** Al recibirse una ruta por calles, el mapa debe dibujar el trayecto entre el depósito y el cliente, encuadrar ambos puntos junto con la ruta, informar en la barra de estado los kilómetros y minutos estimados y ofrecer un botón **"Limpiar ruta"** para quitar el trazado.
- **RF-09 (Degradación elegante ante fallo o modo offline):** Si la geocodificación/ruteo está deshabilitada por configuración, no hay conexión a Internet o el servicio externo falla/excede el tiempo de espera, el sistema debe informar claramente el inconveniente y dibujar una **línea guía punteada directa** entre el depósito y el cliente indicando la distancia en línea recta.
- **RF-10 (Control de permisos SoD):** Los endpoints de consulta de mapa y cálculo de ruta por calles deben admitir únicamente `administrador`, `operador`, `despachador` y `consulta` (rechazando `picker` y `master` con `403`, y peticiones sin credenciales válidas con `401`). La edición del depósito debe exigir `administrador` o `master`.
- **RF-11 (Seguridad de red, CSP y aislamiento Prod/QA):** Las consultas externas de ruteo deben realizarse exclusivamente desde el servidor (nunca desde el navegador), validando URL y TLS estricto, sin relajar la política `connect-src 'self'` de la vista del mapa, renderizando todos los textos de forma segura contra XSS y manteniendo separación total entre Producción y QA Sandbox.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Pin del depósito Pasteur 731 visible por defecto (`RF-01`, `RF-02`)
- **Dado (Given):** El ambiente activo no tiene configuración personalizada previa del depósito y un usuario `operador` abre el mapa interactivo.
- **Cuando (When):** Se cargan los datos iniciales del mapa.
- **Entonces (Then):** Aparece el marcador diferenciado de **"Depósito Pasteur"** en **Pasteur 731, Buenos Aires, Argentina**, y el botón **"Centrar en Depósito"** enfoca el mapa sobre ese punto y abre su popup.

### Escenario 2: Distancia directa instantánea y orden por cercanía (`RF-03`, `RF-04`, `RF-05`)
- **Dado (Given):** Existen un cliente ubicado a ~1,2 km del depósito, otro a ~8,5 km y un tercero sin dirección.
- **Cuando (When):** Un `despachador` consulta el mapa y selecciona el orden **"Más cercanos al depósito"**.
- **Entonces (Then):** Cada cliente ubicado muestra su distancia al depósito en tarjeta y popup (`1,2 km` y `8,5 km`), el listado queda ordenado del más cercano al más lejano dejando al final al cliente sin ubicación, y todo funciona sin requerir Internet.

### Escenario 3: Enlace "Cómo llegar" desde el depósito (`RF-06`)
- **Dado (Given):** El depósito está en Pasteur 731 y un cliente tiene coordenadas válidas.
- **Cuando (When):** El usuario abre el popup del cliente.
- **Entonces (Then):** El enlace **"Cómo llegar (OSM)"** apunta a OpenStreetMap Directions con origen en las coordenadas del depósito y destino en las coordenadas del cliente.

### Escenario 4: Trazado de ruta real por calles y caché (`RF-07`, `RF-08`)
- **Dado (Given):** Un `operador` o `despachador` visualiza un cliente ubicado en el mapa y el servicio de ruteo está disponible.
- **Cuando (When):** Presiona **"Ver ruta por calles"** sobre ese cliente.
- **Entonces (Then):** El servidor obtiene y cachea la ruta vehicular desde el depósito hasta el cliente, el mapa dibuja la polilínea por calles, encuadra el recorrido, muestra distancia real en `km` y duración estimada en `min`, y habilita **"Limpiar ruta"** para borrarla. Una segunda consulta sobre el mismo par origen-destino se resuelve desde caché local.

### Escenario 5: Degradación elegante sin conexión o fallo de ruteo (`RF-09`)
- **Dado (Given):** El servicio de ruteo externo no responde o la geolocalización está deshabilitada en configuración.
- **Cuando (When):** El usuario presiona **"Ver ruta por calles"** sobre un cliente ubicado.
- **Entonces (Then):** El mapa no falla ni pierde estado: informa claramente que no se pudo obtener la ruta por calles y dibuja una línea guía punteada directa entre el depósito y el cliente mostrando la distancia en línea recta.

### Escenario 6: Edición y auditoría de la ubicación del depósito (`RF-01`, `RF-10`)
- **Dado (Given):** Un usuario con rol `administrador` abre **Configurar Mapa**.
- **Cuando (When):** Actualiza el nombre/dirección o coordenadas del depósito y guarda.
- **Entonces (Then):** La nueva ubicación se guarda de forma atómica en el ambiente activo, se registra el evento en auditoría, se recalculan inmediatamente las distancias de todos los clientes respecto al nuevo origen y se invalida la caché de rutas previas.

### Escenario 7: Segregación SoD y cliente sin coordenadas (`RF-07`, `RF-10`)
- **Dado (Given):** Existen usuarios con todos los roles oficiales y un cliente sin coordenadas.
- **Cuando (When):** `picker` o `master` intenta consultar la ruta de un cliente; o `operador`/`despachador`/`consulta` intenta modificar el depósito; o se solicita ruta para un cliente sin coordenadas.
- **Entonces (Then):** Los accesos de roles no autorizados reciben `403`, las peticiones sin sesión ni `?dt=` reciben `401`, y solicitar ruta para un cliente sin coordenadas devuelve un error claro (`400`) sin romper la vista.

### Escenario 8: Aislamiento Prod vs. QA y CSP segura (`RF-11`)
- **Dado (Given):** Se configura una ubicación distinta del depósito en QA Sandbox.
- **Cuando (When):** Se consulta el mapa en Producción y en QA.
- **Entonces (Then):** Producción mantiene intacta su configuración de depósito, la vista `/mapa-clientes` conserva `connect-src 'self'` y ningún código frontend usa inserción insegura de HTML.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos / Stock:** Operación 100% libre de impacto sobre inventario o pedidos; la configuración del depósito se escribe atómicamente (`tmp -> os.replace`) en el archivo de configuración del ambiente activo.
- **Seguridad y Auditoría:** Control SoD en servidor, validación anti-SSRF + TLS estricto + bloqueo de redirecciones hacia el proveedor OSRM, validación de rangos geográficos `[-90, 90]` / `[-180, 180]` (excluyendo `(0, 0)`), renderizado anti-XSS (`textContent`) y auditoría de cambios del depósito.
- **Rendimiento / UX:** Distancias Haversine calculadas en `< 10 ms` en memoria para cientos de clientes; consultas OSRM estrictamente bajo demanda (1 cliente a la vez, nunca en bucle automático para todos los clientes), con timeout `<= 8 s` y caché local con TTL para no abusar del servidor público.
- **Documentación SOP:** **Sí** — requiere actualizar `README.md` y los manuales de procedimiento/ayuda afectados (`rol_administrador.py`, `rol_operador.py`, `rol_despachador.py`, `rol_consulta.py` si mencionan el mapa).

---

## 7. Casos Borde y Reglas de Negocio

- **Coordenadas inválidas del depósito:** Rechazar latitud/longitud fuera de rango, no numéricas o `(0, 0)`.
- **Cliente muy cerca del depósito (`< 1 km`):** Formatear en metros (ej. `350 m`) y en kilómetros con 1 decimal a partir de `1,0 km`.
- **Cliente en las mismas coordenadas que el depósito:** Distancia `0 m` y manejo seguro sin división por cero ni error de `fitBounds`.
- **Cambio de filtro o búsqueda con ruta activa:** Si el usuario cambia el filtro o limpia el mapa, ofrecer limpieza coherente sin dejar capas huérfanas.
- **Retrocompatibilidad de `maps_config.json`:** Archivos existentes sin campos `deposito_*` deben cargar automáticamente los valores por defecto de **Depósito Pasteur (`Pasteur 731, Buenos Aires, Argentina`)** sin romper la lectura.
- **Compatibilidad del kill switch:** Si `STOCKAGENT_UI_MAPA_CLIENTES=0`, toda la vista del mapa permanece deshabilitada igual que en Feature `025`.

---

## 8. Preguntas Abiertas y Supuestos

Sin elementos `[NEEDS CLARIFICATION]` bloqueantes. Decisiones confirmadas con el usuario:
- **Dirección inicial del depósito:** `Pasteur 731, Buenos Aires, Argentina` (`Depósito Pasteur`), editable por `administrador`/`master`.
- **Estrategia de distancias:** Combinada — distancia directa Haversine instantánea para toda la lista + ruta real por calles (OSRM gratuito bajo demanda a través del backend) con degradación a línea guía punteada si no hay red.

---

## 9. Criterio de Definición de Hecho (DoD)

- [ ] Todos los escenarios de aceptación verificados con pruebas automatizadas.
- [ ] Cumplimiento validado contra `specs/constitution.md`.
- [ ] Controles de CI en verde (`ruff`, `compileall`, `pytest`, `tsc --noEmit`).
- [ ] Documentación operativa actualizada (`README.md` y manuales/ayuda correspondientes).

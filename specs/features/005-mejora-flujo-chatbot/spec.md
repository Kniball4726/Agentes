# Especificación Funcional: 005 - Mejora Integral del Flujo Conversacional del Chatbot Interno

- **ID:** `005-mejora-flujo-chatbot`
- **Estado:** `Implemented` *(Draft | Approved | Planned | In Progress | Implemented | Superseded)*
- **Autor:** `Equipo StockAgent`
- **Fecha:** `2026-12-06`
- **Módulos / Superficies estimadas:** `Backend de Chat / Persistencia SQLite / UI Flet (Chat Flotante y Métricas) / Documentación SOP`

---

## 1. Resumen y Problema a Resolver

El asistente interno actual de StockAgent opera como un bot rígido sin estado (*scripted-bot*), lo que genera fricción diaria en el depósito y brechas de consistencia y seguridad:

1. **Inconsistencias y brechas SoD:** existen comandos y botones rápidos prometidos que no están implementados (`/full` y `/fabrica` para `picker`), un desvío que permite ejecutar `/reposicion <texto>` saltándose la validación de rol, listas negras incompletas para `operador` y `consulta`, omisión de la ubicación física prometida en `/stock` y una lectura de respaldos sin aislamiento Prod vs. QA.
2. **Clasificación frágil sin contexto:** reglas literales en cascada producen falsos positivos (por ejemplo, *"pedidos pendientes"* responde estado de archivos, *"ayuda con stock 1002"* responde ayuda genérica, y mencionar *"simular"* en una pregunta dispara la simulación sin confirmar).
3. **Desconexión con la base de conocimiento oficial:** el asistente desconoce el catálogo de ayuda por botón (Feature `004`), por lo que falla ante preguntas operativas básicas (*"¿cómo anulo un pedido?"*, *"¿cómo escaneo QR?"*).
4. **Sin memoria multi-turno ni fallback progresivo:** ante cualquier parámetro faltante o ambigüedad responde con un rechazo seco único (`"No reconocí la consulta."`) y olvida lo conversado en el turno anterior.
5. **Escalamiento humano sin contexto (*broken handoff*):** derivar al Chat de Equipo obliga al usuario a repetir su consulta, código de producto o número de pedido desde cero.
6. **Cero visibilidad analítica:** no existen métricas de tasa de reconocimiento, fallback, escalamiento ni satisfacción para detectar vacíos y mantener actualizado el catálogo de intenciones.

Esta funcionalidad transforma el chatbot interno en un asistente de **conversación guiada estructurada (*structured-guided-conversation*)**, estricto en SoD, fundamentado en las fuentes oficiales de StockAgent, con memoria acotada multi-turno, *fallback* en 4 capas, *handoff* limpio al Chat de Equipo y analítica conversacional persistente.

---

## 2. Alcance

### Incluido (In Scope)
- **Fuente única de verdad de intenciones y SoD (*allow-list fail-closed*):** una única definición declarativa que gobierna permisos por rol, comandos `/ayuda`, chips rápidos, íconos y sugerencias de fallback.
- **Correcciones operativas y de aislamiento:**
  - Cierre del bypass SoD en `/reposicion` y alineación estricta de permisos para los 6 roles.
  - Implementación real de `/full` (estado de planes de Mercado Full) y `/fabrica` (estado de planes de ingreso de fábrica).
  - Incorporación de chip rápido `/auditoria` para `master` e íconos completos para los chips de `picker`.
  - Inclusión de la ubicación física de estantería en las respuestas de `/stock`.
  - Adaptación por rol de los cierres orientativos de `/pedidos`.
  - Aislamiento estricto Prod vs. QA en consultas de `/backup`.
- **Motor de intenciones por puntuación y extracción de entidades:** resolución de lenguaje natural sin colisiones, soporte para códigos de producto, referencias `#nota_pedido` y menciones `@usuario`.
- **Fundamentación (*grounding*) en el Centro de Ayuda oficial:** respuesta a preguntas de procedimiento (*"¿cómo...?"*, *"¿dónde...?"*) usando las fichas autorizadas por rol, con citación explícita de fuente, pasos numerados y acceso directo a la pantalla/ficha correspondiente.
- **Memoria conversacional multi-turno acotada (hasta 5 turnos):** completado de parámetros pendientes (*slot filling*), selección sobre resultados recientes (lista de productos o sustitutos) y confirmación explícita antes de acciones operativas como `/simular`.
- **Fallback multicapa (4 capas) anti-bucle:** clarificación con intenciones sugeridas del rol, derivación a fichas de ayuda, ofrecimiento de escalamiento tras 2 fallbacks consecutivos y escalamiento inmediato ante triggers explícitos, frustración o incidentes críticos.
- **Escalamiento con transferencia de contexto (*handoff*) al Chat de Equipo:** armado de resumen estructurado con rol, motivo, últimos turnos y entidades detectadas, enrutamiento sugerido por rol destinatario y comunicación honesta de disponibilidad (en línea vs. asíncrono).
- **Analítica conversacional y valoración rápida:** persistencia local aislada por ambiente (Prod/QA), botones de feedback (`Útil` / `No útil`) por respuesta del bot y vista de métricas conversacionales para `administrador` y `master`.

### Excluido explícitamente (Out of Scope)
- Integración con modelos LLM externos en la nube (el asistente debe funcionar 100% local/offline sin fuga de datos de inventario ni latencia externa).
- Mutaciones destructivas de stock o pedidos desde el chat (anular, eliminar o descontar stock siguen realizándose exclusivamente desde sus pantallas dedicadas con validaciones y auditoría).
- Chatbot nativo dentro de la app móvil Flutter (`stockagent_mobile/`).
- Comandos de voz o IVR.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Permitido (Seguridad, Auditoría e Infraestructura):** `/auditoria`, `/backup`, `/estado`, `/ayuda`, `/equipo`, `/msg`, `/limpiar`, ayuda de procedimientos propios, escalamiento y **analítica del chatbot**. | **Prohibido** consultar stock, críticos, reposición, pedidos, cierres, Mercado Libre, Mercado Full, fábrica, informes operativos ni ejecutar simulaciones. |
| `administrador` | **Permitido (Gestión Operativa):** `/stock`, `/criticos`, `/reposicion`, `/diagnostico`, `/estado`, `/informes`, `/ultimo`, `/simular` (con confirmación), `/pedidos`, `/cierre`, `/mercadolibre`, `/full`, `/fabrica`, `/metricas`, `/backup`, `/ayuda`, `/equipo`, `/msg`, `/limpiar`, ayuda de procedimientos propios, escalamiento y **analítica del chatbot**. | **Prohibido** acceder a `/auditoria` forense (exclusiva de `master`). |
| `operador` | **Permitido (Operación Diaria):** `/stock`, `/pedidos`, `/cierre`, `/mercadolibre`, `/full`, `/fabrica`, `/ayuda`, `/equipo`, `/msg`, `/limpiar`, ayuda de procedimientos propios y escalamiento. | **Prohibido** acceder a `/simular`, `/reposicion`, `/diagnostico`, `/backup`, `/metricas`, `/auditoria`, `/informes`, `/ultimo`, `/criticos` y analítica del chatbot. |
| `picker` | **Permitido (Preparación y Movimientos):** `/stock` (con ubicación), `/mercadolibre`, `/full`, `/fabrica`, `/pedidos`, `/ayuda`, `/equipo`, `/msg`, `/limpiar`, ayuda de procedimientos propios y escalamiento. | **Prohibido** acceder a `/simular`, `/reposicion`, `/diagnostico`, `/cierre`, `/auditoria`, `/informes`, `/ultimo`, `/backup`, `/metricas`, `/criticos` y analítica del chatbot. |
| `despachador` | **Permitido (Despacho):** `/pedidos` (enfocado a despacho), `/ayuda`, `/equipo`, `/msg`, `/limpiar`, ayuda de procedimientos propios y escalamiento. | **Prohibido** acceder a `/stock`, `/criticos`, `/reposicion`, `/diagnostico`, `/cierre`, `/mercadolibre`, `/full`, `/fabrica`, `/simular`, `/auditoria`, `/informes`, `/ultimo`, `/backup`, `/metricas` y analítica del chatbot. |
| `consulta` | **Permitido (Solo Lectura):** `/stock`, `/criticos`, `/informes`, `/ultimo`, `/ayuda`, `/equipo`, `/msg`, `/limpiar`, ayuda de procedimientos propios y escalamiento. | **Prohibido** acceder a `/simular`, `/reposicion`, `/diagnostico`, `/cierre`, `/mercadolibre`, `/full`, `/fabrica`, `/pedidos`, `/backup`, `/metricas`, `/auditoria` y analítica del chatbot. |

---

## 4. Requisitos Funcionales

- **RF-01 (Catálogo unificado y matriz SoD *fail-closed*):** Toda intención del chatbot debe definirse en una única fuente de verdad con su lista explícita de roles permitidos, comandos, chips rápidos e íconos; cualquier rol no listado explícitamente debe ser denegado antes de ejecutar cualquier lógica (eliminando el bypass de `/reposicion <texto>` y las incoherencias de `operador`, `consulta` y `master`).
- **RF-02 (Completitud operativa y aislamiento Prod/QA):**
  - El bot debe responder `/full` y `/fabrica` con el estado real de los planes pendientes/en proceso y guía de acceso según el rol autorizado.
  - La consulta `/stock` debe incluir la ubicación física de estantería cuando el producto la tenga cargada (o indicar `"Sin asignar"`).
  - La respuesta de `/pedidos` debe adaptar sus indicaciones finales al rol del usuario (sin sugerir cargar pedidos a `picker` ni a `despachador`).
  - La consulta `/backup` debe leer los respaldos del directorio activo del ambiente (Producción o QA Sandbox) sin cruzar ambientes.
- **RF-03 (Motor de intenciones por puntuación y extracción de entidades):** El sistema debe clasificar consultas combinando comandos exactos, reglas ponderadas y extracción de entidades (código/término de stock, `#nota_pedido`, `@usuario`) para resolver frases naturales sin colisiones de prioridad (por ejemplo, *"pedidos pendientes"* -> `pedidos`, *"ayuda con stock 1002"* -> `buscar_stock`, *"¿cómo funciona simular?"* -> guía de procedimiento sin ejecutar simulación).
- **RF-04 (*Grounding* en el Centro de Ayuda oficial con citación):** Ante consultas de procedimiento (*"¿cómo...?"*, *"¿dónde...?"*, *"guía de..."*) o coincidencias en fallback, el bot debe buscar exclusivamente en las fichas de ayuda autorizadas para el rol del usuario, responder citando la fuente oficial (`Centro de Ayuda · <Sección> > <Nombre>`) con pasos resumidos y ofrecer acción directa para abrir la pantalla o la ficha completa, sin inventar información fuera del catálogo.
- **RF-05 (Confirmación explícita en acciones operativas):** Acciones con efecto operativo en la sesión (como `/simular`) no deben ejecutarse de inmediato al mencionarse; el bot debe resumir las fuentes seleccionadas y solicitar confirmación explícita (`Confirmar` / `Cancelar`) en un turno adicional antes de disparar la operación.
- **RF-06 (Estado conversacional multi-turno acotado):** El asistente debe mantener estado por usuario/sesión (máximo 5 turnos activos, reiniciable con `/limpiar` o cambio de usuario) que permita:
  1. Completar parámetros faltantes (*slot filling*): tras `/stock` sin parámetro, responder `"1002"` resuelve el producto directamente.
  2. Seleccionar resultados previos: tras una lista múltiple de `/stock` o alternativas sustitutas, responder el índice (`"1"`, `"el segundo"`) o código muestra el detalle completo.
  3. Procesar respuestas de confirmación (`"sí"`, `"confirmar"`, `"cancelar"`).
- **RF-07 (Fallback estructurado en 4 capas anti-bucle):** Cuando una consulta no alcanza confianza suficiente:
  - **Capa 1 (1er fallo):** responde con honestidad y sugiere 2–3 intenciones/acciones concretas autorizadas para el rol (botones clicables).
  - **Capa 2 (búsqueda de recursos):** si existe coincidencia parcial en las fichas de ayuda autorizadas para el rol, presenta esa ficha como alternativa de auto-ayuda.
  - **Capa 3 (2do fallo consecutivo):** detiene el ciclo de aclaraciones y ofrece escalamiento en 1 clic al Chat de Equipo.
  - **Capa 4 (escalamiento inmediato):** se activa sin esperar fallbacks ante solicitud explícita de humano (*"hablar con alguien"*, *"supervisor"*), señales de frustración (*"no funciona"*, *"error"*, *"trabado"*) o temas sensibles (discrepancia crítica de stock, problema de acceso/cuenta).
- **RF-08 (Escalamiento con *handoff* contextual al Chat de Equipo):** Al escalar, el bot debe generar un resumen estructurado con rol del usuario, motivo del escalamiento, últimas consultas y entidades relevantes (SKU, `#nota_pedido`), sugerir el rol destinatario adecuado (`administrador` para operación/stock, `master` para seguridad/acceso, `operador`/`despachador` para logística), informar honestamente si el envío será asíncrono o si hay destinatarios disponibles, y al confirmar el usuario cambiar a la pestaña *Chat Equipo* preseleccionando el destinatario y **pre-cargando el borrador editable** en el campo de mensaje para que el usuario revise y envíe con 1 clic.
- **RF-09 (Analítica conversacional persistente y feedback rápido):**
  - Cada interacción del bot debe registrar de forma persistente (respetando aislamiento Prod vs. QA): rol, intención detectada, nivel de confianza, resultado (`resuelto`, `confirmacion_pendiente`, `confirmado`, `cancelado`, `fallback_c1`, `fallback_c2`, `fallback_c3`, `escalado`, `denegado_sod`, `grounding_ayuda`), cantidad de turnos del flujo, latencia en ms y, solo en fallbacks, el texto sanitizado/truncado (sin secretos ni credenciales).
  - Cada respuesta útil del bot debe ofrecer valoración rápida (`Útil` / `No útil`) que actualice el registro del evento correspondiente.
  - Los roles `administrador` y `master` deben poder consultar métricas agregadas del chatbot mediante el comando `/metricas_bot` (y para `administrador`, además, en una sección compacta integrada dentro del panel existente de *Métricas y Rendimiento*): total de interacciones, tasa de reconocimiento, tasa de fallback por rol, tasa de escalamiento por intención, tasa de satisfacción y top de consultas sin cobertura.
- **RF-10 (Transparencia, voz consistente y ergonomía UI):** El bot debe mantener un tono claro, operativo y honesto sobre sus límites en todas las ramas, exponer acciones rápidas interactivas dentro de sus burbujas (confirmación, sugerencias, abrir pantalla, escalar, feedback) y conservar legibilidad en modo claro/oscuro y pantallas escritorio/móvil.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Bloqueo SoD estricto *fail-closed* y cierre del bypass `/reposicion` (`RF-01`)
- **Dado (Given):** Un usuario autenticado con rol `despachador`, `picker`, `operador` o `master`.
- **Cuando (When):** Envía `"/reposicion urgente"`, `"/backup"` (como `operador` o `consulta`) o `"/auditoria"` (como `administrador`).
- **Entonces (Then):**
  - El sistema deniega la operación antes de consultar datos protegidos, responde indicando qué comandos sí están habilitados para su rol y registra el evento con resultado `denegado_sod`.
  - Los chips visibles y el texto de `/ayuda` de cada rol coinciden 1:1 con sus intenciones autorizadas.

### Escenario 2: Comandos `/full`, `/fabrica`, ubicación en `/stock` y aislamiento QA en `/backup` (`RF-02`)
- **Dado (Given):** Un usuario `picker` en ambiente QA con al menos un producto con `ubicacion = "A-01-2"`, un plan de Mercado Full pendiente y un plan de ingreso de fábrica activo; y un `master` en ambiente QA.
- **Cuando (When):** El `picker` pulsa los chips `/full`, `/fabrica` y consulta `/stock <código>`; y el `master` consulta `/backup`.
- **Entonces (Then):**
  - `/full` y `/fabrica` devuelven el resumen real de planes activos/pendientes (nunca `"No reconocí la consulta"`).
  - `/stock <código>` muestra `"Ubicación: A-01-2"`.
  - `/backup` inspecciona exclusivamente el directorio de respaldos del ambiente QA activo (sin leer respaldos de Producción).

### Escenario 3: Resolución de lenguaje natural sin colisiones de prioridad (`RF-03`)
- **Dado (Given):** Un usuario `administrador` u `operador`.
- **Cuando (When):** Escribe `"¿qué pedidos están pendientes?"`, `"necesito ayuda con el stock del 1002"` y `"¿cómo funciona la simulación?"`.
- **Entonces (Then):**
  - La primera consulta resuelve la intención `pedidos` (no `estado` de archivos).
  - La segunda consulta resuelve `buscar_stock` para `"1002"` (no `ayuda` genérica).
  - La tercera consulta explica el funcionamiento mediante el catálogo de ayuda **sin ejecutar** la simulación.

### Escenario 4: *Grounding* en Centro de Ayuda con citación y respeto de SoD (`RF-04`)
- **Dado (Given):** Un usuario `operador` y un usuario `consulta`.
- **Cuando (When):** Ambos preguntan `"¿cómo anulo un pedido?"` o `"¿cómo hago el cierre de jornada?"`.
- **Entonces (Then):**
  - El `operador` recibe una respuesta fundamentada en la ficha oficial autorizada, citando `Centro de Ayuda`, con pasos resumidos y botón para abrir la ficha/acción correspondiente.
  - El `consulta` no recibe fichas ni pasos de acciones de escritura no permitidas para su rol; recibe una respuesta honesta indicando su alcance de solo lectura y alternativas válidas.

### Escenario 5: Confirmación explícita para `/simular` y flujo multi-turno en `/stock` (`RF-05`, `RF-06`)
- **Dado (Given):** Un usuario `administrador` con fuentes seleccionadas y productos cargados (`1001`, `1002`).
- **Cuando (When):**
  1. Envía `"/stock"`, recibe solicitud de código y en el turno siguiente responde `"1002"`.
  2. Envía `"/simular"`, recibe pedido de confirmación con el listado de fuentes y responde `"cancelar"` (o pulsa Cancelar), y luego repite respondiendo `"confirmar"`.
- **Entonces (Then):**
  - En el flujo 1, el segundo turno resuelve el stock del producto `1002` sin exigir repetir `/stock`.
  - En el flujo 2, la simulación NO se ejecuta al recibir `/simular` ni tras `"cancelar"`, y SÍ se ejecuta una única vez tras `"confirmar"`.

### Escenario 6: Fallback en 4 capas y escalamiento con *handoff* contextual (`RF-07`, `RF-08`)
- **Dado (Given):** Un usuario `picker` que primero consultó `/stock 1002` (sin stock).
- **Cuando (When):** Envía dos mensajes ambiguos/fuera de alcance consecutivos (ej. `"asdfgh"` y luego `"no encuentro lo que busco"`) o escribe `"quiero hablar con un supervisor"`.
- **Entonces (Then):**
  - Al primer mensaje ambiguo recibe clarificación con 2–3 acciones sugeridas autorizadas para `picker` (Capa 1/2).
  - Al segundo fallo consecutivo (o ante `"supervisor"` en el acto) el bot detiene el bucle y ofrece escalar al Chat de Equipo con un contexto pre-armado que incluye rol `picker`, referencia a `SKU 1002` y última consulta, evitando que el usuario deba repetir todo.

### Escenario 7: Analítica conversacional y métricas restringidas a gestión (`RF-09`)
- **Dado (Given):** Un entorno aislado con varias interacciones registradas (resueltas, fallbacks, denegaciones SoD, escalamientos y valoraciones `Útil`/`No útil`).
- **Cuando (When):** Un `administrador` o `master` consulta las métricas del chatbot, y un `operador` intenta acceder a ellas.
- **Entonces (Then):**
  - `administrador` y `master` visualizan tasa de reconocimiento, tasa de fallback por rol, tasa de escalamiento por intención, porcentaje de utilidad y top de consultas sin cobertura.
  - `operador` recibe denegación SoD.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos y aislamiento Prod/QA:** La persistencia de analítica debe usar SQLite con cierre determinista y migración versionada idempotente sobre el ambiente activo, sin tocar datos reales desde pruebas.
- **Seguridad y privacidad:** Los textos guardados para diagnóstico de fallbacks deben truncarse y sanitizarse (evitando fórmulas peligrosas, tokens, claves API o contraseñas accidentales). Validación SoD siempre del lado de negocio, nunca solo ocultando botones UI.
- **Rendimiento y UX:** Respuesta local instantánea (`< 150 ms` para detección y formateo en memoria); compatible con modo claro/oscuro, viewport móvil y escritorio.
- **Modularidad:** Mantener módulos cohesivos por responsabilidad y componentes/diálogos UI por debajo del límite de 300 líneas del repositorio.
- **Documentación SOP:** Sí — actualizar `README.md`, `src/README.md` y manuales por rol impactados cuando se implemente.

---

## 7. Casos Borde y Reglas de Negocio

- **Expiración de estado multi-turno:** Si el usuario ejecuta `/limpiar`, cambia de sesión/usuario o inicia un comando `/` nuevo mientras había un slot o confirmación pendiente, el estado previo se descarta limpiamente sin contaminar el nuevo comando.
- **Consulta de código puro sin comando:** Si el usuario escribe únicamente un código alfanumérico existente o tras un `/stock` vacío, solo debe resolver stock si el rol tiene permiso `buscar_stock` (nunca para `master` ni `despachador`).
- **Catálogo vacío o sin planes activos:** `/full`, `/fabrica`, `/criticos` y `/reposicion` deben devolver mensajes claros y útiles cuando no existan registros pendientes.
- **Texto con signos, tildes o espacios extra:** Normalización insensible a tildes y mayúsculas sin romper códigos alfanuméricos con guiones (ej. `FIL-101`).
- **Disponibilidad humana en escalamiento:** Si no hay otros usuarios conectados o fuera de turno, el mensaje de escalamiento debe aclarar explícitamente que el mensaje quedará registrado en el Chat de Equipo para atención asíncrona.

---

## 8. Preguntas Abiertas y Supuestos

Decisiones resueltas y aprobadas por el usuario antes de pasar a diseño técnico:

- [x] **Comportamiento del *handoff* al escalar al Chat de Equipo:** Pre-cargar borrador editable en el campo de mensaje del Chat de Equipo (cambiando de pestaña y preseleccionando destinatario sugerido) para que el usuario revise y envíe.
- [x] **Superficie de visualización de Analítica del Chatbot (Fase 4):** Comando `/metricas_bot` (habilitado para `administrador` y `master`) + sección compacta integrada dentro del panel existente de *Métricas y Rendimiento* (`administrador`).
- [x] **Motor de clasificación:** 100% local y determinista por defecto (offline, sin costos ni alucinaciones), exponiendo un puerto extensible (`Protocol`) para inyectar opcionalmente un clasificador LLM en el futuro.

---

## 9. Criterio de Definición de Hecho (DoD)

- [x] Todos los escenarios de aceptación (1 a 7) verificados con pruebas automatizadas herméticas.
- [x] Cumplimiento validado contra `specs/constitution.md` y `tests/test_sdd_governance.py`.
- [x] Controles de CI en verde (`ruff check src tests`, `compileall`, `pytest tests/ -q -p no:cacheprovider`).
- [x] Documentación operativa (`README.md`, `src/README.md` y manuales impactados) actualizada.

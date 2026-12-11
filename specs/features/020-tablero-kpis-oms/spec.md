# Especificación Funcional: 020 - Tablero de Salud del Ciclo OMS (KPIs y Tendencias)

- **ID:** `020-tablero-kpis-oms`
- **Estado:** `Planned`
- **Autor:** Equipo StockAgent
- **Fecha:** 2026-12-10
- **Módulos / Superficies estimadas:** `Backend` (consultas OMS) · `UI Flet` · `API v1` · `Documentación SOP`

---

## 1. Resumen y Problema a Resolver

El sistema ya tiene alertas operativas: pedidos estancados con niveles de 24 h y 48 h, envíos pendientes demorados y backorders que exceden su umbral. También registra cada transición de estado con usuario y fecha. Pero toda esa información se usa como **incendio del día**: no existe una vista que muestre si la operación está mejorando o empeorando.

Sin una lectura de tendencia, el negocio no puede responder preguntas básicas:

- ¿Cuánto tarda un pedido desde la reserva hasta la entrega, y cuánto se demora en cada etapa?
- ¿Aumentaron los envíos parciales o son estables?
- ¿Cuántos backorders se generan y qué proporción se cumple en el período?
- ¿Se está despachando dentro del SLA o el cumplimiento se deterioró?
- ¿Hay envíos despachados que nunca se confirman como entregados?

La funcionalidad agrega un **tablero de salud del ciclo OMS** con métricas de tiempo, volumen, calidad y cumplimiento, sobre un período seleccionable, con definiciones visibles y exportación. No predice ni automatiza decisiones: convierte los datos que ya existen en una herramienta de gestión medible y comparable.

---

## 2. Alcance

### Incluido (In Scope)

- Panel de salud OMS con selector de período: últimos 7, 30 o 90 días, y rango personalizado.
- **Tiempos de ciclo** por etapa: reserva → armado, armado → despacho, despacho → entrega y ciclo total, expresados como mediana y percentil 90, con tamaño de muestra visible.
- **Volumen**: pedidos cargados, armados, despachados, entregados, anulados y devueltos en el período.
- **Envíos parciales**: proporción de pedidos con más de un envío y distribución de envíos por pedido.
- **Backorders**: creados, asignados, pendientes al cierre del período, antigüedad media de los pendientes y tasa de cumplimiento del período.
- **Cumplimiento SLA**: proporción de pedidos despachados dentro del umbral y cantidad fuera de SLA.
- **Envíos despachados sin entrega**: cantidad y antigüedad media, calculado sobre los datos existentes.
- **Discrepancias de entrega pendientes**: se incorporan cuando la feature `018` esté implementada; si no está disponible, la tarjeta se muestra como "no habilitada" y no rompe el tablero.
- Comparación contra el período inmediatamente anterior de igual duración.
- Definición visible de cada métrica (denominador, exclusiones y unidad) y fecha de última actualización.
- Exportación del período y filtros activos a un archivo CSV con nombre identificable.
- Registro de auditoría de cada exportación.
- Estado "sin datos suficientes" cuando no hay muestra, sin mostrar ceros engañosos.

### Excluido explícitamente (Out of Scope)

- Pronóstico, predicción de demanda o aprendizaje automático.
- Métricas monetarias, de costos o de rentabilidad.
- Ranking o evaluación individual de personas.
- Tablero en tiempo real con streaming; la actualización es por consulta o refresco manual.
- Integración con herramientas externas de BI.
- Cambios a la máquina de estados, a las alertas SLA o al cálculo de backorders.
- Nuevos eventos o cambios en los datos históricos existentes.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Sin acceso operativo.** | Puede consultar la auditoría de exportaciones. No ve el tablero de gestión. |
| `administrador` | Acceso completo: consulta, cambia período y exporta. | Cada exportación queda auditada con usuario, período y filtros. |
| `operador` | Sin acceso al tablero. | — |
| `picker` | Sin acceso. | — |
| `despachador` | Sin acceso al tablero. | — |
| `consulta` | Acceso de **solo lectura**, incluida la exportación. | No modifica parámetros del sistema; la exportación queda auditada. |
| Sin sesión | Sin acceso. | — |

**Regla SoD:** el tablero es información agregada de gestión, no una superficie operativa. No permite cambiar estados, reasignar pedidos ni alterar umbrales.

**Regla de privacidad:** las métricas son agregadas; no se exponen datos personales de clientes ni se permite segmentar por persona.

---

## 4. Requisitos Funcionales

- **RF-01:** El sistema debe ofrecer un tablero de salud OMS con período por defecto de 30 días y opciones de 7, 30, 90 días y rango personalizado.
- **RF-02:** El tablero debe mostrar la mediana y el percentil 90 de los tiempos de cada etapa del ciclo, junto con la cantidad de pedidos considerados.
- **RF-03:** El tablero debe mostrar el volumen del período por estado final alcanzado: cargados, armados, despachados, entregados, anulados y devueltos.
- **RF-04:** El tablero debe mostrar la proporción de pedidos con más de un envío y la distribución de envíos por pedido.
- **RF-05:** El tablero debe mostrar backorders creados, asignados, pendientes y la antigüedad media de los pendientes.
- **RF-06:** El tablero debe mostrar la tasa de cumplimiento de backorders del período, definida como asignados sobre creados, con la definición visible.
- **RF-07:** El tablero debe mostrar la proporción de pedidos despachados dentro del umbral SLA y la cantidad fuera de SLA.
- **RF-08:** El tablero debe mostrar la cantidad y antigüedad media de los envíos despachados sin confirmación de entrega.
- **RF-09:** Cuando la feature `018` esté disponible, el tablero debe mostrar las discrepancias pendientes; cuando no lo esté, debe indicarlo sin fallar.
- **RF-10:** Cada métrica debe compararse contra el período anterior de igual duración, mostrando variación absoluta y relativa.
- **RF-11:** Cada métrica debe tener una definición consultable con denominador, exclusiones y unidad.
- **RF-12:** El sistema debe indicar "sin datos suficientes" cuando la muestra sea cero, sin mostrar valores inventados.
- **RF-13:** El sistema debe permitir exportar la vista actual a CSV, con período y filtros en el nombre del archivo, respetando la sanitización anti-fórmulas.
- **RF-14:** Cada exportación debe quedar auditada con usuario, fecha, período, filtros y cantidad de filas.
- **RF-15:** Solo `administrador` y `consulta` pueden acceder al tablero; cualquier otro rol debe ser rechazado del lado servidor.
- **RF-16:** El panel debe indicar la fecha y hora del último cálculo y ofrecer una acción de refresco.
- **RF-17:** Los pedidos anulados no deben contarse en los tiempos de ciclo ni en la tasa de cumplimiento; sí deben contarse en el volumen de anulados.
- **RF-18:** Los retrocesos administrativos de estado deben contabilizarse una sola vez por etapa, usando la primera entrada a cada estado, para evitar duplicar tiempos.
- **RF-19:** El cálculo debe usar el rango de fechas local, con inicio y fin inclusivos, y comportarse igual en escritorio y modo web.
- **RF-20:** El tablero debe ser operable por teclado y legible en pantalla compacta, con tarjetas que se apilen sin scroll horizontal.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Vista por defecto (`RF-01`, `RF-02`, `RF-07`)
- **Dado:** un `administrador` que abre el tablero.
- **Cuando:** no selecciona período.
- **Entonces:** ve los últimos 30 días con tiempos por etapa, cumplimiento SLA y cantidad de pedidos considerados.

### Escenario 2: Cambio de período (`RF-01`, `RF-10`)
- **Dado:** un tablero abierto en 30 días.
- **Cuando:** el usuario selecciona 7 días.
- **Entonces:** todas las métricas se recalculan para los últimos 7 días y muestran la comparación contra los 7 días anteriores.

### Escenario 3: Sin datos (`RF-12`)
- **Dado:** un período sin pedidos entregados.
- **Cuando:** se consulta el tiempo despacho → entrega.
- **Entonces:** la tarjeta indica "sin datos suficientes" y no muestra 0 h como si fuera un dato real.

### Escenario 4: Pedidos anulados (`RF-17`)
- **Dado:** un período con pedidos anulados antes del despacho.
- **Cuando:** se calculan los tiempos de ciclo.
- **Entonces:** los anulados no afectan los tiempos ni la tasa de cumplimiento, pero sí aparecen en el volumen de anulados.

### Escenario 5: Retroceso administrativo (`RF-18`)
- **Dado:** un pedido que fue despachado, retrocedido a armado y vuelto a despachar.
- **Cuando:** se calculan los tiempos de etapa.
- **Entonces:** cada etapa se cuenta una sola vez con la primera entrada, y el caso no duplica el volumen.

### Escenario 6: Exportación (`RF-13`, `RF-14`)
- **Dado:** un tablero con período y filtros activos.
- **Cuando:** el `consulta` exporta el CSV.
- **Entonces:** el archivo se genera con el período en el nombre, los valores se sanitizan y la exportación queda auditada.

### Escenario 7: Rol no autorizado (`RF-15`)
- **Dado:** un usuario `operador` o `despachador`.
- **Cuando:** intenta acceder al tablero o exportar.
- **Entonces:** el servidor rechaza la operación con mensaje claro.

### Escenario 8: Feature 018 no disponible (`RF-09`)
- **Dado:** un despliegue sin la funcionalidad de discrepancias de entrega.
- **Cuando:** se abre el tablero.
- **Entonces:** la tarjeta de discrepancias indica "no habilitada" y el resto de las métricas funciona normalmente.

### Escenario 9: Pantalla compacta (`RF-20`)
- **Dado:** una ventana de ancho reducido.
- **Cuando:** se abre el tablero.
- **Entonces:** las tarjetas se apilan, los valores y las definiciones son legibles y no hay scroll horizontal.

### Escenario 10: Coherencia con el panel existente (`RF-02`, `RF-03`)
- **Dado:** un período de un día ya visible en el panel de jornada.
- **Cuando:** se compara el volumen de pedidos despachados con el tablero.
- **Entonces:** ambos valores coinciden para el mismo rango y la diferencia, si existe, está explicada por una exclusión documentada.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos:** el tablero es de solo lectura; las métricas se calculan sobre el historial de estados y eventos, sin modificar pedidos ni stock.
- **Seguridad y Auditoría:** validación de roles del lado servidor; exportación sanitizada y auditada; sin datos personales en las métricas.
- **Aislamiento Prod/QA:** las consultas usan la base del ambiente activo; las pruebas usan datos temporales y no tocan `data/` real.
- **Rendimiento:** con hasta 10.000 pedidos en 90 días, el tablero debe responder en menos de 3 s y la exportación en menos de 10 s, sin bloquear la interfaz.
- **Exactitud:** las definiciones de cada métrica deben ser deterministas y testeables con conjuntos de datos conocidos.
- **Accesibilidad:** navegación por teclado, contraste AA, valores con unidad explícita y definiciones accesibles sin depender del color.
- **Compatibilidad:** mismo resultado en escritorio y modo web; el cliente móvil no incluye este tablero.
- **Documentación SOP:** **Sí** — actualizar `README.md` y las fichas de `administrador` y `consulta` (con sus PDF), describiendo las métricas, sus definiciones y la exportación.

---

## 7. Casos Borde y Reglas de Negocio

- **Período sin pedidos:** todas las tarjetas muestran "sin datos suficientes"; el tablero no falla.
- **Rango personalizado invertido:** se rechaza con mensaje claro.
- **Rango que cruza un cambio de horario:** se usa la fecha local y se documenta el criterio.
- **Pedido entregado y luego devuelto:** cuenta como devuelto en volumen; el tiempo de entrega se conserva para el análisis de ciclo.
- **Pedido reabierto por retroceso:** se cuenta una vez por etapa (primera entrada).
- **Backorder creado y asignado en el mismo período:** cuenta en creados y asignados, no en pendientes.
- **Backorder creado antes del período y asignado dentro:** cuenta como asignado del período, no como creado.
- **Pedido con varios envíos parciales:** el tiempo de despacho → entrega se mide hasta la entrega del último envío.
- **Pedido sin entrega registrada:** no entra en el tiempo despacho → entrega; sí entra en "envíos sin entrega".
- **Muestra pequeña:** se muestra la cantidad de casos junto al valor para evitar interpretar un p90 sobre 2 pedidos.
- **Exportación vacía:** se permite, con encabezados y sin filas; queda auditada.
- **Datos heredados sin estado de ciclo:** se excluyen de las métricas que lo requieren y se informa el total excluido.

---

## 8. Preguntas Abiertas y Supuestos

- [x] Supuesto: la unidad de análisis es el **pedido**, salvo las métricas de envíos y bultos, que se calculan por envío.
- [x] Supuesto: se muestran mediana y percentil 90, no promedio, para resistir valores extremos.
- [x] Supuesto: el período por defecto es de 30 días y la comparación es contra los 30 días anteriores.
- [x] Supuesto: la exportación es CSV; no se agrega PDF en esta feature.
- [x] Supuesto: las tarjetas de discrepancias dependen de `018` y se degradan sin fallar si no está.
- [x] Supuesto: `master` no accede al tablero de gestión; su vía es la auditoría forense.
- [x] Supuesto: no se incluyen métricas por persona ni rankings de desempeño.

---

## 9. Criterio de Definición de Hecho (DoD)

- [ ] Todos los escenarios de aceptación verificados con pruebas automatizadas sobre datasets conocidos.
- [ ] Cumplimiento validado contra `specs/constitution.md` (Principio I: solo lectura; Principio II: IAM/SoD, sanitización y auditoría; Principio IV: aislamiento; Principio VI: documentación).
- [ ] Verificado que las métricas coinciden con el panel de jornada para un mismo rango y que las definiciones son deterministas.
- [ ] Controles de CI en verde (`ruff`, `pytest`).
- [ ] Documentación operativa actualizada (`README.md` + fichas y PDF de `administrador` y `consulta`).

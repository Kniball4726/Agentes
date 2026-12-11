# Especificación Funcional: 018 - Evidencia de Entrega (POD) y Discrepancias de Bultos

- **ID:** `018-evidencia-entrega-pod-discrepancias`
- **Estado:** `Planned`
- **Autor:** Equipo StockAgent
- **Fecha:** 2026-12-10
- **Módulos / Superficies estimadas:** `Backend` (OMS + auditoría) · `UI Flet` · `API v1` · `Flutter Móvil` · `Documentación SOP`

---

## 1. Resumen y Problema a Resolver

Hoy, al registrar la entrega de un envío, el sistema guarda **quién la registró** (el usuario del sistema) y **cuándo**. No guarda **quién la recibió**, con qué documento, ni cuántos bultos llegaron realmente. Tampoco existe un lugar donde registrar que llegaron menos bultos de los declarados.

Para el negocio esto significa que, ante un reclamo ("me faltó una caja", "nunca lo recibí", "firmó otra persona"), el sistema no puede aportar evidencia de recepción ni distinguir un faltante real de un error de conteo. El `entregado_por` actual es un dato de auditoría interna, no una prueba de entrega.

La funcionalidad incorpora un **registro de evidencia de entrega** en el momento de confirmar la recepción: receptor, documento opcional, bultos recibidos y observación. Si los bultos recibidos no coinciden con los declarados, el sistema **no bloquea el cierre del pedido**: registra una discrepancia, avisa y deja una tarea de resolución para el administrador. Así el pedido puede cerrarse aunque haya un faltante, sin perder el rastro del problema.

---

## 2. Alcance

### Incluido (In Scope)

- Registro obligatorio de **nombre del receptor** al confirmar una entrega.
- Registro opcional del **documento o identificación** del receptor.
- Registro obligatorio de la **cantidad de bultos recibidos** (entero mayor o igual a cero).
- Observación de entrega con límite de longitud.
- Comparación automática entre bultos declarados y recibidos, con detección de discrepancia.
- Registro de la discrepancia con estado "pendiente de resolución", aun cuando el envío pase a entregado.
- Bandeja de discrepancias para el `administrador`, con filtros por estado, fecha y cliente, y acceso al pedido.
- Resolución de la discrepancia con tipo (faltante confirmado, error de conteo, reposición enviada, devolución/RMA) y comentario obligatorio.
- Visualización del receptor, documento, bultos recibidos y observación en el detalle del envío y del pedido.
- Inclusión del conteo de discrepancias pendientes en el resumen diario y en el panel de jornada.
- Registro del mismo flujo desde escritorio, modo web y cliente móvil.
- Auditoría de la evidencia registrada y de cada resolución.

### Excluido explícitamente (Out of Scope)

- Firma digital, firma manuscrita capturada o fotografía de la entrega.
- Integración con tracking de transportistas o comprobantes electrónicos externos.
- Gestión de reclamos formales, notas de crédito o indemnizaciones.
- Resolución automática de discrepancias.
- Cambios a la asignación FIFO de backorders o a la generación de envíos parciales.
- Modificación de bultos declarados después del despacho (salvo el flujo administrativo ya existente).
- Registro de evidencia para envíos que no fueron despachados.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Sin acceso operativo.** | Puede consultar la auditoría de entregas y resoluciones. |
| `administrador` | Registra entregas, consulta y **resuelve discrepancias**. | Cada resolución exige tipo y comentario, y queda auditada de forma inmutable. |
| `operador` | Registra entregas con evidencia y consulta discrepancias. | No resuelve discrepancias. |
| `picker` | Sin acceso. | — |
| `despachador` | Registra entregas con evidencia desde escritorio o móvil. | No resuelve discrepancias; puede consultar las de sus envíos. |
| `consulta` | Solo lectura de la evidencia y del estado de la discrepancia. | No registra entregas ni resuelve. |
| Sin sesión | Sin acceso. | — |

**Regla SoD:** quien registra la entrega no puede resolver por sí mismo la discrepancia que esa entrega generó. La resolución es exclusiva del `administrador`. La regla se valida del lado servidor.

**Regla de trazabilidad:** la evidencia de entrega es inmutable una vez confirmada; una corrección posterior se registra como nota o resolución, nunca sobrescribiendo el dato original.

---

## 4. Requisitos Funcionales

- **RF-01:** Al confirmar una entrega, el sistema debe exigir el **nombre del receptor** y la **cantidad de bultos recibidos**.
- **RF-02:** El sistema debe permitir registrar opcionalmente un documento o identificación del receptor, con límite de longitud y sanitización.
- **RF-03:** El sistema debe mostrar los bultos declarados del envío junto al campo de bultos recibidos, para que la comparación sea evidente.
- **RF-04:** Si la cantidad recibida difiere de la declarada, el sistema debe registrar una **discrepancia** y permitir completar la entrega igualmente.
- **RF-05:** La observación debe ser obligatoria cuando hay discrepancia o cuando se registran cero bultos recibidos.
- **RF-06:** El sistema debe validar que los bultos recibidos sean un entero mayor o igual a cero y rechazar valores negativos, decimales o no numéricos.
- **RF-07:** El envío debe pasar a entregado con su evidencia registrada, sin que la discrepancia bloquee el cierre del pedido.
- **RF-08:** Debe existir una bandeja de discrepancias pendientes para el `administrador`, con filtros por estado, fecha y cliente, y acceso directo al pedido y al envío.
- **RF-09:** Cada discrepancia debe poder resolverse una sola vez, indicando tipo y comentario obligatorio; la resolución queda auditada y no se puede sobrescribir.
- **RF-10:** El resumen diario y el panel de jornada deben informar la cantidad de discrepancias pendientes, sin generar alertas por cada una si no se configuró así.
- **RF-11:** Los datos de receptor, documento, bultos recibidos y observación deben ser visibles en el detalle del envío y del pedido para los roles con acceso.
- **RF-12:** El registro de evidencia debe funcionar igual desde escritorio, modo web y cliente móvil, con las mismas validaciones.
- **RF-13:** No se debe permitir registrar evidencia de entrega sobre un envío cancelado, no despachado o ya entregado; en el último caso se informa que ya existe registro.
- **RF-14:** Si el envío se marca posteriormente como devuelto/RMA, la discrepancia debe poder resolverse indicando esa causa y quedar vinculada al caso.
- **RF-15:** Solo los roles habilitados pueden registrar evidencia; solo el `administrador` puede resolver discrepancias. Toda denegación se valida del lado servidor.
- **RF-16:** El texto libre (receptor, documento, observación, comentario de resolución) debe estar protegido contra inyección de fórmulas, XSS y caracteres de control.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Entrega sin discrepancia (`RF-01`, `RF-03`, `RF-07`)
- **Dado:** un envío despachado con 3 bultos declarados.
- **Cuando:** el `despachador` registra la entrega con receptor "María Pérez", documento "DNI 30111222" y 3 bultos recibidos.
- **Entonces:** el envío queda entregado con la evidencia guardada y no se crea ninguna discrepancia.

### Escenario 2: Faltante de bultos (`RF-04`, `RF-05`, `RF-07`)
- **Dado:** un envío con 3 bultos declarados.
- **Cuando:** se registra la entrega con 2 bultos recibidos y observación "llegó una caja abierta".
- **Entonces:** el envío queda entregado, se crea una discrepancia pendiente con la diferencia y la observación, y el administrador la ve en su bandeja.

### Escenario 3: Falta de observación con discrepancia (`RF-05`)
- **Dado:** un usuario registrando una entrega con bultos recibidos distintos a los declarados.
- **Cuando:** intenta confirmar sin observación.
- **Entonces:** el sistema bloquea la confirmación, resalta el campo y no registra la entrega.

### Escenario 4: Cero bultos recibidos (`RF-05`, `RF-06`)
- **Dado:** un envío con 2 bultos declarados.
- **Cuando:** se intenta registrar 0 bultos recibidos.
- **Entonces:** el sistema exige observación obligatoria y, si se completa, registra la discrepancia correspondiente.

### Escenario 5: Resolución de discrepancia (`RF-09`, `RF-14`)
- **Dado:** una discrepancia pendiente por faltante de un bulto.
- **Cuando:** el `administrador` la resuelve como "faltante confirmado" con el comentario "se repone en el próximo envío".
- **Entonces:** la discrepancia queda resuelta, con tipo, comentario, usuario y fecha, y deja de figurar como pendiente.

### Escenario 6: Doble resolución (`RF-09`)
- **Dado:** una discrepancia ya resuelta.
- **Cuando:** otro administrador intenta resolverla nuevamente.
- **Entonces:** el sistema lo rechaza e informa quién y cuándo la resolvió.

### Escenario 7: Entrega duplicada (`RF-13`)
- **Dado:** un envío ya entregado desde el móvil.
- **Cuando:** se intenta registrar la entrega nuevamente desde escritorio.
- **Entonces:** el sistema informa que ya existe un registro de entrega y no duplica evidencia ni discrepancia.

### Escenario 8: Envío no despachado (`RF-13`)
- **Dado:** un envío en estado pendiente o armado.
- **Cuando:** se intenta registrar su entrega.
- **Entonces:** el sistema rechaza la operación y mantiene el estado actual.

### Escenario 9: Rol no autorizado (`RF-15`)
- **Dado:** un usuario `despachador` frente a una discrepancia pendiente.
- **Cuando:** intenta resolverla.
- **Entonces:** el servidor rechaza la operación y registra el intento si corresponde.

### Escenario 10: Texto malicioso (`RF-16`)
- **Dado:** un campo de observación con una fórmula de hoja de cálculo o etiquetas HTML.
- **Cuando:** se guarda la evidencia.
- **Entonces:** el valor se sanitiza, se conserva como texto y no se ejecuta ni se interpreta al exportar.

### Escenario 11: Visibilidad en el detalle (`RF-11`)
- **Dado:** una entrega registrada con evidencia.
- **Cuando:** un usuario autorizado abre el detalle del envío.
- **Entonces:** ve receptor, documento, bultos declarados, bultos recibidos y observación.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos:** la transición a entregado y el alta de la discrepancia deben ocurrir en la misma operación; si falla una, no se guarda la otra. Los bultos recibidos no modifican el stock por sí mismos.
- **Seguridad y Auditoría:** validación de roles del lado servidor; sanitización de todo texto libre; la evidencia original es inmutable y las resoluciones se agregan, nunca se sobrescriben.
- **Aislamiento Prod/QA:** el flujo usa las bases del ambiente activo; las pruebas no deben tocar `data/` ni `Descuentos/` reales.
- **Rendimiento / UX:** el registro de entrega debe completarse en menos de 1 s en escritorio y móvil; la bandeja debe responder en menos de 2 s con hasta 500 discrepancias.
- **Accesibilidad / Ergonomía móvil:** campos con etiquetas asociadas, teclado numérico para bultos, objetivos táctiles de al menos 48 dp y mensajes de error claros.
- **Compatibilidad:** el cliente móvil usa el mismo contrato de `/api/v1/` y las mismas reglas; sin lógica duplicada.
- **Documentación SOP:** **Sí** — actualizar `README.md` y las fichas de `administrador`, `operador` y `despachador` (con sus PDF), describiendo la evidencia de entrega y la resolución de discrepancias.

---

## 7. Casos Borde y Reglas de Negocio

- **Más bultos recibidos que declarados:** se registra discrepancia positiva con observación obligatoria.
- **Receptor con nombre muy corto:** se exige un mínimo razonable de caracteres; no se aceptan solo espacios.
- **Documento vacío:** permitido; el receptor es el dato mínimo obligatorio.
- **Envío con un solo bulto:** la discrepancia solo puede ser 0 o más de 1.
- **Pedido anulado después de la entrega:** la evidencia se conserva; la discrepancia sigue su curso.
- **Devolución posterior:** la discrepancia puede resolverse como "devolución/RMA" y queda vinculada.
- **Discrepancia antigua sin resolver:** permanece visible y se incluye en el resumen; no se cierra por antigüedad.
- **Usuario que registra y luego cambia de rol:** la evidencia conserva el usuario y rol del momento.
- **Datos heredados sin evidencia:** los envíos entregados antes de esta feature se muestran como "sin evidencia registrada", sin bloquear consultas.
- **Corrección de un dato de receptor:** no se permite editar; se agrega una nota de corrección auditada.

---

## 8. Preguntas Abiertas y Supuestos

- [x] Supuesto: la evidencia mínima es **nombre del receptor + bultos recibidos**; el documento es opcional.
- [x] Supuesto: la discrepancia **no bloquea** la transición a entregado.
- [x] Supuesto: la resolución es exclusiva del `administrador` y no puede reabrirse ni sobrescribirse.
- [x] Supuesto: no se incorporan fotos ni firma digital en esta feature.
- [x] Supuesto: el cliente móvil registra la misma evidencia mediante el contrato existente de `/api/v1/`.
- [x] Supuesto: "bultos declarados" es el valor ya registrado en el envío; esta feature no lo recalcula.

---

## 9. Criterio de Definición de Hecho (DoD)

- [ ] Todos los escenarios de aceptación verificados con pruebas automatizadas.
- [ ] Cumplimiento validado contra `specs/constitution.md` (Principio I: atomicidad; Principio II: IAM/SoD, sanitización y auditoría; Principio IV: aislamiento de rutas; Principio V: ergonomía móvil).
- [ ] Verificado que la discrepancia no impide el cierre del pedido y que la evidencia es inmutable.
- [ ] Controles de CI en verde (`ruff`, `pytest`, `tsc` si aplica y `flutter analyze` / `flutter test` por el móvil).
- [ ] Documentación operativa actualizada (`README.md` + fichas y PDF de `administrador`, `operador` y `despachador`).

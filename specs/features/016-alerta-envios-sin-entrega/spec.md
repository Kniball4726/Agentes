# Especificación Funcional: 016 - Alerta y Recordatorio de Envíos Despachados sin Confirmación de Entrega

- **ID:** `016-alerta-envios-sin-entrega`
- **Estado:** `Implemented`
- **Autor:** Equipo StockAgent
- **Fecha:** 2026-12-10
- **Módulos / Superficies estimadas:** `Backend` (OMS + alertas) · `UI Flet` · `API v1` · `PWA` · `Documentación SOP`

---

## 1. Resumen y Problema a Resolver

El seguimiento actual del ciclo de vida cubre dos momentos: los pedidos que **todavía no salieron** (estancados en reserva, armado o despacho parcial) y los **envíos pendientes o armados** que exceden su umbral de tiempo. Una vez que un envío pasa a `despachado`, deja de generar cualquier alerta.

Ese silencio produce un agujero operativo concreto: si la entrega nunca se registra —porque el transportista no avisó, porque el cliente recibió sin firma, o simplemente porque nadie cargó el dato—, el pedido queda en `despachado` de forma indefinida. No hay alerta, no hay recordatorio y no hay evidencia de que el cierre esté pendiente. Consecuencias:

- La jornada no cierra con trazabilidad completa: hay pedidos "en el aire".
- El cliente nunca recibe una confirmación de entrega, aunque el sistema ya lo dio por despachado.
- Los indicadores de ciclo se distorsionan: el tiempo despacho → entrega se vuelve infinito o se pierde.
- Un reclamo posterior ("no me llegó") no tiene contraparte operativa que lo detecte a tiempo.

La funcionalidad agrega supervisión del **tramo post-despacho**: detecta envíos despachados sin confirmación de entrega, alerta en dos niveles, permite registrar la entrega o declarar una demora logística informada, y prepara un recordatorio para el cliente. **No cambia estados automáticamente**: alerta y facilita la acción humana.

---

## 2. Alcance

### Incluido (In Scope)

- Detección de **envíos en estado despachado sin registro de entrega**, con cálculo de antigüedad desde el despacho.
- Dos niveles de severidad configurables: **alerta temprana** (por defecto 72 h) y **crítico** (por defecto 120 h).
- Inclusión del bloque de envíos sin entrega en el **resumen diario** existente (correo y canales de respaldo).
- Bandeja/panel con los envíos afectados, ordenados por antigüedad, con nivel, pedido, cliente, envío, logística, guía, bultos y horas transcurridas.
- Acción de **registrar entrega** desde la alerta, reutilizando el flujo de entrega vigente (sin duplicar reglas ni estados).
- Acción de **demora logística informada**: motivo obligatorio y nueva fecha estimada; reinicia el conteo y vuelve a alertar al vencer.
- **Borrador de recordatorio al cliente** con los datos del envío, listo para envío manual y auditado.
- Distinción explícita entre "pedido con todos sus envíos despachados" y "pedido con otros envíos aún pendientes".
- Registro de auditoría de umbrales modificados, demoras informadas, recordatorios generados y entregas registradas desde la alerta.

### Excluido explícitamente (Out of Scope)

- Confirmación automática de entrega a partir de tracking del transportista.
- Integraciones con APIs de logística o lectura de archivos de novedades.
- Cambios a la máquina de estados OMS o a las transiciones permitidas.
- Envío automático de mensajes al cliente (el envío sigue siendo manual, como en la feature 013).
- Registro de evidencia de entrega (receptor, documento, bultos recibidos): se especifica en `018`.
- Gestión de reclamos, devoluciones o RMA (ya cubierto por `008`).
- Modificación de bultos declarados o reimpresión de etiquetas.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Sin acceso operativo.** | Puede consultar la auditoría de las acciones registradas. No configura umbrales ni opera envíos. |
| `administrador` | Configura umbrales, consulta la bandeja, registra entregas, declara demoras informadas y genera recordatorios. | Cada cambio de umbral y cada demora informada queda auditado con usuario, fecha y motivo. |
| `operador` | Consulta la bandeja y registra entregas desde la alerta. | No configura umbrales ni declara demoras. Toda acción queda auditada. |
| `despachador` | Consulta la bandeja, registra entregas y declara demoras informadas con motivo. | No configura umbrales. Cada demora exige motivo y fecha estimada. |
| `picker` | Sin acceso. | — |
| `consulta` | Solo lectura de la bandeja. | No ejecuta acciones ni ve datos personales más allá de los ya visibles en el pedido. |
| Sin sesión | Sin acceso. | — |

**Regla SoD:** la validación de roles se hace del lado servidor, no solo ocultando botones. Registrar una entrega desde la alerta no otorga permisos nuevos: usa exactamente las mismas reglas que el flujo de entrega vigente.

**Regla de trazabilidad:** ninguna alerta cambia el estado de un pedido o envío por sí sola. Toda transición la ejecuta una persona identificada.

---

## 4. Requisitos Funcionales

- **RF-01:** El sistema debe identificar los envíos en estado `despachado` que no tengan registro de entrega y calcular su antigüedad desde el despacho.
- **RF-02:** El sistema debe clasificar cada envío en dos niveles: `alerta` (umbral temprano, por defecto 72 h) y `crítico` (umbral crítico, por defecto 120 h), ambos configurables.
- **RF-03:** El sistema debe validar que el umbral crítico sea mayor que el temprano y rechazar valores no positivos o superiores al máximo permitido.
- **RF-04:** El resumen diario existente debe incluir un bloque "envíos despachados sin entrega" con el conteo por nivel y el detalle de los casos más antiguos.
- **RF-05:** Debe existir una bandeja de envíos sin entrega, filtrable por nivel y ordenada por antigüedad descendente, con acceso 1-clic al pedido y al envío.
- **RF-06:** Desde la bandeja se debe poder **registrar la entrega** del envío, reutilizando el flujo vigente y respetando sus validaciones.
- **RF-07:** El sistema debe permitir declarar una **demora logística informada** con motivo obligatorio y nueva fecha estimada; el conteo de antigüedad se reinicia y el envío vuelve a alertar cuando la nueva fecha vence.
- **RF-08:** El sistema debe permitir generar un **borrador de recordatorio al cliente** con número de pedido, envío, logística, guía, bultos y días transcurridos, sin enviarlo automáticamente.
- **RF-09:** El envío deja de aparecer en la bandeja en cuanto se registra su entrega, se cancela el envío o el pedido pasa a anulado o devuelto.
- **RF-10:** Un envío no debe aparecer duplicado: se muestra una sola vez con el nivel de severidad más alto que le corresponda.
- **RF-11:** La bandeja debe indicar si el pedido tiene otros envíos pendientes o armados, para no confundir una entrega parcial con el cierre total del pedido.
- **RF-12:** Solo el `administrador` puede modificar los umbrales; cada cambio debe quedar auditado con valor anterior, valor nuevo, usuario y fecha.
- **RF-13:** El sistema debe registrar en auditoría cada demora informada, cada recordatorio generado y cada entrega registrada desde la alerta, con usuario y marca temporal.
- **RF-14:** La bandeja y el detalle deben ser operables por teclado y usables en pantalla compacta, con etiquetas de nivel legibles y sin depender solo del color.
- **RF-15:** Los umbrales deben aplicar tanto en el resumen automático como en la bandeja, sin valores distintos entre superficies.
- **RF-16:** Si no hay envíos afectados, el resumen y la bandeja deben indicarlo explícitamente, sin bloquear el resto de la operación.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Detección y clasificación (`RF-01`, `RF-02`, `RF-05`)
- **Dado:** un envío despachado hace 80 h sin registro de entrega y umbrales de 72 h / 120 h.
- **Cuando:** se abre la bandeja o se genera el resumen diario.
- **Entonces:** el envío aparece en nivel `alerta`, ordenado por antigüedad, con pedido, cliente, guía y horas transcurridas.

### Escenario 2: Escalamiento a crítico (`RF-02`, `RF-10`)
- **Dado:** el mismo envío que ahora lleva 130 h despachado y sigue sin entrega.
- **Cuando:** se refresca la bandeja.
- **Entonces:** aparece una sola vez, en nivel `crítico`, sin duplicar la fila anterior.

### Escenario 3: Registrar entrega desde la alerta (`RF-06`, `RF-09`)
- **Dado:** un envío en nivel crítico.
- **Cuando:** un `despachador` registra la entrega desde la alerta.
- **Entonces:** la entrega se registra con las mismas validaciones del flujo vigente, el envío desaparece de la bandeja y la acción queda auditada.

### Escenario 4: Demora logística informada (`RF-07`, `RF-13`)
- **Dado:** un envío demorado por un paro de transporte.
- **Cuando:** el `despachador` declara demora con motivo "paro de transporte" y nueva fecha estimada a 5 días.
- **Entonces:** el envío sale de la alerta activa, el conteo se reinicia y queda auditado el motivo, la fecha y el usuario; al vencer la nueva fecha vuelve a la bandeja.

### Escenario 5: Demora sin motivo (`RF-07`)
- **Dado:** un usuario con permiso para declarar demora.
- **Cuando:** intenta confirmar sin motivo o con fecha estimada inválida.
- **Entonces:** el sistema bloquea la acción, resalta el campo y no modifica el envío.

### Escenario 6: Recordatorio al cliente (`RF-08`, `RF-13`)
- **Dado:** un envío crítico sin entrega.
- **Cuando:** el `administrador` genera el recordatorio.
- **Entonces:** se muestra un borrador con los datos del envío, no se envía nada automáticamente y queda registrado que se generó el aviso.

### Escenario 7: Entrega ya registrada en otra superficie (`RF-09`, `RF-10`)
- **Dado:** el envío fue entregado desde el cliente móvil mientras la bandeja estaba abierta.
- **Cuando:** el usuario intenta registrar la entrega desde la alerta.
- **Entonces:** el sistema informa que ya está entregado, no duplica el registro y retira el envío de la bandeja.

### Escenario 8: Pedido con envíos mixtos (`RF-11`)
- **Dado:** un pedido con un envío despachado sin entrega y otro envío pendiente.
- **Cuando:** se consulta la bandeja.
- **Entonces:** la fila indica que el pedido tiene otro envío pendiente y no se presenta como entrega total.

### Escenario 9: Umbral inválido (`RF-03`, `RF-12`)
- **Dado:** un `administrador` en la configuración de umbrales.
- **Cuando:** ingresa un crítico menor o igual al temprano, o un valor no positivo.
- **Entonces:** el sistema rechaza el cambio con mensaje claro y conserva los valores anteriores.

### Escenario 10: Rol no autorizado (`RF-06`, `RF-12`)
- **Dado:** un usuario `consulta` o `picker`.
- **Cuando:** intenta registrar una entrega, declarar demora o cambiar umbrales.
- **Entonces:** el servidor rechaza la operación y no se modifica ningún dato.

### Escenario 11: Sin casos pendientes (`RF-16`)
- **Dado:** todos los envíos despachados tienen entrega registrada.
- **Cuando:** se genera el resumen diario.
- **Entonces:** el bloque informa "sin envíos pendientes de confirmación" y no se genera una alerta artificial.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos:** la detección es de solo lectura sobre pedidos y envíos; no crea, modifica ni cierra estados. Registrar entrega usa el flujo transaccional existente.
- **Seguridad y Auditoría:** validación de roles del lado servidor; toda demora, recordatorio y cambio de umbral queda auditado. El recordatorio no se envía solo.
- **Aislamiento Prod/QA:** los umbrales se leen de la configuración del ambiente activo; las pruebas no deben escribir en `data/` ni `Descuentos/` reales.
- **Rendimiento / UX:** la bandeja debe responder en menos de 2 s con hasta 500 envíos afectados, con paginación o límite visible; el cálculo no debe bloquear el resumen diario.
- **Accesibilidad:** navegación por teclado, foco visible, nivel indicado por texto además de color, contraste AA.
- **Compatibilidad:** mismo criterio en escritorio, modo web, PWA y cliente móvil cuando consulte alertas.
- **Documentación SOP:** **Sí** — actualizar `README.md` y las fichas de `administrador` y `despachador` (con sus PDF), describiendo la bandeja, la demora informada y el recordatorio manual.

---

## 7. Casos Borde y Reglas de Negocio

- **Envío despachado sin guía cargada:** alerta igual; el recordatorio indica "guía pendiente" en lugar de un dato vacío.
- **Envío despachado y luego retrocedido a armado por un administrador:** sale de esta bandeja y vuelve a la alerta de envíos pendientes existente.
- **Pedido devuelto después del despacho:** el envío no se alerta como "sin entrega"; sigue el circuito RMA.
- **Demora informada vencida:** vuelve a la bandeja con el nivel que corresponda a la antigüedad real desde el despacho, sin acumular demoras.
- **Demora informada sin nueva fecha:** no se permite; el campo es obligatorio.
- **Envío entregado y luego devuelto:** prevalece el estado final del pedido; no se alerta.
- **Dos usuarios actúan a la vez:** la segunda acción recibe un aviso de estado ya actualizado, sin duplicar auditoría de entrega.
- **Cambio de umbral mientras hay casos abiertos:** la bandeja se recalcula con los nuevos valores al refrescar, sin reescribir el historial.
- **Zona horaria:** la antigüedad se calcula con la hora local del servidor y se muestra en la zona del usuario.

---

## 8. Preguntas Abiertas y Supuestos

- [x] Supuesto: la unidad de alerta es el **envío**, no el pedido; un pedido puede tener varios envíos y solo algunos sin entrega.
- [x] Supuesto: los umbrales por defecto son 72 h (alerta) y 120 h (crítico), configurables por el administrador.
- [x] Supuesto: el recordatorio al cliente es un **borrador manual**, consistente con la política de comunicación de la feature 013.
- [x] Supuesto: "demora logística informada" no cambia el estado del envío; solo pospone la alerta y exige motivo.
- [x] Supuesto: no se integra tracking de transportistas en esta feature.
- [x] Supuesto: se reutiliza el resumen diario y sus canales de respaldo, sin crear un nuevo motor de notificaciones.

---

## 9. Criterio de Definición de Hecho (DoD)

- [x] Todos los escenarios de aceptación verificados con pruebas automatizadas.
- [x] Cumplimiento validado contra `specs/constitution.md` (Principio I: solo lectura y transacciones existentes; Principio II: IAM/SoD y auditoría; Principio IV: aislamiento de rutas).
- [x] Verificado que la alerta no altera estados y que registrar entrega reutiliza el flujo vigente.
- [x] Controles de CI en verde (`ruff`, `pytest`, y `tsc` / `flutter analyze` si se toca PWA o móvil).
- [x] Documentación operativa actualizada (`README.md` + fichas y PDF de `administrador` y `despachador`).

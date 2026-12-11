# Especificación Funcional: 017 - ETA de Backorders Alimentada por el Pedido a Fábrica

- **ID:** `017-eta-backorders-desde-pedido-fabrica`
- **Estado:** `Planned`
- **Autor:** Equipo StockAgent
- **Fecha:** 2026-12-10
- **Módulos / Superficies estimadas:** `Backend` (reposición + backorders + auditoría) · `UI Flet` · `API v1` · `Documentación SOP`

---

## 1. Resumen y Problema a Resolver

Cuando un pedido no se puede completar por falta de stock, el sistema registra un **backorder** y le asigna una **fecha estimada de llegada (ETA)**. Esa ETA es un texto que se carga a mano y **nunca se actualiza** cuando el administrador confirma el pedido de reposición a fábrica.

El resultado es un circuito cortado: el administrador ya sabe que pidió el producto y en qué fecha aproximada llega, pero el backorder sigue mostrando una ETA vieja, vacía o inventada, y el cliente recibe información que no refleja la decisión real de compra. Peor aún, si el administrador ajustó cantidades o excluyó productos en la revisión previa, el sistema no distingue entre lo que se pidió y lo que se decidió no pedir.

La funcionalidad conecta la confirmación del pedido a fábrica con los backorders abiertos: al confirmar, el sistema calcula la fecha estimada de llegada según un **plazo de reposición configurable**, actualiza las ETA afectadas, registra el cambio y deja preparado el aviso al cliente. El cliente deja de recibir una fecha huérfana y el negocio gana un compromiso trazable.

---

## 2. Alcance

### Incluido (In Scope)

- Configuración de un **plazo de reposición en días** a nivel global y, opcionalmente, por producto (el valor por producto tiene precedencia).
- Cálculo de la fecha estimada de llegada al confirmar un pedido a fábrica: fecha de confirmación + plazo aplicable.
- Vista previa, dentro de la confirmación del pedido, con la cantidad de backorders y clientes afectados y la fecha estimada resultante.
- Opción explícita de **aplicar o no** la actualización de ETA al confirmar (activada por defecto).
- Actualización masiva de la ETA de los backorders **abiertos** de los productos incluidos con cantidad mayor que cero.
- Exclusión de los productos que el administrador dejó en cero en la revisión del pedido.
- Regla de no empeorar silenciosamente: nunca se promete una fecha **anterior** a la ETA ya comprometida; si el cálculo da antes, se conserva la vigente y se marca para revisión.
- Visualización del origen y la fecha del último cambio de ETA en la cola y el detalle de backorders.
- Borrador de aviso al cliente por cada pedido afectado, agrupando sus productos, listo para envío manual y auditado.
- Registro de auditoría de la actualización: pedido a fábrica de origen, plazo aplicado, cantidad de backorders afectados, ETA anterior y nueva por producto, usuario y fecha.
- Idempotencia: reconfirmar el mismo pedido no duplica cambios ni avisos.

### Excluido explícitamente (Out of Scope)

- Órdenes de compra formales, proveedores o condiciones comerciales.
- Registro de la llegada real de mercadería (recepción de stock).
- Gestión de la asignación FIFO de backorders (ya cubierta por `007`).
- Envío automático de mensajes al cliente (el aviso se genera como borrador y se envía manualmente).
- Predicción estadística de plazos o aprendizaje automático de lead times.
- Análisis de desvío entre ETA prometida y real (se especifica en `020`).
- Cambios al cálculo de la sugerencia de reposición.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Sin acceso operativo.** | Puede consultar la auditoría de las actualizaciones de ETA. |
| `administrador` | Configura plazos, confirma el pedido a fábrica y decide si actualiza ETA; genera avisos al cliente. | Toda actualización queda auditada con el pedido de origen, usuario y fecha. No puede editar la ETA de un pedido individual desde esta feature. |
| `operador` | Consulta la ETA vigente y el origen del último cambio; genera avisos al cliente desde los flujos existentes. | No configura plazos ni dispara actualizaciones masivas. |
| `picker` | Sin acceso. | — |
| `despachador` | Sin acceso a configuración ni actualización; consulta la ETA en el detalle del pedido. | — |
| `consulta` | Solo lectura de la ETA y su origen. | — |
| Sin sesión | Sin acceso. | — |

**Regla SoD:** la actualización masiva de ETA es una consecuencia de la confirmación del pedido a fábrica, que ya exige rol `administrador`. No se habilita una acción independiente para modificar ETAs en bloque.

**Regla de trazabilidad:** cada ETA actualizada debe poder reconstruirse: qué pedido a fábrica la originó, qué plazo se usó y cuál era el valor anterior.

---

## 4. Requisitos Funcionales

- **RF-01:** El `administrador` debe poder configurar un plazo de reposición global en días y, opcionalmente, un plazo por producto que prevalezca sobre el global.
- **RF-02:** El sistema debe validar que el plazo sea un entero mayor que cero y menor o igual al máximo permitido, rechazando valores inválidos con mensaje claro.
- **RF-03:** Al confirmar un pedido a fábrica, el sistema debe calcular la fecha estimada de llegada sumando el plazo aplicable a la fecha de confirmación.
- **RF-04:** Antes de confirmar, el sistema debe mostrar cuántos backorders y cuántos clientes se verán afectados y la fecha estimada resultante.
- **RF-05:** La confirmación debe ofrecer la opción explícita de actualizar la ETA de los backorders, activada por defecto, sin impedir la generación de la planilla si se desactiva.
- **RF-06:** La actualización debe alcanzar únicamente a los backorders **abiertos** de los productos incluidos en el pedido con cantidad mayor que cero.
- **RF-07:** Los productos que el administrador excluyó (cantidad cero) no deben recibir ETA nueva ni aparecer entre los afectados.
- **RF-08:** El sistema no debe reemplazar una ETA vigente por una fecha anterior; en ese caso conserva la vigente y marca el caso como "revisar".
- **RF-09:** Si el backorder no tenía ETA, debe quedar con la fecha calculada.
- **RF-10:** Si la cantidad pedida de un producto es menor que la cantidad total pendiente en backorders, la ETA se aplica igual pero el sistema debe registrar la cobertura parcial para que sea visible.
- **RF-11:** Cada actualización debe registrar en auditoría: pedido a fábrica de origen, plazo aplicado, cantidad de backorders y clientes afectados, ETA anterior y nueva por producto, usuario y marca temporal.
- **RF-12:** El sistema debe generar un borrador de aviso al cliente por cada pedido afectado, agrupando los productos con nueva ETA, sin enviarlo automáticamente.
- **RF-13:** La cola y el detalle de backorders deben mostrar la ETA vigente, su origen (manual o pedido a fábrica) y la fecha del último cambio.
- **RF-14:** Reconfirmar el mismo pedido a fábrica no debe duplicar actualizaciones ni avisos; solo se registran los cambios efectivos.
- **RF-15:** Si entre la vista previa y la confirmación un backorder se asigna o se cierra, el sistema debe omitirlo y reportar cuántos quedaron sin actualizar.
- **RF-16:** La actualización de ETA debe ser atómica con la confirmación del pedido: si falla la generación de la planilla, no se actualiza ninguna ETA ni se generan avisos.
- **RF-17:** Solo el `administrador` puede configurar plazos y confirmar la actualización; cualquier otro rol debe ser rechazado del lado servidor.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Actualización exitosa (`RF-01`, `RF-03`, `RF-06`, `RF-11`)
- **Dado:** un `administrador` con plazo global de 15 días y 8 backorders abiertos de productos incluidos en el pedido.
- **Cuando:** confirma el pedido a fábrica con la opción de actualizar ETA activa.
- **Entonces:** la planilla se genera y los 8 backorders quedan con la fecha de confirmación + 15 días; queda auditado el origen, el plazo y la cantidad afectada.

### Escenario 2: Vista previa de impacto (`RF-04`)
- **Dado:** un pedido a fábrica con productos que tienen backorders asociados.
- **Cuando:** el administrador abre la confirmación.
- **Entonces:** ve cuántos backorders, cuántos clientes y qué fecha de llegada se aplicarían antes de decidir.

### Escenario 3: Producto excluido (`RF-07`)
- **Dado:** un producto con backorders que el administrador dejó en cantidad cero.
- **Cuando:** confirma la actualización de ETA.
- **Entonces:** ese producto no recibe ETA nueva y no aparece en el aviso al cliente.

### Escenario 4: ETA vigente más temprana (`RF-08`)
- **Dado:** un backorder con ETA comprometida para el 20/12 y un cálculo que da 15/12.
- **Cuando:** se aplica la actualización.
- **Entonces:** se conserva el 20/12, el caso se marca "revisar" y la diferencia queda registrada.

### Escenario 5: Cobertura parcial (`RF-10`)
- **Dado:** 10 unidades pendientes en backorders y un pedido a fábrica de 4 unidades del mismo producto.
- **Cuando:** se aplica la actualización.
- **Entonces:** la ETA se informa, el sistema registra cobertura parcial y la cola lo muestra con esa condición.

### Escenario 6: Actualización desactivada (`RF-05`)
- **Dado:** un `administrador` que desactiva la opción de actualizar ETA.
- **Cuando:** confirma el pedido.
- **Entonces:** la planilla se genera normalmente y ninguna ETA ni aviso se modifica.

### Escenario 7: Backorder cerrado durante la revisión (`RF-15`)
- **Dado:** un backorder que se asigna desde otra sesión mientras la confirmación está abierta.
- **Cuando:** el administrador confirma.
- **Entonces:** el backorder se omite, se informa cuántos quedaron sin actualizar y el resto se actualiza normalmente.

### Escenario 8: Fallo de generación (`RF-16`)
- **Dado:** un error al escribir la planilla del pedido a fábrica.
- **Cuando:** el administrador confirma.
- **Entonces:** no se actualiza ninguna ETA, no se generan avisos y el sistema permite reintentar con los datos cargados.

### Escenario 9: Plazo inválido (`RF-02`)
- **Dado:** un `administrador` en la configuración de plazos.
- **Cuando:** ingresa cero, un valor negativo o superior al máximo.
- **Entonces:** el sistema rechaza el valor y conserva la configuración anterior.

### Escenario 10: Rol no autorizado (`RF-17`)
- **Dado:** un usuario `operador` o `despachador`.
- **Cuando:** intenta configurar plazos o disparar una actualización masiva de ETA.
- **Entonces:** el servidor rechaza la operación con mensaje claro.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos:** la actualización de ETA y la generación de la planilla deben confirmarse juntas o no confirmarse. No se modifica stock ni la asignación de backorders.
- **Seguridad y Auditoría:** validación de roles del lado servidor; cada ETA modificada conserva valor anterior, valor nuevo, origen y autor.
- **Aislamiento Prod/QA:** plazos y datos se resuelven por el ambiente activo; las pruebas usan bases temporales y no tocan `data/` real.
- **Rendimiento / UX:** la vista previa de impacto debe calcularse sin recorrer la tabla completa en la interfaz; con hasta 500 backorders afectados debe responder en menos de 2 s.
- **Accesibilidad:** formulario de plazos y vista previa operables por teclado, con etiquetas asociadas y errores anunciados.
- **Compatibilidad:** el comportamiento debe ser idéntico en escritorio y modo web; el cliente móvil solo consume la ETA resultante.
- **Documentación SOP:** **Sí** — actualizar `README.md` y las fichas de `administrador` y `operador` (con sus PDF), explicando plazos, impacto en backorders y aviso manual al cliente.

---

## 7. Casos Borde y Reglas de Negocio

- **Producto sin plazo específico:** usa el plazo global.
- **Producto con plazo específico:** prevalece sobre el global, aunque sea mayor.
- **Pedido a fábrica sin backorders asociados:** no se muestra el paso de ETA ni se registra nada.
- **Todos los productos excluidos:** no hay actualización de ETA; el sistema lo informa.
- **Backorder sin producto en el catálogo:** no se actualiza y se reporta como omitido.
- **ETA vacía:** se completa con la fecha calculada.
- **ETA igual a la calculada:** no se registra cambio (idempotencia).
- **Cambio posterior del plazo global:** no es retroactivo; solo aplica a confirmaciones futuras.
- **Fecha de confirmación en fin de semana:** el cálculo usa días corridos por defecto; si el negocio configura días hábiles, se respeta esa opción y se documenta.
- **Cliente con varios backorders del mismo pedido:** recibe un solo borrador agrupado, no uno por producto.
- **Backorder asignado después de la actualización:** conserva la ETA informada hasta que se cierre; no se recalcula solo.
- **Pedido a fábrica regenerado:** se trata como una nueva confirmación y solo actualiza lo que cambió.

---

## 8. Preguntas Abiertas y Supuestos

- [x] Supuesto: el plazo se expresa en **días corridos** por defecto, con opción configurable de días hábiles.
- [x] Supuesto: la ETA se calcula como fecha de confirmación + plazo, sin hora.
- [x] Supuesto: solo se actualizan backorders abiertos al momento de confirmar.
- [x] Supuesto: nunca se promete una fecha anterior a la ya comprometida; se marca para revisión.
- [x] Supuesto: los avisos al cliente son borradores manuales, consistentes con la feature 013.
- [x] Supuesto: la actualización es parte de la confirmación del pedido a fábrica (feature 015), no un proceso separado.
- [x] Supuesto: el plazo por producto es opcional y no requiere configurar todos los productos.

---

## 9. Criterio de Definición de Hecho (DoD)

- [ ] Todos los escenarios de aceptación verificados con pruebas automatizadas.
- [ ] Cumplimiento validado contra `specs/constitution.md` (Principio I: atomicidad; Principio II: IAM/SoD y auditoría; Principio IV: aislamiento de rutas).
- [ ] Verificado que un fallo de generación no deja ETAs ni avisos a medio aplicar.
- [ ] Controles de CI en verde (`ruff`, `pytest`, y `tsc` / `flutter analyze` si aplica).
- [ ] Documentación operativa actualizada (`README.md` + fichas y PDF de `administrador` y `operador`).

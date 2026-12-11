# Especificación Funcional: 015 - Revisión y Ajuste del Pedido a Fábrica antes de Generar la Planilla

- **ID:** `015-revision-pedido-fabrica-administrador`
- **Estado:** `Implemented`
- **Autor:** Equipo StockAgent
- **Fecha:** 2026-12-10
- **Módulos / Superficies estimadas:** `UI Flet` · `Backend` (reposición + auditoría) · `Documentación SOP`

---

## 1. Resumen y Problema a Resolver

Hoy, cuando el `administrador` ejecuta **"Generar pedido a fábrica"**, el sistema calcula la sugerencia de reposición y **escribe el archivo Excel en disco de inmediato**, sin ningún paso intermedio. El flujo es: clic → archivo creado → diálogo de éxito con "Abrir Excel / Enviar correo / WhatsApp".

El administrador no ve el contenido antes de que el archivo exista. Si la sugerencia automática no es la que quiere comprar —porque un producto no se está fabricando, porque conviene pedir más de un artículo, porque hay un sobrante en tránsito, o simplemente porque no coincide con el criterio comercial—, tiene que abrir el Excel, editarlo a mano por fuera del sistema y volver a circular un archivo que ya no coincide con ninguna decisión registrada.

El problema de negocio: **la decisión de compra no queda en el sistema**. La planilla que se manda a fábrica es una edición manual sin autor, sin fecha, sin comparación contra la sugerencia original y sin vínculo con lo que el sistema había calculado.

La funcionalidad agrega un **paso de revisión previo**: se muestra el pedido sugerido como documento en pantalla, el administrador ajusta lo que necesita, y recién al confirmar se genera la planilla definitiva. Queda registrado qué se sugirió, qué se aprobó, quién y cuándo.

---

## 2. Alcance

### Incluido (In Scope)

- **Vista previa en pantalla** del pedido sugerido a fábrica antes de generar cualquier archivo.
- Detalle por producto: código, nombre, stock actual, stock mínimo, stock máximo, **cantidad sugerida a pedir**, estado de inventario y unidades en backorder.
- Totales visibles: cantidad de productos y total de unidades.
- **Edición de la cantidad a pedir por producto** y exclusión de productos (cantidad cero) sin eliminarlos de la lista.
- Recálculo en vivo del total y de la diferencia contra la sugerencia calculada.
- Observación/motivo único por pedido cuando existe al menos un ajuste.
- Generación de la planilla Excel **solo al confirmar**, reflejando las cantidades aprobadas.
- Conservación de la sugerencia original junto con lo confirmado, para comparación posterior.
- Registro de auditoría de la generación y de los ajustes.
- Mantener los accesos posteriores actuales (abrir Excel, correo, WhatsApp) sobre el archivo confirmado.

### Excluido explícitamente (Out of Scope)

- **Precios, costos unitarios, importes monetarios y totales en dinero.** Hoy el pedido a fábrica no tiene ningún valor monetario y esta feature no lo introduce.
- Listas de precios, proveedores, órdenes de compra formales o condiciones comerciales.
- Cambios al cálculo de la sugerencia de reposición (stock mínimo/máximo, demanda, backorders).
- Alta, baja o edición del catálogo de productos desde esta pantalla.
- Edición de planillas ya generadas en `Fabrica/Pedidos_Sugeridos/`.
- Envío automático a fábrica (el envío sigue siendo manual por correo o WhatsApp).
- Aprobación por un segundo rol o doble firma.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Sin acceso operativo.** | Por constitución, `master` administra IAM, auditoría e infraestructura y **nunca** opera pedidos ni compras. Puede consultar la auditoría de pedidos a fábrica. |
| `administrador` | **Único rol habilitado.** Abre la vista previa, ajusta cantidades y confirma la generación. | Cada ajuste queda auditado con cantidad sugerida, cantidad confirmada, usuario y marca temporal. No puede alterar el registro de la sugerencia original. |
| `operador` | Sin acceso. | — |
| `picker` | Sin acceso. | — |
| `despachador` | Sin acceso. | — |
| `consulta` | Sin acceso. | — |
| Sin sesión | Sin acceso. | — |

**Regla SoD:** el permiso ya existe hoy (la función exige rol `administrador`) y se mantiene. La validación debe seguir del lado servidor: no alcanza con ocultar el botón.

**Regla de trazabilidad:** la planilla generada debe poder reconstruirse: qué sugirió el sistema, qué confirmó el administrador, quién y cuándo. La sugerencia original es inmutable.

---

## 4. Requisitos Funcionales

- **RF-01:** Al iniciar "Generar pedido a fábrica", el sistema debe mostrar una **vista previa** del pedido sugerido y **no debe escribir ningún archivo** en ese momento.
- **RF-02:** La vista previa debe mostrar, por cada producto: código, nombre, stock actual, stock mínimo, stock máximo, cantidad sugerida a pedir, estado de inventario y unidades en backorder.
- **RF-03:** La vista previa debe mostrar los totales de cantidad de productos y de unidades a pedir.
- **RF-04:** Solo un usuario con rol `administrador` puede abrir la vista previa y confirmar la generación. Cualquier otro rol debe ser rechazado con mensaje claro.
- **RF-05:** El administrador debe poder **editar la cantidad a pedir de cada producto** dentro de la vista previa.
- **RF-06:** El administrador debe poder **excluir un producto** del pedido (dejándolo en cero) sin que desaparezca de la lista, para que se vea que fue considerado y descartado.
- **RF-07:** Cada edición debe recalcular el total de unidades y mostrar la **diferencia** respecto de la sugerencia calculada.
- **RF-08:** El pedido no debe generarse hasta que el administrador confirme explícitamente la acción de generar la planilla.
- **RF-09:** Cancelar la vista previa no debe crear archivos, no debe registrar ajustes y no debe dejar rastros del pedido en el directorio de salida.
- **RF-10:** Al confirmar, la planilla debe incluir **las cantidades aprobadas**, no las sugeridas, y mantener el mismo formato y ubicación que hoy.
- **RF-11:** El sistema debe conservar la **cantidad sugerida original** junto con la cantidad confirmada por producto, de modo que la diferencia sea consultable después.
- **RF-12:** Si existe al menos un ajuste distinto de cero, el sistema debe exigir una **observación del pedido** antes de confirmar.
- **RF-13:** Cada generación debe registrar en auditoría: usuario, marca temporal, cantidad de productos, total de unidades sugerido, total de unidades confirmado, observación y ruta del archivo generado.
- **RF-14:** Las cantidades deben validarse como enteros mayores o iguales a cero, con un máximo por línea y un máximo total configurable; los valores inválidos deben mostrar el error y bloquear la confirmación.
- **RF-15:** Si el análisis de reposición cambia entre la apertura de la vista previa y la confirmación (por ejemplo, otra sesión descontó stock), el sistema debe avisar y ofrecer recalcular antes de generar, en lugar de producir una planilla con datos desactualizados.
- **RF-16:** Tras confirmar, deben seguir funcionando los accesos actuales a abrir el Excel, compartir por correo y compartir por WhatsApp.
- **RF-17:** La vista previa debe ser operable por teclado y usable en pantalla compacta, con campos de cantidad visibles y botones de confirmar/cancelar accesibles.
- **RF-18:** Si la sugerencia no contiene productos para reponer, la vista previa debe indicarlo y no permitir generar una planilla vacía.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Revisión sin ajustes (`RF-01`, `RF-02`, `RF-03`, `RF-08`, `RF-10`)
- **Dado:** un `administrador` con productos que requieren reposición.
- **Cuando:** ejecuta "Generar pedido a fábrica".
- **Entonces:** ve la vista previa con el detalle y los totales, no se crea ningún archivo todavía, y al confirmar sin cambios se genera la planilla con las cantidades sugeridas.

### Escenario 2: Ajuste de cantidad con observación (`RF-05`, `RF-07`, `RF-12`, `RF-11`, `RF-13`)
- **Dado:** un `administrador` en la vista previa con un producto sugerido en 40 unidades.
- **Cuando:** cambia la cantidad a 25, escribe la observación "sobrante en tránsito" y confirma.
- **Entonces:** el total se recalcula y muestra la diferencia; la planilla sale con 25; queda registrado que se sugirió 40 y se confirmó 25, con usuario, fecha y observación.

### Escenario 3: Exclusión de producto (`RF-06`)
- **Dado:** un `administrador` en la vista previa.
- **Cuando:** deja un producto en cantidad cero.
- **Entonces:** el producto sigue visible marcado como excluido, la planilla no lo incluye y el hecho queda auditado.

### Escenario 4: Ajuste sin observación (`RF-12`)
- **Dado:** un `administrador` que modificó al menos una cantidad.
- **Cuando:** intenta confirmar sin escribir la observación.
- **Entonces:** el sistema bloquea la generación, resalta el campo y no crea ningún archivo.

### Escenario 5: Cancelación (`RF-09`)
- **Dado:** un `administrador` en la vista previa con ajustes cargados.
- **Cuando:** cancela.
- **Entonces:** no se genera archivo, no se registra auditoría y el directorio de salida queda igual que antes.

### Escenario 6: Rol no autorizado (`RF-04`)
- **Dado:** un usuario con rol `operador` o `master`.
- **Cuando:** intenta acceder a la generación del pedido a fábrica.
- **Entonces:** el sistema rechaza la operación del lado servidor con un mensaje claro y no expone la vista previa.

### Escenario 7: Cantidad inválida (`RF-14`)
- **Dado:** un `administrador` en la vista previa.
- **Cuando:** ingresa una cantidad negativa, decimal o superior al máximo permitido.
- **Entonces:** el campo muestra el error, el total no incorpora el valor inválido y la confirmación queda bloqueada.

### Escenario 8: Datos desactualizados (`RF-15`)
- **Dado:** la vista previa abierta mientras el stock cambia en otra sesión.
- **Cuando:** el administrador confirma.
- **Entonces:** el sistema detecta la diferencia, avisa y ofrece recalcular antes de generar la planilla.

### Escenario 9: Sin productos para reponer (`RF-18`)
- **Dado:** un `administrador` sin productos críticos.
- **Cuando:** ejecuta "Generar pedido a fábrica".
- **Entonces:** la vista previa informa que no hay reposición pendiente y no permite generar una planilla vacía.

### Escenario 10: Pantalla compacta (`RF-17`)
- **Dado:** un `administrador` en una ventana de ancho reducido.
- **Cuando:** abre la vista previa.
- **Entonces:** las cantidades, los totales y los botones confirmar/cancelar son visibles y operables sin recortes ni scroll horizontal.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos:** la vista previa es de solo lectura sobre el inventario; ajustar cantidades no debe modificar stock, reservas ni la sugerencia de reposición. La generación de la planilla y su registro de auditoría deben escribirse juntos o no escribirse.
- **Seguridad y Auditoría:** validación de rol del lado servidor. Toda generación con ajustes exige observación, usuario y marca temporal. La sugerencia original no se sobrescribe.
- **Aislamiento Prod/QA:** la ruta de salida debe resolverse por los mecanismos oficiales de rutas/entorno; las pruebas no deben escribir en `data/` ni en `Descuentos/` reales.
- **Rendimiento / UX:** la vista previa debe abrir sin volver a calcular dos veces el análisis; el recálculo de totales debe ser inmediato al editar.
- **Accesibilidad:** navegación por teclado completa, foco inicial en la primera cantidad editable, etiquetas asociadas y contraste AA.
- **Compatibilidad:** mismo comportamiento en escritorio y en el modo web servido por la aplicación.
- **Documentación SOP:** **Sí** — actualizar `README.md` y la ficha de procedimiento del rol `administrador` en `Documentacion/procedimientos/` (con su PDF), describiendo la revisión previa y la obligación de observación cuando hay ajustes.

---

## 7. Casos Borde y Reglas de Negocio

- **Ajuste que iguala la sugerencia:** cuenta como "sin cambio" y no exige observación.
- **Todos los productos excluidos:** no se puede generar una planilla sin líneas; el sistema lo informa.
- **Cantidad mayor a la sugerida:** permitida hasta el máximo configurado, siempre que quede auditada como diferencia positiva.
- **Productos en backorder:** la columna se mantiene informativa y no se altera por el ajuste de cantidad.
- **Error al escribir el archivo:** si falla la generación, la vista previa conserva los valores cargados para reintentar sin recargar el análisis.
- **Reintento tras cancelar:** al volver a abrir, la vista previa parte de la sugerencia vigente, no de los ajustes descartados.
- **Sesión expirada al confirmar:** se rechaza con aviso y no se genera el archivo.
- **Concurrencia de dos administradores:** si ambos generan, cada planilla queda auditada con su autor; el sistema no debe sobrescribir archivos de otra generación.
- **Cambio de stock mínimo/máximo:** si el administrador modifica parámetros de reposición (fuera de esta pantalla), la sugerencia de la próxima apertura ya refleja el cambio; esta feature no lo revierte.

---

## 8. Preguntas Abiertas y Supuestos

- [x] **"Montos" = cantidades (resuelto).** El pedido a fábrica se ajusta exclusivamente por **cantidad a pedir por producto**. No se incorporan precios, costos ni totales monetarios; el alcance monetario queda fuera de esta feature.
- [x] Supuesto: la vista previa reemplaza el paso actual "clic → archivo generado", y el archivo se crea solo al confirmar.
- [x] Supuesto: se mantiene la exclusividad del rol `administrador` y la validación del lado servidor.
- [x] Supuesto: se conserva el formato y la ubicación actuales de la planilla Excel.
- [x] Supuesto: la observación es una sola por pedido, no una por línea.
- [x] Supuesto: no se agrega aprobación de un segundo rol.

---

## 9. Criterio de Definición de Hecho (DoD)

- [x] Todos los escenarios de aceptación verificados con pruebas automatizadas.
- [x] Cumplimiento validado contra `specs/constitution.md` (Principio II: IAM/SoD y auditoría; Principio IV: aislamiento de rutas).
- [x] Verificado que cancelar no deja archivos ni registros, y que confirmar es atómico.
- [x] Controles de CI en verde (`ruff`, `pytest`).
- [x] Documentación operativa actualizada (`README.md` + ficha y PDF del rol `administrador`).

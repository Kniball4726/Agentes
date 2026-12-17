# Especificación Funcional: 023 - Selección de Productos y Ajuste de Cantidades a Descontar al Cargar un Remito

- **ID:** `023-seleccion-productos-descuento-remito`
- **Estado:** `Implemented`
- **Autor:** Equipo StockAgent
- **Fecha:** `2026-12-17`
- **Módulos / Superficies estimadas:** `Backend` (reglas de selección, transacción de stock/pedidos y auditoría) · `UI Flet` (diálogo de carga de pedido del operador) · `Documentación SOP`

---

## 1. Resumen y Problema a Resolver

Actualmente, cuando un **Operador** adjunta un remito o comprobante (`.pdf`, `.xlsx`/`.xls` o `.docx`) en **Cargar y Armar Pedido** y confirma la operación, el sistema descuenta automáticamente **todos los productos y la totalidad de las unidades** declaradas en el documento.

En la operación diaria del depósito ocurre con frecuencia que un remito incluye artículos que finalmente **no salen en ese armado** (por ejemplo, un producto que el cliente retiró por otro canal, un artículo que queda excluido del bulto o un renglón que se despacha con menor cantidad física que la impresa en el comprobante). Hoy el operario no tiene forma de excluir artículos ni reducir cantidades antes de descontar el stock: se ve obligado a descontar el remito completo y luego corregir diferencias manualmente, o a desistir de cargar el comprobante hasta conseguir uno modificado, generando desfasajes entre el stock físico real y el inventario registrado.

Esta funcionalidad incorpora un **selector interactivo de productos y cantidades a descontar** dentro del mismo diálogo de carga del remito para el rol `operador`: por defecto todos los productos del remito aparecen seleccionados con su cantidad completa (preservando la agilidad del flujo actual), pero el operario puede desmarcar productos específicos o reducir la cantidad a descontar de cualquiera de ellos antes de confirmar el pedido.

---

## 2. Alcance

### Incluido (In Scope)

- Visualización de la lista consolidada de productos detectados al adjuntar un comprobante (`.pdf`, `.xlsx`/`.xls` o `.docx`) en **Cargar y Armar Pedido**.
- Selección por defecto de **todos** los productos catalogados con la cantidad total declarada en el remito.
- Capacidad de **marcar o desmarcar** individualmente qué productos se descontarán, más acciones rápidas para seleccionar todos o restablecer las cantidades originales del remito.
- Capacidad de **reducir la cantidad a descontar** por producto (cantidad entera entre `1` y la cantidad del remito; `0` equivale a excluir el producto) mediante edición directa o botones de ajuste.
- Recálculo en vivo del resumen de selección (productos seleccionados vs. total del remito, unidades a descontar vs. unidades del remito) y bloqueo de confirmación si no queda al menos un producto seleccionado.
- Aplicación exacta de la selección tanto en el flujo estándar (**Confirmar y Descontar**) como en el modo **Solo reservar stock** y en la verificación preventiva de quiebre / armado parcial con backorder.
- Integración transparente con el alta guiada de productos nuevos o inactivos detectados desde el remito: al incorporar un código faltante, la lista se refresca automáticamente incluyéndolo seleccionado por defecto.
- Observación opcional del operario cuando existan exclusiones o reducciones, y registro automático en auditoría e historial del pedido detallando lo declarado en el remito frente a lo efectivamente descontado.
- Consistencia total con operaciones posteriores (*Cierre de Jornada*, *Picking*, *Desarmar*/restitución de stock y *Detalle del Pedido*).
- Actualización del Centro de Ayuda interactivo y de la guía operativa del rol `operador`.

### Excluido explícitamente (Out of Scope)

- Aumentar la cantidad a descontar **por encima** de lo declarado en el comprobante original (para evitar errores de tipeo que sobre-descuenten stock; el límite superior por producto es la cantidad del remito).
- Agregar manualmente productos nuevos que no figuren en el comprobante adjunto.
- Generar automáticamente backorders por los productos desmarcados o reducidos manualmente por el operario (las unidades excluidas simplemente no se descuentan; la creación de backorders ante faltante de stock sigue operando mediante el flujo existente de alerta preventiva).
- Modificar el flujo de carga de pedidos para otros roles fuera de `operador`, o agregar nuevos endpoints en `/api/v1/`, cambios en el escáner PWA o en la aplicación móvil Flutter.
- Modificar la detección de archivos duplicados o permitir cargar el mismo archivo de comprobante dos veces.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Sin acceso operativo.** | Por segregación de funciones, `master` no carga pedidos ni descuenta stock. Puede consultar y exportar los registros de auditoría de selecciones parciales. |
| `administrador` | **Sin acceso de carga; solo supervisión y consulta.** | No utiliza el diálogo de carga en tiempo real del operador. Puede inspeccionar el detalle del pedido, la línea de tiempo y los eventos de selección parcial registrados. |
| `operador` | **Único rol habilitado.** Adjunta el remito, selecciona productos, ajusta cantidades menores y confirma el descuento o reserva. | Toda carga con productos excluidos o cantidades reducidas queda auditada automáticamente con usuario, fecha/hora, detalle de diferencias y observación opcional. |
| `picker` | **Sin acceso.** | No carga remitos ni registra pedidos operativos. |
| `despachador` | **Sin acceso.** | Opera despacho y entregas; no carga ni descuenta remitos. |
| `consulta` | **Sin acceso de carga; solo lectura en historial.** | Puede ver el detalle y los ítems finalmente registrados en el pedido sin modificar datos. |
| Sin sesión | **Sin acceso.** | Todo acceso exige sesión autenticada válida. |

**Regla SoD:** La exclusividad del rol `operador` debe validarse tanto en la interfaz de usuario como en la capa de lógica de negocio del servidor al procesar la selección y confirmar el descuento.

---

## 4. Requisitos Funcionales

- **RF-01 (Exclusividad de rol y control SoD):** La selección de productos y el ajuste de cantidades al cargar un remito deben estar habilitados exclusivamente para usuarios con rol `operador`, validado en interfaz y en lógica de negocio. Cualquier otro rol debe ser rechazado con un mensaje claro.
- **RF-02 (Visualización previa de productos consolidados del remito):** Al adjuntar un comprobante válido (`.pdf`, `.xlsx`/`.xls` o `.docx`) en **Cargar y Armar Pedido**, el sistema debe mostrar dentro del mismo diálogo la lista consolidada de productos detectados que existen en el catálogo activo, exhibiendo por cada uno: código, descripción, stock disponible actual de referencia y cantidad indicada en el remito. Los códigos repetidos en el mismo documento deben consolidarse en una única fila con la suma de sus unidades.
- **RF-03 (Todos seleccionados por defecto):** Al cargarse la lista de productos detectados, todos los productos catalogados deben aparecer **seleccionados por defecto** con su cantidad a descontar igual a la cantidad total del remito. Si el operario confirma sin modificar la lista, el comportamiento debe ser equivalente al descuento completo habitual.
- **RF-04 (Selección y exclusión individual y rápida):** El operario debe poder marcar o desmarcar cada producto individualmente para incluirlo o excluirlo del descuento. Los productos desmarcados deben seguir visibles con una indicación clara de *Omitido* (sin desaparecer de la lista) para poder volver a incluirlos antes de confirmar. También deben existir controles rápidos para **Seleccionar todos** y **Restablecer cantidades del remito**.
- **RF-05 (Ajuste de cantidad menor por producto):** Para cada producto seleccionado, el operario debe poder colocar una cantidad menor a la del remito (mediante campo numérico y controles `-` / `+`). Solo se aceptan enteros entre `1` y la cantidad original del remito. Ingresar `0` equivale a excluir/desmarcar el producto. No se permiten valores negativos, decimales, texto no numérico ni cantidades mayores a las del remito.
- **RF-06 (Resumen dinámico y bloqueo de selección vacía):** Ante cada cambio de selección o cantidad, el sistema debe actualizar en tiempo real los contadores visibles: productos seleccionados sobre total detectado y unidades a descontar sobre unidades del remito, destacando visualmente cuando la selección es parcial. Si no queda ningún producto seleccionado (0 unidades a descontar) o existe alguna cantidad inválida, el sistema debe impedir la confirmación con un mensaje claro.
- **RF-07 (Aplicación exacta en inventario, pedido y modo "Solo reservar"):** Al confirmar el pedido:
  - Se debe descontar del inventario (o reservar, si está marcada la opción *"Solo reservar stock"*) únicamente la selección de productos y cantidades definidas por el operario.
  - El pedido debe quedar registrado con los ítems y cantidades efectivamente descontados/reservados, garantizando que *Cierre de Jornada*, *Picking* y *Desarmar* (restitución de stock) trabajen sobre esas cantidades exactas sin doble descuento ni restitución de unidades nunca descontadas.
  - Los productos omitidos y las unidades reducidas no modifican el stock ni crean backorders automáticos.
- **RF-08 (Coherencia con alerta preventiva de quiebre y armado parcial + backorder):** La simulación preventiva de quiebres físicos y conflictos contra reservas activas debe evaluarse exclusivamente sobre los productos seleccionados y sus cantidades ajustadas. Excluir un producto sin stock o bajar su cantidad hasta cubrirla con el stock disponible debe evitar alertas innecesarias; si aun con la selección ajustada persiste un faltante, debe mostrarse la alerta preventiva vigente operando sobre esa selección.
- **RF-09 (Integración con códigos no catalogados y alta guiada):** Si el comprobante contiene códigos ausentes o inactivos en el catálogo, deben informarse claramente como no descontables sin permitir seleccionarlos. Si el operario los incorpora o reactiva mediante el diálogo existente de alta desde remito, la lista de productos seleccionables debe actualizarse automáticamente incorporándolos seleccionados por defecto.
- **RF-10 (Observación opcional y auditoría de selección parcial):** Cuando exista al menos un producto omitido o una cantidad reducida respecto del remito original:
  - El diálogo debe habilitar un campo opcional breve para indicar el motivo del ajuste (sin bloquear la operación si queda vacío).
  - Al confirmar, el sistema debe registrar automáticamente en la bitácora de auditoría y en el historial de eventos del pedido las diferencias entre lo declarado en el remito y lo efectivamente descontado (productos omitidos, cantidades reducidas, totales, usuario y observación si corresponde).
- **RF-11 (Cambio de archivo, protección de duplicados y cancelación):** Si el operario adjunta un nuevo comprobante antes de confirmar, la lista debe reemplazarse por los productos del nuevo archivo (todos seleccionados por defecto). La validación de comprobante duplicado y nota de pedido repetida debe continuar vigente sin alteraciones. Cancelar la carga no debe modificar inventario ni dejar registros.
- **RF-12 (Diseño responsive y aislamiento Prod/QA):** La lista de selección debe mostrarse con desplazamiento propio dentro del diálogo sin ocultar los botones principales de acción, funcionar en escritorio y pantallas móviles/estrechas en tema claro u oscuro, y respetar estrictamente el ambiente activo (Producción o QA Sandbox).

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Carga por defecto sin cambios (`RF-02`, `RF-03`, `RF-07`)
- **Dado (Given):** Un `operador` autenticado abre **Cargar y Armar Pedido** y adjunta un remito con 3 productos catalogados (`A`: 10 u., `B`: 5 u., `C`: 2 u.).
- **Cuando (When):** Visualiza el formulario sin desmarcar ningún producto ni cambiar cantidades y presiona **Confirmar y Descontar**.
- **Entonces (Then):** Todos los productos aparecen marcados por defecto con sus cantidades completas (`10`, `5`, `2`), se descuentan `17` unidades en total y el pedido se registra con los 3 productos completos sin registrar evento de selección parcial.

### Escenario 2: Exclusión de productos y reducción de cantidades (`RF-04`, `RF-05`, `RF-06`, `RF-07`, `RF-10`)
- **Dado (Given):** Un `operador` adjunta un remito con `A` (10 u.), `B` (5 u.) y `C` (4 u.).
- **Cuando (When):** Desmarca `B`, cambia la cantidad de `A` de `10` a `6`, deja `C` en `4`, escribe la observación *"Sin stock físico en estantería"* y confirma.
- **Entonces (Then):**
  - El resumen previo muestra `2/3 productos · 10/19 u. (Selección parcial)`.
  - Se descuentan exactamente `6` u. de `A` y `4` u. de `C`; el stock de `B` permanece intacto.
  - El pedido queda registrado con `A: 6` y `C: 4` (`10` unidades).
  - La auditoría y la línea de tiempo del pedido registran la selección parcial indicando `B` omitido (`5 → 0`), `A` reducido (`10 → 6`) y la observación ingresada.

### Escenario 3: Restitución exacta al Desarmar un pedido con selección parcial (`RF-07`)
- **Dado (Given):** Se cargó el remito del Escenario 2 descontando solo `A: 6` y `C: 4` (con `B` omitido).
- **Cuando (When):** Posteriormente se ejecuta **Desarmar** sobre ese pedido.
- **Entonces (Then):** El sistema restituye exactamente `6` u. a `A` y `4` u. a `C`, y no suma unidades a `B` ni devuelve las `4` unidades de `A` que nunca fueron descontadas.

### Escenario 4: Validación de cantidad inválida o selección vacía (`RF-05`, `RF-06`)
- **Dado (Given):** Un `operador` cargó un remito con `A` (5 u.) y `B` (3 u.).
- **Cuando (When):** Intenta ingresar `8` en `A` (mayor al remito), o un valor negativo, o desmarca todos los productos dejando `0` unidades seleccionadas y presiona confirmar.
- **Entonces (Then):** El sistema bloquea la confirmación, muestra un mensaje claro indicando el error y no modifica el stock ni registra ningún pedido.

### Escenario 5: Ingreso de cantidad 0 equivale a excluir producto (`RF-04`, `RF-05`)
- **Dado (Given):** Un `operador` tiene `A` (5 u.) y `B` (3 u.) seleccionados.
- **Cuando (When):** Coloca `0` en la cantidad de `B` y mantiene `A` en `5`.
- **Entonces (Then):** `B` pasa visualmente a estado *Omitido* (desmarcado), el resumen muestra `1/2 productos · 5/8 u.`, y al confirmar solo se descuenta `A` por `5` unidades.

### Escenario 6: Coherencia con alerta preventiva de quiebre (`RF-08`)
- **Dado (Given):** El catálogo tiene stock `0` para `B` y stock `20` para `A`; el remito solicita `A` (4 u.) y `B` (2 u.).
- **Cuando (When):** El `operador` desmarca `B` y confirma el pedido.
- **Entonces (Then):** No se dispara alerta preventiva de quiebre por `B` y el pedido se descuenta y registra limpiamente con `A: 4`.

### Escenario 7: Compatibilidad con "Solo reservar stock" (`RF-07`)
- **Dado (Given):** Un `operador` adjunta un remito con `A` (10 u.) y `B` (6 u.), reduce `A` a `7`, desmarca `B` y marca la casilla **Solo reservar stock**.
- **Cuando (When):** Confirma **Confirmar y Reservar**.
- **Entonces (Then):** Se reservan exactamente `7` unidades de `A` (sin descontar stock físico aún), no se reserva nada de `B`, y queda auditada la selección parcial.

### Escenario 8: Actualización automática tras alta de producto nuevo desde remito (`RF-09`)
- **Dado (Given):** Un `operador` adjunta un remito con 1 producto catalogado (`A`: 2 u.) y 1 código nuevo no catalogado (`Z`: 3 u.).
- **Cuando (When):** Confirma el alta del producto `Z` en el diálogo de productos no encontrados.
- **Entonces (Then):** La lista de selección del remito se refresca automáticamente mostrando `A` (2 u.) y `Z` (3 u.), ambos seleccionados por defecto.

### Escenario 9: Reemplazo de comprobante y cancelación (`RF-11`)
- **Dado (Given):** Un `operador` desmarcó productos del Remito 1 y luego adjunta el Remito 2, o bien presiona **Cancelar**.
- **Cuando (When):** Cambia el archivo al Remito 2 (o cancela el diálogo).
- **Entonces (Then):** Al cambiar el archivo, la lista se reinicia con todos los productos del Remito 2 marcados por defecto; al cancelar, el stock y el historial de pedidos permanecen sin cambios.

### Escenario 10: Control de acceso por rol (SoD) (`RF-01`)
- **Dado (Given):** Un usuario con rol distinto a `operador` (por ejemplo `administrador`, `master`, `picker`, `despachador` o `consulta`).
- **Cuando (When):** Intenta invocar el flujo de carga con selección de productos.
- **Entonces (Then):** El sistema rechaza la operación con un error de autorización claro sin alterar inventario ni registrar pedidos.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos / Stock:** Operación atómica con compensación automática ante fallos (si falla el registro del pedido tras descontar stock, se revierten exactamente las unidades seleccionadas). Cero doble descuento y cero restitución excedente en *Desarmar*. Total aislamiento entre Producción y QA Sandbox.
- **Seguridad y Auditoría:** Validación de rol `operador` del lado del servidor/dominio; sanitización y límite de longitud en la observación opcional (sin inyección de fórmulas ni caracteres de control); trazabilidad inmutable de exclusiones y reducciones en auditoría y eventos del pedido.
- **Rendimiento / UX:** Construcción instantánea de la lista tras el parseo del comprobante sin congelar la interfaz; controles cómodos para teclado y pantalla táctil/compacta con desplazamiento propio; compatibilidad con tema claro/oscuro y contraste legible WCAG AA.
- **Documentación SOP:** **Sí.** Actualizar `README.md`, la ficha del Centro de Ayuda para `Cargar / Armar Pedido` y el manual del rol `operador` (`Documentacion/procedimientos/rol_operador.py` + `Documentacion/Manual_Operador.pdf`).

---

## 7. Casos Borde y Reglas de Negocio

1. **Códigos repetidos en el mismo remito:** Si un código aparece en dos renglones (ej. `3` u. y `2` u.), se presenta consolidado como `5` u. y el operario puede elegir cualquier entero entre `1` y `5` (o excluirlo).
2. **Comprobante sin ningún producto coincidente con el catálogo:** Se muestra un aviso claro de que no hay productos catalogados descontables (ofreciendo el alta guiada si aplica para PDF/Excel) y se impide confirmar un descuento vacío si el comprobante tenía ítems sin catalogar pendientes o 0 unidades seleccionadas.
3. **Observación opcional sin fricción:** Cuando el operario deja todos los productos seleccionados con sus cantidades originales, el campo de observación ni siquiera aparece; solo se despliega al detectar al menos un ajuste, y es opcional para no ralentizar la carga en horas pico.
4. **Stock de referencia vs. permiso de descuento:** Mostrar el stock disponible actual junto a cada producto ayuda al operario a decidir si bajar la cantidad antes de confirmar, pero no impide que la alerta preventiva habitual actúe si decide mantener una cantidad mayor al stock disponible.
5. **Re-selección de un producto omitido:** Si el operario desmarca un producto que tenía cantidad `6` (de `10` en el remito) y luego vuelve a marcarlo, se restaura su última cantidad válida (o la cantidad del remito si había ingresado `0`), evitando perder trabajo innecesariamente.
6. **Inmutabilidad del hash de duplicado:** El archivo del remito sigue identificado por su huella única; cargar parcialmente un remito no habilita re-subir el mismo archivo para descontar el resto (para entregas posteriores existen los flujos de edición/envíos parciales o un nuevo comprobante).

---

## 8. Preguntas Abiertas y Supuestos

> **Decisiones confirmadas por el usuario (2026-12-17):**

- [x] **Decisión 1 (Límite superior de cantidad):** Confirmado — la cantidad editable por producto no puede superar la cantidad declarada en el remito (`1 <= cantidad <= cantidad_remito`).
- [x] **Decisión 2 (Destino de unidades no descontadas):** Confirmado — los productos desmarcados y las unidades reducidas simplemente no se descuentan ni crean backorders automáticos; quedan trazados en auditoría y eventos del pedido.
- [x] **Decisión 3 (Observación de ajuste):** Confirmado — el motivo/observación al omitir o reducir es opcional, mientras que el detalle de diferencias por SKU se audita automáticamente.

*(Sin bloqueantes `[NEEDS CLARIFICATION]` abiertos; especificación aprobada y planificada en `plan.md` y `tasks.md`.)*

---

## 9. Criterio de Definición de Hecho (DoD)

- [x] Todos los escenarios de aceptación verificados con pruebas automatizadas.
- [x] Cumplimiento validado contra `specs/constitution.md`.
- [x] Controles de CI en verde (`ruff`, `compileall`, `pytest`).
- [x] Documentación operativa (`README.md`, ayuda interactiva y manual de `operador`) actualizada.

# Especificación Funcional: 021 - Etiquetado por Remito con Trazabilidad de Lotes

- **ID:** `021-etiquetado-remito-trazabilidad`
- **Estado:** `Implemented`
- **Autor:** `StockAgent / usuario`
- **Fecha:** `2026-12-13`
- **Módulos / Superficies estimadas:** `UI Flet / Lectura de comprobantes / Generación de etiquetas QR / Auditoría / Documentación SOP`

---

## 1. Resumen y Problema a Resolver

Al preparar etiquetas manuales de despacho, el usuario necesita adjuntar el remito, reutilizar los datos y productos que contiene, y especificar qué productos van en cada caja. Para que las etiquetas sean útiles en la identificación y trazabilidad física de los productos, cada producto asignado debe incluir lote y fecha de vencimiento, tanto en el contenido impreso como en los datos legibles desde el QR.

Esta función reduce la transcripción manual y permite identificar el contenido de cada caja sin alterar el pedido ni el inventario.

---

## 2. Alcance

### Incluido (In Scope)

- Adjuntar un remito en los formatos de comprobante aceptados por StockAgent y extraer los datos y productos que puedan leerse.
- Precargar desde el documento los datos disponibles, incluido el número de remito y cliente.
- Elegir la cantidad de cajas y asignar a cada caja uno o más productos y cantidades del remito.
- Permitir asignar parcialmente las cantidades del remito. La cantidad asignada de un producto no puede superar la cantidad indicada para ese producto en el documento.
- Permitir varias asignaciones del mismo producto cuando correspondan a lotes o vencimientos distintos.
- Exigir lote y una fecha de vencimiento válida en cada asignación de producto a una caja antes de generar etiquetas en el flujo basado en remito.
- Imprimir el producto, cantidad, lote y vencimiento en la etiqueta de su caja e incluir la trazabilidad en el QR, conservando la compatibilidad con el escáner de despacho existente.
- Mantener el modo actual de etiquetas manuales con descripciones libres como flujo separado, sin exigir lote ni vencimiento en ese modo.
- Mantener los permisos de creación exclusivamente para `administrador` y `operador`.

### Excluido explícitamente (Out of Scope)

- Crear, confirmar o modificar pedidos a partir del remito adjunto.
- Descontar, reservar o modificar stock o catálogo.
- Impedir la emisión por una fecha de vencimiento pasada; la fecha es obligatoria, pero se aceptan fechas anteriores.
- Cambios en los permisos actuales, el flujo de etiquetas automáticas de pedidos, la aplicación móvil o los formatos de comprobante que no estén admitidos por StockAgent.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | Sin acceso operativo al creador | Mantiene exclusión operativa SoD; puede consultar la auditoría según sus permisos existentes. |
| `administrador` | Puede adjuntar remitos, asignar productos y generar etiquetas | No altera pedidos ni stock; la emisión queda auditada. |
| `operador` | Puede adjuntar remitos, asignar productos y generar etiquetas | No altera permisos, pedidos ni stock; la emisión queda auditada. |
| `picker` | Sin acceso a creación de etiquetas | No puede invocar la operación de emisión. |
| `despachador` | Sin acceso a creación de etiquetas | Conserva las funciones existentes de despacho y escaneo, sin crear estas etiquetas. |
| `consulta` | Sin acceso a creación de etiquetas | Acceso de solo lectura; no puede invocar la operación de emisión. |

---

## 4. Requisitos Funcionales

- **RF-01 (Acceso por rol):** El flujo de etiquetas con trazabilidad debe estar disponible únicamente para `administrador` y `operador`; los demás roles deben ser rechazados también al intentar invocar la emisión.
- **RF-02 (Adjuntar remito y precargar datos):** El usuario debe poder adjuntar un remito admitido por StockAgent. El sistema debe presentar los datos y las líneas de producto que haya podido extraer, e informar claramente si no puede leer o procesar el archivo.
- **RF-03 (Asignar productos por caja):** El usuario debe poder distribuir productos y cantidades extraídos entre las cajas configuradas, viendo con claridad la caja de destino, el producto y la cantidad asignada.
- **RF-04 (Lotes múltiples y cantidades):** El usuario debe poder crear más de una asignación del mismo producto cuando pertenezca a lotes distintos. La suma asignada de cada producto no debe superar la cantidad de ese producto indicada en el remito. Se permite dejar parte de las cantidades del remito sin asignar.
- **RF-05 (Lote y vencimiento obligatorios):** Cada asignación de producto debe incluir un lote no vacío y una fecha de vencimiento válida. No se debe generar ninguna etiqueta del flujo basado en remito si falta alguno de esos datos.
- **RF-06 (Etiqueta y QR trazables):** La etiqueta de cada caja debe mostrar únicamente las asignaciones de esa caja, con producto, cantidad, lote y vencimiento. El QR de esa caja debe contener también la información de trazabilidad de sus asignaciones y seguir siendo legible por el escáner de despacho existente.
- **RF-07 (Conservación del modo manual):** El flujo actual de etiquetas con descripción libre debe continuar disponible sin requerir adjuntar un remito ni informar lote o vencimiento.
- **RF-08 (Sin efectos contables):** Adjuntar el remito, asignar productos y generar etiquetas no debe crear ni modificar pedidos, reservas, catálogo o stock. La emisión debe conservar el registro de auditoría existente.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Adjuntar remito y asignar productos con trazabilidad (`RF-02`, `RF-03`, `RF-05`, `RF-06`)

- **Dado (Given):** Un `operador` o `administrador` adjunta un remito legible con productos y cantidades y configura dos cajas.
- **Cuando (When):** Asigna productos a cada caja, completa lote y fecha de vencimiento para cada asignación y genera las etiquetas.
- **Entonces (Then):** Se genera una etiqueta por caja con solo sus productos asignados; cada línea muestra producto, cantidad, lote y vencimiento, y el QR correspondiente incluye esos datos y puede leerse con el escáner de despacho existente.

### Escenario 2: Asignación parcial y varios lotes (`RF-03`, `RF-04`)

- **Dado (Given):** El remito indica diez unidades de un producto.
- **Cuando (When):** El usuario asigna seis unidades a cajas, distribuidas entre dos lotes, y deja cuatro unidades sin asignar.
- **Entonces (Then):** La asignación parcial es aceptada, ambas líneas conservan su lote y vencimiento, y las etiquetas muestran únicamente las seis unidades asignadas.

### Escenario 3: Cantidad asignada superior al remito (`RF-04`)

- **Dado (Given):** El remito indica diez unidades de un producto.
- **Cuando (When):** El usuario intenta asignar más de diez unidades entre una o varias cajas.
- **Entonces (Then):** El sistema impide la emisión y explica qué producto supera la cantidad disponible en el documento.

### Escenario 4: Lote o fecha faltante o fecha inválida (`RF-05`)

- **Dado (Given):** Existe una asignación de producto sin lote, sin vencimiento o con una fecha inválida.
- **Cuando (When):** El usuario intenta generar etiquetas.
- **Entonces (Then):** Se bloquea la generación y se identifica la asignación que debe corregirse. Una fecha pasada, si es válida y está informada, no bloquea la emisión.

### Escenario 5: Remito ilegible o no procesable (`RF-02`)

- **Dado (Given):** El usuario adjunta un archivo no admitido, dañado o cuyo contenido no puede extraerse.
- **Cuando (When):** El sistema intenta precargarlo.
- **Entonces (Then):** Se informa el error sin generar una etiqueta con productos incompletos como si la lectura hubiera sido exitosa.

### Escenario 6: Conservación del modo de descripción manual (`RF-07`)

- **Dado (Given):** El usuario elige el modo actual de etiquetas manuales con contenido libre, sin adjuntar remito.
- **Cuando (When):** Completa las descripciones por caja y genera las etiquetas.
- **Entonces (Then):** El flujo mantiene su comportamiento actual y no exige lote ni fecha de vencimiento.

### Escenario 7: Control de permisos y ausencia de efectos de stock (`RF-01`, `RF-08`)

- **Dado (Given):** Un usuario con rol `master`, `picker`, `despachador` o `consulta` intenta crear etiquetas, o un usuario autorizado procesa un remito.
- **Cuando (When):** Se invoca la operación de generación.
- **Entonces (Then):** El usuario no autorizado es rechazado sin generar archivos; para un usuario autorizado, la emisión queda auditada y no modifica pedidos, reservas, catálogo ni stock.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos / Stock:** El flujo es no destructivo respecto de pedidos y stock. Los archivos y la generación deben respetar el aislamiento entre Producción y QA.
- **Seguridad y Auditoría:** Mantener validación de roles, validación segura de archivos y auditoría de emisión. No confiar únicamente en validaciones visuales de la interfaz.
- **Rendimiento / UX:** Informar el progreso o error al adjuntar el remito; hacer visibles las asignaciones por caja y las validaciones faltantes antes de generar. La información impresa y codificada debe conservar legibilidad.
- **Documentación SOP:** Sí. Actualizar README, ayuda interactiva y procedimientos/manuales de `operador` y `administrador` cuando se implemente.

---

## 7. Casos Borde y Reglas de Negocio

- El mismo producto puede aparecer en varias líneas de asignación cuando cambie el lote o el vencimiento.
- Se permiten asignaciones parciales; las cantidades no asignadas del remito no aparecen en las etiquetas.
- La suma asignada de un producto entre todas las cajas no puede exceder su cantidad extraída del remito.
- Lote y fecha de vencimiento se validan por cada asignación, no una sola vez por pedido ni una sola vez por producto.
- Las fechas de vencimiento pasadas se aceptan si son fechas válidas y están informadas.
- La información de cada caja no debe mezclarse con la de otras cajas en el texto impreso ni en el QR.
- Si la lectura del remito no entrega líneas de producto utilizables, el modo basado en remito no debe aparentar una precarga exitosa; el modo manual actual sigue separado.
- La información de lote y vencimiento en el QR debe respetar los límites necesarios para conservar la lectura y compatibilidad del escáner.

---

## 8. Preguntas Abiertas y Supuestos

Decisiones confirmadas por el usuario el `2026-12-13`:

- [x] Los lotes y vencimientos se registran por cada asignación de producto a una caja.
- [x] Se permiten líneas repetidas del mismo producto para representar lotes o vencimientos diferentes.
- [x] Se aceptan fechas de vencimiento pasadas, siempre que sean fechas válidas e informadas.
- [x] Se permite asignar solo parte de las cantidades del remito.
- [x] La obligación de lote y vencimiento aplica al flujo de productos asignados desde un remito; se conserva aparte el flujo manual actual.
- [x] Lote y vencimiento deben aparecer impresos y también viajar en el QR, manteniendo compatibilidad con el escáner actual.

---

## 9. Criterio de Definición de Hecho (DoD)

- [x] Cada RF tiene pruebas automatizadas que cubren su comportamiento y sus casos borde.
- [x] Cumplimiento validado contra `specs/constitution.md`, en especial SoD, seguridad de archivos, auditoría y aislamiento QA/Producción.
- [x] Las puertas aplicables de CI están en verde (`ruff`, `compileall`, `pytest`).
- [x] Documentación operativa actualizada y manuales por rol regenerados si corresponde.
- [x] La especificación fue aprobada y el plan técnico y las tareas fueron aprobados antes de iniciar la implementación.

# Especificación Funcional: 009 - Alta Guiada de Productos Nuevos desde Remito de Pedido

- **ID:** `009-alta-productos-nuevos-desde-remito`
- **Estado:** `Implemented`
- **Autor:** `Antigravity / Equipo StockAgent`
- **Fecha:** `2026-12-08`
- **Módulos / Superficies estimadas:** `Backend (Inventario/Catálogo/Auditoría) / UI Flet (Carga de Pedidos) / Documentación SOP`

---

## 1. Resumen y Problema a Resolver

Durante la carga diaria de pedidos en depósito, el operario adjunta un comprobante (remito PDF o planilla de canje Excel) para preparar el pedido y descontar el inventario. Con frecuencia aparecen artículos nuevos (códigos SKU recién lanzados por fábrica o aún no incorporados al catálogo) que todavía no figuran en la base de datos de productos.

Actualmente, esos códigos no reconocidos quedan omitidos del descuento del pedido (registrados como sin coincidencia), obligando al operario a detener la preparación, avisar manualmente a un administrador para que cree el producto y luego volver a cargar o corregir el pedido. Esto genera demoras operativas, pedidos incompletos y descuadres entre el remito físico y el stock registrado.

Esta funcionalidad permite que, apenas se lee el comprobante en la pantalla de carga de pedidos, el sistema detecte automáticamente los códigos ausentes del catálogo y **pregunte al operario** si desea darlos de alta de forma guiada, manteniendo la trazabilidad forense, la consistencia con el catálogo y la notificación al administrador bajo Segregación de Funciones (SoD).

---

## 2. Alcance

### Incluido (In Scope)
- Detección automática de códigos de producto ausentes en el catálogo vigente inmediatamente después de leer/parsear un comprobante en el flujo de carga de pedidos (remitos PDF y planillas Excel con código).
- Cuadro de diálogo interactivo dirigido al operario listando cada código no encontrado junto con la descripción y cantidad detectadas en el comprobante.
- Selección individual o masiva de qué códigos nuevos dar de alta o reactivar, con posibilidad de revisar/corregir el nombre del producto, ingresar el stock inicial (sugerido `0` por defecto, editable `>= 0`) y elegir **después de qué producto existente insertarlo** en el catálogo (igual que el flujo de alta del administrador).
- Detección diferenciada de códigos **inexistentes** vs. códigos **existentes pero inactivos/desactivados**, permitiendo al operario reactivar los inactivos desde el mismo modal con notificación obligatoria al administrador.
- Opción explícita de **omitir** el alta y continuar la carga normal del pedido sin bloquear al operario.
- Registro inmediato de los productos confirmados en el catálogo del ambiente activo (Producción o QA Sandbox, estrictamente aislados), actualización del catálogo y recarga transparente del remito para que los códigos recién creados participen en la simulación preventiva y en el descuento/reserva del pedido.
- Registro obligatorio en la bitácora de auditoría forense y generación de una notificación administrativa visible para el rol `administrador` informando los productos dados de alta desde remito.
- Actualización de la documentación operativa (`README.md` y manuales de rol impactados).

### Excluido explícitamente (Out of Scope)
- Edición o eliminación de productos ya existentes por parte del operario.
- Carga masiva de catálogos completos desde planillas maestras (flujo exclusivo del rol `administrador`).
- Alta de productos desde comprobantes DOCX de Mercado Libre sin código SKU (que se resuelven por coincidencia de descripción).
- Modificación de la aplicación móvil Flutter o de la API REST pública en esta iteración.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | Sin acceso operativo; puede auditar los eventos forenses de alta | Mantiene exclusión total de carga de pedidos y alteración del catálogo operativo. Visualiza y exporta los eventos de alta en el Registro de Auditoría Forense. |
| `administrador` | Supervisión, recepción de alertas y mantenimiento posterior del catálogo | Recibe notificación administrativa automática cada vez que un operario da de alta productos nuevos desde un remito, pudiendo revisar descripción, stock mínimo/máximo, código de barras y saldo. |
| `operador` | Puede confirmar u omitir el alta de códigos nuevos detectados durante la carga de su propio remito | Permiso acotado exclusivamente al alta guiada de códigos detectados en un comprobante válido durante la carga de pedido. No puede editar, desactivar ni eliminar productos existentes ni cambiar roles/configuración. Cada alta queda auditada con usuario, remito origen y datos creados. |
| `picker` | Sin acceso | No opera el diálogo de carga de pedidos mayoristas; no puede crear productos. |
| `despachador` | Sin acceso | Solo gestiona expedición y muelle; no puede crear productos. |
| `consulta` | Sin acceso (solo lectura) | Bloqueado para crear productos o cargar pedidos. |

---

## 4. Requisitos Funcionales

- **RF-01 (Detección automática tras lectura del remito):** Al adjuntar y leer un comprobante válido (PDF o Excel) en el formulario de carga de pedido, el sistema debe comparar todos los códigos extraídos contra el catálogo activo del ambiente actual e identificar aquellos que no existan.
- **RF-02 (Confirmación interactiva al operario):** Si se detecta uno o más códigos no encontrados, el sistema debe mostrar un modal claro al operario listando cada código faltante, la descripción leída del comprobante y la cantidad solicitada en el remito, permitiéndole decidir cuáles agregar y cuáles omitir.
- **RF-03 (Edición mínima, posición en catálogo y validación de datos del alta):** Para cada código nuevo seleccionado para alta, el operario debe poder ajustar la descripción (precargada desde el remito, obligatoria y sanitizada), ingresar el stock inicial (valor sugerido `0` por defecto, editable por el operario para valores enteros `>= 0`) y seleccionar **el producto de referencia después del cual se insertará** en el catálogo (con buscador rápido, salvo si el catálogo aún estuviera vacío). El sistema debe rechazar descripciones vacías, códigos inválidos, stock negativo o falta de producto de referencia cuando el catálogo no está vacío.
- **RF-04 (Alta / reactivación atómica y reutilización inmediata en el mismo pedido):** Al confirmar los códigos elegidos, el sistema debe persistir las altas en la posición solicitada (y las reactivaciones en sus registros existentes) en el catálogo del ambiente activo, sincronizar el respaldo de planilla de stock respetando la posición y asegurar que, al confirmar el pedido a continuación, esos códigos ya sean reconocidos en la validación preventiva de quiebre y en el descuento, reserva o armado parcial con backorder.
- **RF-05 (Omisión segura sin bloqueo):** Si el operario elige omitir todos los códigos o cerrar/cancelar el aviso, el formulario de carga de pedido debe permanecer abierto y utilizable con los demás datos del comprobante ya precargados, respetando el comportamiento actual (los códigos no creados quedan como sin coincidencia).
- **RF-06 (Control de duplicados y concurrencia):** Si un código aparece repetido varias veces dentro del mismo remito, debe mostrarse una sola vez en el aviso (con la cantidad consolidada). Si otro usuario creó ese mismo código entre la lectura y la confirmación, el sistema debe evitar duplicados sin fallar ni sobrescribir el producto ya existente.
- **RF-07 (Manejo de códigos previamente inactivos):** Si un código leído del remito ya existe en la base de datos pero está marcado como inactivo (`desactivado`), el modal debe señalarlo explícitamente con una etiqueta visual clara ("Inactivo") y permitir al operario **reactivarlo** desde el mismo modal (opcionalmente ajustando su stock si corresponde o conservando el existente cuando el operario no lo cambia), generando trazabilidad en auditoría y notificación automática al administrador.
- **RF-08 (Trazabilidad forense y notificación al administrador):** Cada producto dado de alta o reactivado desde remito debe registrar un evento inmutable en la bitácora de auditoría (indicando operario, acción alta/reactivación, código, descripción, posición/referencia si aplica, stock inicial y comprobante origen) y generar una notificación operativa dirigida al rol `administrador` para su revisión.
- **RF-09 (Validación SoD del lado servidor/dominio):** La operación de alta guiada desde remito debe validar el rol autorizado (`operador`, además de `administrador` si correspondiera internamente) en la capa de negocio/dominio, rechazando explícitamente cualquier intento desde roles no autorizados (`master`, `picker`, `despachador`, `consulta`).

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Detección y alta exitosa de códigos nuevos desde un remito (`RF-01`, `RF-02`, `RF-03`, `RF-04`, `RF-08`)
- **Dado (Given):** Un usuario con rol `operador` autenticado en el diálogo de "Cargar y Armar Pedido" y un catálogo donde el código `9001` existe pero los códigos `9901` y `9902` no existen.
- **Cuando (When):** Adjunta un remito PDF que contiene los códigos `9001`, `9901` (2 un.) y `9902` (5 un.), el sistema despliega el aviso con `9901` y `9902`, y el operario confirma dar de alta ambos códigos.
- **Entonces (Then):**
  - Ambos productos quedan creados y activos en el catálogo del ambiente actual.
  - Se registra el evento correspondiente en la bitácora de auditoría y una notificación administrativa para `administrador`.
  - Al confirmar el pedido en el mismo formulario, `9001`, `9901` y `9902` son procesados correctamente sin quedar como "sin coincidencia".

### Escenario 2: Selección parcial y omisión segura (`RF-02`, `RF-05`)
- **Dado (Given):** Un operario adjunta un remito con dos códigos ausentes (`9901` y `9902`).
- **Cuando (When):** Marca únicamente `9901` para agregar y desmarca `9902` (o presiona "Omitir por ahora" para todos).
- **Entonces (Then):** Solo los códigos marcados se agregan al catálogo; el formulario de pedido sigue abierto con número de remito, cliente y archivo intactos, permitiendo continuar la carga sin errores.

### Escenario 3: Consolidación de código repetido en el mismo remito e idempotencia ante carrera (`RF-06`)
- **Dado (Given):** Un remito que lista el código inexistente `9950` en dos líneas (3 un. y 4 un.).
- **Cuando (When):** El sistema lee el remito y luego, antes de confirmar, otro usuario ya dio de alta `9950`.
- **Entonces (Then):** El modal muestra una única fila para `9950` con cantidad consolidada `7`; al confirmar, el sistema detecta que `9950` ya existe, no genera error fatal ni duplica ni pisa su stock existente, e informa al operario.

### Escenario 4: Control de permisos SoD (`RF-09`)
- **Dado (Given):** Un usuario con rol no autorizado (`master`, `picker`, `despachador` o `consulta`).
- **Cuando (When):** Intenta invocar el servicio de alta guiada de producto desde remito.
- **Entonces (Then):** La capa de dominio rechaza la operación con error de autorización sin alterar el catálogo ni el inventario.

### Escenario 5: Aislamiento de ambientes Prod vs. QA (`RF-04`)
- **Dado (Given):** El sistema operando en ambiente `QA Sandbox`.
- **Cuando (When):** El operario da de alta el código `9988` desde un remito de prueba.
- **Entonces (Then):** El producto se crea exclusivamente en la base y planilla de QA; el catálogo de Producción permanece completamente inalterado.

### Escenario 6: Validación de entradas y sanitización (`RF-03`)
- **Dado (Given):** Un remito cuyo texto de descripción contiene caracteres problemáticos o prefijos de fórmula (ej. `=SUM(A1)`), o el operario borra la descripción o ingresa un stock negativo.
- **Cuando (When):** Intenta confirmar el alta.
- **Entonces (Then):** El sistema bloquea descripciones vacías o stock negativo con mensaje claro, y sanitiza cualquier texto peligroso antes de persistirlo o exportarlo.

### Escenario 7: Detección y reactivación de un código previamente inactivo (`RF-07`, `RF-08`)
- **Dado (Given):** Un producto con código `8801` existe en el catálogo en estado `inactivo` con stock `4`.
- **Cuando (When):** El operario adjunta un remito que incluye `8801` y acepta reactivarlo desde el modal (conservando stock o actualizando al stock inicial indicado).
- **Entonces (Then):** El producto vuelve a estado `activo`, se registra evento de reactivación en auditoría forense y notificación al `administrador`, y `8801` se procesa normalmente en el pedido.

### Escenario 8: Inserción en posición elegida por el operario (`RF-03`, `RF-04`)
- **Dado (Given):** Un catálogo activo con productos `100`, `200`, `300` en ese orden.
- **Cuando (When):** El operario da de alta `150` eligiendo insertarlo debajo del producto de referencia `100` con stock inicial `10`.
- **Entonces (Then):** `150` queda ubicado inmediatamente después de `100` (antes de `200`) tanto en SQLite como en el orden del catálogo sincronizado, con stock `10`.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos / Stock:** Alta atómica en el almacén transaccional primario con sincronización segura hacia la planilla Excel del ambiente activo (sin sobrescribir ni corromper el catálogo existente y respetando estricto aislamiento Prod vs. QA).
- **Seguridad y Auditoría:** Sanitización anti-inyección de fórmulas/XSS en códigos y descripciones, validación de rol SoD en dominio y trazabilidad forense obligatoria + alerta a `administrador`.
- **Rendimiento / UX:** La detección de códigos faltantes debe ejecutarse de forma instantánea tras la lectura del comprobante (sin bloquear la interfaz) y el modal debe adaptarse correctamente tanto a escritorio como a pantalla móvil/tablet.
- **Documentación SOP:** **Sí.** Requiere actualizar `README.md` y las fichas operativas del rol `operador` (y `administrador` por la notificación de altas desde remito) + regeneración de PDFs de manuales.

---

## 7. Casos Borde y Reglas de Negocio

- **Remito ya duplicado (hash SHA-256 existente):** Si el comprobante adjuntado es detectado como archivo duplicado, el sistema debe mostrar la alerta de duplicado habitual y **no** abrir el modal de alta de productos nuevos.
- **Remito sin ítems legibles o con error de parseo:** Si el archivo no produce ítems válidos, no debe abrirse ningún modal de alta.
- **Stock inicial menor a la cantidad del remito:** Si el operario da de alta el producto con stock `0` (o menor a la cantidad pedida en el remito), al confirmar el pedido entrará en juego normalmente la alerta preventiva de quiebre (permitiendo autorizar descuento, reservar o armar disponible + backorder 1-clic según corresponda).
- **Normalización de código:** Los códigos deben normalizarse consistentemente (espacios, sufijo `.0` en Excel) antes de verificar existencia y antes de dar de alta para evitar duplicados lógicos (`"123"` vs `"123.0"`).

---

## 8. Preguntas Abiertas y Supuestos

> Decisiones confirmadas por el usuario el `2026-12-08`:

- [x] **Stock inicial permitido al operario:** Se sugiere `0` por defecto, permitiendo que el operario ingrese cualquier stock inicial entero `>= 0` si conoce la existencia física.
- [x] **Códigos existentes pero inactivos:** Se muestran con aviso visual diferenciado ("Inactivo") y se permite al operario reactivarlos desde el mismo modal, notificando automáticamente al administrador y registrando auditoría.
- [x] **Ubicación en el catálogo y notificación al administrador:** Para códigos nuevos, el operario selecciona el producto de referencia después del cual insertarlo (mismo patrón que el administrador, con buscador interactivo; si el catálogo estuviera vacío se inserta como primer producto). Todas las altas y reactivaciones desde remito generan notificación automática al administrador y registro forense.

---

## 9. Criterio de Definición de Hecho (DoD)

- [x] Todos los escenarios de aceptación verificados con pruebas automatizadas.
- [x] Cumplimiento validado contra `specs/constitution.md`.
- [x] Controles de CI en verde (`ruff`, `compileall`, `pytest`).
- [x] Documentación operativa (`README.md` y manuales de rol) actualizada.

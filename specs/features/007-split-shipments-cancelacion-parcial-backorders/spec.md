# Especificación Funcional: 007 - Envíos Parciales (Split Shipments), Cancelación Parcial por Línea y Backorders FIFO

- **ID:** `007-split-shipments-cancelacion-parcial-backorders`
- **Estado:** `Implemented` *(Draft | Approved | Planned | In Progress | Implemented | Superseded)*
- **Autor:** `Equipo StockAgent`
- **Fecha:** `2026-12-06`
- **Módulos / Superficies estimadas:** `Dominio Pedidos y Stock / Transacciones Cross-DB / Ingreso de Fábrica / Alertas Programadas / API REST v1 / Chatbot Interno / UI Flet / Documentación SOP`

---

## 1. Resumen y Problema a Resolver

Actualmente, un pedido en StockAgent está acoplado 1:1 con un único despacho físico y sus líneas no tienen seguimiento individual de cumplimiento ni cola de faltantes. Esto genera tres cuellos de botella operativos diarios:

1. **Imposibilidad de envíos parciales (*Split Shipments*):** si un pedido tiene 10 productos y 8 están disponibles mientras 2 faltan (o deben salir en un segundo transporte con otra guía), no puede despacharse lo disponible hoy y el resto después bajo el mismo remito sin duplicar artificialmente el pedido.
2. **Sin cancelación parcial por línea:** si un cliente cancela o reduce un solo ítem antes del despacho, el operario se ve obligado a desarmar el pedido entero, restituir todo el stock y volver a cargarlo desde cero, perdiendo trazabilidad y arriesgando errores.
3. **Faltantes sin seguimiento ni asignación FIFO automática:** cuando falta stock al cargar un pedido, no existe una cola formal de backorders. Al ingresar mercadería desde fábrica o por ingreso rápido, el stock recién llegado puede ser consumido por pedidos nuevos mientras clientes más antiguos siguen esperando.

Esta funcionalidad desacopla el **pedido comercial** de sus **envíos físicos**, incorpora **trazabilidad y cancelación parcial por línea**, y crea una **cola formal de backorders con asignación automática FIFO** al recibir mercadería (sin requerir fecha de vencimiento).

---

## 2. Alcance

### Incluido (In Scope)
- **Trazabilidad por línea de pedido:** cada ítem de un pedido registra cantidad solicitada, asignada, despachada, cancelada y estado propio de línea (`pendiente`, `asignado`, `parcial`, `despachado`, `backorder`, `cancelado`).
- **Envíos parciales (*Split Shipments*):** creación y seguimiento independiente de múltiples envíos físicos (`Envío #1`, `Envío #2`, ...) asociados al mismo pedido, cada uno con sus ítems, bultos, logística, número de guía y ciclo propio (`pendiente -> armado -> despachado -> entregado`), recalculando automáticamente el estado del pedido padre (`parcialmente_despachado`, `despachado`, `entregado`).
- **Cancelación parcial por línea:** cancelación total o parcial de unidades aún no despachadas de una línea específica con motivo obligatorio, restitución exacta de stock o liberación de reserva (sin doble restitución ni desarme completo del pedido) y evento atómico en la línea de tiempo.
- **Cola de Backorders con prioridad y ETA:** registro explícito de líneas faltantes sin descartarlas en silencio, con prioridad (`normal`, `alta`, `urgente`), fecha estimada opcional y visibilidad operativa.
- **Asignación FIFO automática al ingresar mercadería:** al confirmar un ingreso de fábrica (cierre parcial o final) o un ingreso rápido de mercadería, asignación automática por orden de prioridad y antigüedad del pedido (`primero en pedir, primero en recibir`, independiente de vencimientos), reservando el stock entrante, generando el envío pendiente listo para picking y emitiendo aviso al equipo.
- **Extensión de la máquina de estados OMS y alertas SLA:** incorporación de los estados `en_backorder` y `parcialmente_despachado`, y alerta de backorders demorados en el resumen programado.
- **Superficies API REST v1, Chatbot y UI Flet:** endpoints de envíos, cancelación de línea y backorders; comando `/backorders` en el asistente bot; sección de envíos parciales y cancelación de línea en el detalle del pedido; y panel compacto de *Backorders Pendientes*.

### Excluido explícitamente (Out of Scope)
- Enrutamiento multi-depósito entre múltiples almacenes físicos separados o proveedores dropship externos (planificado para Feature `008`).
- Emisión de notas de crédito fiscales / facturación AFIP.
- Pantallas nuevas en la app móvil Flutter (`stockagent_mobile/`), manteniendo 100% intactos los contratos actuales de despacho QR.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Solo auditoría y supervisión de integridad:** visualiza eventos de auditoría de envíos, cancelaciones y compensaciones. | **Prohibido** crear envíos parciales, cancelar líneas, gestionar backorders o alterar stock operativo. |
| `administrador` | **Gestión completa:** crea envíos parciales, cancela líneas no despachadas, gestiona backorders (prioridad, ETA, liberación FIFO manual y cancelación), consulta `/backorders` y recibe alertas SLA. | Todo cambio de prioridad, cancelación o asignación queda auditado con usuario y motivo. No modifica cuentas `master`. |
| `operador` | **Operación diaria:** crea envíos parciales sobre pedidos activos, registra backorders de faltantes, cancela líneas no despachadas con motivo obligatorio y consulta `/backorders` y el panel de backorders. | **Prohibido** cancelar unidades ya despachadas (exige RMA `devuelto` por `administrador`) o alterar prioridades globales reservadas a administración. |
| `picker` | **Preparación:** consulta backorders pendientes (`/backorders` y vista de solo lectura) y prepara envíos asignados listos para picking. | **Prohibido** cancelar líneas, modificar prioridades de backorder o forzar liberaciones administrativas. |
| `despachador` | **Despacho:** avanza el estado de envíos armados (`armado -> despachado -> entregado`) y visualiza el desglose de envíos del pedido. | **Prohibido** crear/cancelar líneas, gestionar backorders o usar `/backorders`. |
| `consulta` | **Solo lectura:** visualiza envíos parciales del pedido, historial de eventos y listado de backorders (`/backorders`). | Sin permisos de escritura, cancelación ni asignación. |

---

## 4. Requisitos Funcionales

- **RF-01 (Trazabilidad por línea de pedido):** Cada línea de un pedido debe mantener `cantidad_solicitada`, `cantidad_asignada`, `cantidad_despachada`, `cantidad_cancelada` y `estado_linea`, migrando automáticamente los pedidos existentes sin pérdida de datos.
- **RF-02 (Envíos parciales / *Split Shipments*):** El sistema debe permitir crear uno o más envíos físicos vinculados a un pedido, validando que nunca se asignen ni despachen más unidades que el saldo activo de cada línea, manteniendo guía, bultos, logística y estado independiente por envío, y recalculando automáticamente el estado del pedido padre (`parcialmente_despachado`, `despachado`, `entregado`) junto con su evento atómico en la línea de tiempo.
- **RF-03 (Cancelación parcial por línea con restitución exacta):** El sistema debe permitir cancelar parcial o totalmente una línea de pedido mientras posea unidades no despachadas, exigiendo motivo obligatorio, bloqueando la cancelación de unidades ya despachadas, restituyendo exclusivamente las unidades canceladas (liberando reserva si era reservado, reincorporando stock si ya estaba descontado, o reduciendo el backorder si era faltante) y recalculando el estado del pedido (pasando a `anulado` solo si se cancela el 100% del pedido).
- **RF-04 (Registro y gestión de cola de Backorders):** Cuando un pedido tiene líneas con stock disponible insuficiente, el sistema debe permitir registrar los faltantes en una cola persistente de backorders vinculados a la línea del pedido (con prioridad `normal | alta | urgente` y `eta_estimada` opcional), reflejando el estado `en_backorder` o `parcialmente_despachado` en el pedido sin descartar los ítems en silencio.
- **RF-05 (Asignación automática FIFO al recibir mercadería):** Al confirmar stock entrante (cierre parcial o final de *Ingreso de Fábrica*, *Ingreso Rápido* o ejecución manual por `administrador`), el sistema debe evaluar los backorders pendientes de cada SKU entrante ordenados estrictamente por `prioridad (urgente > alta > normal)` y antigüedad del pedido (`created_at` más antiguo primero, sin requerir fecha de vencimiento), reservar automáticamente el stock disponible para esos pedidos, generar el envío pendiente correspondiente y emitir notificación al equipo con referencia `#NOTA_PEDIDO`.
- **RF-06 (Extensión de la máquina de estados OMS y alertas SLA):** La máquina de estados formal debe incorporar `en_backorder` y `parcialmente_despachado` con validación estricta de transiciones; además, el monitor de alertas programadas debe incluir los backorders que superen el umbral SLA configurado.
- **RF-07 (Endpoints REST `/api/v1/despacho` con control SoD):** Exponer operaciones protegidas por rol para listar/crear envíos parciales de un pedido, avanzar estado de un envío, cancelar parcialmente una línea, listar backorders pendientes y disparar asignación FIFO manual (`administrador`).
- **RF-08 (Chatbot `/backorders` y UI Flet modular):**
  - Incorporar el comando `/backorders` en el registro único del chatbot (`administrador`, `operador`, `picker`, `consulta`; bloqueado para `master` y `despachador`).
  - Mostrar en el detalle del pedido los envíos parciales y acciones de cancelación parcial por línea (para roles autorizados).
  - Incorporar un panel compacto de *Backorders Pendientes* filtrable por SKU/cliente/estado, permitiendo a `administrador` actualizar prioridad/ETA o ejecutar asignación FIFO manual.
- **RF-09 (Compatibilidad hacia atrás):** Los pedidos tradicionales de envío único, el escaneo QR bulto a bulto, el cierre de jornada y el cliente móvil Flutter deben continuar operando sin cambios disruptivos.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Split Shipment y recálculo automático a `parcialmente_despachado` y `despachado` (`RF-01`, `RF-02`, `RF-06`)
- **Dado (Given):** Un pedido `#NP-2001` con 2 líneas (`SKU 1001` x 10 un. y `SKU 1002` x 5 un.).
- **Cuando (When):** Un `operador` crea el `Envío #1` con `SKU 1001` x 10 un. (guía `G-01`) y un `despachador` marca `Envío #1` como `despachado`; posteriormente se crea `Envío #2` con `SKU 1002` x 5 un. (guía `G-02`) y se marca como `despachado`.
- **Entonces (Then):**
  - Tras despachar `Envío #1`, el pedido padre pasa automáticamente a `parcialmente_despachado`, la línea `1001` queda `despachada` y la línea `1002` permanece pendiente.
  - Al intentar crear un envío con 6 unidades de `SKU 1002` (excediendo el saldo), el sistema lo rechaza.
  - Tras despachar `Envío #2`, el pedido padre pasa automáticamente a `despachado` y todos los eventos quedan registrados atómicamente en la línea de tiempo.

### Escenario 2: Cancelación parcial por línea con restitución exacta y bloqueo post-despacho (`RF-03`)
- **Dado (Given):** Un pedido `#NP-2002` en estado `armado` con `SKU 1001` x 10 un. y `SKU 1002` x 4 un. (stock actual de `1001` = 20 un.).
- **Cuando (When):** Un `operador` cancela 4 unidades de `SKU 1001` indicando motivo `"Cliente redujo cantidad"`, y luego se despachan las 6 restantes y se intenta cancelar 2 unidades ya despachadas.
- **Entonces (Then):**
  - La cancelación parcial devuelve exactamente `+4` unidades de `SKU 1001` al stock (queda en 24), actualiza la línea a 6 activas / 4 canceladas, mantiene vivo el pedido `#NP-2002` y registra `CANCELACION_PARCIAL` en la línea de tiempo y auditoría.
  - El intento posterior de cancelar las unidades ya despachadas es rechazado con error de dominio claro.

### Escenario 3: Backorder y asignación automática FIFO al ingresar mercadería de fábrica (`RF-04`, `RF-05`)
- **Dado (Given):** Dos backorders pendientes para `SKU 1001` sin fecha de vencimiento: Pedido A (creado el lunes, prioridad `normal`, 10 un.) y Pedido B (creado el miércoles, prioridad `normal`, 10 un.), y un Pedido C (creado el jueves, prioridad `urgente`, 4 un.).
- **Cuando (When):** Ingresan `16` unidades de `SKU 1001` desde fábrica y se dispara la asignación FIFO automática.
- **Entonces (Then):**
  - El asignador prioriza primero `urgente` (Pedido C recibe `4 un.` → `asignado`), luego FIFO por antigüedad: Pedido A recibe `10 un.` (`asignado`) y Pedido B recibe las `2 un.` restantes (`parcialmente_asignado`, quedando `8 un.` pendientes).
  - Se crean las reservas activas correspondientes, se generan los envíos listos para picking y se registra aviso en el Chat de Equipo mencionando los remitos beneficiados.
  - No se requiere ninguna fecha de vencimiento para completar la operación.

### Escenario 4: Alerta SLA de backorders demorados y comando `/backorders` con SoD (`RF-06`, `RF-08`)
- **Dado (Given):** Un ambiente QA aislado con un backorder pendiente creado hace 96 horas y otro creado hace 10 horas.
- **Cuando (When):** Se construye el resumen de alertas programadas y distintos roles ejecutan `/backorders` en el chatbot.
- **Entonces (Then):**
  - El resumen QA incluye el backorder de 96 horas en la sección de alertas y excluye el reciente.
  - `administrador`, `operador`, `picker` y `consulta` reciben el listado real de backorders con `/backorders`; `master` y `despachador` reciben denegación SoD.

### Escenario 5: Control SoD en API REST v1 y UI modular (`RF-07`, `RF-08`, `RF-09`)
- **Dado (Given):** Un pedido con envíos parciales y backorders registrados.
- **Cuando (When):** `despachador` intenta cancelar una línea o disparar asignación FIFO manual vía API, `master` intenta crear un envío parcial, y `administrador` consulta y ejecuta las operaciones autorizadas.
- **Entonces (Then):**
  - Los roles no autorizados reciben `403 Forbidden`.
  - `administrador` opera correctamente sobre `/envios`, `/lineas/{id}/cancelar` y `/backorders/asignar-fifo`, y los flujos heredados de despacho QR siguen pasando sin regresión.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Integridad SQLite-First:** Migración idempotente `v6 -> v7` vía `PRAGMA user_version`, conexiones cerradas determinísticamente con `sqlite_connection` y transacciones `BEGIN IMMEDIATE` evitando sobre-asignación concurrente.
- **Consistencia Stock <-> Pedidos:** Cero doble descuento ni doble restitución al combinar reservas, envíos parciales, cancelación por línea y backorders; cualquier fallo compensatorio persistido en `tx_compensaciones_pendientes`.
- **Aislamiento Prod/QA:** Cero rutas hardcodeadas a producción; pruebas herméticas en `tmp_path`.
- **Modularidad UI (`test_sdd_governance.py`):** Todo nuevo diálogo `dlg_*.py` y módulo UI estrictamente `< 300` líneas.
- **Documentación SOP:** Sí — actualizar `README.md`, `src/README.md`, `MEMORY.md` y manuales por rol impactados.

---

## 7. Casos Borde y Reglas de Negocio

- **Cancelación total por líneas:** Si un usuario cancela las últimas unidades activas de un pedido (sin ningún envío ya despachado), el pedido pasa automáticamente a `anulado`. Si ya tenía un envío despachado y se cancela el resto pendiente (backorder), el pedido pasa automáticamente a `despachado` (cerrando el saldo pendiente).
- **Ingreso de mercadería insuficiente para cubrir 1 backorder completo:** Debe admitir asignación parcial (`parcialmente_asignado`), generando envío por lo recibido y conservando el saldo restante en la cola con su timestamp original (`created_at`) para no perder su lugar FIFO.
- **Eliminación/baja de pedido con envíos y backorders:** Al anular un pedido antes de cualquier despacho, se cancelan automáticamente sus envíos pendientes y sus backorders activos en la misma transacción.
- **Concurrencia en asignación FIFO:** Dos ingresos simultáneos del mismo SKU no deben asignar la misma unidad a dos backorders distintos (uso de `BEGIN IMMEDIATE` + verificación de stock disponible neto).

---

## 8. Preguntas Abiertas y Supuestos

Decisiones resueltas y aprobadas por el usuario antes de pasar a diseño técnico:

- [x] **Disparo de asignación FIFO al ingresar mercadería (`RF-05`):** Automático al cerrar un *Ingreso de Fábrica* (parcial/final) o *Ingreso Rápido*, reservando el stock entrante en orden FIFO (prioridad + antigüedad, sin fecha de vencimiento), creando el envío pendiente y avisando en Chat de Equipo.
- [x] **Umbral SLA para backorders en alertas programadas (`RF-06`):** **72 horas** por defecto (configurable en alertas).
- [x] **Permiso de cancelación parcial por línea (`RF-03`):** `operador` y `administrador` pueden cancelar líneas aún no despachadas con motivo obligatorio; cambio de prioridad y disparo manual FIFO reservados a `administrador`.

---

## 9. Criterio de Definición de Hecho (DoD)

- [x] Todos los escenarios de aceptación (1 a 5) verificados con pruebas automatizadas herméticas.
- [x] Cumplimiento validado contra `specs/constitution.md` y `tests/test_sdd_governance.py`.
- [x] Controles de CI en verde (`ruff check src tests`, `compileall`, `pytest tests/ -q -p no:cacheprovider`).
- [x] Documentación operativa (`README.md`, `src/README.md`, `MEMORY.md` y manuales impactados) actualizada.

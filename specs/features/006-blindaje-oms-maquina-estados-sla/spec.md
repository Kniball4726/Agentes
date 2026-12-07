# Especificación Funcional: 006 - Blindaje Transaccional OMS, Máquina de Estados, Eventos Atómicos y Alertas SLA

- **ID:** `006-blindaje-oms-maquina-estados-sla`
- **Estado:** `Implemented` *(Draft | Approved | Planned | In Progress | Implemented | Superseded)*
- **Autor:** `Equipo StockAgent`
- **Fecha:** `2026-12-06`
- **Módulos / Superficies estimadas:** `Dominio Pedidos y Stock / Transacciones Cross-DB / Alertas Programadas / API REST v1 / UI Flet / Chatbot Interno / Documentación SOP`

---

## 1. Resumen y Problema a Resolver

Aunque StockAgent cuenta con reservas de stock, escaneo QR bulto a bulto, soft-locking y rollback compensatorio, una auditoría OMS del subsistema de pedidos reveló 6 debilidades críticas que comprometen la integridad operativa ante fallos concurrentes, cortes de conectividad y volumen creciente:

1. **Ciclo de vida fragmentado y permisivo:** el estado de un pedido se reparte en dos campos independientes (`estado` y `estado_despacho`), un pedido creado bajo reserva aparece erróneamente como `"descontado"`, y hoy es posible anular un pedido ya `despachado` o `entregado` sin validación de transición.
2. **Auditoría no atómica y sin línea de tiempo estructurada por pedido:** los registros de auditoría se escriben fuera de la transacción que modifica el pedido (riesgo de pérdida ante caída) y no existe una línea de tiempo estructurada de transiciones por pedido (`estado anterior -> estado nuevo`, actor, motivo y marca temporal).
3. **Ventana de idempotencia insuficiente para modo offline:** las transacciones procesadas se purgan a la hora, por lo que una cola offline móvil/PWA que sincronice tras un corte prolongado de Wi-Fi pierde protección por `tx_id`.
4. **Compensaciones fallidas sin cola de reconciliación:** si falla la devolución compensatoria de inventario tras un error al registrar o dar de baja un pedido, el descuadre solo queda en un archivo de log de texto sin visibilidad ni recuperación guiada.
5. **Fuga de aislamiento Prod vs. QA en alertas programadas:** el generador de resúmenes diarios consulta directamente el directorio de producción en lugar del ambiente activo.
6. **Ausencia de alertas SLA de pedidos estancados:** el sistema reporta la actividad del día pero no detecta pedidos que quedaron atascados sin despachar por más de 48 horas.

Esta feature blinda la capa núcleo OMS de StockAgent introduciendo una **máquina de estados formal**, **eventos de transición atómicos por pedido**, **idempotencia durable de 7 días**, **cola persistente de compensaciones pendientes**, **aislamiento QA en alertas** y **monitoreo SLA de pedidos estancados**.

---

## 2. Alcance

### Incluido (In Scope)
- **Máquina de estados formal del ciclo de vida del pedido:** validación centralizada de transiciones permitidas (`reservado`, `armado`, `despachado`, `entregado`, `anulado`, `devuelto`), distinguiendo pedidos reservados sin descuento físico frente a pedidos descontados/armados y bloqueando transiciones ilegales (incluyendo la anulación directa de pedidos ya despachados/entregados por roles operativos).
- **Línea de tiempo atómica de eventos por pedido:** cada alta, transición de estado, anulación, devolución o edición relevante registra un evento estructurado vinculado al pedido y su asiento de auditoría **dentro de la misma transacción** de escritura.
- **Consulta de línea de tiempo del pedido:** visualización cronológica de los eventos de un pedido en el historial de pedidos y disponibilidad desde el backend/API.
- **Idempotencia durable (7 días):** extensión de la ventana de retención de transacciones idempotentes para cubrir reintentos tardíos de clientes offline (PWA y Flutter).
- **Cola persistente de reconciliación cross-DB:** registro automático de cualquier compensación de inventario que falle durante un rollback de alta o baja de pedido, con estado (`pendiente` / `resuelta`), consulta por roles autorizados y capacidad de reintento o resolución auditada.
- **Aislamiento Prod vs. QA y alerta SLA de pedidos estancados (`> 48 h`):** corrección del ambiente activo en alertas programadas e incorporación de detección de pedidos retenidos en estado `reservado` o `armado` por encima del umbral SLA (48 h por defecto, configurable), visible en el correo diario, en la consulta de alertas/dashboard/API y en el asistente bot (`/estancados`).

### Excluido explícitamente (Out of Scope)
- Envíos parciales (*split shipments* con múltiples guías por pedido) y cancelación parcial por línea (planificados para Feature `007`).
- Cola de backorders con asignación FIFO automática al recibir mercadería (planificada para Feature `007`).
- Enrutamiento multi-depósito / dropshipping entre múltiples almacenes físicos (planificado para Feature `008`).

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Supervisión de integridad y reconciliación:** consulta la cola de compensaciones pendientes, su resolución forense y la auditoría de transiciones. | **Prohibido** operar pedidos, despachar, anular o alterar stock operativo en jornada. |
| `administrador` | **Gestión completa OMS:** consulta línea de tiempo de pedidos, autoriza retrocesos de estado y devoluciones post-despacho (con motivo obligatorio), consulta/reintenta compensaciones pendientes y consulta pedidos estancados (alertas y `/estancados`). | No puede alterar cuentas `master` ni acceder a exportaciones forenses exclusivas de `master`. Todo retroceso/devolución exige motivo auditado. |
| `operador` | **Operación diaria:** crea pedidos (reservados o armados), consulta línea de tiempo de pedidos, anula pedidos únicamente antes de despacho (`reservado`/`armado`) y consulta `/estancados`. | **Prohibido** retroceder estados, anular pedidos ya `despachado`/`entregado` o resolver compensaciones cross-DB. |
| `picker` | **Preparación:** consulta estado de preparación y alertas operativas de su turno. | **Prohibido** anular pedidos, cambiar estado de despacho o gestionar compensaciones. |
| `despachador` | **Despacho:** avanza transiciones `armado -> despachado -> entregado` (escaneo QR o manual) generando eventos atómicos y consulta `/estancados`. | **Prohibido** anular pedidos, retroceder estados o gestionar compensaciones. |
| `consulta` | **Solo lectura:** visualiza línea de tiempo de eventos de pedidos e indicadores de pedidos estancados. | Sin permisos de escritura, transición ni reconciliación. |

---

## 4. Requisitos Funcionales

- **RF-01 (Máquina de estados formal y unificada):** El sistema debe validar todas las transiciones del ciclo de vida del pedido mediante una matriz explícita de transiciones permitidas:
  - Los pedidos creados bajo reserva sin descuento físico deben quedar diferenciados en estado `reservado` hasta su consolidación a `armado`.
  - Las transiciones operativas normales avanzan ordenadamente (`reservado -> armado -> despachado -> entregado`), admitiendo `anulado` únicamente desde `reservado` o `armado` para roles operativos.
  - Cualquier intento de transición inválida (por ejemplo, `operador` intentando anular un pedido ya `despachado` o `entregado`, o saltar de `armado` directo a `entregado`) debe rechazarse con error de dominio claro sin mutar estado.
  - La transición post-despacho hacia devolución (`despachado`/`entregado` -> `devuelto`) o el retroceso controlado de estado solo deben estar permitidos para `administrador` con motivo explícito.
- **RF-02 (Eventos de transición atómicos y línea de tiempo por pedido):** Toda creación de pedido, cambio de estado, anulación, devolución o modificación de metadatos debe registrar un evento estructurado (`estado_anterior`, `estado_nuevo`, `tipo_evento`, `usuario`, `rol`, `motivo`, `timestamp`) **dentro de la misma transacción** que actualiza el pedido, además de registrar el asiento correspondiente en la bitácora de auditoría, permitiendo consultar el historial cronológico completo de cualquier pedido.
- **RF-03 (Idempotencia durable de 7 días):** El registro de transacciones idempotentes debe retener identificadores `tx_id` durante al menos **7 días** (168 horas) antes de purgarse, preservando la liberación inmediata en caso de rollback fallido para permitir reintentos limpios.
- **RF-04 (Cola persistente de compensaciones cross-DB):** Si durante la coordinación entre stock y pedidos falla una compensación de rollback (ya sea al revertir un descuento en alta fallida o al revertir una restitución en baja fallida), el sistema debe persistir el incidente en una cola duradera de compensaciones pendientes (incluyendo remito/pedido, SKUs y cantidades afectadas, error y marca temporal), exponerlo para consulta a `administrador` y `master`, y permitir ejecutar el reintento/resolución con trazabilidad completa en auditoría.
- **RF-05 (Aislamiento Prod vs. QA en alertas programadas):** La construcción y envío de resúmenes de alertas programadas debe resolver las bases de datos y configuración exclusivamente desde el ambiente activo (Producción o QA Sandbox), sin rutas fijas a producción.
- **RF-06 (Monitor SLA de pedidos estancados):** El sistema debe identificar automáticamente pedidos no anulados que permanezcan en estado `reservado` o `armado` por más del umbral SLA configurado (por defecto **48 horas**, configurable), mostrando antigüedad en horas, remito, cliente y estado:
  - Incluir la sección de pedidos estancados en el resumen de alertas programadas.
  - Exponer consulta estructurada para dashboard/API y comando `/estancados` en el chatbot interno (habilitado para `administrador`, `operador` y `despachador`).
- **RF-07 (Compatibilidad hacia atrás):** Todos los flujos actuales de escaneo QR bulto a bulto, cierre de jornada, cierre de mercado, endpoints `/api/v1/despacho` y sincronización móvil deben continuar funcionando sin rupturas de contrato, migrando de forma idempotente cualquier base existente.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Validación estricta de transiciones y bloqueo de anulación post-despacho (`RF-01`)
- **Dado (Given):** Un pedido registrado en estado `armado` que luego pasa a `despachado`.
- **Cuando (When):** Un `operador` intenta anular el pedido despachado, o un `despachador` intenta saltar directamente de `armado` a `entregado`.
- **Entonces (Then):**
  - Ambas operaciones son rechazadas con un mensaje claro de transición inválida.
  - El pedido conserva intacto su estado original y no se alteran sus eventos ni el stock.
  - Si un `administrador` registra una devolución (`despachado -> devuelto`) con motivo explícito, la transición se acepta y queda auditada.

### Escenario 2: Diferenciación de pedido `reservado` y línea de tiempo atómica (`RF-01`, `RF-02`)
- **Dado (Given):** Un entorno limpio con un producto con stock suficiente.
- **Cuando (When):** Se registra un pedido bajo modalidad de reserva, luego se consolida a `armado`, luego se marca `despachado` y finalmente `entregado`.
- **Entonces (Then):**
  - Tras la reserva el pedido figura con ciclo `reservado` (no `descontado` definitivo).
  - La consulta de línea de tiempo del pedido devuelve la secuencia cronológica exacta (`creacion -> reservado`, `reservado -> armado`, `armado -> despachado`, `despachado -> entregado`) con usuario, rol y timestamp, y si ocurre un fallo dentro de la transacción de cambio de estado no queda ni el estado alterado ni un evento huérfano.

### Escenario 3: Idempotencia durable para sincronizaciones offline tardías (`RF-03`)
- **Dado (Given):** Una transacción `CREAR_PEDIDO` registrada con un `tx_id` hace 48 horas (dentro de la ventana de 7 días).
- **Cuando (When):** Llega un reintento duplicado con el mismo `tx_id`.
- **Entonces (Then):**
  - El sistema detecta que la transacción ya fue procesada y devuelve resultado idempotente sin volver a descontar stock ni duplicar el pedido.
  - En cambio, una transacción de más de 7 días sí puede purgarse automáticamente.

### Escenario 4: Persistencia y resolución de compensación cross-DB fallida (`RF-04`)
- **Dado (Given):** Un alta de pedido que descuenta stock correctamente pero falla al persistir el pedido, y además la llamada automática de compensación de stock lanza una excepción.
- **Cuando (When):** Ocurre el doble fallo durante la coordinación transaccional.
- **Entonces (Then):**
  - Se persiste un registro en la cola de compensaciones pendientes con el remito, SKUs, cantidades y detalle del error.
  - `administrador` y `master` pueden listar el incidente pendiente y resolverlo/reintentarlo dejando constancia en auditoría, mientras `operador` o `picker` no tienen permiso para manipular esa cola.

### Escenario 5: Aislamiento QA en alertas y detección SLA de pedidos estancados (`RF-05`, `RF-06`)
- **Dado (Given):** Un ambiente QA aislado con un pedido `armado` creado hace 54 horas, un pedido `armado` creado hace 6 horas y un pedido `despachado` creado hace 72 horas.
- **Cuando (When):** Se construye el resumen de alertas programadas o un usuario autorizado ejecuta `/estancados` en el chatbot.
- **Entonces (Then):**
  - El resumen lee exclusivamente el ambiente QA (sin contaminarse con Producción).
  - Únicamente el pedido `armado` de 54 horas aparece listado como estancado (`> 48 h`), incluyendo su remito, cliente y horas de espera.
  - El comando `/estancados` es permitido para `administrador`, `operador` y `despachador`, y denegado por SoD para `master`, `picker` y `consulta`.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos y migraciones:** Cambios de esquema versionados e idempotentes en SQLite usando exclusivamente conexiones con cierre determinista.
- **Seguridad y SoD:** Todas las validaciones de rol y transiciones deben ejecutarse en la capa de dominio/backend, nunca solo ocultando botones UI.
- **Rendimiento:** Consulta de pedidos estancados y línea de tiempo resuelta mediante índices dedicados (`< 100 ms`).
- **Modularidad:** Mantener módulos cohesivos por responsabilidad y diálogos UI `< 300` líneas.
- **Documentación SOP:** Sí — actualizar `README.md`, `src/README.md`, `MEMORY.md` y manuales por rol impactados.

---

## 7. Casos Borde y Reglas de Negocio

- **Pedidos heredados previos a la migración:** Todo pedido existente antes de la migración mantiene su estado actual sin perder datos (`descontado` + `armado`/`despachado`/`entregado` o `anulado`), y sus eventos nuevos comienzan a registrarse a partir de la actualización.
- **Motivo obligatorio en excepciones:** Retrocesos de estado por `administrador` y devoluciones post-despacho (`devuelto`) deben registrar un motivo no vacío.
- **Pedidos anulados o entregados excluidos del SLA:** Un pedido `anulado`, `despachado`, `entregado` o `devuelto` nunca debe figurar como estancado.
- **Reintento idempotente de compensación:** Resolver una compensación ya marcada como `resuelta` debe rechazarse limpiamente para impedir doble devolución de stock.

---

## 8. Preguntas Abiertas y Supuestos

Decisiones resueltas y aprobadas por el usuario antes de pasar a diseño técnico:

- [x] **Devolución / anulación post-despacho (`RF-01`):** Se bloquea la anulación de pedidos `despachado`/`entregado` para `operador` y se habilita una transición formal **`devuelto` (RMA)** exclusiva para `administrador` con motivo obligatorio.
- [x] **Umbral SLA de pedidos estancados (`RF-06`):** **48 horas** por defecto (configurable en alertas) aplicando a pedidos en estado `reservado` y `armado`.
- [x] **Superficie visual (`RF-02`, `RF-04`, `RF-06`):** Línea de tiempo de eventos dentro del detalle de pedido en el Historial, comando `/estancados` en el chatbot, endpoints REST en `/api/v1/despacho` y vista/acción de compensaciones pendientes para `administrador` y `master`.

---

## 9. Criterio de Definición de Hecho (DoD)

- [x] Todos los escenarios de aceptación (1 a 5) verificados con pruebas automatizadas herméticas.
- [x] Cumplimiento validado contra `specs/constitution.md` y `tests/test_sdd_governance.py`.
- [x] Controles de CI en verde (`ruff check src tests`, `compileall`, `pytest tests/ -q -p no:cacheprovider`).
- [x] Documentación operativa (`README.md`, `src/README.md`, `MEMORY.md` y manuales impactados) actualizada.

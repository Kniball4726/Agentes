# Especificación Funcional: 019 - Entrega Confiable de Webhooks (Outbox, Reintentos y Dead-Letter)

- **ID:** `019-outbox-webhooks-reintentos`
- **Estado:** `Planned`
- **Autor:** Equipo StockAgent
- **Fecha:** 2026-12-10
- **Módulos / Superficies estimadas:** `Backend` (webhooks + auditoría) · `UI Flet` · `API v1` · `Documentación SOP`

---

## 1. Resumen y Problema a Resolver

Las features 006 a 013 agregaron eventos de ciclo OMS a los webhooks salientes: despacho parcial, backorder asignado, pedido entregado y RMA registrado, además de los eventos previos de stock y cierre de jornada. El envío, sin embargo, sigue siendo **fire-and-forget**: cada evento se despacha en un hilo en segundo plano, el resultado HTTP se descarta y no queda registro del intento.

Eso significa que un evento puede perderse en silencio cuando:

- el receptor está caído o responde lento;
- hay un corte de red o un error de DNS;
- el proceso se cierra antes de que el hilo termine;
- el receptor devuelve un error transitorio.

El sistema no lo sabe, no lo reintenta y nadie puede verlo. Un ERP externo que espera `BACKORDER_ASIGNADO` para actualizar una orden simplemente no se entera, y el negocio descubre el problema días después, cuando ya tomó decisiones con datos incompletos.

La funcionalidad hace **confiable y observable** la entrega de webhooks: cada evento suscrito se persiste antes de intentar enviarse, se reintenta con espera creciente, y los fallos definitivos quedan en una cola visible con posibilidad de reintento manual. El contrato de eventos no cambia; cambia la garantía de entrega.

---

## 2. Alcance

### Incluido (In Scope)

- Persistencia durable de cada entrega de evento a cada webhook activo suscrito, antes de realizar la llamada HTTP.
- Estados de entrega visibles: pendiente, en curso, enviado, fallido (reintentable) y agotado (dead-letter).
- Identificador único por evento, estable entre reintentos, para que el receptor pueda deduplicar.
- Reintentos automáticos con espera creciente, cantidad máxima de intentos y tiempo máximo configurables.
- Clasificación de errores: los transitorios (timeout, red, 5xx, 408, 429) se reintentan; los permanentes (4xx restantes) no se reintentan y pasan a fallidos.
- Cola de agotados (dead-letter) visible, con el último error y la fecha.
- Panel de salud por webhook: último envío exitoso, fallos consecutivos, pendientes, agotados y edad del pendiente más antiguo.
- Reintento manual de un evento fallido o agotado, autorizado y auditado.
- Pausa y reanudación de la entrega cuando un webhook se desactiva y se reactiva.
- Tratamiento de eventos huérfanos cuando el webhook se elimina.
- Retención y purga configurables de eventos enviados y agotados.
- Conservación de las validaciones vigentes: URL anti-SSRF, firma HMAC, timeout y límite de tamaño de payload.
- Registro en auditoría de reintentos manuales y cambios de configuración.

### Excluido explícitamente (Out of Scope)

- Webhooks entrantes o callbacks desde sistemas externos.
- Garantía de orden estricto entre eventos distintos.
- Entrega exactamente una vez (se garantiza al menos una vez, con deduplicación por identificador).
- Message broker externo, colas distribuidas o clúster de workers.
- Nuevos eventos de webhook o cambios al payload de los eventos existentes.
- Reintentos infinitos.
- Panel de métricas generales del OMS (se especifica en `020`).

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Sin acceso operativo.** | Puede consultar la auditoría de reintentos y cambios de configuración. |
| `administrador` | Configura webhooks, parámetros de reintento y retención; consulta la salud de la cola y reintenta manualmente. | Cada reintento manual y cada cambio de configuración queda auditado con usuario y fecha. |
| `operador` | Sin acceso a la gestión de webhooks. | — |
| `picker` | Sin acceso. | — |
| `despachador` | Sin acceso. | — |
| `consulta` | Sin acceso. | — |
| Sin sesión | Sin acceso. | — |

**Regla SoD:** la cola de webhooks es infraestructura de integración; solo el `administrador` la opera. Los eventos se generan desde los flujos de negocio ya existentes, sin que esta feature otorgue permisos nuevos sobre pedidos.

**Regla de trazabilidad:** cada evento conserva el identificador, el tipo, el webhook destino, la cantidad de intentos y el último error; el reintento manual agrega un registro de auditoría sin borrar el historial.

---

## 4. Requisitos Funcionales

- **RF-01:** Al generarse un evento de webhook, el sistema debe persistir una entrega por cada webhook activo suscrito a ese evento, antes de intentar la llamada HTTP.
- **RF-02:** Cada entrega debe tener un identificador único y estable que se reutilice en todos los reintentos.
- **RF-03:** La entrega debe registrar estado, cantidad de intentos, último error, fecha del último intento y próxima fecha de reintento.
- **RF-04:** El sistema debe reintentar automáticamente los errores transitorios con espera creciente, hasta un máximo de intentos y un tiempo máximo configurables.
- **RF-05:** Los errores permanentes no deben reintentarse; deben quedar como fallidos con el error registrado.
- **RF-06:** Al agotar los intentos, la entrega debe pasar a dead-letter y permanecer visible hasta su resolución o purga.
- **RF-07:** El sistema debe evitar encolar dos veces el mismo evento para el mismo webhook.
- **RF-08:** Un webhook desactivado no debe recibir entregas nuevas; sus entregas pendientes deben quedar pausadas y reanudarse al reactivarlo, salvo que hayan excedido la retención.
- **RF-09:** Si un webhook se elimina, sus entregas pendientes deben quedar como huérfanas, visibles y sin envío.
- **RF-10:** Debe existir un panel de salud por webhook con último éxito, fallos consecutivos, pendientes, agotados y edad del pendiente más antiguo.
- **RF-11:** El `administrador` debe poder reintentar manualmente una entrega fallida o agotada; el reintento debe reiniciar el conteo de intentos y quedar auditado.
- **RF-12:** El panel debe permitir filtrar por webhook, estado y rango de fechas, y ver el detalle del último error.
- **RF-13:** Los eventos enviados deben purgarse según una retención configurable (por defecto 30 días); los agotados requieren purga explícita o una retención mayor.
- **RF-14:** Cada intento debe mantener las validaciones vigentes de URL anti-SSRF, firma HMAC, timeout y tamaño máximo de payload.
- **RF-15:** El envío no debe bloquear la transacción de negocio que originó el evento; la persistencia de la entrega sí debe completarse antes de responder al usuario.
- **RF-16:** Si el proceso se reinicia, las entregas pendientes o en curso deben retomarse sin duplicar envíos ya confirmados.
- **RF-17:** Dos instancias del worker no deben enviar la misma entrega al mismo tiempo.
- **RF-18:** El contrato de los eventos existentes (nombre y estructura del payload) no debe cambiar; solo se agrega el identificador para deduplicación.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Entrega exitosa (`RF-01`, `RF-02`, `RF-03`)
- **Dado:** un webhook activo suscrito a `PEDIDO_ENTREGADO`.
- **Cuando:** se registra una entrega de pedido.
- **Entonces:** se persiste la entrega con su identificador, se envía el evento, queda en estado enviado y visible en el panel de salud.

### Escenario 2: Fallo transitorio y reintento (`RF-04`, `RF-06`)
- **Dado:** un receptor que responde 503.
- **Cuando:** se genera un evento.
- **Entonces:** la entrega queda pendiente con el error, se reprograma con espera creciente y, si se agotan los intentos, pasa a dead-letter.

### Escenario 3: Error permanente (`RF-05`)
- **Dado:** un receptor que responde 400 por payload inválido.
- **Cuando:** se genera un evento.
- **Entonces:** la entrega queda fallida con el error, sin reintentos automáticos.

### Escenario 4: Proceso interrumpido (`RF-16`)
- **Dado:** una entrega pendiente y el cierre abrupto del proceso.
- **Cuando:** el sistema vuelve a iniciar.
- **Entonces:** la entrega se retoma y se envía una sola vez; no quedan registros duplicados.

### Escenario 5: Webhook desactivado (`RF-08`)
- **Dado:** un webhook con entregas pendientes que se desactiva.
- **Cuando:** se generan nuevos eventos y luego se reactiva el webhook.
- **Entonces:** no se envían eventos nuevos mientras está inactivo, los pendientes quedan pausados y se reanudan al reactivar, salvo los vencidos por retención.

### Escenario 6: Webhook eliminado (`RF-09`)
- **Dado:** un webhook con entregas pendientes.
- **Cuando:** el administrador lo elimina.
- **Entonces:** las entregas quedan como huérfanas, visibles, y no se envían a ninguna URL.

### Escenario 7: Reintento manual (`RF-11`)
- **Dado:** una entrega en dead-letter.
- **Cuando:** el administrador la reintenta manualmente.
- **Entonces:** la entrega vuelve a pendiente, se reintenta, y el reintento manual queda auditado con usuario y fecha.

### Escenario 8: Duplicado (`RF-07`, `RF-02`)
- **Dado:** el mismo evento generado dos veces por reintento del flujo de negocio.
- **Cuando:** se encola.
- **Entonces:** el sistema no crea una segunda entrega para el mismo webhook y conserva el identificador original.

### Escenario 9: Rol no autorizado (`RF-11`)
- **Dado:** un usuario `operador` o `consulta`.
- **Cuando:** intenta ver la cola o reintentar una entrega.
- **Entonces:** el servidor rechaza la operación con mensaje claro.

### Escenario 10: Retención (`RF-13`)
- **Dado:** entregas enviadas con más de 30 días.
- **Cuando:** se ejecuta la purga programada.
- **Entonces:** se eliminan las enviadas vencidas y se conservan las pendientes, fallidas y agotadas.

### Escenario 11: Payload y SSRF (`RF-14`)
- **Dado:** un webhook con URL no permitida o un evento que excede el tamaño máximo.
- **Cuando:** se intenta enviar.
- **Entonces:** la entrega no se realiza, queda fallida con el motivo y no se reintenta como transitorio.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos:** la entrega se persiste antes del intento HTTP; el estado final se actualiza de forma atómica. Un fallo del worker no puede dejar una entrega "en curso" para siempre: debe existir vencimiento de bloqueo y recuperación.
- **Seguridad y Auditoría:** se conservan anti-SSRF, HMAC, timeout y límites de tamaño; los secretos de webhook siguen cifrados. Los reintentos manuales y cambios de configuración se auditan.
- **Aislamiento Prod/QA:** la cola vive en el almacenamiento del ambiente activo; las pruebas no deben enviar HTTP real ni escribir en `data/` de producción.
- **Rendimiento / UX:** encolar no debe agregar más de 100 ms a la operación de negocio; el panel debe responder en menos de 2 s con hasta 5.000 entregas, con filtros y paginación.
- **Confiabilidad:** el worker debe ser idempotente, recuperable tras reinicio y seguro ante ejecución concurrente.
- **Observabilidad:** errores con causa legible, sin secretos ni tokens en los registros.
- **Documentación SOP:** **Sí** — actualizar `README.md` y la ficha de `administrador` (con su PDF), describiendo la cola, los reintentos y el dead-letter.

---

## 7. Casos Borde y Reglas de Negocio

- **Receptor lento:** se corta por timeout y se trata como transitorio.
- **DNS que no resuelve:** transitorio; se reintenta hasta agotar.
- **Respuesta 429:** se respeta `Retry-After` cuando está presente, dentro del máximo configurado.
- **Webhook sin eventos suscritos:** no se encola nada.
- **Webhook creado después del evento:** no recibe eventos pasados.
- **Evento con payload vacío:** se permite si el evento lo define; el tamaño mínimo no se inventa.
- **Purga con entregas en curso:** no se purgan; se excluyen del proceso.
- **Reintento manual de un evento ya enviado:** se rechaza para evitar duplicados.
- **Reloj del servidor desfasado:** la espera creciente se calcula con tiempo monótono cuando sea posible y se documenta el criterio.
- **Múltiples webhooks para el mismo evento:** cada uno tiene su propia entrega y su propio estado.
- **Dead-letter acumulado:** el panel lo destaca y el resumen diario informa la cantidad.

---

## 8. Preguntas Abiertas y Supuestos

- [x] Supuesto: la garantía es **al menos una vez**, con identificador de evento para deduplicación en el receptor.
- [x] Supuesto: por defecto se reintentan hasta 5 veces con espera exponencial y un máximo de 24 h.
- [x] Supuesto: los 4xx distintos de 408 y 429 son errores permanentes y no se reintentan.
- [x] Supuesto: la retención por defecto es de 30 días para enviados y 90 días para agotados.
- [x] Supuesto: el panel es exclusivo del `administrador`; `master` solo accede por auditoría.
- [x] Supuesto: no se agregan eventos nuevos ni se modifica el payload existente.
- [x] Supuesto: la cola se persiste en el almacenamiento transaccional del OMS, con migración versionada e idempotente.

---

## 9. Criterio de Definición de Hecho (DoD)

- [ ] Todos los escenarios de aceptación verificados con pruebas automatizadas, sin HTTP real.
- [ ] Cumplimiento validado contra `specs/constitution.md` (Principio I: SQLite WAL, migraciones idempotentes y atomicidad; Principio II: anti-SSRF, secretos y auditoría; Principio III: sin ciclos; Principio IV: aislamiento).
- [ ] Verificado que un reinicio no pierde ni duplica entregas y que el worker concurrente no envía dos veces.
- [ ] Controles de CI en verde (`ruff`, `pytest`).
- [ ] Documentación operativa actualizada (`README.md` + ficha y PDF de `administrador`).

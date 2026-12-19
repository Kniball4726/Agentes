# Especificación Funcional: 028 - Asignación de Reparto a Cadete, Aceptación por Escaneo QR, Mapa de Paradas y Notificación de Entrega

- **ID:** `028-reparto-cadete-qr-mapa-entrega`
- **Estado:** `In Progress`
- **Autor:** Equipo StockAgent
- **Fecha:** `2026-12-18`
- **Módulos / Superficies estimadas:** `Backend` (gestión de envíos, geolocalización, seguimiento de ubicación, notificaciones, chat equipo y auditoría) · `UI Flet` (asignación de reparto y visualización en vivo de cadetes en mapa para administrador) · `Flutter Móvil` (aceptación por escaneo QR, mapa de paradas, envío periódico de GPS con consentimiento y cierre de entrega) · `Documentación SOP`

---

## 1. Resumen y Problema a Resolver

Actualmente, el sistema permite preparar pedidos, emitir etiquetas QR por remito/envío, geolocalizar clientes en un mapa respecto del depósito y avanzar el estado de despacho desde escritorio o móvil. Sin embargo, el circuito de **última milla con cadetes** todavía no cuenta con un flujo guiado de principio a fin:

- El `administrador` no puede asignar un conjunto de pedidos precargados a un cadete específico con rol `despachador`.
- El cadete no dispone de una instancia de **aceptación en lote por escaneo QR** (multiselección) para verificar qué pedidos/bultos retira físicamente antes de salir a repartir.
- Al iniciar su recorrido desde la app móvil, el cadete no visualiza un **mapa con sus puntos de entrega asignados** para organizar las visitas.
- Al entregar un pedido en destino, el `administrador` no recibe una **notificación inmediata** con el remito, el cadete y la hora exacta de entrega.

Esta funcionalidad conecta la preparación en depósito con el reparto en calle mediante la app móvil de StockAgent (operando sobre red privada segura como Tailscale o conectividad remota equivalente), garantizando trazabilidad completa, segregación de funciones y operación resiliente ante cortes de señal.

---

## 2. Alcance

### Incluido (In Scope)

- Alta y uso del cadete como cuenta individual con rol `despachador` desde la gestión de usuarios existente.
- Selección y asignación por parte del `administrador` de uno o varios pedidos precargados (aptos para reparto) a un cadete con rol `despachador`, conformando su hoja/lote de reparto pendiente de aceptación.
- Posibilidad para el `administrador` de consultar el estado de cada asignación (pendiente de aceptación, aceptado / en reparto, entregado o no aceptado/reasignado) y reasignar o desasignar pedidos antes de que el cadete los entregue.
- Vista móvil dedicada para el cadete (`despachador`) que lista los pedidos que tiene asignados y pendientes de retirar.
- **Aceptación por escaneo QR (y multiselección en lote)** en la app móvil: el cadete escanea consecutivamente las etiquetas QR de sus pedidos asignados (o selecciona varios de los escaneados/asignados) y confirma en un solo paso la aceptación del lote para salir a reparto.
- Rechazo controlado de escaneos no asignados a ese cadete, ya entregados, anulados o duplicados, con retroalimentación visual y sonora clara.
- **Mapa de paradas en la app móvil** una vez finalizada la aceptación: muestra el punto de partida (depósito configurado), un pin por cada pedido aceptado con coordenadas válidas, la distancia estimada desde el depósito y un botón para abrir navegación paso a paso en la app de mapas externa del teléfono (Google Maps, Waze u OpenStreetMap).
- **Manejo de clientes sin coordenadas:** los pedidos aceptados cuya dirección aún no esté geolocalizada siguen visibles en una lista de paradas pendientes sin bloquear el reparto ni ocultarse del cadete.
- **Seguimiento GPS continuo del cadete en movimiento (con consentimiento activo):** mientras el cadete tiene al menos un pedido aceptado en reparto y otorgó permiso de ubicación en la app móvil, el celular reporta periódicamente su posición al servidor y el `administrador` la visualiza en vivo en el mapa del sistema (indicando cadete, hora de última actualización y estado de frescura de señal). El envío de ubicación se detiene automáticamente cuando ya no quedan pedidos en reparto o el cadete cierra sesión.
- **Cierre de entrega simple desde la parada en la app móvil:** al llegar a destino, el cadete confirma la entrega registrando automáticamente la fecha y hora exacta y el usuario `despachador` responsable (sin exigir datos adicionales de evidencia POD en esta primera versión; compatible con futura integración de la spec `018`).
- **Notificación inmediata al `administrador`:** cuando se registra una entrega, el sistema notifica de inmediato por **bandeja interna / campanita del panel de administrador** y mediante un **mensaje automático en Chat Equipo**, indicando remito, cliente, cadete y hora exacta (más registro en la bitácora de auditoría).
- **Resiliencia offline:** si el cadete pierde conectividad en calle (ej. subsuelo o zona sin señal), el cierre de entrega se conserva localmente aislado por usuario y se sincroniza automáticamente en orden al recuperar conexión, registrando la **hora real en que el cadete cerró la entrega** y disparando las notificaciones al sincronizarse. Si se pierde señal de GPS o de red durante el trayecto, el mapa del administrador muestra claramente el último punto conocido con su antigüedad (sin borrar ni bloquear la entrega).
- Integración compatible con la arquitectura del Terminal Lector Móvil (`024`) y el Mapa de Clientes (`025`/`026`).

### Excluido explícitamente (Out of Scope)

- Rastreo de ubicación únicamente a partir del número telefónico del cadete (sin app móvil ni consentimiento del usuario; no viable técnica ni legalmente).
- Trazado de navegación giro a giro dentro de la propia app móvil (se delega a apps externas como Google Maps / Waze / OpenStreetMap).
- Exigencia obligatoria de nombre del receptor, documento, firma o foto al confirmar entrega (cubierto/extensible por la spec `018`).
- Notificaciones automáticas por Telegram o correo electrónico SMTP en esta primera versión (solo campanita interna y Chat Equipo).
- Acceso público irrestricto del servidor a internet sin medidas de red segura/VPN.
- Modificación de stock, precios, catálogo o datos de clientes desde la vista de reparto del cadete.
- Gestión de reclamos comerciales, facturación, liquidación de fletes o cálculo de comisiones por cadete.
- Reestructuración del proceso de preparación/armado de pedidos o de los backorders FIFO.
- Eliminación o reemplazo del Mapa de Clientes de escritorio/web existente.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Sin acceso operativo de asignación ni reparto.** | Puede auditar el historial de asignaciones, aceptaciones, entregas y denegaciones en la bitácora forense. |
| `administrador` | Crea/habilita cadetes (`despachador`), **asigna y reasigna pedidos**, consulta el estado de los repartos, **visualiza la ubicación GPS en vivo de los cadetes en reparto** y **recibe notificaciones inmediatas** de entrega (campanita + Chat Equipo). | Toda asignación, reasignación y cambio de estado queda auditado con usuario, fecha y detalle. No opera como cadete salvo flujo explícito permitido por política. |
| `operador` | Sin permisos para asignar/reasignar lotes de reparto a cadetes ni ver tracking GPS en vivo (solo visualiza el estado de despacho de los pedidos). | No puede suplantar la aceptación QR de un cadete ni administrar cuentas de `despachador`. |
| `picker` | Sin acceso. | Solo interviene en preparación previa; no gestiona asignaciones ni entregas de calle. |
| `despachador` | En la app móvil: consulta **únicamente sus pedidos asignados**, los **escanea y acepta en lote**, visualiza el **mapa de sus paradas aceptadas**, **comparte su ubicación GPS durante el reparto activo** (con permiso explícito) y **cierra cada entrega**. | No ve pedidos, clientes ni ubicación GPS de otros cadetes; no accede a stock ni a funciones administrativas; no puede revertir un pedido ya entregado. |
| `consulta` | Solo lectura del estado general de reparto y entregas (según sus permisos actuales), sin seguimiento GPS en vivo de cadetes. | No asigna, no acepta ni cierra entregas. |
| Sin sesión | Sin acceso. | Toda acción requiere sesión autenticada y comunicación cifrada. |

**Reglas SoD clave:**
- Toda verificación de permisos y pertenencia del pedido al cadete se aplica en el **servidor**, no solo ocultando botones en la interfaz.
- Un `despachador` **no puede aceptar ni cerrar** un pedido que no le haya sido asignado previamente por un `administrador`.
- Un `administrador` no puede perder trazabilidad: cada asignación, aceptación, reasignación y cierre de entrega deja constancia auditable con responsable y marca temporal.

---

## 4. Requisitos Funcionales

- **RF-01 (Gestión del cadete como `despachador`):** El sistema debe permitir que los cadetes operen exclusivamente bajo cuentas individuales con rol `despachador`, aprovechando el alta y control de cuentas existente sin compartir credenciales entre cadetes.
- **RF-02 (Asignación múltiple de pedidos por `administrador`):** Desde la vista de administración, el `administrador` debe poder seleccionar uno o varios pedidos precargados y aptos para reparto (con estado válido y no anulados ni entregados) y asignarlos a un usuario `despachador` activo, registrando quién realizó la asignación y cuándo.
- **RF-03 (Consulta y reasignación de asignaciones):** El `administrador` debe poder visualizar qué pedidos están asignados a cada cadete y en qué etapa se encuentran (asignado pendiente de aceptación, aceptado / en reparto, entregado), pudiendo desasignar o reasignar pedidos que aún no hayan sido entregados.
- **RF-04 (Lista de pedidos asignados en app móvil):** Al ingresar con rol `despachador`, la app móvil debe mostrar exclusivamente los pedidos asignados a ese usuario, diferenciando claramente cuáles están pendientes de aceptación y cuáles ya fueron aceptados para reparto.
- **RF-05 (Escaneo QR con multiselección / aceptación en lote):** El cadete debe poder escanear consecutivamente los códigos QR de sus pedidos/envíos asignados (con cámara o lector) y/o marcar múltiples elementos en pantalla para aceptarlos en lote. Al confirmar, todos los pedidos aceptados pasan a estado **en reparto / aceptado por cadete**, registrando la hora de aceptación y el usuario `despachador`.
- **RF-06 (Validaciones al escanear en aceptación):** El sistema debe rechazar con mensaje claro e indicación visual/sonora:
  - Pedidos no asignados a ese cadete.
  - Pedidos ya aceptados en el mismo lote (evitar duplicados).
  - Pedidos anulados o ya entregados.
  - Códigos QR inválidos o inexistentes.
- **RF-07 (Continuidad parcial y pedidos no escaneados):** Si el cadete tiene varios pedidos asignados pero acepta solo un subconjunto, debe poder finalizar la aceptación e iniciar el reparto con los pedidos aceptados. Los pedidos asignados **no escaneados permanecen asignados como pendientes** a ese cadete hasta que el `administrador` los reasigne o desasigne.
- **RF-08 (Mapa de paradas tras finalizar el escaneo):** Una vez confirmada la aceptación, la app móvil debe habilitar la vista de **Mapa de Reparto** con:
  - El punto de partida del depósito configurado.
  - Un pin por cada parada aceptada que cuente con coordenadas válidas.
  - Distancia estimada desde el depósito y orden sugerido.
  - Al seleccionar un pin o ítem de la lista, mostrar cliente, remito, dirección, cantidad de bultos, un botón para **abrir navegación en app de mapas externa** (Google Maps, Waze u OpenStreetMap) y acceso para cerrar la entrega.
- **RF-09 (Soporte para paradas sin geolocalización):** Si alguno de los pedidos aceptados no posee coordenadas cargadas para su cliente, el sistema debe mostrarlo en una lista visible de **"Paradas sin ubicación en mapa"** con su dirección textual y permitir igualmente cerrar su entrega.
- **RF-10 (Cierre de entrega simple con marca temporal exacta):** Desde el mapa o la lista de paradas, el cadete debe poder marcar un pedido aceptado como **entregado** mediante confirmación simple, registrando automáticamente la fecha y hora exacta de la entrega y su usuario `despachador`. No debe exigir datos POD adicionales en esta versión ni permitir volver a cerrar un pedido ya entregado.
- **RF-11 (Notificación inmediata al `administrador`):** Cada vez que se confirme la entrega de un pedido asignado, el sistema debe disparar de inmediato:
  - Una notificación en la **bandeja interna / campanita del panel de administrador**.
  - Un **mensaje automático en Chat Equipo** dirigido al rol `administrador` (o canal de coordinación del equipo).
  Ambos avisos deben informar remito, cliente, cadete (`despachador`), fecha y hora exacta de entrega.
- **RF-12 (Operación offline e idempotencia):** Si el cadete pierde conexión de red al cerrar una entrega (o al sincronizar la aceptación en zona sin cobertura), la app móvil debe guardar la acción localmente aislada por usuario, mostrar su estado pendiente de envío y sincronizarla automáticamente al recuperar conexión, evitando duplicados y preservando la hora real del cierre.
- **RF-13 (Control de acceso SoD y aislamiento entre cadetes):** El servidor debe impedir que cualquier rol no autorizado asigne pedidos o consulte ubicaciones en vivo, y que un cadete acceda, acepte, rastree o cierre entregas asignadas a otro cadete, registrando el intento denegado en auditoría cuando corresponda.
- **RF-14 (Aislamiento Prod vs. QA):** Todas las asignaciones, aceptaciones, entregas, posiciones GPS, notificaciones y registros de auditoría deben respetar la separación estricta entre los entornos de Producción y QA Sandbox.
- **RF-15 (Trazabilidad en historial y auditoría):** Los eventos de asignación, reasignación, desasignación, aceptación en lote y cierre de entrega deben quedar registrados en el historial del pedido y en la bitácora de auditoría, con usuario responsable y fecha/hora.
- **RF-16 (Seguimiento GPS continuo con consentimiento y corte automático):** Al iniciar un reparto con al menos un pedido aceptado, la app móvil debe solicitar permiso explícito de ubicación y comenzar a reportar periódicamente la posición GPS (latitud, longitud, precisión aproximada y hora de lectura) mientras el reparto siga activo, mostrando un indicador visible al cadete de que su ubicación se está compartiendo. El reporte debe detenerse automáticamente cuando se cierren todos los pedidos aceptados, cuando el cadete pause manualmente o al cerrar sesión. Si el cadete deniega el permiso de ubicación o pierde señal GPS, **no** se bloquea el escaneo ni el cierre de entregas.
- **RF-17 (Visualización en vivo de cadetes en el mapa del administrador):** El `administrador` debe poder visualizar en el Mapa de Clientes la última posición conocida de cada cadete con reparto activo (marcador diferenciado de clientes y depósito), mostrando nombre de usuario, cantidad de pedidos en reparto, hora de última actualización e indicador visual cuando la señal esté desactualizada. La ubicación en vivo no debe quedar expuesta a roles no autorizados.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Asignación múltiple de pedidos por el administrador (`RF-01`, `RF-02`, `RF-15`)
- **Dado (Given):** Existe un usuario activo `cadete_01` con rol `despachador` y tres pedidos precargados aptos para reparto (`R-101`, `R-102`, `R-103`).
- **Cuando (When):** El `administrador` selecciona los tres pedidos y los asigna a `cadete_01`.
- **Entonces (Then):** Los tres pedidos quedan asociados a `cadete_01` en estado pendiente de aceptación, se registra el evento en auditoría y `cadete_01` los ve en su app móvil al actualizar.

### Escenario 2: Aceptación en lote mediante escaneo QR multiselección (`RF-04`, `RF-05`, `RF-08`)
- **Dado (Given):** `cadete_01` tiene asignados `R-101`, `R-102` y `R-103`, todos con coordenadas cargadas.
- **Cuando (When):** `cadete_01` escanea los códigos QR de los tres pedidos y confirma la aceptación del lote en la app móvil.
- **Entonces (Then):** Los tres pedidos pasan a estado aceptado / en reparto con marca temporal y usuario `cadete_01`, y la app muestra el mapa con el depósito y los tres puntos de entrega.

### Escenario 3: Escaneo de pedido no asignado o duplicado (`RF-06`, `RF-13`)
- **Dado (Given):** `cadete_01` está escaneando su lote asignado (`R-101`), y existe el pedido `R-999` asignado a `cadete_02`.
- **Cuando (When):** `cadete_01` escanea `R-999` o escanea por segunda vez `R-101`.
- **Entonces (Then):**
  - Para `R-999`, el sistema rechaza el escaneo indicando que no está asignado a su cuenta y no lo agrega al lote.
  - Para `R-101`, informa que ya fue incluido en la selección actual sin duplicarlo.

### Escenario 4: Cierre de entrega y notificación inmediata al administrador (`RF-10`, `RF-11`, `RF-15`)
- **Dado (Given):** `cadete_01` aceptó `R-101` y tiene conectividad con el servidor (ej. mediante red privada segura).
- **Cuando (When):** Al llegar al domicilio del cliente, `cadete_01` selecciona la parada `R-101` en el mapa y confirma la entrega.
- **Entonces (Then):** El pedido queda marcado como entregado con la fecha/hora exacta y usuario `cadete_01`, desaparece de sus paradas pendientes, se registra en auditoría y el `administrador` recibe de inmediato tanto la **notificación en la campanita del panel** como el **mensaje automático en Chat Equipo**, con remito, cliente, cadete y hora de entrega.

### Escenario 5: Pedido aceptado sin coordenadas en el mapa (`RF-08`, `RF-09`, `RF-10`)
- **Dado (Given):** `cadete_01` aceptó `R-101` (con coordenadas) y `R-104` (cliente sin coordenadas).
- **Cuando (When):** Abre la vista de reparto tras confirmar la aceptación.
- **Entonces (Then):** `R-101` aparece en el mapa como pin interactivo y `R-104` aparece en la sección visible de paradas sin ubicación con su dirección textual, pudiendo cerrarse igualmente la entrega de ambos.

### Escenario 6: Segregación de funciones y aislamiento entre cadetes (`RF-02`, `RF-13`)
- **Dado (Given):** Un usuario con rol `operador`, `picker`, `consulta` o `master` intenta asignar pedidos a un cadete; o `cadete_02` intenta aceptar o cerrar el pedido `R-101` asignado a `cadete_01`.
- **Cuando (When):** Ejecuta la solicitud hacia el servidor.
- **Entonces (Then):** El servidor rechaza la operación con error de permisos sin modificar ningún dato y deja constancia en auditoría.

### Escenario 7: Cierre de entrega sin señal y sincronización posterior (`RF-12`, `RF-11`)
- **Dado (Given):** `cadete_01` tiene `R-102` aceptado y pierde temporalmente señal de datos móviles al entregar en un subsuelo a las `14:32`.
- **Cuando (When):** Confirma la entrega offline y recupera conexión a las `14:40`.
- **Entonces (Then):** La entrega queda guardada localmente como pendiente de sincronización, al reconectar se envía automáticamente una sola vez preservando la hora real de cierre (`14:32`) y el `administrador` recibe la notificación correspondiente al sincronizarse.

### Escenario 8: Reasignación antes de la entrega (`RF-03`, `RF-06`)
- **Dado (Given):** `R-103` fue asignado a `cadete_01` y aún no fue entregado.
- **Cuando (When):** El `administrador` reasigna `R-103` a `cadete_02`.
- **Entonces (Then):** `R-103` deja de pertenecer a `cadete_01` (si `cadete_01` intenta aceptarlo o cerrarlo, el servidor lo rechaza), aparece como pendiente para `cadete_02` y el cambio queda auditado.

### Escenario 9: Aceptación parcial de un lote asignado (`RF-07`, `RF-08`)
- **Dado (Given):** `cadete_01` tiene 3 pedidos asignados (`R-101`, `R-102`, `R-103`), pero solo carga y escanea `R-101` y `R-102`.
- **Cuando (When):** Confirma la aceptación parcial e inicia el reparto.
- **Entonces (Then):** `R-101` y `R-102` pasan a estado aceptado / en reparto y aparecen en el mapa de paradas con distancia desde el depósito y botón de navegación externa; `R-103` **no** aparece en el mapa y **permanece asignado como pendiente** a `cadete_01` hasta que el `administrador` lo reasigne o desasigne.

### Escenario 10: Aislamiento entre entornos Producción y QA (`RF-14`)
- **Dado (Given):** El sistema se ejecuta en modo QA Sandbox con pedidos de prueba y un usuario `despachador` de prueba.
- **Cuando (When):** Se asigna, acepta, reporta GPS y cierra una entrega en QA.
- **Entonces (Then):** Ningún pedido, mapa de seguimiento, registro de auditoría, Chat Equipo ni notificación del entorno de Producción se ve alterado o notificado.

### Escenario 11: Seguimiento GPS en vivo y detención automática (`RF-16`, `RF-17`, `RF-13`)
- **Dado (Given):** `cadete_01` tiene dos pedidos aceptados (`R-101`, `R-102`) y aceptó compartir su ubicación en la app móvil.
- **Cuando (When):** Se desplaza con la app reportando su posición y luego confirma la entrega de `R-101` y posteriormente `R-102`.
- **Entonces (Then):**
  - Mientras tenga pedidos en reparto, el `administrador` ve su marcador en movimiento en el Mapa de Clientes con su hora de última actualización y cantidad de paradas pendientes.
  - Un usuario `operador`, `consulta` o `cadete_02` **no** puede consultar la posición de `cadete_01`.
  - Al entregarse `R-102` (último pedido activo), la app detiene automáticamente el envío de ubicación GPS.

### Escenario 12: Permiso GPS denegado o señal perdida sin bloquear la operación (`RF-16`, `RF-17`, `RF-10`)
- **Dado (Given):** `cadete_01` tiene `R-101` aceptado en reparto y deniega el permiso de ubicación GPS (o entra a una zona sin señal GPS).
- **Cuando (When):** Continúa su recorrido y confirma la entrega de `R-101`.
- **Entonces (Then):** La app muestra un aviso no bloqueante de ubicación desactivada/sin señal, el mapa del `administrador` indica señal desactualizada (o sin ubicación en vivo) y `cadete_01` puede cerrar igualmente la entrega de `R-101`.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos y concurrencia:** Las asignaciones, aceptaciones en lote y cierres de entrega deben ejecutarse de forma atómica y ser idempotentes ante reintentos de red o doble toque en pantalla. No deben alterar cantidades de stock ni duplicar entregas.
- **Seguridad, privacidad y auditoría:** Comunicación siempre cifrada (compatible con despliegue sobre red privada segura como Tailscale); validación estricta de permisos e identidad en servidor; consentimiento explícito del cadete para ubicación GPS continua con indicador visible en pantalla y corte automático al finalizar el reparto o cerrar sesión; aislamiento de datos locales por usuario en el móvil; sanitización de textos libres; trazabilidad de cada transición y rechazo SoD.
- **Rendimiento y UX móvil:** Escaneo fluido compatible con cámara y lectores portátiles, envío de GPS con frecuencia moderada para cuidar batería y datos móviles, botones y objetivos táctiles de tamaño ergonómico (`>= 48dp`), feedback visual y sonoro/háptico inmediato en aceptaciones y errores, y funcionamiento claro en pantallas pequeñas y exteriores.
- **Documentación SOP:** **Sí.** Requerirá actualizar `README.md`, la guía de uso móvil y los manuales por rol impactados (`administrador` y `despachador`), incluyendo la puesta en marcha operativa con red privada segura y política de ubicación en reparto.

---

## 7. Casos Borde y Reglas de Negocio

- **Pedidos anulados o ya entregados:** No pueden asignarse ni aceptarse para reparto. Si un pedido asignado se anula mientras está pendiente de aceptación, debe reflejarse como inválido al escanearse y bloquear su salida a reparto.
- **Pedidos con múltiples bultos o envíos parciales:** Un mismo pedido puede contar con más de un bulto o más de un envío; la regla exacta de si se acepta por envío/remito completo o bulto a bulto debe alinearse con la política vigente de despacho QR del sistema.
- **Cadete deshabilitado:** Un usuario `despachador` inactivo no puede recibir nuevas asignaciones; si se desactiva teniendo pedidos sin entregar, el `administrador` debe poder reasignarlos a otro cadete activo.
- **Reapertura de sesión / cambio de usuario en el mismo celular:** Las colas offline y pedidos pendientes en memoria local deben permanecer aislados por usuario para evitar cruces de entregas entre cadetes que compartan un equipo; el reporte de GPS debe detenerse al cerrar sesión.
- **Notificación de cierre tardío (sincronización offline):** Cuando una entrega realizada sin señal se sincroniza más tarde, tanto la notificación interna como el mensaje de Chat Equipo deben dejar clara la hora real de entrega (y distinguirla de la hora de recepción si hubiera diferencia significativa).
- **Retención y privacidad de ubicación:** Solo se requiere conservar la **última posición conocida** del cadete durante el reparto activo (y, si se define en el plan técnico, un historial acotado solo para diagnóstico); no se debe continuar capturando ubicación una vez cerradas todas las entregas.
- **Entorno QA vs. Producción:** Las pruebas de reparto, GPS y notificaciones en QA no deben enviar avisos reales a canales productivos ni alterar pedidos reales.

---

## 8. Decisiones Resueltas y Supuestos

Todas las preguntas abiertas quedaron resueltas por el usuario el `2026-12-18`:

1. **Ubicación en tiempo real:** Se incluye **seguimiento GPS continuo** del cadete en movimiento visible en el mapa del `administrador` (con consentimiento explícito, indicador visible y corte automático al finalizar el reparto o cerrar sesión).
2. **Pedidos asignados y no escaneados:** Permanecen **asignados como pendientes** al cadete hasta que el `administrador` los reasigne o desasigne.
3. **Datos al cerrar la entrega:** **Confirmación simple** (fecha/hora exacta y usuario `despachador`) en esta primera versión.
4. **Canales de notificación inmediata:** **Bandeja interna / campanita del panel de administrador** + **mensaje automático en Chat Equipo**.
5. **Navegación desde el mapa móvil:** Pines de paradas aceptadas + distancia desde el depósito + botón para abrir navegación en app externa (Google Maps / Waze / OpenStreetMap).

### Supuestos iniciales
- El cadete accede remotamente al servidor mediante una red privada segura (p. ej. Tailscale) con certificado HTTPS compatible con la política de seguridad de la app móvil.
- Se reutilizan las coordenadas de clientes ya gestionadas por la funcionalidad de Mapa de Clientes (`025`/`026`) y el punto del depósito configurado.
- Un pedido solo puede estar asignado activamente a **un único cadete** a la vez.

---

## 9. Criterio de Definición de Hecho (DoD)

- [x] Todos los `[NEEDS CLARIFICATION]` resueltos y especificación marcada como `Approved`.
- [ ] Plan técnico (`plan.md`) validado contra `specs/constitution.md` y desglose en `tasks.md`.
- [ ] Todos los escenarios de aceptación verificados con pruebas automatizadas (backend y cliente móvil).
- [ ] Controles de CI en verde (`ruff`, `compileall`, `pytest`, y `flutter analyze` / `flutter test`).
- [ ] Documentación operativa (`README.md`, guía móvil y manuales por rol) actualizada.

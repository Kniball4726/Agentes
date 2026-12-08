# Feature 011 · Blindaje Operativo OMS (FIFO Unificado, Picking Parcial y QR por Envío)

- **Estado:** `Implemented`
- **Fecha:** `2026-12-08`
- **Responsable:** Equipo StockAgent

## 1. Problema y Motivación

El sistema OMS de StockAgent ya soporta envíos parciales (*Split Shipments*), cancelaciones parciales por línea y cola FIFO de *backorders*, pero presenta cuatro brechas operativas concretas en depósito:

1. **Backorders dormidos:** La asignación FIFO automática solo se dispara en algunos puntos de ingreso de stock, pero no al ingresar mercadería de fábrica por archivo/escáner, ni al reingresar unidades vendibles desde una inspección RMA, ni al restituir stock por desarme/anulación o cancelación parcial de líneas.
2. **Riesgo de sobreventa cross-DB:** Si la reserva de stock físico falla después de asignar un *backorder* FIFO, el fallo solo se registra en log sin encolar compensación reconciliable.
3. **Doble picking en pedidos divididos o parcialmente cancelados:** La ola de picking toma las cantidades originales de las líneas del pedido sin descontar unidades ya despachadas ni canceladas, pudiendo instruir al picker a recolectar mercadería que ya salió o se dio de baja.
4. **Rótulos y escaneo QR acoplados al pedido completo:** El escaneo QR de despacho solo interpreta bultos a nivel de pedido completo y no permite despachar individualmente un envío parcial (`Envío #N`) ni generar rótulos QR dedicados por envío.

## 2. Roles e IAM / Segregación de Funciones (SoD)

| Rol | Permisos en esta Feature | Restricciones |
| :--- | :--- | :--- |
| `master` | Auditoría y reconciliación de compensaciones | Sin acceso a pedidos operativos ni emisión de rótulos |
| `administrador` | Ingreso fábrica, RMA, compensaciones, cancelación parcial, emisión de etiquetas QR por envío | Todo cambio auditado |
| `operador` | Ingreso fábrica escáner, desarme/cancelación parcial, emisión de etiquetas QR por envío | Sin acceso a RMA ni configuración de compensaciones |
| `picker` | Consulta de ola de picking filtrada por saldo pendiente real | Sin emisión de etiquetas ni despacho |
| `despachador` | Escaneo QR de bultos por pedido completo o por envío parcial (`Envío #N`) | Sin edición de stock ni cancelación de líneas |
| `consulta` | Solo lectura | Sin mutaciones |

## 3. Requisitos Funcionales

- **RF-01 (Triggers FIFO unificados):** Todo ingreso de stock vendible positivo (control de ingreso, ingreso de fábrica por archivo/escáner, movimientos rápidos, reingreso vendible por RMA y restitución por desarme o cancelación parcial de líneas) debe invocar de forma automática y determinista la asignación FIFO de *backorders* pendientes para los SKUs afectados.
- **RF-02 (Compensación cross-DB en asignación FIFO):** Cuando la reserva de stock posterior a una asignación FIFO falle o sea rechazada, el sistema debe registrar una compensación pendiente (`RESERVA_FIFO_BACKORDER`) reconciliable y reintentable desde la cola de compensaciones, reportándola en el resultado de la operación.
- **RF-03 (Ola de Picking consciente de Split Shipments y Cancelaciones Parciales):** La generación de ola de picking debe excluir unidades ya despachadas o canceladas, calculando exclusivamente el saldo neto pendiente de armado (o los ítems de envíos parciales aún no despachados) y omitiendo líneas con saldo pendiente cero.
- **RF-04 (QR y Escaneo de Despacho por Envío Parcial `ENVIO:<N>`):**
  - El formato QR debe aceptar de forma retrocompatible el segmento opcional `ENVIO:<N>` junto a `REMITO:<remito>` y `BULTO:<i/n>`.
  - Al escanear un QR con `ENVIO:<N>`, el sistema debe validar y registrar los bultos de ese envío físico de forma independiente, marcar solo dicho envío como `despachado` al completar sus bultos y recalcular el estado OMS del pedido padre (`parcialmente_despachado` o `despachado`).
  - Los roles `operador` y `administrador` deben poder emitir etiquetas QR individuales para un `Envío #N` con sus ítems exactos y el identificador `ENVIO:<N>` embebido en el QR.

## 4. Criterios de Aceptación (Given / When / Then)

- **Escenario 1 (RF-01 · RMA vendible y archivo fábrica disparan FIFO):**
  - **Dado** un SKU `A1` con un *backorder* activo de 5 unidades
  - **Cuando** un administrador registra una inspección RMA con 5 unidades vendibles de `A1` (o procesa un archivo de fábrica con 5 unidades de `A1`)
  - **Entonces** el *backorder* se asigna automáticamente en orden FIFO y crea el envío pendiente correspondiente sin intervención manual adicional.
- **Escenario 2 (RF-02 · Fallo de reserva en FIFO encola compensación):**
  - **Dado** un *backorder* asignado por FIFO cuyo paso de reserva de stock falla por error técnico
  - **Cuando** finaliza la ejecución del asignador FIFO
  - **Entonces** queda registrada una compensación pendiente de tipo `RESERVA_FIFO_BACKORDER` con los SKUs afectados, visible y reintentable por un administrador.
- **Escenario 3 (RF-03 · Ola de picking omite unidades ya despachadas o canceladas):**
  - **Dado** un pedido de 10 unidades de `SKU-1` donde 6 ya fueron despachadas en `Envío #1` y 2 fueron canceladas parcialmente
  - **Cuando** se genera la ola de picking para ese pedido
  - **Entonces** la ola incluye exactamente 2 unidades pendientes de `SKU-1` (y omite líneas con saldo 0).
- **Escenario 4 (RF-04 · Escaneo QR por envío parcial + retrocompatibilidad):**
  - **Dado** un pedido dividido en `Envío #1` (2 bultos) y `Envío #2` (1 bulto)
  - **Cuando** el despachador escanea `REMITO:R-100|ENVIO:1|BULTO:1/2` y luego `REMITO:R-100|ENVIO:1|BULTO:2/2`
  - **Entonces** únicamente `Envío #1` pasa a `despachado`, el pedido padre pasa a `parcialmente_despachado`, y los QR sin `ENVIO:` siguen funcionando de forma retrocompatible.

# Feature 012 · Inteligencia de SLA y Reposición a Fábrica con Backorders

- **Estado:** `Implemented`
- **Fecha:** `2026-12-08`
- **Responsable:** Equipo StockAgent

## 1. Problema y Motivación

Actualmente la visibilidad operativa de demoras (SLA) y la reposición sugerida a fábrica presentan dos puntos ciegos críticos:

1. **Puntos ciegos y canal único en alertas SLA:** El monitor de estancados solo contempla pedidos en `reservado` y `armado` con un único umbral de 48h, omitiendo pedidos en `parcialmente_despachado` y envíos parciales asignados por FIFO que siguen en estado `pendiente`/`armado`. Además, el resumen programado solo se envía por correo SMTP; si SMTP no está configurado o falla, las alertas SLA se pierden silenciosamente.
2. **Reposición a fábrica ciega a la demanda en backorder:** La planilla de pedido sugerido a fábrica calcula la reposición mirando únicamente `stock`, `stock_minimo` y `stock_maximo`, sin sumar las unidades ya vendidas y retenidas en la cola activa de `backorders`.

## 2. Roles e IAM / Segregación de Funciones (SoD)

| Rol | Permisos en esta Feature | Restricciones |
| :--- | :--- | :--- |
| `master` | Auditoría y diagnóstico de alertas | Sin mutación operativa |
| `administrador` | Recibe alertas SLA (SMTP/Telegram/Chat Equipo), consulta estancados y genera planilla sugerida a fábrica enriquecida | Solo ejecución en ambiente activo (Prod/QA aislado) |
| `operador` | Visualiza avisos SLA en Chat de Equipo y consulta estancados | Sin acceso a configuración SMTP/Telegram ni pedido sugerido a fábrica |
| `picker` | Visualiza avisos operativos en Chat de Equipo | Solo lectura |
| `despachador` | Consulta estancados para priorizar salida | Sin acceso a compras a fábrica |
| `consulta` | Solo lectura | Sin mutaciones |

## 3. Requisitos Funcionales

- **RF-01 (Monitor SLA completo con niveles 24h / 48h):**
  - El monitoreo de pedidos estancados debe incluir también pedidos en estado `parcialmente_despachado` y detectar envíos físicos pendientes/armados que superen el umbral SLA.
  - Cada registro estancado debe incluir su severidad SLA (`alerta` desde 24h y `critico` desde 48h o al duplicar el umbral configurado).
- **RF-02 (Alertas SLA multicanal QA-safe):**
  - El resumen automático debe distinguir alertas tempranas (24h), críticas (48h) y envíos parciales demorados.
  - Cuando SMTP no esté configurado o falle y existan alertas activas, el sistema debe despachar un respaldo automático hacia **Telegram** (si está activo y configurado) y publicar un resumen conciso en el **Chat de Equipo** del ambiente activo (sin contaminar Producción desde QA).
- **RF-03 (Reposición a fábrica consciente de Backorders):**
  - El cálculo de pedido sugerido a fábrica debe integrar la demanda activa de *backorders* por SKU, calculando el stock neto (`stock - unidades_backorder`) y ajustando la cantidad sugerida para cubrir los backorders pendientes más la reposición objetivo.
  - La planilla Excel generada debe exponer una columna `EN BACKORDER` (preservando la compatibilidad exacta de las 7 columnas existentes) e incluir SKUs con demanda en backorder que exceda su stock disponible aunque no estuvieran previamente bajo el mínimo.

## 4. Criterios de Aceptación (Given / When / Then)

- **Escenario 1 (RF-01 · Estancados incluye `parcialmente_despachado` y severidad 24h/48h):**
  - **Dado** un pedido en `parcialmente_despachado` con 30h de antigüedad y otro en `armado` con 52h
  - **Cuando** se consultan los pedidos estancados con umbral temprano de 24h
  - **Entonces** ambos aparecen listados: el de 30h con nivel `alerta` y el de 52h con nivel `critico`.
- **Escenario 2 (RF-02 · Respaldo multicanal cuando SMTP no está disponible):**
  - **Dado** al menos una alerta activa de stock/SLA y sin destinatarios SMTP configurados
  - **Cuando** se ejecuta el envío del resumen de alertas
  - **Entonces** se publica el resumen en Chat de Equipo y (si Telegram está activo) se despacha por Telegram, sin fallar en silencio ni tocar datos de Producción si corre en QA.
- **Escenario 3 (RF-03 · Planilla sugerida a fábrica suma demanda de backorders):**
  - **Dado** un SKU `X1` con stock actual `5`, mínimo `4`, máximo `10` y `12` unidades activas en backorder
  - **Cuando** se genera el pedido sugerido a fábrica integrando los backorders activos
  - **Entonces** el SKU `X1` aparece en el Excel con `EN BACKORDER = 12` y una cantidad sugerida suficiente para cubrir el déficit y alcanzar el stock objetivo (`>= 17`), manteniendo intactos los encabezados de las columnas 1 a 7.

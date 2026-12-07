# Especificación Funcional: 008 - Backorder 1-Clic en Carga de Pedidos, Inspección RMA (Vendible vs. Cuarentena/Merma) y Alineación App Móvil OMS

- **ID:** `008-backorder-1clic-rma-inspeccion-movil-oms`
- **Estado:** `Implemented` *(Draft | Approved | Planned | In Progress | Implemented | Superseded)*
- **Autor:** `Equipo StockAgent`
- **Fecha:** `2026-12-06`
- **Módulos / Superficies estimadas:** `Carga de Pedidos (Flet + Core TX) / Esquema SQLite v8 / Dominio RMA / API REST v1 / App Móvil Flutter (stockagent_mobile) / Documentación SOP`

---

## 1. Resumen y Problema a Resolver

Las Features `006` y `007` construyeron el motor OMS de máquina de estados, envíos parciales (*Split Shipments*), cola FIFO de backorders, alertas SLA y estado `devuelto` (RMA). Sin embargo, quedan tres brechas operativas para cerrar el ciclo de punta a punta:

1. **Carga manual con faltante sin flujo 1-clic:** Cuando un `operador` carga un comprobante y la simulación preventiva detecta quiebre o conflicto de reserva en uno o más SKUs, hoy solo puede *autorizar en negativo* o *cancelar*. Falta un botón 1-clic **"Armar disponible + Backorder faltante"** que descuente solo lo disponible neto, cree automáticamente el **Envío #1** y envíe el saldo faltante a la cola FIFO de `pedido_backorders`.
2. **Devolución RMA sin inspección física de destino:** Al marcar un pedido despachado/entregado como `devuelto` (RMA), el sistema no discrimina por línea qué unidades reingresan a **stock vendible**, cuáles pasan a zona **`cuarentena`** para revisión y cuáles se descartan como **`merma`** sin inflar el inventario comercial.
3. **App Móvil Flutter desalineada de Features `006` y `007`:** El backend REST v1 ya expone `/estancados`, `/backorders`, `/pedidos/{id}/envios`, `/envios/{id}/estado` y `/pedidos/{id}/eventos`, pero `stockagent_mobile/` todavía muestra únicamente el estado global heredado del pedido.

---

## 2. Alcance

### Incluido (In Scope)
- **Flujo 1-clic de armado parcial + backorder (`RF-01`, `RF-02`):** Orquestador transaccional cross-DB `src/core/order_partial_tx.py` + integración directa en el modal de alerta preventiva de carga de pedidos (`pedidos_crear_modales.py` / `pedidos_crear.py`).
- **Inspección formal RMA por línea (`RF-03`, `RF-04`, `RF-05`):** Migración SQLite `v7 -> v8` (`pedido_devoluciones_rma`), repositorio `src/orders/rma_repo.py`, reingreso diferenciado (`vendible` suma stock comercial; `cuarentena` asigna a zona `cuarentena` sin inflar stock vendible; `merma` solo audita descarte), endpoints API v1 y diálogo Flet `< 250` líneas (`src/ui/dialogs/dlg_rma_inspeccion.py`) accesible desde el detalle de pedido.
- **Alineación App Móvil Flutter (`RF-06`, `RF-07`, `RF-08`):** Modelos OMS (`oms_models.dart`, `estadoCiclo` en `order_dispatch.dart`), extensión REST (`api_oms_extension.dart`), sección de Envíos Parciales + Línea de Tiempo OMS + RMA en `dispatch_tab.dart` (`oms_order_detail_section.dart`), hoja de alertas **Estancados (> 48h)** y **Backorders FIFO** (`oms_alerts_sheet.dart`) respetando SoD por rol, y pruebas Dart (`oms_models_test.dart`).

### Excluido (Out of Scope)
- Ruteo multi-depósito entre múltiples sucursales físicas.
- Generación de notas de crédito fiscales AFIP/ERP externas.

---

## 3. Actores y Matriz de Permisos (IAM / SoD)

| Acción / Capacidad | `master` | `administrador` | `operador` | `picker` | `despachador` | `consulta` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Flujo 1-clic Armar disponible + Backorder (carga pedido) | No | No | **Sí** | No | No | No |
| Registrar inspección RMA por línea (UI / API `POST`) | No | **Sí** | No | No | No | No |
| Consultar historial de inspecciones RMA (`GET`) | **Sí** | **Sí** | No | No | No | **Sí** |
| App Móvil: ver Envíos Parciales y Timeline OMS | No | **Sí** | **Sí** | No | **Sí** | **Sí** |
| App Móvil: avanzar estado de envío parcial | No | **Sí** | **Sí** | No | **Sí** | No |
| App Móvil: ver pestaña Estancados (> 48h) | No | **Sí** | **Sí** | No | **Sí** | **Sí** |
| App Móvil: ver pestaña Backorders FIFO | No | **Sí** | **Sí** | **Sí** | No | **Sí** |

---

## 4. Requisitos Funcionales

- **RF-01 (Planificación de disponibilidad neta por línea):** Dado el resultado simulado de un comprobante y `ProductStore`, calcular para cada SKU `cantidad_disponible = min(solicitada, max(0, stock_disponible_neto))` y `cantidad_faltante = solicitada - cantidad_disponible`, sin pisar reservas activas ni generar stock negativo.
- **RF-02 (Transacción 1-clic Envío #1 + Backorders):** Descontar únicamente las unidades disponibles (`> 0`), registrar el pedido con las cantidades solicitadas originales, crear automáticamente el **Envío #1** (`pedido_envios`) por las unidades disponibles (si existen), registrar cada faltante (`> 0`) en `pedido_backorders` con su `pedido_item_id`, recalcular el estado OMS del pedido (`en_backorder`) y aplicar compensación automática (con cola `tx_compensaciones_pendientes`) ante cualquier fallo posterior al descuento. Exponer el botón 1-clic en el modal preventivo de `pedidos_crear_modales.py`.
- **RF-03 (Migración SQLite `v7 -> v8` para RMA):** Crear tabla `pedido_devoluciones_rma` e índice `idx_pedido_devoluciones_rma_pedido` mediante migración idempotente `PRAGMA user_version = 8`.
- **RF-04 (Inspección RMA por línea con destino diferenciado):** Exclusivo de `administrador` sobre pedidos en `despachado`, `parcialmente_despachado` o `entregado` con motivo obligatorio. Para cada línea validar `vendible + cuarentena + merma > 0` y `<= cantidad_retornable` (sin exceder lo despachado/activo):
  - `vendible > 0`: reingresa exactamente al stock vendible (`StockManager` o `ProductStore`) con movimiento `RMA_VENDIBLE`.
  - `cuarentena > 0`: registra/incrementa ubicación `CUARENTENA` (`tipo_zona="cuarentena"`) en `product_locations` sin alterar `products.stock` vendible, registrando movimiento trazado `RMA_CUARENTENA`.
  - `merma > 0`: no modifica stock vendible; queda auditada con movimiento `RMA_MERMA`.
  - Transiciona el pedido a `devuelto`, registra evento `DEVOLUCION_RMA_INSPECCION` y auditoría `INSPECCION_RMA` atómicamente.
- **RF-05 (API REST v1 y UI Flet de Inspección RMA):** Exponer `POST /api/v1/despacho/pedidos/{pedido_id}/rma-inspeccion` (`administrador` exclusivo vía `require_exact_roles`) y `GET /api/v1/despacho/pedidos/{pedido_id}/rma-inspeccion` (`administrador`, `master`, `consulta`), más modal Flet `< 300` líneas `src/ui/dialogs/dlg_rma_inspeccion.py` accesible desde `historial_detalle.py`.
- **RF-06 (Modelos y Cliente API OMS en Flutter):** Agregar `estadoCiclo` a `OrderDispatch`, crear `oms_models.dart` (`PartialShipment`, `OrderTimelineEvent`, `BackorderItem`, `StaleOrderAlert`, `RmaInspectionRecord`) y `api_oms_extension.dart` conectado exclusivamente a `/api/v1/despacho/...` sobre HTTPS/TOFU.
- **RF-07 (Detalle OMS y Avance de Envíos Parciales en App Móvil):** Integrar `oms_order_detail_section.dart` en el detalle de pedido de `dispatch_tab.dart` mostrando Envíos Parciales con botones táctiles `>= 48dp` para avanzar estado según SoD, línea de tiempo OMS y resumen de inspección RMA.
- **RF-08 (Panel Móvil de Alertas SLA Estancados y Backorders FIFO):** Crear `oms_alerts_sheet.dart` accesible desde `home_screen.dart` / `dispatch_tab.dart` filtrando pestañas estrictamente según el rol autenticado (`AuthUser.role`).

---

## 5. Escenarios de Aceptación (Given / When / Then)

### Escenario 1: Armado parcial 1-clic + Backorder al cargar un remito con faltante (`RF-01`, `RF-02`)
- **Dado (Given):** `SKU 1001` con stock disponible neto `6` un. y `SKU 1002` con stock disponible neto `0` un. (o reservado). Un remito `#NP-3001` solicita `10` un. de `1001` y `4` un. de `1002`.
- **Cuando (When):** El `operador` ejecuta el flujo 1-clic **"Armar disponible + Backorder faltante"**.
- **Entonces (Then):**
  - Se descuentan exactamente `6` un. de `1001` (queda en `0`, nunca negativo) y `0` un. de `1002`.
  - Se crea el pedido `#NP-3001` en estado `en_backorder`, con **Envío #1** (`armado`) conteniendo `1001 x 6`, y dos backorders activos en `pedido_backorders`: `1001 x 4` y `1002 x 4`.
  - Si el registro SQLite fallase tras el descuento, el stock de `1001` se revierte automáticamente a `6`.

### Escenario 2: Inspección RMA por línea discriminando Vendible, Cuarentena y Merma (`RF-03`, `RF-04`)
- **Dado (Given):** Un pedido `#NP-3002` en estado `despachado` con `SKU 1001` x 10 un. (stock vendible actual = `20` un.).
- **Cuando (When):** Un `administrador` registra inspección RMA con motivo `"Caja golpeada en transporte"`: `5` un. vendibles, `3` un. a cuarentena y `2` un. merma.
- **Entonces (Then):**
  - El stock vendible de `1001` sube exactamente `+5` (queda en `25`, sin sumar cuarentena ni merma).
  - Se registra ubicación `CUARENTENA` (`tipo_zona="cuarentena"`) con `3` un. en `product_locations`.
  - El pedido transiciona a `devuelto`, persiste la fila en `pedido_devoluciones_rma`, registra evento `DEVOLUCION_RMA_INSPECCION` y rechaza cualquier segundo intento de RMA o cantidades superiores a `10`.

### Escenario 3: SoD estricto en API v1 y UI modular de Inspección RMA (`RF-04`, `RF-05`)
- **Dado (Given):** Un pedido despachado listo para inspección RMA.
- **Cuando (When):** `operador`, `despachador` y `master` llaman a `POST /api/v1/despacho/pedidos/{id}/rma-inspeccion`, y luego `administrador` ejecuta la inspección y `master`/`consulta` consultan `GET`.
- **Entonces (Then):**
  - `operador`, `despachador` y `master` reciben `403 Forbidden` en `POST`.
  - `administrador` obtiene `200 OK`, y `GET /rma-inspeccion` responde `200 OK` para `administrador`, `master` y `consulta` (y `403` para `operador`/`picker`/`despachador`).
  - El diálogo `dlg_rma_inspeccion.py` (`< 300` líneas) y el modal preventivo de `pedidos_crear_modales.py` se construyen sin errores.

### Escenario 4: Contratos API v1 y Modelos OMS de App Móvil Flutter (`RF-06`, `RF-07`, `RF-08`)
- **Dado (Given):** Los endpoints `/api/v1/despacho/{estancados,backorders,pedidos/{id}/envios,envios/{id}/estado,pedidos/{id}/eventos,pedidos/{id}/rma-inspeccion}` y el código Flutter en `stockagent_mobile/`.
- **Cuando (When):** Se verifican los payloads JSON reales devueltos por FastAPI contra los campos consumidos en `oms_models.dart`, `api_oms_extension.dart`, `oms_order_detail_section.dart` y `oms_alerts_sheet.dart`.
- **Entonces (Then):**
  - Todos los campos esperados por los `fromJson` de Dart coinciden 1:1 con los schemas Pydantic de FastAPI.
  - Los controles SoD en la UI móvil exponen solo las pestañas/acciones permitidas a cada rol.

---

## 6. Requisitos No Funcionales y Restricciones

- **SQLite-First:** Migración idempotente `v7 -> v8` usando exclusivamente `sqlite_connection`, `BEGIN IMMEDIATE` y cero `try/except: pass` en backend/core/orders.
- **Límite Modular UI:** Todo `src/ui/dialogs/dlg_*.py` estrictamente `< 300` líneas.
- **Flutter Desacoplado:** Comunicación exclusiva vía `/api/v1/`, sin romper modelos/widgets existentes ni controles de seguridad TLS/TOFU.
- **Documentación SOP:** Actualizar `README.md`, `src/README.md`, `MEMORY.md`, `stockagent_mobile/DESACOPLAMIENTO.md` y manuales PDF impactados (`Administrador`, `Operador`, `Despachador`, `Picker`).

---

## 7. Criterio de Definición de Hecho (DoD)

- [x] Escenarios 1 a 4 verificados con pruebas automatizadas herméticas.
- [x] Cumplimiento validado contra `specs/constitution.md` y `tests/test_sdd_governance.py`.
- [x] Controles CI Python (`ruff`, `compileall`, `pytest`) y verificación Flutter (si SDK disponible) completados.
- [x] Documentación operativa y manuales por rol actualizados.

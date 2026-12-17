# Plan Técnico: 023 - Selección de Productos y Ajuste de Cantidades a Descontar al Cargar un Remito

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed`
- **Fecha:** `2026-12-17`
- **ADRs relacionados:** `Ninguno` (composición pura sobre `StockManager`, `stock_order_tx.py`, `order_partial_tx.py` y `pedidos_crear.py` sin cambios de esquema SQLite ni excepciones a la constitución)

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** Sin cambios de esquema (`ORDERS_SCHEMA_VERSION = 11` y `PRODUCTS_SCHEMA_VERSION = 4` se mantienen intactas). Toda persistencia sigue ejecutándose mediante `sqlite_connection` en `OrderCoreRepository.registrar_pedido` y `ProductStore` con rollback compensatorio automático en `stock_order_tx.py` y `order_partial_tx.py`. Al persistir en `pedido_items` exactamente las cantidades seleccionadas y descontadas, se mantiene paridad total entre SQLite, `Productos.xlsx`, *Cierre de Jornada*, *Picking* y *Desarmar* (cero doble descuento ni restitución excedente).
- [x] **Principio II (IAM / SoD / Seguridad):** Validación estricta del rol `operador` tanto en el dominio (`validar_rol_seleccion_descuento_remito`, lanzando `OrderValidationError(campo="rol")`) como en `mostrar_dialogo_crear_pedido`. Validación de cantidades enteras en rango (`1 <= cantidad <= cantidad_remito`), bloqueo de selecciones vacías en dominio y UI, y sanitización de la observación opcional (`MAX_OBSERVACION_SELECCION_CHARS = 240`, sin caracteres de control ni fórmulas peligrosas vía `src/core/sanitize_utils.py`).
- [x] **Principio III (Composición Pura):** Arquitectura modular y acíclica:
  - Dominio puro sin Flet ni SQLite en `src/core/remito_descuento_seleccion.py`.
  - Extensión retrocompatible con parámetros opcionales en `src/core/stock_order_tx.py`, `src/core/order_partial_tx.py` y `src/orders/order_core_repo.py`.
  - Componente UI aislado en `src/ui/dialogs/pedidos_crear_productos.py` (`< 260` líneas), manteniendo `pedidos_crear.py` y todos los `dlg_*.py` por debajo del límite modular (`< 300` líneas).
  - Uso de excepciones tipadas `OrderValidationError` (`src/core/exceptions.py`), sin `try/except: pass` en backend/core.
- [x] **Principio IV (Aislamiento Prod/QA):** Toda lectura de catálogo, simulación de stock y persistencia de pedidos resuelve sus rutas a través de `interfaz.menu.ruta_excel_base`, `interfaz.order_store` y `src/core/environment.py` / `src/paths.py`. Todas las pruebas corren en `tmp_path` sin mutar `data/` ni `Descuentos/`.
- [x] **Principio V (Offline / PWA / Flutter):** Respeta tokens WCAG AA de `src/ui/design/`, `ESCALA_BOTONES` y `card_styles.py`, layout responsive desktop/tablet/móvil y despacho thread-safe vía `ejecutar_en_loop_ui`. No modifica `assets/` ni `stockagent_mobile/`.
- [x] **Principio VI (Calidad y SOP):** Pruebas automatizadas cubriendo los 10 escenarios Given/When/Then, trazabilidad forense atómica (`SELECCION_PARCIAL_REMITO` en `logs_auditoria` y `pedido_eventos`), puertas de CI (`ruff`, `compileall`, `pytest`) y actualización de `README.md`, `src/ui/help/catalog_entries.py` y `Documentacion/procedimientos/rol_operador.py` (+ `Documentacion/Manual_Operador.pdf`).

**Resultado:** Cumple los 6 principios constitucionales sin excepciones ni necesidad de ADR.

---

## 2. Resumen de Diseño Técnico

La solución se organiza en **tres capas desacopladas** que encajan sobre el flujo actual de `mostrar_dialogo_crear_pedido` sin romper ninguna firma existente ni requerir migraciones SQLite:

```text
[UI · pedidos_crear.py] mostrar_dialogo_crear_pedido (exclusivo rol == 'operador')
       │
       ├──► [UI · pedidos_crear_componentes.py] SelectorComprobantePedido
       │        Parsea PDF / Excel / DOCX → on_datos_extraidos(datos_doc, ...)
       │        Si Feature 009 (dlg_remito_alta_productos.py) da de alta/reactiva SKU
       │        → callback on_catalogo_actualizado() recarga la lista de productos
       │
       ├──► [UI · pedidos_crear_productos.py] SelectorProductosRemito (nuevo)
       │        Construye filas seleccionables (todas marcadas por defecto)
       │        Checkbox por SKU + controles (- / TextField / +) + "Todos" / "Restablecer"
       │        Resumen en vivo (X/Y productos · A/B u.) + campo observación condicional
       │        Kill switch: STOCKAGENT_UI_SELECCION_PRODUCTOS_REMITO (default "1")
       │
       ├──► [Dominio puro · src/core/remito_descuento_seleccion.py] (nuevo)
       │        construir_lineas_seleccionables_remito(...)
       │        validar_rol_seleccion_descuento_remito(rol)
       │        validar_y_aplicar_seleccion_remito(lineas, decisiones, observacion)
       │        filtrar_reporte_descuento_por_seleccion(reporte, seleccion_cantidades)
       │        formatear_detalle_auditoria_seleccion(nota_pedido, resumen)
       │
       └──► [Orquestación transaccional · pedidos_crear_modales.py → stock_order_tx.py / order_partial_tx.py]
                1) Simulación preventiva (AgenteRemitosStock.ejecutar(..., simulacion=True))
                2) Filtra/ajusta `rep_sim` con `filtrar_reporte_descuento_por_seleccion`
                3) `detectar_conflictos_stock_y_reservas` evalúa SOLO los ítems seleccionados
                4) Descuenta / Reserva / Arma parcial SOLO la selección validada
                5) `OrderCoreRepository.registrar_pedido` persiste `pedido_items` exactos
                   y, si `tiene_ajustes=True`, emite en la MISMA transacción:
                   - `pedido_eventos`: tipo `SELECCION_PARCIAL_REMITO`
                   - `logs_auditoria`: acción `SELECCION_PARCIAL_REMITO`
```

**Decisiones clave de arquitectura:**

1. **Filtrado y recálculo sobre `RegistroDescuento` en un único punto puro:** `filtrar_reporte_descuento_por_seleccion` crea una copia del `ReporteMisionAgente` / `ReporteStock` conservando solo los códigos con `cantidad_seleccionada >= 1`, ajustando `cantidad_descontada = cantidad_seleccionada` y recalculando `stock_nuevo = stock_anterior - cantidad_seleccionada`. Así, tanto la simulación preventiva de quiebres como `actualizar_stock_base`, `reservar_stock`, `planificar_armado_parcial_y_backorder` y el diálogo de éxito con alertas de stock crítico trabajan de manera 100% consistente sobre la misma estructura.
2. **Paridad de `pedido_items` sin deuda en Picking ni en Desarmar:** Al registrar en `pedido_items` únicamente los ítems seleccionados con `cantidad = cantidad_solicitada = cantidad_seleccionada`, `obtener_items_pedido` (usado por *Desarmar*), `obtener_items_pendientes_cierre` (usado por *Cierre de Jornada*) y `obtener_items_pendientes_picking` (usado por olas de picking) operan automáticamente sobre las unidades reales sin riesgo de restituir unidades nunca descontadas ni generar saldos fantasma.
3. **Auditoría atómica sin migración de esquema:** El detalle comparativo (`remito original vs. descontado`, lista de omitidos/reducidos y observación opcional) se persiste dentro de la misma transacción SQLite de `registrar_pedido` usando las tablas existentes `pedido_eventos` (`tipo_evento="SELECCION_PARCIAL_REMITO"`) y `logs_auditoria` (`accion="SELECCION_PARCIAL_REMITO"`). Esto lo hace visible de inmediato en la línea de tiempo del pedido (`historial_timeline_widget.py`) y exportable en la auditoría forense de `master` (Feature 001).
4. **Coherencia con comprobantes `.docx`:** En `pedidos_crear.py` y `pedidos_crear_modales.py`, la clasificación de `tipo_archivo` y los argumentos de `AgenteRemitosStock.ejecutar` contemplan explícitamente `.pdf` (`rutas_pdf`), `.docx` (`rutas_mercado_libre`) y `.xlsx`/`.xls` (`rutas_canjes`) para que la selección funcione uniformemente en los tres formatos permitidos por `SelectorComprobantePedido`.
5. **Integración reactiva con Feature 009 (Alta de productos nuevos desde remito):** `verificar_y_ofrecer_alta_productos_remito` recibe un callback opcional `on_completado` para que, si el operario incorpora o reactiva SKUs faltantes, `SelectorProductosRemito` recargue automáticamente la lista con el catálogo actualizado (incluyendo los recién creados marcados por defecto).
6. **Kill switch operativo:** La variable de entorno `STOCKAGENT_UI_SELECCION_PRODUCTOS_REMITO` (default `"1"`) permite desactivar el selector visual en caliente (`"0"`) y volver de inmediato al comportamiento previo de descuento completo del remito sin reiniciar migraciones ni alterar datos.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Dominio puro | `src/core/remito_descuento_seleccion.py` | Nuevo | Modelos inmutables (`LineaRemitoSeleccionable`, `DecisionLineaRemito`, `AjusteLineaRemito`, `ResumenSeleccionRemito`), validación SoD (`validar_rol_seleccion_descuento_remito`), validación de rangos/selección no vacía, construcción desde `datos_doc`, filtrado/recálculo de `ReporteMisionAgente` y formateo de detalle de auditoría (`RF-01`..`RF-08`, `RF-10`) |
| Transacciones Core | `src/core/stock_order_tx.py`, `src/core/order_partial_tx.py` | Modificar | Aceptar `seleccion_cantidades`, `resumen_seleccion` y `rol` opcionales; validar SoD y no-vacío en backend; aplicar `filtrar_reporte_descuento_por_seleccion` antes de descontar/reservar/planificar parcial; propagar `detalle_seleccion_parcial` y resumen ajustado a `order_store.registrar_pedido` (`RF-01`, `RF-07`, `RF-08`, `RF-10`) |
| Persistencia / Repos | `src/orders/order_core_repo.py` | Modificar | Agregar parámetro opcional retrocompatible `detalle_seleccion_parcial: str = ""` en `registrar_pedido`; si viene informado, emitir evento `SELECCION_PARCIAL_REMITO` en `pedido_eventos` y registro `SELECCION_PARCIAL_REMITO` en `logs_auditoria` dentro de la misma transacción SQLite (`RF-10`) |
| UI Flet (Selector productos) | `src/ui/dialogs/pedidos_crear_productos.py` | Nuevo | Componente modular `SelectorProductosRemito` (`< 260` líneas): filas con checkbox (default `True`), stock disponible de referencia, `- / TextField / +`, estado visual *Omitido*, botones `"Todos"` / `"Restablecer"`, resumen dinámico, aviso de no catalogados, observación opcional condicional y kill switch (`RF-02`..`RF-06`, `RF-09`..`RF-12`) |
| UI Flet (Creación pedido) | `src/ui/dialogs/pedidos_crear.py`, `src/ui/dialogs/pedidos_crear_componentes.py`, `src/ui/dialogs/pedidos_crear_modales.py`, `src/ui/dialogs/dlg_remito_alta_productos.py` | Modificar | Integrar `SelectorProductosRemito` en `mostrar_dialogo_crear_pedido` (manteniendo `pedidos_crear.py < 300` líneas), conectar recarga tras alta guiada de Feature 009, aplicar selección a la simulación preventiva y a los 3 ejecutores (descuento, reserva, parcial+backorder), y completar soporte `.docx` (`RF-01`..`RF-12`) |
| Ayuda interactiva | `src/ui/help/catalog_entries.py` | Modificar | Actualizar la ficha `cargar_pedido` documentando la selección de productos y ajuste de cantidades al cargar un remito (`RF-02`, `RF-04`, `RF-05`) |
| Documentación SOP | `README.md`, `Documentacion/procedimientos/rol_operador.py`, `Documentacion/Manual_Operador.pdf` | Modificar | Documentar el procedimiento de selección y ajuste de cantidades para el rol `operador` |
| Pruebas | `tests/test_remito_descuento_seleccion.py` | Nuevo | Pruebas unitarias de dominio, integración transaccional SQLite (`descuento`, `reserva`, `parcial+backorder`, `Desarmar`, `Cierre de Jornada`), SoD, aislamiento Prod/QA y pruebas de composición UI Flet (`RF-01`..`RF-12`) |

**No se modifica:** `src/orders/schema.py`, `src/products/schema.py`, `src/orders/state_machine.py`, `src/api/v1/`, `assets/`, `stockagent_mobile/`.

---

## 4. Modelo de Datos y Migraciones SQLite

**Sin cambios en esquemas SQLite.** (`ORDERS_SCHEMA_VERSION = 11` en `pedidos.sqlite3` y `PRODUCTS_SCHEMA_VERSION = 4` en `productos.sqlite3` permanecen intactas).

- **`pedidos.sqlite3` (tablas existentes reutilizadas):**
  - `pedido_items`: almacena exclusivamente las líneas seleccionadas con `cantidad = cantidad_descontada` y `cantidad_solicitada = cantidad_descontada` (garantizando consistencia exacta en `Desarmar`, `Cierre de Jornada` y `Picking`).
  - `pedidos.resumen_items`: cuando hay selección parcial, refleja claramente ambos valores (ej. `"2 productos (10 un. · parcial de 19 u. remito)"`); cuando es selección completa, conserva el formato exacto actual (`"3 productos (17 un.)"`).
  - `pedido_eventos`: recibe un evento atómico `tipo_evento = "SELECCION_PARCIAL_REMITO"` con `motivo = detalle_seleccion_parcial`, `usuario = armador` y `rol = "operador"` solo cuando `resumen_seleccion.tiene_ajustes` es `True`.
  - `logs_auditoria`: recibe un registro atómico `accion = "SELECCION_PARCIAL_REMITO"` con el mismo detalle comparativo y observación sanitizada.
- **Compatibilidad hacia atrás:** Todas las llamadas existentes a `registrar_pedido`, `ejecutar_descuento_y_registro_atomico`, `ejecutar_reserva_y_registro_atomico` y `ejecutar_armado_parcial_y_backorder_atomico` sin los nuevos parámetros opcionales conservan comportamiento 100% idéntico.

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

### Dominio puro — `src/core/remito_descuento_seleccion.py`

```python
ROLES_SELECCION_DESCUENTO_REMITO: frozenset[str] = frozenset({"operador"})
MAX_OBSERVACION_SELECCION_CHARS = 240

@dataclass(frozen=True)
class LineaRemitoSeleccionable:
    codigo: str
    nombre_producto: str
    cantidad_remito: int
    stock_actual: int
    stock_reservado: int
    stock_disponible: int
    en_catalogo: bool = True
    motivo_no_catalogado: str = ""

@dataclass(frozen=True)
class DecisionLineaRemito:
    codigo: str
    seleccionado: bool
    cantidad_descontar: int

@dataclass(frozen=True)
class AjusteLineaRemito:
    codigo: str
    nombre_producto: str
    cantidad_remito: int
    cantidad_descontar: int
    tipo: Literal["omitido", "reducido"]

@dataclass(frozen=True)
class ResumenSeleccionRemito:
    total_lineas_catalogadas: int
    lineas_seleccionadas: int
    total_unidades_remito: int
    total_unidades_descontar: int
    tiene_ajustes: bool
    ajustes: tuple[AjusteLineaRemito, ...]
    observacion: str = ""
```

**Funciones públicas del dominio:**
- `validar_rol_seleccion_descuento_remito(rol: str) -> None`
- `construir_lineas_seleccionables_remito(datos_doc: Any, stock_manager: Any) -> tuple[list[LineaRemitoSeleccionable], list[LineaRemitoSeleccionable]]`
- `validar_y_aplicar_seleccion_remito(lineas_catalogadas: Sequence[LineaRemitoSeleccionable], decisiones: Sequence[DecisionLineaRemito] | None, *, observacion: str = "") -> tuple[dict[str, int], ResumenSeleccionRemito]`
- `filtrar_reporte_descuento_por_seleccion(reporte: Any, seleccion_cantidades: Mapping[str, int]) -> Any`
- `formatear_detalle_auditoria_seleccion(nota_pedido: str, resumen: ResumenSeleccionRemito) -> str`

### Códigos de error (`src/core/exceptions.py`)
- `OrderValidationError(..., campo="rol")` cuando el rol no es `operador`.
- `OrderValidationError(..., campo="seleccion")` cuando no queda al menos 1 producto con cantidad `>= 1`.
- `OrderValidationError(..., campo="cantidad")` cuando una cantidad no es entera, es `< 0`, supera `cantidad_remito`, o referencia un código inexistente en el comprobante.

### Eventos de auditoría y ciclo OMS
- **`pedido_eventos.tipo_evento`:** `SELECCION_PARCIAL_REMITO` (emitido solo si hay al menos un producto omitido o reducido).
- **`logs_auditoria.accion`:** `SELECCION_PARCIAL_REMITO` con formato estructurado:
  `Remito <nota>: selección parcial (<desc>/<remito> u., <sel>/<tot> prod.) | Omitidos: [COD] Nombre (X→0) | Reducidos: [COD] Nombre (X→Y) | Obs: <texto>` (truncado de forma segura si el remito tiene muchos renglones).

---

## 6. Seguridad, Concurrencia y Resiliencia

- **Control de acceso (SoD):**
  - En UI: `mostrar_dialogo_crear_pedido` ya exige `usuario_actual.role == "operador"`.
  - En backend/dominio: `ejecutar_descuento_y_registro_atomico`, `ejecutar_reserva_y_registro_atomico` y `ejecutar_armado_parcial_y_backorder_atomico` validan `validar_rol_seleccion_descuento_remito(rol)` cuando se recibe `seleccion_cantidades`, evitando bypass desde llamadas directas.
- **Sanitización de entradas:**
  - Las cantidades se parsean estrictamente como enteros positivos acotados (`0 <= val <= cantidad_remito`); se rechazan `bool`, flotantes, signos negativos y texto arbitrario.
  - La observación opcional se limpia de saltos de línea/caracteres de control, se trunca a `240` caracteres y se sanitiza contra inyección de fórmulas Excel/CSV (`sanitizar_celda_excel` o equivalente en `src/core/sanitize_utils.py`).
- **Concurrencia e idempotencia:**
  - Se preserva la guardia anti-doble clic (`confirmar_pedido._en_curso`), el `tx_id` idempotente en `OrderStore` y el hash SHA-256 anti-duplicado (`buscar_pedido_por_hash`).
  - Ante cualquier fallo posterior al descuento o reserva de stock, `_compensar_descuento_stock` / `liberar_reserva` / `_revertir_descuento_parcial` revierten **exactamente** las cantidades seleccionadas y descontadas (ya filtradas en `descuentos_aplicados`), nunca las omitidas.
- **Resiliencia UI en Flet 1.0.5 Web:**
  - Si un comprobante se reemplaza por otro, `SelectorProductosRemito.limpiar()` descarta estado anterior y carga las nuevas líneas desde cero.
  - Si el archivo falla el parseo o es rechazado como duplicado, el selector se limpia y oculta sin dejar controles huérfanos.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo de test objetivo |
| :--- | :--- | :--- |
| Escenario 1 (Carga completa por defecto, `RF-02`, `RF-03`, `RF-07`) | Unitario + Integración SQLite | `tests/test_remito_descuento_seleccion.py` |
| Escenario 2 (Exclusión + reducción + auditoría/evento, `RF-04`..`RF-07`, `RF-10`) | Integración SQLite + StockManager | `tests/test_remito_descuento_seleccion.py` |
| Escenario 3 (Restitución exacta al Desarmar + Cierre de Jornada, `RF-07`) | Regresión / Integridad inventario | `tests/test_remito_descuento_seleccion.py` |
| Escenario 4 (Cantidad > remito, negativa, no numérica o 0 seleccionados, `RF-05`, `RF-06`) | Unitario / Validación | `tests/test_remito_descuento_seleccion.py` |
| Escenario 5 (Cantidad 0 equivale a omitir, `RF-04`, `RF-05`) | Unitario + UI Flet | `tests/test_remito_descuento_seleccion.py` |
| Escenario 6 (Sin falsa alerta de quiebre al excluir/bajar SKU sin stock, `RF-08`) | Integración simulación preventiva | `tests/test_remito_descuento_seleccion.py` |
| Escenario 7 (Compatibilidad con "Solo reservar stock" y parcial + backorder, `RF-07`, `RF-08`) | Integración SQLite + reservas | `tests/test_remito_descuento_seleccion.py` |
| Escenario 8 (Refresco automático tras alta de SKU nuevo Feature 009, `RF-09`) | Integración UI / callback | `tests/test_remito_descuento_seleccion.py` |
| Escenario 9 (Reemplazo de archivo y cancelación sin mutación, `RF-11`) | Integración UI Flet | `tests/test_remito_descuento_seleccion.py` |
| Escenario 10 (Rechazo SoD para roles != `operador` + aislamiento QA, `RF-01`, `RF-12`) | Seguridad / SoD / Ambiente | `tests/test_remito_descuento_seleccion.py` |

**Comandos de verificación requeridos:**
- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests`
- `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`

---

## 8. Riesgos y Plan de Rollback

- **Riesgos identificados y mitigación:**
  1. *Desincronización entre la vista previa parseada y la simulación de `AgenteRemitosStock`:* Mitigado consolidando códigos con la misma función `consolidar_productos` y `normalizar_codigo` que utiliza `AgenteRemitosStock`, y verificando en `filtrar_reporte_descuento_por_seleccion` con códigos normalizados.
  2. *Crecimiento excesivo de `pedidos_crear.py` (límite `< 300` líneas):* Mitigado aislando toda la UI de selección de líneas en `src/ui/dialogs/pedidos_crear_productos.py` y toda la lógica pura en `src/core/remito_descuento_seleccion.py`.
  3. *Comprobantes con muchos ítems (50+ renglones) desbordando el modal:* Mitigado encerrando la lista de productos en un contenedor de altura acotada con scroll propio (`height=220`, `ScrollMode.AUTO`), manteniendo siempre visibles cabecera, resumen y botones de acción.
  4. *Regresión en tests existentes que invocan `ejecutar_descuento_y_registro_pedido` / `mostrar_dialogo_crear_pedido`:* Mitigado manteniendo todos los parámetros nuevos como opcionales con valor `None` (comportamiento 100% retrocompatible cuando no se pasan decisiones personalizadas).
- **Plan de rollback:**
  - **Inmediato en operación (sin despliegue):** Fijar `STOCKAGENT_UI_SELECCION_PRODUCTOS_REMITO=0` en `.env` para ocultar el selector y restaurar instantáneamente la carga completa directa del remito.
  - **Reversión de código:** Al no existir migraciones SQLite ni cambios de esquema, un `git revert` es limpio, reversible al 100% y sin riesgo de corrupción de `pedidos.sqlite3` ni `productos.sqlite3`.

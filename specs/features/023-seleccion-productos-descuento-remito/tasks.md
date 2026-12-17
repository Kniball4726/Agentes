# Desglose de Tareas: 023 - Selección de Productos y Ajuste de Cantidades a Descontar al Cargar un Remito

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Completed`

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Fundamentos y Dominio Puro

- [x] **T-01** `[RF-01, RF-02, RF-03, RF-04, RF-05, RF-06, RF-08, RF-10]` Crear módulo de dominio puro `src/core/remito_descuento_seleccion.py` (sin Flet ni SQLite) con:
  - constantes `ROLES_SELECCION_DESCUENTO_REMITO = frozenset({"operador"})` y `MAX_OBSERVACION_SELECCION_CHARS = 240`;
  - modelos inmutables `LineaRemitoSeleccionable`, `DecisionLineaRemito`, `AjusteLineaRemito` y `ResumenSeleccionRemito`;
  - `validar_rol_seleccion_descuento_remito(rol)` usando `OrderValidationError(..., campo="rol")`;
  - `construir_lineas_seleccionables_remito(datos_doc, stock_manager)` consolidando códigos repetidos con `consolidar_productos` y resolviendo stock físico/reservado/disponible y códigos no catalogados;
  - `validar_y_aplicar_seleccion_remito(lineas_catalogadas, decisiones, observacion="")` (todos seleccionados por defecto si `decisiones is None`, rango entero `1..cantidad_remito`, `0` equivale a omitir, bloqueo si selección vacía con `OrderValidationError`, sanitización de observación opcional);
  - `filtrar_reporte_descuento_por_seleccion(reporte, seleccion_cantidades)` recalculando `cantidad_descontada` y `stock_nuevo = stock_anterior - cantidad_seleccionada` sin mutar el reporte original;
  - `formatear_detalle_auditoria_seleccion(nota_pedido, resumen)`.
  - **Archivo(s):** `src/core/remito_descuento_seleccion.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/core/remito_descuento_seleccion.py`

## Fase B · Persistencia, Transacciones Atómicas y Auditoría

- [x] **T-02** `[RF-10]` Extender `OrderCoreRepository.registrar_pedido` con parámetro opcional retrocompatible `detalle_seleccion_parcial: str = ""` para emitir atómicamente, dentro de la misma transacción SQLite de creación del pedido, el evento `SELECCION_PARCIAL_REMITO` en `pedido_eventos` y el registro `SELECCION_PARCIAL_REMITO` en `logs_auditoria` cuando `detalle_seleccion_parcial` no esté vacío.
  - **Archivo(s):** `src/orders/order_core_repo.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/orders/order_core_repo.py` y `.\.venv\Scripts\python.exe -m pytest tests/test_sqlite_closing.py -q -p no:cacheprovider`

- [x] **T-03** `[RF-01, RF-07, RF-08, RF-10]` Actualizar `ejecutar_descuento_y_registro_atomico`, `ejecutar_reserva_y_registro_atomico` (`src/core/stock_order_tx.py`) y `ejecutar_armado_parcial_y_backorder_atomico` (`src/core/order_partial_tx.py`) aceptando los parámetros opcionales retrocompatibles `seleccion_cantidades: dict[str, int] | None = None`, `resumen_seleccion: ResumenSeleccionRemito | None = None` y `rol: str = "operador"`:
  - validar rol SoD y selección no vacía en backend cuando se reciba `seleccion_cantidades`;
  - aplicar `filtrar_reporte_descuento_por_seleccion` antes de descontar stock, reservar o planificar armado parcial + backorder;
  - asegurar que el rollback compensatorio revierta únicamente las unidades seleccionadas efectivamente descontadas;
  - propagar `resumen_items` (con mención parcial si `tiene_ajustes=True`) y `detalle_seleccion_parcial` a `order_store.registrar_pedido`.
  - **Archivo(s):** `src/core/stock_order_tx.py`, `src/core/order_partial_tx.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/core/stock_order_tx.py src/core/order_partial_tx.py` y `.\.venv\Scripts\python.exe -m pytest tests/test_etapa_b_order_reservations.py tests/test_fase1_security_ui_fixes.py -q -p no:cacheprovider`

## Fase C · Interfaz de Usuario Flet y Ayuda Interactiva

- [x] **T-04** `[RF-02, RF-03, RF-04, RF-05, RF-06, RF-09, RF-10, RF-11, RF-12]` Crear componente modular `SelectorProductosRemito` en `src/ui/dialogs/pedidos_crear_productos.py` (`< 260` líneas):
  - oculto hasta adjuntar comprobante; kill switch `STOCKAGENT_UI_SELECCION_PRODUCTOS_REMITO` (default `"1"`);
  - listado scrollable (`height` acotada, responsive desktop/móvil, tema claro/oscuro WCAG AA) con todos los productos catalogados marcados por defecto y cantidad = `cantidad_remito`;
  - checkbox individual, estado visual *Omitido* sin quitar la fila, restauración de última cantidad válida al re-marcar, controles `-` / `TextField` numérico / `+`, ingreso de `0` equivale a desmarcar, botones rápidos `"Todos"` y `"Restablecer"`;
  - badge dinámico `X/Y productos · A/B u.` con destaque al ser parcial, aviso compacto de códigos fuera de catálogo no descontables, y campo opcional `"Motivo del ajuste (opcional)"` visible solo cuando `tiene_ajustes=True`;
  - métodos `cargar_desde_documento(datos_doc, stock_manager)`, `obtener_seleccion_validada()` y `limpiar()`.
  - **Archivo(s):** `src/ui/dialogs/pedidos_crear_productos.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/ui/dialogs/pedidos_crear_productos.py`

- [x] **T-05** `[RF-01, RF-02, RF-06, RF-07, RF-08, RF-09, RF-11, RF-12]` Integrar `SelectorProductosRemito` en el diálogo de carga de pedidos y flujos conectados (manteniendo `pedidos_crear.py` y `dlg_*.py` `< 300` líneas):
  - `dlg_remito_alta_productos.py`: aceptar `on_completado` opcional en `verificar_y_ofrecer_alta_productos_remito` para refrescar la lista tras alta/reactivación (Feature 009);
  - `pedidos_crear_componentes.py`: conectar callback de recarga tras alta guiada y limpieza del selector cuando se rechaza un archivo duplicado;
  - `pedidos_crear.py` y `pedidos_crear_modales.py`: montar `SelectorProductosRemito` en `mostrar_dialogo_crear_pedido`, validar selección antes de cerrar el diálogo, soportar `.pdf`, `.xlsx`/`.xls` y `.docx` en simulación y ejecución, filtrar `rep_sim` antes de `detectar_conflictos_stock_y_reservas` y propagar `seleccion_cantidades` / `resumen_seleccion` / `rol` a los 3 ejecutores (descuento, reserva y armado parcial + backorder).
  - **Archivo(s):** `src/ui/dialogs/dlg_remito_alta_productos.py`, `src/ui/dialogs/pedidos_crear_componentes.py`, `src/ui/dialogs/pedidos_crear.py`, `src/ui/dialogs/pedidos_crear_modales.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/ui/dialogs` y `.\.venv\Scripts\python.exe -m pytest tests/test_client_code_and_order_fields.py tests/test_remito_upload_resilience.py tests/test_sdd_governance.py -q -p no:cacheprovider`

- [x] **T-06** `[RF-02, RF-04, RF-05]` Actualizar la ficha interactiva `cargar_pedido` en el Centro de Ayuda explicando la selección de productos y el ajuste de cantidades menores al cargar un remito.
  - **Archivo(s):** `src/ui/help/catalog_entries.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/ui/help/catalog_entries.py`

## Fase D · Pruebas Automatizadas

- [x] **T-07** `[RF-01..RF-12]` Crear suite integral `tests/test_remito_descuento_seleccion.py` cubriendo los 10 escenarios Given/When/Then de `spec.md`:
  - Escenario 1: carga completa por defecto sin cambios y sin evento parcial;
  - Escenario 2: exclusión + reducción + observación opcional + auditoría `SELECCION_PARCIAL_REMITO` y `pedido_eventos`;
  - Escenario 3: restitución exacta al *Desarmar* y totales exactos en *Cierre de Jornada* y *Picking*;
  - Escenario 4: rechazo de cantidad `> remito`, negativa, no numérica o selección vacía (en dominio y UI);
  - Escenario 5: ingreso de `0` equivale a excluir/omitir;
  - Escenario 6: ausencia de falsa alerta preventiva de quiebre al omitir o bajar SKU sin stock;
  - Escenario 7: compatibilidad con *"Solo reservar stock"* y *"Armado parcial + Backorder"* sobre la selección;
  - Escenario 8: refresco automático tras alta de producto nuevo desde remito (Feature 009);
  - Escenario 9: reemplazo de archivo reinicia selección y cancelación no muta datos;
  - Escenario 10: rechazo SoD para `master`, `administrador`, `picker`, `despachador`, `consulta` y sin sesión + aislamiento Prod/QA + kill switch `=0` + consolidación de códigos repetidos + rollback compensatorio exacto.
  - **Archivo(s):** `tests/test_remito_descuento_seleccion.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_remito_descuento_seleccion.py -v -p no:cacheprovider`

## Fase E · Refactorización Modular, Documentación y Cierre de Calidad

- [x] **T-08** Pase obligatorio de refactorización modular (SRP / composición pura): revisar archivos nuevos y modificados, confirmar diálogos `< 300` líneas, funciones cohesivas, ausencia de ciclos y cero regresiones de contratos públicos.
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_remito_descuento_seleccion.py tests/test_sdd_governance.py -q -p no:cacheprovider`

- [x] **T-09** Actualizar documentación operativa: `README.md`, `Documentacion/procedimientos/rol_operador.py`, regenerar `Documentacion/Manual_Operador.pdf` y validar compilación de `Documentacion/`.
  - **Archivo(s):** `README.md`, `Documentacion/procedimientos/rol_operador.py`, `Documentacion/Manual_Operador.pdf`
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q Documentacion` y verificación del PDF generado.

- [x] **T-10** Ejecutar puertas de CI completas: `ruff check src tests`, `compileall -q src tests` y `pytest tests/ -q -p no:cacheprovider`.
  - **Verificación:** 0 errores en lint, compilación y suite completa de pruebas.

- [x] **T-11** Ejecutar auditoría final `sdd-verify`, marcar `spec.md` como `Implemented`, `plan.md` y `tasks.md` como `Completed`, y actualizar `specs/features/README.md` y `MEMORY.md`.
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sdd_governance.py -q -p no:cacheprovider`

---

## Registro de Desviaciones o Notas de Implementación

> Registrar aquí cualquier ajuste menor respecto a `plan.md` descubierto durante la ejecución (si cambia el alcance funcional, actualizar primero `spec.md`).

- Se alineó el contrato de excepciones con `OrderValidationError` (`src/core/exceptions.py`, `campo="rol" | "seleccion" | "cantidad"`), consistente con las validaciones vigentes en `src/orders/` (como en Feature `022`).
- Durante la refactorización modular (`T-08`), se extrajeron los helpers visuales de filas y el control de bultos a `src/ui/dialogs/pedidos_crear_productos_fila.py` para mantener `pedidos_crear.py` (`288` líneas), `pedidos_crear_productos.py` (`291` líneas) y `pedidos_crear_productos_fila.py` (`238` líneas) por debajo de `300` líneas.

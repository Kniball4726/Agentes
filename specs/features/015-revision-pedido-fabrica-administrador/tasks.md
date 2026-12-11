# Desglose de Tareas: 015 - Revisión y Ajuste del Pedido a Fábrica antes de Generar la Planilla

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Completed`

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Excepciones y Dominio Puro

- [x] **T-01** `[RF-14, RF-15]` *(Definir errores tipados del pedido a fábrica en la jerarquía existente)* — Archivo(s): `src/core/exceptions.py`
  - **Verificación:** `PedidoFabricaError(StockError)` y `PedidoFabricaDesactualizadoError(PedidoFabricaError)` existen, con `codigo` propio y mensaje legible; `python -c "from src.core.exceptions import PedidoFabricaDesactualizadoError"` sin error.

- [x] **T-02** `[RF-02, RF-03, RF-05, RF-06, RF-07, RF-11, RF-18]` *(Modelar y construir la revisión: líneas, totales, diferencia, excluidas, ajustadas y huella)* — Archivo(s): `src/stock/pedido_fabrica_revision.py`
  - **Verificación:** `construir_revision(items)` sin cantidades deja `confirmada == sugerida` y `hay_ajustes is False`; con cantidades calcula `total_confirmado`, `diferencia`, `productos`, `excluida` y `lineas_ajustadas` correctamente; no importa `flet`, `sqlite3` ni `src.ui`.

- [x] **T-03** `[RF-14, RF-15]` *(Validar cantidades y calcular la huella del análisis)* — Archivo(s): `src/stock/pedido_fabrica_revision.py`
  - **Verificación:** `validar_cantidades` rechaza negativos, no enteros, `> max_linea` y total `> max_total`, y acepta los límites exactos; `calcular_huella` es estable ante reordenamiento de la misma lista y cambia si varía cualquier campo relevante.

## Fase B · Generación del Excel y Orquestación

- [x] **T-04** `[RF-10]` *(Permitir cantidades confirmadas en la planilla sin alterar la salida por defecto)* — Archivo(s): `src/stock/replenishment.py`
  - **Verificación:** `generar_pedido_sugerido_fabrica_excel(..., cantidad_pedir_override={...})` escribe la columna de cantidad con los valores confirmados y totaliza sobre ellos; sin el parámetro, el archivo generado es idéntico al actual.

- [x] **T-05** `[RF-10]` *(Propagar `cantidades_confirmadas` por la fachada de inventario)* — Archivo(s): `src/inventory/manager.py`
  - **Verificación:** `StockManager.generar_pedido_sugerido_fabrica(cantidades_confirmadas=...)` pasa el override al generador de Excel; la firma previa sigue funcionando sin argumentos nuevos.

- [x] **T-06** `[RF-08, RF-10, RF-12, RF-13, RF-15]` *(Servicio de confirmación: recálculo, huella, escritura temporal, auditoría y reemplazo atómico)* — Archivo(s): `src/stock/pedido_fabrica_generacion.py`
  - **Verificación:** con `stock_manager` y `order_store` falsos, genera en `tmp_path`, registra `PEDIDO_FABRICA_GENERADO` con sugerido/confirmado/observación, no deja `*_tmp_*`, no sobrescribe un archivo previo (agrega sufijo) y lanza `PedidoFabricaDesactualizadoError` si la huella no coincide.

## Fase C · Interfaz Flet

- [x] **T-07** `[RF-05, RF-06, RF-14, RF-17]` *(Fila editable del pedido: cantidad numérica, estado excluida/ajustada y marcado de error por línea)* — Archivo(s): `src/ui/dialogs/pedido_fabrica_filas.py`
  - **Verificación:** la fila expone código, nombre, stock, mínimo, máximo, sugerida, backorder y un campo de cantidad; un producto en 0 se marca como excluido; un valor inválido marca error sin romper la fila.

- [x] **T-08** `[RF-01, RF-02, RF-03, RF-05, RF-07, RF-08, RF-09, RF-12, RF-17, RF-18]` *(Diálogo de vista previa: tabla, totales en vivo, observación y acciones confirmar/cancelar)* — Archivo(s): `src/ui/dialogs/pedido_fabrica_revision.py`
  - **Verificación:** el diálogo no genera ningún archivo al abrirse; recalcula el total y la diferencia al editar; bloquea confirmar si hay ajustes sin observación o cantidades inválidas; con revisión vacía informa que no hay reposición y no permite generar.

- [x] **T-09** `[RF-01, RF-04, RF-09, RF-16, RF-18]` *(Entrada del flujo: rol, kill switch, apertura de la vista previa y diálogo de éxito existente)* — Archivo(s): `src/ui/dialogs/dlg_pedido_fabrica.py`
  - **Verificación:** con rol distinto de `administrador` no se abre nada; con `STOCKAGENT_UI_PEDIDO_FABRICA_REVISION=0` se mantiene la generación directa; tras confirmar se conservan las acciones Abrir Excel / Enviar correo / WhatsApp sobre el archivo generado.

- [x] **T-10** *(Reexportar la entrada y el diálogo sin romper imports existentes)* — Archivo(s): `src/ui/dialogs/__init__.py`
  - **Verificación:** `from src.ui.dialogs import generar_pedido_fabrica` sigue funcionando y los símbolos nuevos quedan en `__all__`.

## Fase D · Pruebas Automatizadas

- [x] **T-11** `[RF-02, RF-03, RF-05, RF-06, RF-07, RF-11, RF-14, RF-18]` *(Tests de dominio: construcción, totales, diferencias, excluidas y validación)* — Archivo(s): `tests/test_pedido_fabrica_revision.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_pedido_fabrica_revision.py -v`

- [x] **T-12** `[RF-08, RF-10, RF-12, RF-13, RF-15]` *(Tests del servicio: auditoría, observación obligatoria, escritura atómica y huella desactualizada)* — Archivo(s): `tests/test_pedido_fabrica_revision.py`
  - **Verificación:** idem T-11; incluye el caso en que `registrar_auditoria` falla y el archivo final no existe.

- [x] **T-13** `[RF-01, RF-04, RF-09, RF-16, RF-17, RF-18]` *(Tests de UI y SoD: composición del diálogo, rol no autorizado, cancelación y kill switch)* — Archivo(s): `tests/test_pedido_fabrica_revision.py`
  - **Verificación:** idem T-11; cancelar no invoca generación ni auditoría y no crea archivos.

- [x] **T-14** `[RF-10]` *(Test de regresión de la planilla Excel sin override y con override)* — Archivo(s): `tests/test_pedido_fabrica_revision.py`
  - **Verificación:** idem T-11; el encabezado y las columnas se mantienen y el total refleja las cantidades efectivas.

## Fase E · Refactorización, Documentación y Cierre de Calidad

- [x] **T-15** *(Refactorización modular anti-monolito: revisar los módulos nuevos, extraer helpers cohesivos, mantener cada diálogo UI `< 300` líneas y sin ciclos de importación)*
  - **Verificación:** revisión manual + `ruff check` sin hallazgos nuevos.

- [x] **T-16** *(Actualizar `README.md` con la revisión previa del pedido a fábrica y la observación obligatoria, y la ficha `Documentacion/procedimientos/rol_administrador.py`; regenerar `Documentacion/Manual_Administrador.pdf` vía `Documentacion/procedimientos/runner.py`)* — Archivo(s): `README.md`, `Documentacion/procedimientos/rol_administrador.py`
  - **Verificación:** `README.md` describe el flujo nuevo y el kill switch; el manual se regenera sin errores y menciona la revisión previa.

- [x] **T-17** *(Puertas de CI completas)*
  - **Verificación:** `ruff` y `compileall` limpios; `pytest tests/` → `826 passed` (23 tests nuevos de la feature + regresión de `test_flet_gui`).

- [x] **T-18** *(Auditoría `sdd-verify` y actualización de estados: `tasks.md` → `Completed`, `plan.md` → `Completed`, `spec.md`/catálogo → `Implemented`)*
  - **Verificación:** checklist 1:1 entre `RF-01`…`RF-18`, los 10 escenarios, los tests y el código, sin faltantes.

---

## Registro de Desviaciones o Notas de Implementación

> Registrar aquí cualquier ajuste menor respecto a `plan.md` descubierto durante la ejecución (si cambia el alcance funcional, actualizar primero `spec.md`).

- *(Sin desviaciones)*

# Desglose de Tareas: 021 - Etiquetado por Remito con Trazabilidad de Lotes

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `In Progress`

> Ejecutar en orden y marcar `[x]` solo cuando el cambio y su verificación estén completos.

## Fase A · Fundamentos, Esquema y Contratos

Sin cambios de esquema, migraciones SQLite, API REST o protocolos persistentes. Los contratos de asignación son internos al dominio de etiquetas y se definen en T-01.

## Fase B · Lógica de Dominio, Seguridad y API

- [x] **T-01** `[RF-04, RF-05, RF-08]` Definir tipos inmutables para líneas de remito y asignaciones por caja; extender la solicitud de etiqueta de forma opcional y validar referencias, cantidades positivas, suma por línea fuente, lote requerido y fecha válida. Conservar el modo manual y el control SoD existente. — Archivos: `src/labels/manual_labels.py`, `src/labels/__init__.py`.
  - **Verificación:** pruebas unitarias de aceptación/rechazo para cada regla en T-07; `.\.venv\Scripts\python.exe -m ruff check src/labels`.
- [x] **T-02** `[RF-06]` Añadir al QR un segmento versionado y compacto con las asignaciones de la caja; conservar intactos los campos legados de remito y bulto, sanitizar delimitadores y rechazar un payload que no quepa completo en el QR. Depende de T-01. — Archivo: `src/labels/manual_labels.py`; revisar `src/orders/dispatch_qr.py` solo si la prueba requiere un ajuste aditivo de compatibilidad.
  - **Verificación:** T-08 comprueba lote/vencimiento completos y que `extraer_datos_qr_despacho` siga devolviendo remito, índice y total para payloads legados y nuevos.
- [x] **T-03** `[RF-06, RF-07]` Renderizar en A4 y térmica los productos, cantidades, lotes y vencimientos de cada caja; mantener el render actual de descripciones libres sin campos de trazabilidad. Depende de T-01 y T-02. — Archivo: `src/labels/manual_labels_render.py`.
  - **Verificación:** T-08 genera ambos formatos y comprueba el texto extraído de cada etiqueta; `.\.venv\Scripts\python.exe -m ruff check src/labels`.

## Fase C · Interfaz de Usuario (Flet)

- [x] **T-04** `[RF-02]` Crear un adaptador de adjuntos para etiquetas que use el servicio de transferencia y el parser existente, precargue metadatos/líneas y comunique errores; no ejecutar comprobación de duplicados ni alta guiada de productos del flujo de pedidos. — Archivo nuevo: `src/ui/dialogs/etiquetas_remito.py`.
  - **Verificación:** prueba con carga cancelada y parser fallido; verificar que no se llama a onboarding ni se registra un pedido, en T-09.
- [x] **T-05** `[RF-03, RF-04, RF-05]` Agregar controles de asignación de productos por caja, cantidad, lote y vencimiento; permitir repetir producto por lote y mostrar cantidades disponibles/restantes sin superar la cantidad de origen. Depende de T-01 y T-04. — Archivos: `src/ui/dialogs/etiquetas_asignaciones.py`, `src/ui/dialogs/creador_etiquetas_componentes.py`.
  - **Verificación:** pruebas de controles para asignaciones por caja, repetición por lote y validación visual de cantidades en T-09.
- [x] **T-06** `[RF-01, RF-02, RF-03, RF-05, RF-06, RF-07, RF-08]` Integrar la selección entre modo manual y modo por remito en el diálogo; precargar datos, construir la solicitud estructurada y mostrar errores de validación sin cerrar el formulario ni producir PDFs incompletos. Depende de T-01 a T-05. — Archivos: `src/ui/dialogs/dlg_creador_etiquetas.py`, `src/ui/dialogs/creador_etiquetas_componentes.py`.
  - **Verificación:** prueba de integración del diálogo para ambos modos, roles autorizados y rechazo de rol no autorizado, en T-09.

## Fase D · Pruebas Automatizadas

- [x] **T-07** `[RF-01, RF-04, RF-05, RF-08]` Añadir pruebas de dominio para acceso SoD, asignación parcial, varios lotes, suma por línea fuente, datos faltantes/fecha inválida, fecha pasada aceptada y ausencia de cambios en pedidos/stock. — Archivo nuevo: `tests/test_manual_label_traceability.py`.
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_manual_label_traceability.py -q -p no:cacheprovider`.
- [x] **T-08** `[RF-06, RF-07]` Añadir pruebas de payload QR, compatibilidad del escáner, salida A4/térmica y regresión del flujo manual sin lotes ni vencimientos. — Archivos: `tests/test_manual_label_traceability.py`, `tests/test_manual_labels.py`.
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_manual_label_traceability.py tests/test_manual_labels.py -q -p no:cacheprovider`.
- [x] **T-09** `[RF-02, RF-03, RF-05, RF-08]` Añadir pruebas de carga/parseo, error visible, presentación de líneas y asignación UI; cubrir que el flujo no invoque lógica de duplicados ni alta de productos y que cancelar/fallar el adjunto no genere etiquetas. — Archivos: `tests/test_remito_upload_resilience.py`, `tests/test_manual_label_traceability.py`.
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_remito_upload_resilience.py tests/test_manual_label_traceability.py -q -p no:cacheprovider`.

## Fase E · Refactorización Modular, Documentación y Cierre de Calidad

- [x] **T-10** `[RF-01..RF-08]` Revisar cohesión, composición y tamaño de los módulos cambiados; validar que ningún diálogo UI supere 300 líneas ni se introduzcan dependencias circulares. — Archivos: todos los módulos de producción indicados en el plan.
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src tests` y revisión de imports/estructura.
- [x] **T-11** `[RF-02, RF-03, RF-05, RF-06, RF-07]` Actualizar instrucciones de uso de ambos modos y generar los manuales de Operador y Administrador con los procedimientos existentes. — Archivos: `README.md`, `src/ui/help/catalog_entries.py`, `Documentacion/procedimientos/rol_operador.py`, `Documentacion/procedimientos/rol_administrador.py`, PDFs de ambos roles.
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q Documentacion`; verificar el contenido actualizado de los dos PDFs generados y del README/ayuda.
- [ ] **T-12** `[RF-01..RF-08]` Ejecutar las puertas de calidad y corregir cualquier regresión antes de cerrar. — Archivos: `src/`, `tests/`, `Documentacion/`.
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src tests`; `.\.venv\Scripts\python.exe -m compileall -q src tests Documentacion`; `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`.
- [ ] **T-13** `[RF-01..RF-08]` Ejecutar `sdd-verify` para comprobar trazabilidad 1:1 de RF, escenarios, código, pruebas, documentación, Constitución y CI; actualizar el estado de la spec a `Implemented` solo si todas las puertas pasan. — Archivos: `specs/features/021-etiquetado-remito-trazabilidad/spec.md`, `specs/features/README.md`.
  - **Verificación:** informe de `sdd-verify` sin discrepancias; estado `Implemented` reflejado en spec y catálogo.

## Trazabilidad

| Requisito / escenario | Tareas |
| :--- | :--- |
| `RF-01` / Escenario 7 (SoD) | T-06, T-07, T-09, T-12, T-13 |
| `RF-02` / Escenario 1 y 5 | T-04, T-06, T-09, T-11, T-12, T-13 |
| `RF-03` / Escenarios 1 y 2 | T-05, T-06, T-08, T-09, T-11, T-13 |
| `RF-04` / Escenarios 2 y 3 | T-01, T-05, T-07, T-13 |
| `RF-05` / Escenario 4 | T-01, T-05, T-06, T-07, T-09, T-11, T-13 |
| `RF-06` / Escenario 1 y compatibilidad QR | T-02, T-03, T-06, T-08, T-11, T-13 |
| `RF-07` / Escenario 6 | T-03, T-06, T-08, T-11, T-13 |
| `RF-08` / Escenario 7 | T-01, T-06, T-07, T-09, T-12, T-13 |

## Registro de Desviaciones o Notas de Implementación

- Sin desviaciones aprobadas. Si la implementación revela que el QR no puede contener toda la trazabilidad manteniendo legibilidad, detenerse y volver a especificación para acordar el comportamiento; no truncar lote ni vencimiento.
- **Puerta T-12 pendiente:** `ruff check src tests` y `compileall -q src tests Documentacion` pasan. La suite completa reporta 849 pasadas y 7 fallos no relacionados con esta feature: cinco pruebas de `test_auto_updater.py` fallan al ejecutar `git symbolic-ref HEAD refs/heads/master`; `test_rf04_qr_por_envio_parcial_y_etiqueta_manual` y `test_orders_db_indexes_migration` esperan la versión de esquema 10 mientras el código actual informa 11. No se alteraron esos módulos ni sus pruebas.
- **T-13 no ejecutada:** queda pendiente hasta completar la puerta T-12 sin fallos.

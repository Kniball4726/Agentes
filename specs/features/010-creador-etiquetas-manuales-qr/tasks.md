# Desglose de Tareas: 010 - Módulo Creador de Etiquetas Manuales con Contenido por Caja y QR Grande

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Completed`

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Motor de Generación de Etiquetas Manuales con QR Grande

- [x] **T-01** `[RF-01, RF-03, RF-04, RF-05, RF-06, RF-08]` Implementar `src/labels/manual_labels.py` (`SolicitudEtiquetaManual`, validación SoD `operador`/`administrador`, sanitización/escape, payload QR compatible con `dispatch_qr`, generador A4 2-por-hoja con QR `5.2 cm`, generador Térmica 100×150 mm con QR `4.8 cm`, auditoría `CREAR_ETIQUETA_MANUAL`) y exportar en `src/labels/__init__.py` — Archivo(s): `src/labels/manual_labels.py`, `src/labels/__init__.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_manual_labels.py -q -p no:cacheprovider`

## Fase B · Interfaz Flet Modular y Cableado por Rol SoD

- [x] **T-02** `[RF-02, RF-03, RF-05, RF-07]` Crear componentes y diálogo Flet `< 300` líneas con selector de cliente (autocompletado + libre), dirección opcional, número de remito con precarga rápida desde pedido existente, contador de bultos, campo de contenido por cada caja + botón **"Aplicar a todas"**, y emisión en A4 o Térmica 100×150 mm (con soporte de impresión directa al spooler + apertura protegida) — Archivo(s): `src/ui/dialogs/creador_etiquetas_componentes.py`, `src/ui/dialogs/dlg_creador_etiquetas.py`, `src/ui/dialogs/__init__.py`
  - **Verificación:** `< 300` líneas por archivo + pruebas UI en `tests/test_manual_labels.py`
- [x] **T-03** `[RF-01]` Cablear `mostrar_creador_etiquetas` en `DialogCoordinator` (`roles=("operador", "administrador")`), `InterfazFlet`, `protocols.py`, `sidebar_sections.py`, `command_registry.py` y `help/catalog_entries.py` — Archivo(s): `src/ui/controllers/dialog_coordinator.py`, `src/flet_gui.py`, `src/ui/protocols.py`, `src/ui/components/sidebar_sections.py`, `src/ui/commands/command_registry.py`, `src/ui/help/catalog_entries.py`
  - **Verificación:** Pruebas de visibilidad por rol SoD en `tests/test_manual_labels.py`

## Fase C · Pruebas Automatizadas, Refactorización Modular y Documentación SOP

- [x] **T-04** `[RF-01..RF-08]` Crear `tests/test_manual_labels.py` cubriendo los 5 escenarios (PDFs A4 y Térmica, QR compatible con `extraer_datos_qr_despacho`, SoD 4 roles bloqueados, visibilidad sidebar/paleta, validación/escape, aislamiento QA y flujo UI modal con "Aplicar a todas") — Archivo(s): `tests/test_manual_labels.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_manual_labels.py -v -p no:cacheprovider`
- [x] **T-05** Pase de refactorización modular (SRP, helpers cohesivos, diálogos `< 300` líneas, sin `try/except: pass` en backend)
  - **Verificación:** Conteo de líneas + `ruff check src tests`
- [x] **T-06** Actualizar `README.md`, `Documentacion/procedimientos/rol_operador.py`, `Documentacion/procedimientos/rol_administrador.py` y regenerar `Manual_Operador.pdf` y `Manual_Administrador.pdf`; verificar `compileall -q Documentacion`
  - **Verificación:** PDFs regenerados + `compileall -q Documentacion`
- [x] **T-07** Ejecutar puertas de CI (`ruff`, `compileall`, `pytest`) y auditoría `sdd-verify`, marcando Feature `010` como `Implemented` y actualizando `MEMORY.md`
  - **Verificación:** Matriz 1:1 completa + CI en verde

---

## Registro de Desviaciones o Notas de Implementación

- *(Sin desviaciones)*

# Desglose de Tareas: 004 - Ayuda Interactiva por Botón

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Completed` *(Pending | In Progress | Completed)*

---

## Fase A · Catálogo SoD y Motor Modo Inspector `?`

- [x] **T-01** `[RF-01, RF-02, RF-07]` Crear `src/ui/help/catalog_entries.py` y `src/ui/help/button_help_catalog.py` con `FichaAyudaBoton`, normalización, alias y fichas completas de todos los botones reales de los 6 roles, más `obtener_ficha_boton`, `listar_fichas_por_rol`, `obtener_tooltip_boton` y `resolver_accion_boton`.
- [x] **T-02** `[RF-03, RF-04]` Crear `src/ui/help/inspector_mode.py` y `src/ui/help/__init__.py` con estado `modo_ayuda_interactiva`, `alternar_modo_ayuda_interactiva`, `desactivar_modo_ayuda_interactiva`, `envolver_accion_con_ayuda` y `crear_boton_modo_ayuda_header`.

## Fase B · Diálogo Interactivo de Ayuda (`< 300` líneas)

- [x] **T-03** `[RF-05, RF-06]` Crear `src/ui/dialogs/dlg_ayuda_interactiva.py` (`198` líneas) y `src/ui/dialogs/ayuda_interactiva_views.py` (`124` líneas) con `mostrar_ficha_ayuda_boton` (*"Ejecutar ahora"*, *"Guía completa"*, *"Manual PDF"*) y `mostrar_centro_ayuda_interactiva` buscable por rol.

## Fase C · Integración en Header, Sidebars, Accesos Rápidos y Paleta F2

- [x] **T-04** `[RF-03, RF-04, RF-06, RF-07]` Integrar botón `?` en `src/ui/components/header.py` (desktop y móvil), envolver acciones y asignar tooltips en `sidebar.py`, `sidebar_horizontal.py`, `sidebar_quick_actions.py`, y agregar entradas en `sidebar_sections.py` y `src/ui/commands/command_registry.py`.

## Fase D · Pruebas Herméticas, Refactorización Modular, Docs y Cierre

- [x] **T-05** `[RF-01..RF-07]` Crear `tests/test_ayuda_interactiva_botones.py` cubriendo los 5 escenarios y la cobertura completa de todos los botones de los 6 roles, y actualizar las 3 aserciones de conteo fijo (`+1`) en `tests/test_flet_gui.py` y `tests/test_nuevas_funcionalidades.py`.
- [x] **T-06** Pase obligatorio de refactorización modular anti-monolito: extraídos constructores de vista a `src/ui/dialogs/ayuda_interactiva_views.py` (`124` líneas), reduciendo `dlg_ayuda_interactiva.py` de `292` a `198` líneas (`< 300`), manteniendo `button_help_catalog.py` (`104` líneas) e `inspector_mode.py` (`145` líneas).
- [x] **T-07** Actualizar `README.md`, `src/README.md` y `CHANGELOG.md`.
- [x] **T-08** Ejecutar puertas de CI (`ruff check src tests`, `compileall -q src tests`, suite completa `pytest tests/ -q -p no:cacheprovider`).
- [x] **T-09** Ejecutar **`sdd-verify`**, cerrar estados a `Implemented` / `Completed` en `spec.md`, `plan.md`, `tasks.md`, `specs/features/README.md` y `MEMORY.md`.

---

## Registro de Desviaciones o Notas de Implementación

- **Extracción modular (T-06):** Se separaron `catalog_entries.py` (datos puros del catálogo) y `ayuda_interactiva_views.py` (renderizado de tarjetas/fichas Flet) para mantener `dlg_ayuda_interactiva.py` en `198` líneas (`< 300`) y respetar SRP estricto.
- **Actualización de aserciones de conteo fijo:** Se actualizaron 3 conteos fijos de controles UI (+1 botón `"Ayuda Interactiva (Botones)"` en `test_flet_gui.py` y +1 botón `?` móvil en `test_nuevas_funcionalidades.py`), exactamente como se anticipó en `plan.md §4`.

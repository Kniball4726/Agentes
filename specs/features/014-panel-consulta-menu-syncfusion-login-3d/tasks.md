# Tasks · Feature 014 · Panel Consulta 2×2, Menú Syncfusion y Login 3D

- **Estado:** `Completed`
- **Plan:** [plan.md](./plan.md)

## Lista de Tareas

- [x] **T-01 (`RF-03`):** Crear `src/ui/components/sidebar_button_styles.py` y rediseñar `sidebar_sections.py`, `sidebar.py`, `sidebar_quick_actions.py` y `sidebar_horizontal.py` para los 6 roles con íconos semánticos, jerarquía Syncfusion (`Primary`, `ButtonGroup`, `Flat + Icon`, `Outline Danger`) y sin duplicados.
- [x] **T-02 (`RF-01`):** Habilitar lectura de `consulta` en `POLITICA_ROLES_DOCUMENTOS["fabrica"]` en `src/api/v1/documentos_acl.py` manteniendo bloqueos SoD.
- [x] **T-03 (`RF-02`):** Crear `src/ui/components/consulta_data_loader.py` y `src/ui/components/consulta_dashboard.py` (grilla 2×2 con buscador, filtro de fechas, ficha solo lectura y visor seguro de documentos) e integrarlos en `panels.py` y `flet_gui.py`.
- [x] **T-04 (`RF-04`):** Incorporar `assets/vendor/three.module.min.js` + `three.core.min.js` locales y `assets/js/warehouse_login_bg.js` (escena procedural de depósito adaptable a tema claro/oscuro), conectarlo en `assets/index.html`, `static_routes.py`, `auth_styles.py` y `shell_builder.py`.
- [x] **T-05 (Tests):** Actualizar pruebas existentes (`test_documentos_acl_sod.py`, `test_flet_gui.py`) y crear `tests/test_feature_014_consulta_menu_3d.py` cubriendo Consulta 2×2, menú Syncfusion y fondo 3D Login.
- [x] **T-06 (Refactor, Docs y CI):** Pase de refactorización modular, actualización de `README.md`, `MEMORY.md` y `Documentacion/Manual_Consulta.pdf`, verificación `ruff`, `compileall`, `pytest`, `tsc` y cierre SDD (`Implemented`).

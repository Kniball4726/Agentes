# Plan Técnico: 004 - Ayuda Interactiva por Botón

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed` *(Draft | Approved | In Progress | Completed)*
- **Fecha:** `2026-12-04`
- **ADRs relacionados:** `Ninguno (100% alineado con specs/constitution.md y arquitectura modular UI)`

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First):** Sin cambios en esquemas ni conexiones SQLite.
- [x] **Principio II (IAM / SoD / Seguridad):** El catálogo aplica filtrado fail-closed por rol (`roles_permitidos`); ningún rol ve fichas ni acciones fuera de su alcance SoD; "Ejecutar ahora" sigue invocando los callbacks reales protegidos por `exigir_roles(...)`.
- [x] **Principio III (Composición Pura):** Paquete cohesivo `src/ui/help/` (`button_help_catalog.py`, `inspector_mode.py`, `__init__.py`) + diálogo ligero `src/ui/dialogs/dlg_ayuda_interactiva.py` (`< 220` líneas). Cero ciclos con `src/core/` ni engrosamiento de `src/flet_gui.py`.
- [x] **Principio IV (Aislamiento Prod/QA):** 100% en memoria/UI; pruebas herméticas sin tocar `data/` ni `Descuentos/`.
- [x] **Principio V (Responsive / WCAG AA):** Modal con `ancho_adaptable`, botones táctiles en móvil y soporte modo claro/oscuro.
- [x] **Principio VI (Calidad y SOP):** Suite `tests/test_ayuda_interactiva_botones.py` cubriendo los 6 roles, los 5 escenarios y compatibilidad con `test_sdd_governance.py`.

---

## 2. Arquitectura y Módulos

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Catálogo Ayuda | `src/ui/help/button_help_catalog.py` | Nuevo | Dataclass `FichaAyudaBoton`, catálogo completo de los 6 roles, alias, normalización y consultas SoD (`RF-01`, `RF-02`, `RF-07`) |
| Motor Inspector `?` | `src/ui/help/inspector_mode.py` | Nuevo | Estado `modo_ayuda_interactiva`, alternador, wrapper `envolver_accion_con_ayuda` y botón `?` de header (`RF-03`, `RF-04`) |
| Paquete Ayuda | `src/ui/help/__init__.py` | Nuevo | Exportaciones públicas del subpaquete `src/ui/help` |
| Diálogo Interactivo | `src/ui/dialogs/dlg_ayuda_interactiva.py` | Nuevo | `mostrar_ficha_ayuda_boton` (con *"Ejecutar ahora"*) y `mostrar_centro_ayuda_interactiva` buscable, estrictamente `< 300` líneas (`RF-05`, `RF-06`) |
| Integración Header | `src/ui/components/header.py` | Modificar | Botón `?` en `_construir_encabezado_desktop` y `_construir_encabezado_movil` (`RF-03`) |
| Integración Menús | `src/ui/components/sidebar.py`, `sidebar_horizontal.py`, `sidebar_quick_actions.py`, `sidebar_sections.py` | Modificar | Envolver acciones con `envolver_accion_con_ayuda`, tooltips en menú y acceso `"Ayuda Interactiva (Botones)"` en *HERRAMIENTAS* (`RF-04`, `RF-06`, `RF-07`) |
| Paleta Comandos | `src/ui/commands/command_registry.py` | Modificar | Registrar `"Ayuda Interactiva por Botón"` y `"Modo Inspector de Ayuda (?)"` en `obtener_comandos_sistema` (`RF-03`, `RF-06`) |
| Documentación | `README.md`, `src/README.md` | Modificar | Documentar Modo Inspector `?` y Centro de Ayuda Interactiva por Botón |
| Pruebas | `tests/test_ayuda_interactiva_botones.py` | Nuevo | Cobertura 100% de botones de los 6 roles, SoD, Modo Inspector `?`, "Ejecutar ahora", búsqueda en Centro de Ayuda y tooltips (`RF-01..RF-07`) |

---

## 3. Notas de Diseño Clave

- **Soporte de callbacks con 0 o 1 parámetro:** En Flet algunos callbacks reciben `(_evento)` y otros no aceptan argumentos (ej. `lambda: ...` vs `def mostrar_x(self, _e=None)`). Se crea un helper seguro `_invocar_callback_ui(accion, evento)` usando `inspect.signature` / fallback limpio para no romper ningún botón existente.
- **Desactivación limpia en "Ejecutar ahora":** Al pulsar *"Ejecutar ahora"* desde la ficha, se cierra el diálogo (`page.pop_dialog()`), se llama `desactivar_modo_ayuda_interactiva(interfaz)` y se invoca la acción original directamente.
- **Sin duplicar lógica en `sidebar_quick_actions.py` ni `sidebar_horizontal.py`:** Se envuelve centralmente en `_crear_boton_rapido_sidebar` y `_crear_pildora_horizontal` + bucle de `MenuItemButton`.
- **Tolerancia a mocks parciales en tests heredados:** Si un test pasa un `interfaz` minimalista sin `modo_ayuda_interactiva`, `esta_modo_ayuda_activo(interfaz)` devuelve `False` por defecto sin lanzar `AttributeError`.

---

## 4. Riesgos y Plan de Rollback

- **Riesgo 1:** Romper algún test UI existente que comprueba la cantidad exacta de controles en `header.py` o `sidebar.py`. Mitigación: correr la suite completa (`701+` tests) y ajustar solo si algún test verifica índices fijos.
- **Riesgo 2:** Superar `300` líneas en `dlg_ayuda_interactiva.py`. Mitigación: mantener el diálogo en ~180–220 líneas (verificado automáticamente por `tests/test_sdd_governance.py`).
- **Rollback:** Revertir los archivos de `src/ui/help/`, `dlg_ayuda_interactiva.py` y los hooks ligeros en `header.py` / `sidebar*.py` sin tocar datos ni backend.

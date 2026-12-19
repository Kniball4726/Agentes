# Tareas de Implementación: 030 - Rol Dedicado Logística y Delegación Exclusiva de Asignación de Reparto

- **Spec:** [`spec.md`](spec.md)
- **Plan:** [`plan.md`](plan.md)
- **ADR:** [`../../adrs/ADR-0002-rol-logistica-delegacion-reparto.md`](../../adrs/ADR-0002-rol-logistica-delegacion-reparto.md)
- **Estado:** `Completed`

---

## Fase A · Gobernanza e IAM (`RF-01`)
- [x] **T-01** Crear `ADR-0002` y actualizar `specs/constitution.md` (8 roles oficiales).
- [x] **T-02** Agregar rol `logistica` en `src/auth/models.py`, migrar `AUTH_SCHEMA_VERSION = 5` en `src/auth/schema.py` y habilitarlo en `usuarios_form_builder.py` y `dlg_usuarios.py`.

## Fase B · Delegación SoD, Mapa, Notificaciones, ACL y Chatbot (`RF-02`..`RF-05`, `RF-07`)
- [x] **T-03** Delegar asignación/reasignación/desasignación exclusivamente a `logistica` en `src/orders/delivery_assignment_repo.py` y `src/api/v1/reparto.py` (dejando a `administrador` en supervisión de solo lectura y `403` ante mutaciones).
- [x] **T-04** Extender `delivery_notifications.py` para notificar por Chat Equipo a usuarios activos `logistica` y `administrador`.
- [x] **T-05** Habilitar `logistica` en `src/api/v1/clientes_mapa.py` (lectura, GPS en vivo de cadetes y edición/geocodificación de direcciones), `src/api/v1/despacho.py` + `fulfillment_repo.py` (consulta + demora logística), `src/api/v1/documentos_acl.py` (`Manual_Logistica.pdf` y 8 roles) y `src/chat/intent_registry.py`.

## Fase C · UI Web Flet (`RF-06`)
- [x] **T-06** Refactorizar `dlg_asignacion_reparto.py` (`272` líneas) y `reparto_admin_views.py` en vista reusable `construir_vista_asignacion_reparto` (operativa para `logistica`, solo lectura para `administrador`).
- [x] **T-07** Integrar el rol `logistica` en `dlg_mapa_clientes.py`, `dlg_envios_sin_entrega.py`, `historial_detalle.py`, `dialog_coordinator.py`, `document_viewer_service.py`, `sidebar_sections.py`, `sidebar_horizontal.py`, `sidebar_quick_actions.py`, `mobile_nav.py`, `panels.py`, `command_registry.py` y `catalog_entries.py`.

## Fase D · App Móvil Flutter y Documentación SOP (`RF-07`, `RF-08`)
- [x] **T-08** Bloquear el rol `logistica` en la App Móvil Flutter (`auth_user.dart`, `scanner_home_widgets.dart`, `scanner_home_screen.dart`, `reparto_controller_test.dart`).
- [x] **T-09** Crear `Documentacion/procedimientos/rol_logistica.py`, actualizar `rol_administrador.py`, `rol_cadete.py` y `runner.py`, y regenerar `Manual_Logistica.pdf`, `Manual_Administrador.pdf` y `Manual_Cadete.pdf`.

## Fase E · Pruebas, Refactor Modular y Verificación SDD (`RF-08`)
- [x] **T-10** Crear `tests/test_rol_logistica.py` cubriendo los 5 escenarios Given/When/Then y actualizar pruebas previas afectadas por la Opción B.
- [x] **T-11** Refactorización modular, actualizar `README.md` y `MEMORY.md` (`< 24 KB`), ejecutar puertas de CI (`ruff`, `compileall`, `tsc --noEmit`, `pytest` completo) y cerrar `sdd-verify`.

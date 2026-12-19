# Tareas de Implementación: 029 - Rol Dedicado Cadete, Separación de Despachador en Local y Geofencing Auditado

- **Spec:** [`spec.md`](spec.md)
- **Plan:** [`plan.md`](plan.md)
- **ADR:** [`../../adrs/ADR-0001-rol-cadete-separado-y-geofence.md`](../../adrs/ADR-0001-rol-cadete-separado-y-geofence.md)
- **Estado:** `Completed`

---

## Fase A · Gobernanza, IAM y Migraciones SQLite (`RF-01`, `RF-05`, `RF-07`)
- [x] **T-01** Crear `ADR-0001` y actualizar `specs/constitution.md` (7 roles oficiales).
- [x] **T-02** Agregar rol `cadete` en `src/auth/models.py`, migrar `AUTH_SCHEMA_VERSION = 4` en `src/auth/schema.py` y habilitarlo en `src/ui/dialogs/usuarios_form_builder.py` y `src/ui/dialogs/dlg_usuarios.py`.
- [x] **T-03** Definir constantes `LOGISTICAS_CADETE` y `LOGISTICAS_LOCAL_DESPACHADOR` en `src/orders/models.py` y migrar `ORDERS_SCHEMA_VERSION = 14` en `src/orders/schema.py` con columnas de geofencing/excepción en `pedido_asignaciones_reparto`.
- [x] **T-04** Incorporar `radio_entrega_metros` (`200 m`, rango `50–1000 m`) en `src/integrations/maps_config_store.py`, `src/api/schemas.py`, `src/api/v1/clientes_mapa.py` y `src/ui/dialogs/mapa_clientes_modales.py`.

## Fase B · Lógica de Geofencing, SoD Logístico y API v1 (`RF-02`, `RF-03`, `RF-04`, `RF-07`)
- [x] **T-05** Crear `src/orders/delivery_geofence.py` (cálculo Haversine en metros, evaluación de radio y validación estricta de excepción auditada).
- [x] **T-06** Actualizar `src/orders/delivery_helpers.py`, `src/orders/delivery_assignment_repo.py` y `src/orders/delivery_notifications.py` para restringir asignaciones a `Domicilio`/`Transporte`, validar geofence server-side al entregar y destacar alertas de excepción en campanita + Chat Equipo.
- [x] **T-07** Actualizar `src/api/schemas_reparto.py` y `src/api/v1/reparto.py` para exigir rol `cadete`, autorizar `X-Doc-Token` en rutas de mapa cadete y devolver `radio_entrega_metros` + campos de geofence.
- [x] **T-08** Blindar `src/orders/dispatch_repo.py`, `src/api/v1/despacho.py` y `src/ui/dialogs/dlg_modulo_despacho.py` para que `despachador` opere solo logísticas locales (`403` + auditoría si intenta operar `Domicilio`/`Transporte`).
- [x] **T-09** Actualizar `src/api/v1/clientes_mapa.py` (acceso de `cadete` filtrado únicamente a sus paradas asignadas + `es_cadete` + `radio_entrega_metros`), `src/api/v1/documentos_acl.py` (`Manual_Cadete.pdf` y 7 roles) y `src/chat/intent_registry.py` (rol `cadete`).

## Fase C · UI Web Flet y Mapa Web HTTPS (`RF-06`, `RF-08`)
- [x] **T-10** Actualizar `src/ui/dialogs/dlg_asignacion_reparto.py` y `reparto_admin_views.py` para listar solo usuarios `cadete` activos y solo pedidos `Domicilio`/`Transporte`.
- [x] **T-11** Crear `src/ui/dialogs/dlg_mis_entregas_cadete.py` (`214` líneas) + `reparto_cadete_views.py` (`108` líneas) e integrar el rol `cadete` en `sidebar_sections.py`, `sidebar_horizontal.py`, `sidebar_quick_actions.py`, `mobile_nav.py`, `panels.py`, `command_registry.py`, `catalog_entries.py`, `document_viewer_service.py` y `flet_gui.py`.
- [x] **T-12** Implementar modo cadete con GPS en vivo y geofencing auditado en Mapa Web HTTPS (`assets/js/clientes_mapa_geofence.js`, `assets/js/clientes_mapa.js`, `assets/css/clientes_mapa.css`, `assets/types/clientes_mapa.d.ts`, `src/server_app/maps_routes.py`) y verificar `tsc --noEmit`.

## Fase D · App Móvil Flutter (`RF-06`, `RF-09`)
- [x] **T-13** Migrar acceso *Reparto y Entregas* a rol `cadete` en `auth_user.dart` / `scanner_home_screen.dart` y actualizar modelos, API, controlador, tracking GPS y pantallas/tarjetas (`reparto_models.dart`, `api_reparto_extension.dart`, `reparto_controller.dart`, `reparto_location_service.dart`, `reparto_stop_card.dart`, `reparto_map_screen.dart`, `reparto_home_screen.dart`, `test/reparto_controller_test.dart`) con geofencing en vivo y excepción auditada offline.

## Fase E · Pruebas, Manuales SOP, Refactor Modular y Verificación SDD (`RF-10`)
- [x] **T-14** Crear `tests/test_rol_cadete_geofence.py` cubriendo los 6 escenarios Given/When/Then y actualizar tests existentes afectados por la separación `cadete` vs. `despachador`.
- [x] **T-15** Crear `Documentacion/procedimientos/rol_cadete.py`, actualizar `rol_despachador.py`, `rol_administrador.py` y `runner.py`, y regenerar PDFs oficiales (`Manual_Cadete.pdf`, `Manual_Despachador.pdf`, `Manual_Administrador.pdf`).
- [x] **T-16** Pase dedicado de refactorización modular (SRP, `< 300` líneas en diálogos Flet), actualizar `README.md` y compactar/actualizar `MEMORY.md` respetando presupuesto `< 24 KB`.
- [x] **T-17** Ejecutar puertas de CI (`ruff`, `compileall`, `tsc --noEmit`, `pytest` completo: `931 passed, 23 subtests passed`) y cerrar `sdd-verify` marcando la feature `Implemented`.

# Plan Técnico: 030 - Rol Dedicado Logística y Delegación Exclusiva de Asignación de Reparto

- **Spec:** [`spec.md`](spec.md)
- **ADR:** [`../../adrs/ADR-0002-rol-logistica-delegacion-reparto.md`](../../adrs/ADR-0002-rol-logistica-delegacion-reparto.md)
- **Estado:** `Completed`
- **Fecha:** `2026-12-18`

---

## 1. Validación contra `specs/constitution.md`

| Principio | Cumplimiento |
| :--- | :--- |
| **I · SQLite-First y Migraciones** | `AUTH_SCHEMA_VERSION = 5` agrega `'logistica'` al `CHECK` de `users` de forma idempotente sin alterar datos. Sin cambios de esquema requeridos en `pedidos.sqlite3` ni `productos.sqlite3`. |
| **II · IAM / SoD y Seguridad** | Enmienda formalizada en `ADR-0002` (8 roles). Mutación de asignaciones exclusiva de `logistica`; `administrador` en supervisión de solo lectura (`403` + auditoría si intenta mutar). |
| **III · Arquitectura Modular** | Reutilización limpia de `dlg_asignacion_reparto.py` (`< 300` líneas) soportando `modo_dialogo` y `solo_lectura` para distinguir la consola operativa de `logistica` de la vista supervisión de `administrador`. |
| **IV · Aislamiento Prod vs. QA** | Todas las pruebas y configuraciones operan en `tmp_path` respetando `STOCKAGENT_ENV`. |
| **V · Móvil y Web** | `logistica` bloqueado en App Móvil Flutter (`isBlockedFromMobileTerminal`); experiencia Web Flet dedicada + Mapa Web HTTPS con GPS en vivo y edición de direcciones. |
| **VI · CI y SOP** | Pruebas integrales + actualización de tests impactados, `Manual_Logistica.pdf`, `Manual_Administrador.pdf`, `Manual_Cadete.pdf`, `README.md` y `MEMORY.md`. |

---

## 2. Diseño por Capa

### 2.1 IAM y Migración SQLite (`RF-01`)
1. `src/auth/models.py`: agregar `"logistica"` a `UserRole` y `USER_ROLES`.
2. `src/auth/schema.py`: subir `AUTH_SCHEMA_VERSION = 5`, actualizar `migrar_esquema()` y `_crear_tablas_base()` para incluir `'logistica'` y agregar `MigrationStep(5, ...)`.
3. `src/ui/dialogs/usuarios_form_builder.py` y `src/ui/dialogs/dlg_usuarios.py`: incluir `"logistica"` en `roles_creables` / `roles_asignables` para `master` y `administrador`.

### 2.2 Backend, Reparto, Despacho, Mapa, Notificaciones, ACL y Chatbot (`RF-02`..`RF-05`, `RF-07`)
1. `src/api/v1/reparto.py`:
   - `_require_logistica = _require_reparto_roles("logistica")` -> exclusivo para `POST /asignaciones` y `DELETE /asignaciones/{pedido_id}`.
   - `_require_supervision_reparto = _require_reparto_roles("logistica", "administrador")` -> lectura en `GET /cadetes` y `GET /asignaciones`.
   - `_require_ubicaciones_reparto` -> lectura de GPS en vivo (`GET /ubicaciones`) para `("logistica", "administrador")` vía sesión API o `X-Doc-Token` de `mapa-clientes`.
2. `src/orders/delivery_assignment_repo.py`: validar `rol_asignador == "logistica"` (si `rol_asignador` se provee explícitamente y no es `"logistica"`, lanzar `PermissionError` + auditoría `REPARTO_ACCESO_DENEGADO` también a nivel de dominio en `asignar_pedidos_a_cadete` y `desasignar_pedido_reparto`).
3. `src/orders/delivery_notifications.py`: al despachar avisos por Chat Equipo, incluir tanto cuentas activas con rol `"logistica"` como `"administrador"` (conservando la campanita para `administrador`).
4. `src/api/v1/clientes_mapa.py`:
   - `ROLES_LECTURA_MAPA = ("administrador", "logistica", "operador", "despachador", "cadete", "consulta")`.
   - `ROLES_ESCRITURA_MAPA = ("administrador", "logistica", "operador")` (edición de direcciones, coordenadas manuales y geocodificación).
   - `puede_ver_cadetes = rol in ("administrador", "logistica")`.
5. `src/api/v1/despacho.py` y `src/orders/fulfillment_repo.py`:
   - Permitir a `"logistica"` solo lectura en `GET /pedidos`, `GET /estancados`, `GET /pedidos/{id}/eventos`, `GET /pedidos/{id}/envios`, `GET /envios/sin-entrega`, `GET /pedidos/{nota_pedido}`.
   - Habilitar `"logistica"` en `POST /envios/{envio_id}/demora` (`registrar_demora_logistica` para `administrador`, `logistica`, `despachador`).
   - Mantener bloqueado (`403`) a `"logistica"` en `/escanear`, `/escanear-lote`, `/envios/{id}/estado`, `/devolucion`, `/rma-inspeccion`, `/backorders/asignar-fifo`, `/lineas/{id}/cancelar` y endpoints de stock/productos/escáner.
6. `src/api/v1/documentos_acl.py`:
   - Sumar `"logistica"` a `ROLES_OFICIALES` y `"manual_logistica.pdf": "logistica"` a `MANUALES_POR_ROL`.
   - Permitir `pedidos_archivos` (consulta de remitos) e `informes_operativos` si corresponde; bloquear `catalogo_maestro_excel`, `stock_fisico`, `fabrica`, `manual_master` y `documentacion_comercial`.
7. `src/chat/intent_registry.py`: agregar `"logistica"` a `TODOS_LOS_ROLES` con intenciones `pedidos`, `estancados`, `chat_equipo`, `escalar_humano`, `ayuda_procedimiento`, `ayuda`, `saludo`, `limpiar`.

### 2.3 UI Web Flet (`RF-06`)
1. `src/ui/dialogs/dlg_asignacion_reparto.py` (`< 300` líneas) y `reparto_admin_views.py`:
   - Extraer `construir_vista_asignacion_reparto(interfaz, *, modo_dialogo: bool = False)` para montar en dashboard principal de `logistica` y en diálogo modal.
   - Si `rol == "logistica"`: modo operativo completo (asignar, reasignar, desasignar).
   - Si `rol == "administrador"`: modo **supervisión solo lectura** (sin selección, sin botón "Asignar" ni botón "Desasignar", con banner claro indicando que la asignación corresponde a `logistica`).
2. `src/ui/dialogs/dlg_mapa_clientes.py`, `dlg_envios_sin_entrega.py`, `dlg_historial_pedidos.py` (o su guardia de roles), `dialog_coordinator.py`, `document_viewer_service.py`: habilitar `"logistica"` donde corresponda (edición en mapa, consulta + demora en envíos sin entrega, solo lectura en historial, `Manual_Logistica.pdf`).
3. `src/ui/components/{sidebar_sections,sidebar_horizontal,sidebar_quick_actions,mobile_nav,panels}.py`, `command_registry.py`, `catalog_entries.py`:
   - Menú minimalista `logistica`: sección **LOGÍSTICA Y REPARTO** (`Asignar Reparto`, `Mapa de Clientes`, `Envíos sin entrega`, `Historial de Pedidos`) + **HERRAMIENTAS** (`Preferencias de Interfaz`, `Chat Interno`, `Ayuda Interactiva (Botones)`, `Manual de Uso`, `Búsqueda Rápida (F2)`).
   - Dashboard principal de `logistica`: monta directamente `construir_vista_asignacion_reparto(interfaz, modo_dialogo=False)`.

### 2.4 App Móvil Flutter y Documentación SOP (`RF-07`, `RF-08`)
1. `stockagent_mobile/lib/models/auth_user.dart`: agregar `isLogistica` e incluir `'logistica'` en `isBlockedFromMobileTerminal` (`const {'master', 'logistica'}.contains(normalizedRole)`), actualizando mensaje en `scanner_home_widgets.dart` si menciona solo Master.
2. Crear `Documentacion/procedimientos/rol_logistica.py`, actualizar `rol_administrador.py`, `rol_cadete.py` y `runner.py`, y regenerar `Manual_Logistica.pdf`, `Manual_Administrador.pdf` y `Manual_Cadete.pdf`.
3. Crear `tests/test_rol_logistica.py`, actualizar tests de `028`/`029` afectados por la Opción B, refactorizar modularmente, actualizar `README.md` y `MEMORY.md`, y ejecutar CI completo.

# Plan Técnico: 029 - Rol Dedicado Cadete, Separación de Despachador en Local y Geofencing Auditado

- **Spec:** [`spec.md`](spec.md)
- **ADR:** [`../../adrs/ADR-0001-rol-cadete-separado-y-geofence.md`](../../adrs/ADR-0001-rol-cadete-separado-y-geofence.md)
- **Estado:** `Completed`
- **Fecha:** `2026-12-18`

---

## 1. Validación contra `specs/constitution.md`

| Principio | Cumplimiento en este plan |
| :--- | :--- |
| **I · SQLite-First y Migraciones** | `AUTH_SCHEMA_VERSION = 4` (agrega `'cadete'` al `CHECK` de `users` sin perder cuentas) y `ORDERS_SCHEMA_VERSION = 14` (columnas de geofencing y excepción en `pedido_asignaciones_reparto`). Todas las consultas usan `sqlite_connection`. |
| **II · IAM / SoD y Seguridad** | Enmienda constitucional documentada en `ADR-0001` (7 roles). Validación server-side estricta: `administrador` asigna solo `Domicilio`/`Transporte` a `cadete` activo; `despachador` bloqueado (`403` + auditoría) sobre `Domicilio`/`Transporte`; `cadete` solo accede a sus pedidos asignados. Token efímero por header `X-Doc-Token` en mapa web. |
| **III · Arquitectura Modular** | Separación SRP: nuevo módulo puro `src/orders/delivery_geofence.py`, nuevo diálogo `src/ui/dialogs/dlg_mis_entregas_cadete.py` (`< 300` líneas), nueva capa JS `assets/js/clientes_mapa_geofence.js` (DOM `textContent` anti-XSS). |
| **IV · Aislamiento Prod vs. QA** | `maps_config.json`, SQLite y notificaciones se resuelven vía `src/core/environment.py` y `src/paths.py`. |
| **V · Móvil y PWA/Web** | Paridad completa Web HTTPS (`navigator.geolocation.watchPosition`) y Flutter (`geolocator` + cola FIFO offline por `username` preservando coordenadas, precisión y motivo de excepción). |
| **VI · CI y Documentación SOP** | Pruebas integrales + actualización de tests impactados, `Manual_Cadete.pdf`, `Manual_Despachador.pdf`, `Manual_Administrador.pdf`, `README.md` y `MEMORY.md`. |

---

## 2. Arquitectura y Cambios por Capa

### 2.1 IAM y Esquemas SQLite (`RF-01`, `RF-05`, `RF-07`)
1. `src/auth/models.py`: agregar `"cadete"` a `UserRole` y `USER_ROLES`.
2. `src/auth/schema.py`: subir `AUTH_SCHEMA_VERSION = 4`, actualizar `migrar_esquema()` y `_crear_tablas_base()` para incluir `'cadete'` en `CHECK (role IN (...))`, y agregar `MigrationStep(4, ...)`.
3. `src/ui/dialogs/usuarios_form_builder.py`: incorporar `"cadete"` a los roles creables por `master` y `administrador`.
4. `src/orders/models.py`: exportar `LOGISTICAS_CADETE = ("Domicilio", "Transporte")` y `LOGISTICAS_LOCAL_DESPACHADOR = ("Centro de distribución", "Comisionista", "Mabel", "Canje")`.
5. `src/orders/schema.py`: subir `ORDERS_SCHEMA_VERSION = 14` con paso idempotente que agrega a `pedido_asignaciones_reparto`:
   - `entrega_lat REAL`
   - `entrega_lng REAL`
   - `entrega_accuracy_m REAL`
   - `entrega_distancia_m REAL`
   - `entrega_geofence_estado TEXT NOT NULL DEFAULT ''`
   - `entrega_excepcion_motivo TEXT NOT NULL DEFAULT ''`
6. `src/integrations/maps_config_store.py`: agregar `radio_entrega_metros: int = 200` (constantes `DEFAULT_RADIO_ENTREGA_METROS = 200`, `MIN_RADIO_ENTREGA_METROS = 50`, `MAX_RADIO_ENTREGA_METROS = 1000`), persistido en `maps_config.json`, expuesto en `src/api/schemas.py`, `src/api/v1/clientes_mapa.py` y `src/ui/dialogs/mapa_clientes_modales.py`.

### 2.2 Dominio de Reparto, Geofencing y SoD de Despacho (`RF-02`, `RF-03`, `RF-04`, `RF-07`)
1. **Nuevo módulo puro `src/orders/delivery_geofence.py`:**
   - `evaluar_geofence_entrega(cliente_lat, cliente_lng, entrega_lat, entrega_lng, radio_metros, forzar_excepcion, motivo_excepcion)` -> `ResultadoGeofence`.
   - Calcula distancia exacta en metros usando `haversine_km * 1000.0`.
   - Estados canónicos: `"dentro_radio"`, `"fuera_de_radio"`, `"sin_coordenadas_cliente"`, `"sin_gps"`.
   - Si no es `"dentro_radio"`, exige `forzar_excepcion=True` y `len(motivo.strip()) >= 5`; caso contrario lanza `OrderStoreError` con mensaje accionable.
2. **`src/orders/delivery_helpers.py` y `src/orders/delivery_assignment_repo.py`:**
   - `asignar_pedidos_a_cadete`: validar que `pedido.logistica` pertenezca a `LOGISTICAS_CADETE`; si no, incluir en `rechazados` con motivo claro y no asignar.
   - `cerrar_entrega_reparto`: recibir coordenadas de entrega, precisión, `forzar_excepcion`, `motivo_excepcion` y `radio_entrega_metros`; evaluar `delivery_geofence.evaluar_geofence_entrega`; persistir columnas de geofence; registrar evento `REPARTO_ENTREGADO` o `ENTREGA_FUERA_DE_RADIO` en `pedido_eventos` y `logs_auditoria`.
   - Exponer `logistica` y metadatos de geofence en `row_a_item_asignacion` y `src/api/schemas_reparto.py`.
3. **`src/orders/delivery_notifications.py`:**
   - Resaltar en la notificación al administrador (campanita + Chat Equipo) cuando la entrega se cierra por excepción auditada (`⚠️ EXCEPCIÓN GEOFENCE`, estado, distancia real en metros y motivo).
4. **`src/api/v1/reparto.py`:**
   - Cambiar dependencia operativa de `"despachador"` a `"cadete"`.
   - Permitir autenticación con `X-Doc-Token` (`recurso="mapa-clientes"`) para `cadete` en `GET /mis-asignaciones`, `POST /pedidos/{id}/entregar`, `POST /ubicacion` y `POST /ubicacion/detener`, habilitando el Mapa Web HTTPS sin re-login.
   - `GET /cadetes` y `POST /asignaciones`: validar estrictamente `role == "cadete"` y `active == True`.
   - Retornar `radio_entrega_metros` en `MisAsignacionesResponse`.
5. **`src/orders/dispatch_repo.py` y `src/api/v1/despacho.py`:**
   - `validar_logistica_para_despachador(logistica)`: si `rol == "despachador"` y `logistica in LOGISTICAS_CADETE`, bloquear con `PermissionError` / HTTP `403` y registrar `ACCESO_DESPACHO_DENEGADO` en `logs_auditoria`.
   - En `GET /api/v1/despacho/pedidos`, `POST /escanear`, `POST /escanear-lote`, `POST /envios/{id}/estado`, `POST /envios/{id}/demora` y `dlg_modulo_despacho.py`: filtrar cola del `despachador` a `LOGISTICAS_LOCAL_DESPACHADOR` y bloquear acciones sobre `Domicilio`/`Transporte`.
6. **`src/api/v1/clientes_mapa.py`, `src/api/v1/documentos_acl.py` y `src/chat/intent_registry.py`:**
   - `clientes_mapa.py`: permitir lectura a `"cadete"` en `/mapa` y `/{cliente_id}/ruta`, filtrando estrictamente a los clientes de pedidos activamente asignados al propio `cadete` (`pendiente_aceptacion` / `aceptado`) y exponiendo `es_cadete=True` y `radio_entrega_metros`.
   - `documentos_acl.py`: sumar `"cadete"` a `ROLES_OFICIALES` y `"manual_cadete.pdf": "cadete"` a `MANUALES_POR_ROL` (manteniendo bloqueados informes/catálogo/pedidos para `cadete`).
   - `intent_registry.py`: agregar `"cadete"` a `TODOS_LOS_ROLES` con intenciones seguras (`chat_equipo`, `escalar_humano`, `ayuda_procedimiento`, `ayuda`, `saludo`, `limpiar`).

### 2.3 Superficie Web (Flet + Mapa Web HTTPS) (`RF-06`, `RF-08`)
1. `src/ui/dialogs/dlg_asignacion_reparto.py` + `reparto_admin_views.py`: listar solo usuarios activos con rol `"cadete"` y solo pedidos con `logistica in LOGISTICAS_CADETE`.
2. **Nuevo panel/diálogo modular `src/ui/dialogs/dlg_mis_entregas_cadete.py` (`< 300` líneas):**
   - Muestra al `cadete` únicamente sus pedidos `pendiente_aceptacion` y `aceptado`, con aceptación rápida por QR/remito o selección y botón destacado para abrir el **Mapa de Reparto** (`/mapa-clientes` con GPS y geofencing en vivo).
3. `src/ui/components/{sidebar_sections,sidebar_horizontal,sidebar_quick_actions,mobile_nav,panels}.py`, `src/ui/commands/command_registry.py`, `src/ui/help/catalog_entries.py`, `src/flet_gui.py`, `src/ui/dialogs/dlg_manual.py`:
   - Menú y dashboard minimalistas exclusivos de `cadete` (*Mis Entregas*, *Mapa de Reparto*, *Chat Interno*, *Ayuda Interactiva*, *Manual de Uso*, *Salir*).
4. **Mapa Web HTTPS (`src/server_app/maps_routes.py`, `assets/js/clientes_mapa_geofence.js`, `assets/js/clientes_mapa.js`, `assets/css/clientes_mapa.css`, `assets/types/clientes_mapa.d.ts`):**
   - Cuando `es_cadete === true`: adapta cabecera/barra lateral a **"Mis Paradas de Reparto"**, consulta `/api/v1/reparto/mis-asignaciones` con `X-Doc-Token`, inicia `navigator.geolocation.watchPosition` (HTTPS), envía pulso GPS al servidor mientras haya paradas aceptadas, calcula distancia en vivo en metros a cada cliente, habilita **Registrar Entrega** automáticamente cuando `dist <= radio_entrega_metros`, y muestra modal **"Registrar con excepción"** (motivo obligatorio `>= 5` chars) cuando está fuera de radio / sin GPS / sin coordenadas.

### 2.4 App Móvil Flutter (`stockagent_mobile/`) (`RF-06`, `RF-09`)
1. `scanner_home_screen.dart`: mostrar *Reparto y Entregas* exclusivamente para `role == 'cadete'`, manteniendo *Despacho QR* para roles de muelle local (`despachador`, `operador`, `administrador`).
2. `reparto_models.dart`: agregar `logistica`, `radioEntregaMetros` en `MisAsignacionesData`, y campos de geofence/excepción en `RepartoOfflineJob` y `EntregaRepartoResultado`.
3. `api_reparto_extension.dart` y `reparto_controller.dart`:
   - Almacenar posición GPS en vivo (`currentLat`, `currentLng`, `currentAccuracyM`), calcular distancia Haversine en metros a cada parada y enviar `lat`, `lng`, `accuracy_m`, `forzar_excepcion`, `motivo_excepcion` tanto en línea como en la cola FIFO offline.
4. `reparto_location_service.dart`, `reparto_stop_card.dart`, `reparto_map_screen.dart`, `reparto_home_screen.dart`:
   - Exponer callback de posición actual al controlador; habilitar botón primario **Registrar Entrega** automáticamente al entrar en el radio y ofrecer **"Registrar con excepción"** con diálogo de motivo obligatorio (`>= 5` chars) cuando esté fuera de radio / sin GPS / sin coordenadas.

### 2.5 Manuales SOP y Pruebas (`RF-10`)
- Crear `Documentacion/procedimientos/rol_cadete.py`, actualizar `rol_despachador.py`, `rol_administrador.py` y `runner.py`, y regenerar `Manual_Cadete.pdf`, `Manual_Despachador.pdf` y `Manual_Administrador.pdf`.
- Crear `tests/test_rol_cadete_geofence.py` y actualizar pruebas previas de 6 roles / Feature `028` / `despachador`.

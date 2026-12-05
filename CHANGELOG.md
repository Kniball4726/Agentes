# Changelog - StockAgent

Todas las modificaciones notables de este proyecto se documentan en este archivo.

## [2.0.6] - 2026-12-04

### 📋 Adopción de Spec-Driven Development (SDD) y Gobernanza CI
- **Estructura SDD Nativa:** Incorporación de `AGENTS.md`, `MEMORY.md` (memoria viva siempre activa), `specs/constitution.md`, plantillas (`spec`, `plan`, `tasks`, `ADR`), reglas en `.agents/rules/` y skills de 5 fases en `.agents/skills/sdd-*`.
- **Guardrails Automatizados (`tests/test_sdd_governance.py`):** Verificación en CI del límite modular `< 300` líneas en todos los diálogos `src/ui/dialogs/dlg_*.py`, presupuesto `< 24 KB` de `AGENTS.md + MEMORY.md`, salud de specs `Implemented` y enlaces relativos SDD.

### 🛡️ Seguridad Forense y Segregación de Funciones (Features 001, 002 y 003)
- **Feature `001` — Exportación Filtrada de Auditoría Forense (Exclusivo Master):**
  - Extensión de `AuditRepository.listar_auditoria` con rango de fechas (`fecha_desde`/`fecha_hasta`), formateadores puros CSV (UTF-8 BOM + sanitización anti-fórmulas) y JSON (metadatos + `sha256_eventos`) en `src/orders/audit_formatters.py` y `src/orders/audit_exporter.py`.
  - Nuevo endpoint `GET /api/v1/auditoria/exportar` bajo `require_roles("master")` con `Cache-Control: no-store`, trazabilidad automática `EXPORTAR_AUDITORIA` y controles `Desde`/`Hasta` + botones CSV/JSON en la consola Master (`src/ui/dialogs/auditoria_export_actions.py`), manteniendo `analytics_auditoria_notif.py` en `258` líneas (`< 300`).
- **Feature `002` — Control Granular ACL (SoD) y Aislamiento Prod/QA en Documentos:**
  - Motor centralizado `src/api/v1/documentos_acl.py` integrado en `src/api/v1/documentos.py` y `src/server_app/protected_docs_routes.py`: `master` restringido a `Documentacion/`, `Manual_Master.pdf` exclusivo de `master`, `Productos.xlsx` exclusivo de `administrador`, bloqueo explícito de `auditoria_exports/`, cabecera `X-Content-Type-Options: nosniff` y confinamiento estricto por ambiente activo (`data/` vs. `data_qa/`).
  - Refresco inmediato del rol vigente en SQLite al validar tokens efímeros `?dt=` (`src/api/tokens.py`).
- **Feature `003` — Auditoría Forense Persistente de Denegaciones Documentales:**
  - Cada rechazo `403 Forbidden` de la política documental persiste el evento `ACCESO_DOCUMENTO_DENEGADO` en `logs_auditoria` vía `AuditRecorderProtocol` y `resolver_order_store_opcional` (fail-closed ante errores de BD), exportable directamente por `master` mediante la Feature `001`.
- **Feature `004` — Ayuda Interactiva por Botón (Modo Inspector `?` + Centro de Ayuda SoD + Tooltips):**
  - Catálogo completo por rol en `src/ui/help/` (`catalog_entries.py`, `button_help_catalog.py`, `inspector_mode.py`) con botón `?` en encabezado (desktop/móvil) que intercepta clics del menú y accesos rápidos para mostrar pasos numerados, reglas SoD y botón **"Ejecutar ahora"**, más Centro de Ayuda buscable (`dlg_ayuda_interactiva.py` en `198` líneas + `ayuda_interactiva_views.py`).
- **Documentación SOP:** Actualización de `Documentacion/procedimientos/rol_master.py`, `Manual_Master.pdf`, `README.md` y `src/README.md`.

### 🧪 Optimización y Hermetismo de Pruebas
- Aceleración segura de PBKDF2 en `tests/conftest.py` (`~30%` menos tiempo total de suite) con marcador opt-out `@pytest.mark.real_pbkdf2` y verificación explícita de las `600,000` iteraciones de producción en `tests/test_security_hardening.py`.
- Hermetización de `tests/test_documentos_visor.py` (sin tocar `data/informes/` real) y corrección de deprecación `asyncio.iscoroutinefunction` -> `inspect.iscoroutinefunction`.

## [2.0.5] - 2026-11-30

### 🎨 Modularización de la Interfaz de Usuario (Meta < 300 líneas)
- **100% de Diálogos Refactorizados:** Todos los diálogos modales en `src/ui/dialogs/` ahora se encuentran estrictamente por debajo de las 300 líneas de código, desacoplando la lógica de negocio, maquetación de tarjetas y constructores de formularios:
  - `dlg_cierre_full_plan.py` (288 líneas): Delegado en `cierre_full_views.py` (`resolver_nota_unica_full`, `construir_controles_cierre_full`, `poblar_items_cierre_full`).
  - `dlg_movimientos_rapidos.py` (296 líneas): Delegado en `movimientos_rapidos_cards.py` (`construir_campos_formulario_movimiento`, `construir_dialogo_movimiento_rapido`).
  - `dlg_control_ingreso_fabrica.py` (292 líneas): Delegado en `control_ingreso_fabrica_views.py`.
  - `dlg_modulo_despacho.py` (284 líneas): Delegado en `despacho_vista_builder.py`.
  - `dlg_inventario_vivo.py` (283 líneas): Componentes auxiliares extraídos.
  - `dlg_ingreso_fabrica.py` (274 líneas): Delegado en `ingreso_fabrica_views.py`.
  - `dlg_usuarios.py` (267 líneas): Delegado en `usuarios_form_builder.py`.
  - `dlg_heatmap.py` (260 líneas): Delegado en `heatmap_tabs_views.py`.
  - `dlg_email.py` (190 líneas): Delegado en `email_composer_views.py`.
  - `dlg_cierres_admin.py` (125 líneas): Delegado en `cierres_admin_cards.py`.
- **Compatibilidad de Interfaces:** Preservación de aliases y contratos `__all__` en cada módulo para retrocompatibilidad total.

### 🗄️ Base de Datos y Optimización de Consultas (SQLite v4)
- **Migración v4 (`ORDERS_SCHEMA_VERSION = 4`):** Migración idempotente del motor de órdenes en `src/orders/schema.py`.
- **Índices Compuestos y Parciales:**
  - `idx_pedidos_despacho_compuesto`: Optimiza búsquedas concurrentes por `estado` y `estado_despacho`.
  - `idx_pedidos_pendientes_cierre`: Índice parcial (`WHERE cierre_id IS NULL AND estado = 'descontado'`) para acelerar cierres de jornada sin escanear históricos.
  - `idx_pedidos_despacho_fecha`, `idx_pedidos_armador`, `idx_logs_auditoria_accion`, `idx_cierres_jornada_created`.

### 📱 Sincronización Móvil Flutter (`stockagent_mobile`)
- **Modelos de Datos:**
  - Actualización de `OrderDispatch` con campos `numeroGuia`, `canal`, `cierreId`, `cierreMercadoId`, getters booleanos `hasGuia`, `hasCanal`, `isCerrado` y método `copyWith`.
- **Experiencia de Usuario en Depósito:**
  - Visualización del canal de venta en tarjetas de pedidos y número de guía logística en la hoja modal de remitos.
- **Versionado:** Bump a `v2.0.5+8` en `pubspec.yaml` y sincronización de `dist_movil/version.json`.

### ⚡ Red y API REST FastAPI (Optimización LAN)
- **Compresión GZip al Vuelo:** Activación de `GZipMiddleware(minimum_size=1000)` en el servidor FastAPI para reducir 70% a 85% el tráfico Wi-Fi en depósitos.
- **Eliminación de Consultas $N+1$:** Método `obtener_items_pedidos_lote` en `OrderStore` para cargar artículos de múltiples pedidos en una única consulta SQL.
- **Filtros Indexados en Despacho:** Delegación en `listar_pedidos_por_estado_despacho` directamente respaldado por el índice compuesto de SQLite v4.
- **Consistencia en Inventario:** Estandarización de `POST /api/v1/inventario/comparar-preliminar` retornando `ok: True` y colecciones `items` y `comparativa`.

### 🧪 Suites de Pruebas Unitarias
- Cobertura completa de vistas modularizadas (`test_cierres_admin_and_email_views.py`, `test_cierre_full_and_movimientos_rapidos_views.py`, `test_fabrica_control_and_ingreso_views.py`, `test_heatmap_usuarios_despacho_views.py`).
- Verificación de migraciones y planes de consulta (`test_orders_db_indexes_migration.py`).
- Pruebas de contrato móvil y compresión LAN (`test_etapa_c_despacho_api_and_mobile_contract.py`, `test_api_v1.py`).

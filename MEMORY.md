# Memoria Viva del Proyecto · StockAgent

> **Propósito:** Memoria táctica y concisa entre sesiones (lecciones aprendidas, trampas reales del código, particularidades del entorno y estado en curso).
> **Reglas de mantenimiento:**
> - Mantener este archivo **compacto (`< 150` líneas / `< 8 KB`)** porque se incluye siempre desde `AGENTS.md` (límite total expandido: `24 KB`).
> - **NO** guardar contraseñas, tokens, claves API, rutas locales personales ni datos reales de clientes/stock.
> - **NO** duplicar `specs/constitution.md`, `README.md` ni `CHANGELOG.md`; registrar solo hallazgos operativos y decisiones tácticas concretas.
> - Al resolver un bug sutil o cerrar una feature (`sdd-verify`), agregar aquí solo aprendizajes reutilizables y podar entradas obsoletas.

---

## 1. Trampas Conocidas del Código (*Gotchas*) y Disciplina de Refactorización

- **Refactorización modular obligatoria tras cada feature:** Cada vez que se implemente una feature (`sdd-implement`), antes de cerrar y pasar a `sdd-verify` se debe revisar y refactorizar el código nuevo y modificado aplicando **modularidad estricta (SRP / composición pura)** y evitando archivos o funciones monolíticas (manteniendo módulos cohesivos, helpers extraídos y diálogos UI Flet `< 300` líneas) para asegurar mantenimiento a largo plazo sin romper contratos ni tests.
- **Actualización obligatoria de `README.md` y manuales por rol (si amerita):** Al terminar los cambios de una feature en `sdd-implement`, siempre evaluar y actualizar `README.md`, `src/README.md`, `CHANGELOG.md` y las fichas/PDFs de los roles impactados (`Documentacion/procedimientos/rol_*.py` + regeneración de `Documentacion/Manual_<Rol>.pdf`).
- **`sqlite3.Row` y Ruff `SIM118`:** Nunca usar `"columna" in row` sobre `sqlite3.Row` porque en Python evalúa **valores** y no nombres de columna; usar siempre `"columna" in row.keys()` (`SIM118` está deshabilitada intencionalmente en `pyproject.toml`).
- **Aislamiento SoD de archivos Master vs. `/api/v1/documentos`:** `data/informes/` y `data_qa/informes/` están en la lista blanca de `src/api/v1/documentos.py` accesible a cualquier sesión autenticada. **Nunca** guardar exportaciones exclusivas de `master` (como auditoría forense) dentro de `data/informes/`; usar respuesta en memoria o `get_data_dir() / "auditoria_exports"`.
- **Límite modular de diálogos UI Flet (`< 300` líneas):** Todos los diálogos de `src/ui/dialogs/` fueron modularizados para mantenerse por debajo de 300 líneas (`v2.0.5`). Al agregar botones o formularios a un diálogo existente (ej. `analytics_auditoria_notif.py`), extraer helpers/acciones a un módulo hermano en lugar de engrosar el archivo principal.
- **Baja de pedidos sin doble restitución:** Diferenciar estrictamente **Desarmar** (anulación lógica que restituye stock en SQLite + `Productos.xlsx`) de **Eliminar** (baja administrativa sin duplicar devolución de stock).
- **Conexiones SQLite (`tests/test_sqlite_closing.py`):** Existe un test estático/regresión que exige uso determinista de `sqlite_connection` (`src/core/sqlite_utils.py`). Abrir `sqlite3.connect()` directo rompe CI.
- **Esquemas SQLite actuales:** `ORDERS_SCHEMA_VERSION = 8` (`src/orders/schema.py`, incluye índices `logs_auditoria`, `chat_bot_eventos` v5, OMS/compensaciones v6, `pedido_envios`/`pedido_backorders` v7 y `pedido_devoluciones_rma` v8) y `PRODUCTS_SCHEMA_VERSION = 4` (`src/products/schema.py`).
- **Ruff `B008` y `S110`/`S112`:** `B008` solo está exceptuado en `src/api/**/*.py` y `src/server_app/protected_docs_routes.py`; `S110`/`S112` solo en `src/ui/**/*.py`, `src/flet_gui.py` y `tests/**/*.py`. En backend/core/datos cualquier `try/except: pass` falla lint.
- **Firma de `UserStore.create_api_key(...)`:** Devuelve `(raw_key, key_hash)` — la clave en claro es el **primer** elemento de la tupla, no el segundo (`src/auth/api_tokens_repo.py`).

## 2. Entorno Local y Comandos Prácticos (Windows)

- **Intérprete del workspace:** Usar siempre `.\.venv\Scripts\python.exe` (no depender del `python` global).
- **Pytest sin bloqueo de caché en Windows:** Preferir `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`.
- **Aislamiento de pruebas y `.env_active`:** Nunca tocar `data/` ni `Descuentos/` desde tests ni scripts de prueba; usar `tmp_path` y fijar `STOCKAGENT_ENV` explícitamente porque `.env_active` local puede estar en `qa`.
- **Gitignore:** `.gitignore` ignora `*.spec` (PyInstaller), lo cual **no** afecta a `spec.md` ni a `specs/`.

## 3. Contexto Activo y Decisiones Recientes

- **2026-12-04 · Adopción de SDD:** Se estableció la estructura Spec-Driven Development en `specs/`, `AGENTS.md`, `.agents/rules/` y `.agents/skills/sdd-*`.
- **2026-12-04 · Feature piloto `001-exportacion-auditoria-forense` (`Implemented`):** Implementada, refactorizada modularmente (`audit_formatters.py` + `audit_exporter.py` + `api/v1/auditoria.py` + `auditoria_export_actions.py`), verificada con `sdd-verify` y suite completa en verde (`687 passed`).
- **2026-12-04 · Feature `002-control-acceso-documentos-sod` (`Implemented`):** Política ACL documental por rol SoD y aislamiento estricto Prod vs. QA (`src/api/v1/documentos_acl.py`, integrado en `documentos.py`, `protected_docs_routes.py` y refresco de rol en `tokens.py`), verificada con `sdd-verify` y suite completa en verde (`693 passed`).
- **2026-12-04 · Feature `003-auditoria-denegaciones-documentos` (`Implemented`):** Persistencia forense `ACCESO_DOCUMENTO_DENEGADO` en `logs_auditoria` ante cada `403` documental SoD (`AuditRecorderProtocol` + `resolver_order_store_opcional`), exportable vía Feature `001` + guardrails CI en `tests/test_sdd_governance.py`.
- **2026-12-04 · Feature `004-ayuda-interactiva-por-boton` (`Implemented`):** Modo Inspector `?` en header (desktop/móvil), Centro de Ayuda buscable filtrado por SoD y tooltips de menú (`src/ui/help/` + `dlg_ayuda_interactiva.py` en `198` líneas + `ayuda_interactiva_views.py`).
- **2026-12-06 · Feature `005-mejora-flujo-chatbot` (`Implemented`):** Chatbot estructurado con matriz SoD *allow-list* (`src/chat/intent_registry.py`), motor local ponderado + `IntentClassifierProtocol`, *grounding* en Centro de Ayuda, memoria multi-turno (5 turnos + confirmación `/simular`), fallback 4 capas + *handoff* editable a Chat Equipo, `/full` y `/fabrica`, `ubicacion` en `/stock`, `/backup` QA-safe y analítica SQLite v5 (`/metricas_bot` + `analytics_chatbot_card.py`).
- **2026-12-06 · Feature `006-blindaje-oms-maquina-estados-sla` (`Implemented`):** Máquina de estados OMS (`src/orders/state_machine.py`, bloqueo anulación post-despacho + RMA `devuelto`), eventos atómicos `pedido_eventos` + línea de tiempo en detalle, idempotencia offline 7 días, cola de reconciliación `tx_compensaciones_pendientes` (`compensation_repo.py` + `compensaciones_actions.py`), alertas programadas QA-safe con SLA 48h configurable, `/estancados` y endpoints `/api/v1/despacho/{estancados,compensaciones,pedidos/{id}/eventos,pedidos/{id}/devolucion}`.
- **2026-12-06 · Feature `007-split-shipments-cancelacion-parcial-backorders` (`Implemented`):** Split Shipments (`pedido_envios` + `fulfillment_repo.py`/`fulfillment_helpers.py`), cancelación parcial por línea con restitución exacta y bloqueo post-despacho, cola FIFO de backorders (`backorder_repo.py` + `backorder_allocator.py` automático al ingresar stock sin vencimiento), alerta SLA `> 72h`, `/backorders`, `dlg_backorders.py`, `historial_envios_widget.py` y `require_exact_roles` SoD estricto en API v1.
- **2026-12-06 · Feature `008-backorder-1clic-rma-inspeccion-movil-oms` (`Implemented`):** Flujo 1-clic de armado parcial + backorder al cargar remito con faltante (`order_partial_tx.py` + `pedidos_crear_modales.py`), inspección RMA por línea vendible/cuarentena/merma en SQLite v8 (`rma_repo.py` + `dlg_rma_inspeccion.py` + `/pedidos/{id}/rma-inspeccion`), y alineación OMS en App Móvil Flutter (`oms_models.dart`, `api_oms_extension.dart`, `oms_order_detail_section.dart`, `oms_alerts_sheet.dart`).

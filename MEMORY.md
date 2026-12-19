# Memoria Viva del Proyecto · StockAgent

> **Propósito:** Memoria táctica y concisa entre sesiones (lecciones aprendidas, trampas reales del código, particularidades del entorno y estado en curso).
> **Reglas de mantenimiento:**
> - Mantener este archivo **compacto (`< 150` líneas / `< 8 KB`)** porque se incluye siempre desde `AGENTS.md` (límite total expandido: `24 KB`).
> - **NO** guardar contraseñas, tokens, claves API, rutas locales personales ni datos reales de clientes/stock.
> - **NO** duplicar `specs/constitution.md`, `README.md` ni `CHANGELOG.md`; registrar solo hallazgos operativos y decisiones tácticas concretas.
> - Al resolver un bug sutil o cerrar una feature (`sdd-verify`), agregar aquí solo aprendizajes reutilizables y podar entradas obsoletas.

---

## 1. Trampas Conocidas del Código (*Gotchas*) y Disciplina de Refactorización

- **Refactorización modular obligatoria tras cada feature:** Antes de cerrar `sdd-implement` y pasar a `sdd-verify`, revisar y refactorizar código nuevo/modificado aplicando SRP/composición pura, evitando monolitos y manteniendo todo `src/ui/dialogs/dlg_*.py < 300` líneas.
- **Actualización obligatoria de `README.md` y manuales por rol:** Al cerrar cambios relevantes, actualizar `README.md` y regenerar los PDFs impactados (`Documentacion/procedimientos/rol_*.py` -> `Documentacion/Manual_<Rol>.pdf`).
- **`sqlite3.Row` y Ruff `SIM118`:** Nunca usar `"columna" in row` sobre `sqlite3.Row` (evalúa valores, no columnas); usar siempre `"columna" in row.keys()` (`SIM118` deshabilitada en `pyproject.toml`).
- **Aislamiento SoD de archivos Master vs. `/api/v1/documentos`:** `data/informes/` y `data_qa/informes/` son accesibles a sesiones operativas autenticadas; nunca guardar exportaciones exclusivas de `master` allí (usar memoria o `get_data_dir() / "auditoria_exports"`).
- **Conexiones SQLite (`tests/test_sqlite_closing.py`):** Abrir siempre vía `sqlite_connection` (`src/core/sqlite_utils.py`); `sqlite3.connect()` directo en `src/` rompe CI.
- **Esquemas SQLite vigentes:** `AUTH_SCHEMA_VERSION = 5` (`src/auth/schema.py`, 8 roles oficiales incluyendo `cadete` y `logistica`), `ORDERS_SCHEMA_VERSION = 14` (`src/orders/schema.py`, reparto + geofencing/excepciones auditadas) y `PRODUCTS_SCHEMA_VERSION = 4` (`src/products/schema.py`). Comparar siempre contra las constantes vigentes.
- **Separación logística `logistica` / `cadete` / `despachador` (ADR-0001 / ADR-0002):** `logistica` es el único rol habilitado para asignar/reasignar/desasignar `LOGISTICAS_CADETE = ("Domicilio", "Transporte")` a `cadete` (`administrador` supervisa solo lectura y recibe `403` si muta); `LOGISTICAS_LOCAL_DESPACHADOR = ("Centro de distribución", "Comisionista", "Mabel", "Canje")` son exclusivas de `despachador` (`403` + `ACCESO_DESPACHO_DENEGADO` en `Domicilio`/`Transporte`). En tests de `despachador`, usar `"Comisionista"` o `"Centro de distribución"`.
- **Escala canónica Syncfusion y tarjetas:** Usar `ESCALA_BOTONES` (`sm=34 / md=38 / lg=44`, `RADIO_BOTON_ESTANDAR=8`) vía `src/ui/design/buttons.py` / `sidebar_button_styles.py`, y `RADIO_TARJETA_RAIZ=12` / `RADIO_TARJETA_ITEM=10` + `clip_behavior=ANTI_ALIAS` en `card_styles.py`.
- **Baja de pedidos sin doble restitución:** Diferenciar **Desarmar** (anulación con restitución SQLite + Excel) de **Eliminar** (baja administrativa sin duplicar restitución).
- **`MagicMock` en `StockManager`:** Configurar `obtener_items_pedido_fabrica.return_value` explícitamente en tests de reposición.
- **Ruff `B008` y `S110`/`S112`:** `B008` solo exceptuado en `src/api/**/*.py` y `protected_docs_routes.py`; `S110`/`S112` solo en `src/ui/**`, `src/flet_gui.py` y `tests/**`. Prohibido `try/except: pass` en backend/core/datos.
- **Firma de `UserStore.create_api_key(...)`:** Devuelve `(raw_key, key_hash)` — la clave en claro es el primer elemento.
- **Flet 1.0.5 thread-safety y `FilePicker`:** Despachar actualizaciones desde hilos vía `ejecutar_en_loop_ui()` (`src/ui/thread_safe_ui.py`) y resetear `FilePicker` en `page.on_connect`.

## 2. Entorno Local y Comandos Prácticos (Windows)

- **Intérprete del workspace:** Usar siempre `.\.venv\Scripts\python.exe` y `pytest ... -q -p no:cacheprovider`.
- **CD del APK (AGP y Maven 429):** Flutter stable eleva el AGP mínimo (`stockagent_mobile/android/settings.gradle`); `scripts/ci/build_android_apk.sh` inyecta `scripts/ci/gradle-maven-mirror.init.gradle` con espejo Google Maven Central y 3 reintentos ante HTTP 429.
- **Pruebas Git bare en sandbox:** Invocar `-c safe.bareRepository=all` en helpers; en sandbox Windows, `tests/test_auto_updater.py` puede fallar con `git clone` (exit 128) aunque pasa en GitHub CI.
- **Aislamiento Prod vs. QA:** Nunca tocar `data/` ni `Descuentos/` desde tests; usar `tmp_path` y fijar `STOCKAGENT_ENV` explícitamente.

## 3. Contexto Activo y Decisiones Recientes

- **2026-12-04 a 2026-12-17 · Features `001`–`016`, `022`, `023`, `025`, `026` (`Implemented`):** Auditoría forense exportable, ACL documental SoD + auditoría `403`, Ayuda Interactiva `?`, Chatbot v2 SoD/analítica, OMS máquina de estados/SLA/split shipments/backorders FIFO/RMA inspección/QR por envío/avisos cliente/webhooks, alta de productos desde remito, creador de etiquetas QR, panel `consulta` + menú Syncfusion + login 3D local, revisión previa pedido fábrica, alerta envíos sin entrega (`72/120h`), buscador de pedidos en panel operador, selección parcial de productos en remito y Mapa de Clientes OSM/Leaflet local con Depósito Pasteur 731 + rutas OSRM (`Referrer-Policy: strict-origin-when-cross-origin`).
- **2026-12-18 · Feature `027-blindaje-seguridad-concurrencia-api` (`Implemented`):** Blindaje OMS (`fulfillment_repo.py`, `order_core_repo.py`), API v1/`deps.py` síncronos, `require_exact_roles` SoD, `SlidingWindowRateLimiter`, `X-Doc-Token` + `history.replaceState` en `clientes_mapa.js` y paginación SQL.
- **2026-12-18 · Features `028`–`030` (`Implemented` · `ADR-0001`/`ADR-0002`):** 8 roles oficiales (`AUTH_SCHEMA_VERSION = 5`: `cadete` + `logistica`). `logistica` asigna/reasigna/desasigna en exclusiva `Domicilio`/`Transporte` a `cadete`, edita direcciones/geocodifica y ve GPS en vivo en `/mapa-clientes`, registra demoras y recibe alertas en Chat Equipo (`administrador` en supervisión solo lectura; `logistica` bloqueado en Flutter móvil); `despachador` exclusivo local (`403` + `ACCESO_DESPACHO_DENEGADO`); geofencing server-side (`delivery_geofence.py`, SQLite v14, `radio_entrega_metros=200` configurable `50..1000`) con excepción auditada (`ENTREGA_FUERA_DE_RADIO`), Web Flet + Mapa HTTPS (`clientes_mapa_geofence.js`), Flutter móvil y `Manual_Cadete.pdf` + `Manual_Logistica.pdf`.

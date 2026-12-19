# Constitución Técnica de StockAgent

Este documento define los **principios arquitectónicos, de seguridad y de calidad no negociables** de **StockAgent**.
Todo `plan.md`, ADR e implementación debe validarse explícitamente contra esta constitución antes de escribir código. Cualquier excepción requiere un **ADR aprobado** en `specs/adrs/`.

---

## Principio I · Integridad Transaccional y Persistencia SQLite-First

1. **SQLite WAL como fuente transaccional primaria:** Los dominios `usuarios.sqlite3`, `pedidos.sqlite3` y `productos.sqlite3` operan en modo WAL con `PRAGMA foreign_keys = ON`.
2. **Cierre determinista obligatorio:** Toda conexión SQLite debe abrirse exclusivamente mediante el gestor de contexto `sqlite_connection` (`src/core/sqlite_utils.py`, con `contextlib.closing`). Nunca dejar conexiones abiertas ni omitir el cierre (verificado por `tests/test_sqlite_closing.py`).
3. **Migraciones versionadas e idempotentes:** Todo cambio de esquema en SQLite debe versionarse con `PRAGMA user_version` (`src/core/sqlite_migrations.py`) y ser 100% seguro al re-ejecutarse sobre bases existentes.
4. **Sincronización atómica con Excel:** Cualquier operación que altere inventario o catálogo debe respetar la consistencia entre SQLite y `Descuentos/Productos.xlsx` (`src/inventory/`), sin doble descuento ni doble restitución (ej. diferenciar *Desarmar* lógico con restitución vs. *Eliminar* administrativo).
5. **Concurrencia e idempotencia:** Las ediciones críticas de pedidos deben respetar soft-locking con TTL (`src/orders/concurrency_repo.py`) y prevención de duplicados por hash SHA-256.

---

## Principio II · Segregación de Funciones (IAM / SoD) y Seguridad por Defecto

1. **Separación estricta de roles (`UserRole`):** Respetar la matriz IAM/SoD entre los 8 roles oficiales: `master`, `administrador`, `logistica`, `operador`, `picker`, `despachador`, `cadete` y `consulta` (ampliaciones formalizadas en [`ADR-0001`](adrs/ADR-0001-rol-cadete-separado-y-geofence.md) y [`ADR-0002`](adrs/ADR-0002-rol-logistica-delegacion-reparto.md)).
   - `master` (`Auditoria`) administra IAM, auditoría forense, backups/rollback e infraestructura; **nunca** opera pedidos ni altera inventario contable en jornada.
   - `administrador` supervisa operación y usuarios operativos, pero **no** modifica cuentas `master`, **no** accede a la auditoría forense exclusiva de `master` y supervisa asignaciones de reparto en solo lectura.
   - `logistica` es el único rol habilitado para asignar/reasignar/desasignar pedidos `Domicilio`/`Transporte` a cadetes activos, coordinar el mapa con GPS en vivo/edición de direcciones y registrar demoras logísticas, sin acceso a stock, usuarios ni backups.
   - `despachador` opera exclusivamente entregas en local (`Centro de distribución`, `Comisionista`, `Mabel`, `Canje`); `cadete` opera exclusivamente reparto externo (`Domicilio`, `Transporte`) sobre pedidos asignados a su propia cuenta por `logistica`.
   - Ningún rol operativo puede escalar privilegios ni saltar validaciones del lado servidor.
2. **Autenticación y secretos:**
   - Contraseñas con `PBKDF2-HMAC-SHA256` (`600_000` iteraciones) y comparación en tiempo constante (`hmac.compare_digest`), bloqueo preventivo (5 intentos / 15 min) y longitud mínima de 10 caracteres (`src/auth/`).
   - Secretos en disco (SMTP, Telegram, Mercado Libre OAuth) cifrados exclusivamente mediante `src/secretos.py` (Windows DPAPI `enc:dpapi:` / Fernet `enc:fernet:`). Prohibido guardar credenciales en texto plano o hardcodear claves por defecto.
3. **Perímetro HTTP/HTTPS y protección de rutas:**
   - HTTPS activo por defecto (`STOCKAGENT_HTTPS=1`). OpenAPI/Swagger deshabilitado por defecto (`STOCKAGENT_ENABLE_API_DOCS=0`).
   - Documentos e informes (`/documentacion/`, `/informes/`, `/documentos/ver`) siempre protegidos por sesión activa, API Key o token HMAC firmado (`?dt=`).
   - Rutas de archivo confinadas vía `src/paths.py` / `src/core/security_utils.py` (anti Directory Traversal), validación anti-SSRF en `src/core/network_security.py` y sanitización anti-inyección de fórmulas Excel/CSV y HTML/XML (`src/core/sanitize_utils.py`).
   - Carga de archivos y parsers (`src/parsers/safe_loader.py`) con límites anti-DoS (máx. 25 MB, límites de páginas/celdas y mitigación Zip-Bomb con `defusedxml`).

---

## Principio III · Arquitectura Modular por Composición Pura

1. **Sin monolitos ni ciclos:** Cada dominio (`src/core`, `src/auth`, `src/orders`, `src/products`, `src/inventory`, `src/stock`, `src/api`, `src/server_app`, `src/parsers`, `src/integrations`, `src/ui`) mantiene responsabilidades acotadas y grafo de dependencias acíclico (`src/core` no depende de dominios superiores).
2. **Composición sobre herencia:** Stores (`UserStore`, `OrderStore`, `ProductStore`, `StockManager`) e `InterfazFlet` (`src/flet_gui.py`) se extienden mediante composición, contratos `Protocol` (`protocols.py`) e inyección de dependencias (`AppDependencies`, `DelegadoAtributo`), evitando mixins implícitos o acoplamiento directo.
3. **Jerarquía unificada de excepciones:** Usar las excepciones tipadas de `src/core/exceptions.py` (`StockAgentError` -> `DomainError` / `InfrastructureError` / `ValidationError`) con `code`, `status_code` y `context`. Prohibido tragar excepciones silenciosamente en backend/core/datos (Ruff `S110`/`S112`).
4. **Retrocompatibilidad de contratos:** Las refactorizaciones internas deben preservar las firmas públicas, contratos de `/api/v1/` y fachadas documentadas salvo cambio versionado explícito en spec + ADR.

---

## Principio IV · Aislamiento de Ambientes (Producción vs. QA Sandbox)

1. **Separación total de datos:** Toda lectura/escritura de bases SQLite, reportes, comprobantes y `Productos.xlsx` debe resolver sus rutas a través de `src/core/environment.py` y `src/paths.py` para garantizar que el modo QA (`data_qa/`, `Descuentos_QA/`) jamás toque datos de producción (`data/`, `Descuentos/`).
2. **Tests aislados:** Las pruebas automatizadas nunca deben mutar los directorios reales `data/` o `Descuentos/`; deben usar `tmp_path` / fixtures aislados.

---

## Principio V · Resiliencia Offline, PWA y Cliente Móvil Desacoplado

1. **Cliente Flutter desacoplado (`stockagent_mobile/`):**
   - Comunicación exclusivamente vía REST `/api/v1/` sobre HTTPS por defecto con Certificate Pinning (TOFU) y sin downgrade silencioso a HTTP.
   - Tokens cifrados en almacenamiento seguro (`AndroidKeyStore`), datos offline aislados por usuario (`username`) y colas FIFO persistentes con auto-sincronización al recuperar Wi-Fi.
   - Ergonomía de depósito: objetivos táctiles `>= 48dp`, transferencia explícita de `FocusNode` para lectores láser HID y verificación SHA-256 en actualizaciones OTA.
2. **PWA y UI Flet Responsive:**
   - Respetar el Sistema de Diseño (`src/ui/design/`, tokens WCAG AA, tarjetas responsivas `responsive.py`) y la cola offline del escáner (`assets/js/scanner.js`, `assets/sw.js`).

---

## Principio VI · Calidad Verificable, Trazabilidad y Documentación SOP

1. **Verificación obligatoria antes de dar por cerrada una tarea (puertas de CI `.github/workflows/ci.yml`):**
   - **Lint y sintaxis Python:** `ruff check src tests` y `python -m compileall -q src tests` (respetando `pyproject.toml`, incluyendo no usar `SIM118` sobre `sqlite3.Row`).
   - **Suite de pruebas Python:** `.\.venv\Scripts\python.exe -m pytest tests/ -v --tb=short` (o `-q -p no:cacheprovider`) con **0 fallos** y pruebas nuevas cubriendo cada criterio de aceptación de la spec.
   - **PWA JS/TS (si se toca `assets/`):** `npx --yes -p typescript tsc --noEmit -p tsconfig.json` y `tsconfig.sw.json`.
   - **Flutter Móvil (si se toca `stockagent_mobile/`):** `flutter analyze --no-fatal-infos --no-fatal-warnings` y `flutter test`.
2. **Auditoría forense:** Toda acción operativa o de seguridad relevante (altas, bajas, desarmes, ajustes de stock, cierres, cambios IAM) debe quedar trazada en la bitácora de auditoría correspondiente.
3. **Sincronización documental:** Si un cambio modifica comandos de usuario, botones de barra lateral, roles o procedimientos operativos, se debe actualizar `README.md` y/o las fichas SOP en `Documentacion/procedimientos/` como tarea explícita en `tasks.md`.

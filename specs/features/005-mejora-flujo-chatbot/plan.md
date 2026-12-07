# Plan Técnico: 005 - Mejora Integral del Flujo Conversacional del Chatbot Interno

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed` *(Draft | Approved | In Progress | Completed)*
- **Fecha:** `2026-12-06`
- **ADRs relacionados:** `Ninguno`

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** La analítica conversacional se persiste en `pedidos.sqlite3` vía `OrderStore` usando exclusivamente `sqlite_connection` (`src/core/sqlite_utils.py`), con migración idempotente versionada `PRAGMA user_version` (`v4 -> v5`) en `src/orders/schema.py`. No modifica inventario ni `Productos.xlsx`.
- [x] **Principio II (IAM / SoD / Seguridad):** Se reemplazan las listas negras incompletas por una matriz declarativa *allow-list* (*fail-closed*) en `src/chat/intent_registry.py` evaluada siempre antes de consultar datos o ejecutar lógica. Se cierra el bypass de `/reposicion <texto>`. Los textos de fallback guardados en analítica se sanitizan (sin fórmulas ni patrones de secretos/tokens) y truncan a 180 caracteres.
- [x] **Principio III (Composición Pura):** Arquitectura modular acíclica en `src/chat/` (`protocols.py`, `intent_registry.py`, `intent_engine.py`, `knowledge_grounding.py`, `conversation_state.py`, `fallback_handoff.py`, `formatters.py`) + `ChatAnalyticsRepository` compuesto en `OrderStore` vía `DelegadoAtributo`. Retrocompatibilidad total en fachadas `src/chat/__init__.py`, `intent_parser.py` y `role_help.py`. Sin `try/except: pass` en backend/core/datos (`S110`/`S112`).
- [x] **Principio IV (Aislamiento Prod/QA):** `/backup` resuelve rutas mediante `get_data_dir()` (`src/core/environment.py`) en lugar de `app_root / "data"`. La tabla `chat_bot_eventos` vive en el `OrderStore` del ambiente activo (`data/` o `data_qa/`). Todos los tests usan `tmp_path`.
- [x] **Principio V (Offline / PWA / Flutter):** El motor de clasificación es 100% local y determinista (funciona sin internet) con `IntentClassifierProtocol` extensible para futuro LLM opcional. Las burbujas interactivas y la tarjeta analítica respetan tokens de tema claro/oscuro y viewport móvil/escritorio.
- [x] **Principio VI (Calidad y SOP):** Pruebas unitarias e integración cubriendo los 7 escenarios Given/When/Then, puertas de CI (`ruff`, `compileall`, `pytest`, `test_sdd_governance.py`), y actualización documental en `README.md`, `src/README.md` y manuales por rol impactados.

---

## 2. Resumen de Diseño Técnico

La solución reemplaza el esquema actual de *scripted-bot* acoplado a `floating_chat_intents.py` por una arquitectura limpia en capas dentro de `src/chat/`, persistencia en `src/orders/chat_analytics_repo.py` y una capa UI delgada en `src/ui/components/`:

1. **Fuente Única de Verdad (`src/chat/intent_registry.py`):**
   - `IntentDefinition` (dataclass congelada) define por cada intención: `name`, `category`, `allowed_roles`, `slash_commands`, `chip_label`, `chip_icon`, `help_description`, `requires_confirmation`, `priority_weight`.
   - Expone helpers puros: `es_intencion_autorizada(rol, intencion)`, `obtener_intenciones_rol(rol)`, `generar_comandos_ayuda(rol)`, `generar_chips_rol(rol)`, `generar_pie_ayuda(rol)`.
   - `role_help.py` delega a `intent_registry.py` preservando su API pública intacta.
2. **Motor de Clasificación con Puntuación + Puerto Extensible (`src/chat/protocols.py`, `src/chat/intent_engine.py`):**
   - `IntentMatch(intent, confidence, entities, candidates, escalation_reason)`.
   - `IntentClassifierProtocol` permite inyectar un clasificador alternativo (ej. LLM local) manteniendo `LocalIntentClassifier` como implementación predeterminada 100% determinista.
   - Prioridad estructurada:
     1. Comandos explícitos `/comando` (`confidence = 1.0`, resolviendo argumentos como `/reposicion urgente` -> `reposicion` para que pase SIEMPRE por validación SoD).
     2. Detección de triggers de escalamiento directo (solicitud humana, frustración, incidentes críticos) -> `escalar_humano`.
     3. Detección de preguntas de procedimiento (`"como ..."`, `"donde ..."`, `"guia ..."`, `"pasos para ..."`) -> `ayuda_procedimiento` (evitando falsos disparos como `"¿cómo funciona simular?"` ejecutando `/simular`).
     4. Reglas ponderadas por intención con desempate contextual (ej. `"pedidos pendientes"` suma mayor peso en `pedidos` que en `estado`; `"ayuda con stock 1002"` puntúa en `buscar_stock`).
     5. Extracción de entidades (`termino_stock`, `nota_pedido`, `destinatario`, `seleccion_indice`, `confirmacion`).
3. **Grounding en Centro de Ayuda (`src/chat/knowledge_grounding.py`):**
   - Consulta `listar_fichas_por_rol(rol, query)` (y scoring por coincidencia en nombre, resumen, propósito y pasos) desde `src/ui/help/button_help_catalog.py`.
   - Devuelve `GroundingResult(ficha, score, respuesta_formateada, nombre_boton_accion)` con citación explícita: `📚 Fuente: Centro de Ayuda · <Sección> > <Nombre>`.
4. **Máquina de Estado Multi-turno (`src/chat/conversation_state.py`):**
   - `ConversationState` por usuario/sesión (`max_turns=5`, `ttl_seconds=600`):
     - `pending_slot`: `"buscar_stock"` cuando el usuario envió `/stock` vacío.
     - `last_stock_options`: lista de `(code, name)` tras resultados múltiples o sustitutos, resolviendo `"1"`, `"el segundo"`, `"tercero"` o código directo.
     - `pending_confirmation`: acción pendiente (ej. `simular`) con resumen de fuentes, resolviendo `"sí"`/`"confirmar"` o `"no"`/`"cancelar"`.
     - `consecutive_fallbacks`: contador para activar Capa 3 al 2do fallo consecutivo.
     - `recent_turns` y `tracked_entities` (últimos SKU/`#nota_pedido`): insumo directo para el *handoff*.
   - Se reinicia con `/limpiar`, cambio de usuario o al ingresar un nuevo comando `/`.
5. **Fallback Multicapa y *Handoff* Contextual (`src/chat/fallback_handoff.py`):**
   - Capa 1 (1er fallo): mensaje honesto + hasta 3 sugerencias accionables del rol.
   - Capa 2 (coincidencia en Centro de Ayuda): cita ficha autorizada como auto-ayuda.
   - Capa 3 (2do fallo consecutivo): corta el bucle y ofrece escalamiento en 1 clic al Chat de Equipo.
   - Capa 4 (escalamiento inmediato): triggers humanos/frustración/críticos.
   - `construir_handoff_equipo(...)`: arma el borrador editable estructurado, sugiere rol destinatario (`administrador` / `master` / `operador` / `despachador`) y consulta usuarios disponibles para comunicar disponibilidad honesta (en línea vs. asíncrono).
6. **Analítica Conversacional (`src/orders/schema.py` v5 + `src/orders/chat_analytics_repo.py`):**
   - Tabla `chat_bot_eventos` con índices por `created_at`, `rol` e `intencion`.
   - Métodos en `OrderStore` (vía `DelegadoAtributo`): `registrar_evento_chatbot`, `actualizar_feedback_chatbot`, `obtener_metricas_chatbot`.
   - Sanitizador anti-secretos/anti-fórmulas para `consulta_muestra` (solo en fallbacks, máx. 180 chars).
7. **Orquestación UI Delgada y Descomposición Anti-Monolito:**
   - `src/ui/components/floating_chat_handlers.py` (`< 240` líneas): ejecución de intenciones de dominio (`/stock`, `/pedidos`, `/cierre`, `/full`, `/fabrica`, `/reposicion`, `/metricas`, `/metricas_bot`, `/auditoria`, `/backup`, `/diagnostico`, `/simular`).
   - `src/ui/components/floating_chat_intents.py` (`< 220` líneas): orquestador del turno (estado -> clasificación -> SoD -> ejecución/grounding/fallback -> analítica -> burbuja interactiva con acciones y feedback `👍/👎`).
   - `src/ui/controllers/chat_controller.py`: `escribir_chat` con soporte opcional de botones de acción + botones de valoración `Útil / No útil`, y `preparar_handoff_chat_equipo(destinatario, borrador)`.
   - `src/ui/dialogs/analytics_chatbot_card.py` (`< 150` líneas) integrada en `src/ui/dialogs/analytics_metricas.py`.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Dominio Chat | `src/chat/protocols.py` | Nuevo | `IntentClassifierProtocol`, contratos tipados (`RF-03`, `RF-09`) |
| Dominio Chat | `src/chat/intent_registry.py` | Nuevo | Catálogo único + matriz SoD *allow-list* (`RF-01`, `RF-02`) |
| Dominio Chat | `src/chat/intent_engine.py` | Nuevo | Clasificador ponderado + extracción de entidades (`RF-03`, `RF-07`) |
| Dominio Chat | `src/chat/knowledge_grounding.py` | Nuevo | Grounding en `FICHAS_AYUDA_BOTONES` con citación SoD (`RF-04`) |
| Dominio Chat | `src/chat/conversation_state.py` | Nuevo | Estado multi-turno (máx 5 turnos), slots y confirmaciones (`RF-05`, `RF-06`) |
| Dominio Chat | `src/chat/fallback_handoff.py` | Nuevo | Fallback 4 capas + generador de borrador de *handoff* (`RF-07`, `RF-08`) |
| Dominio Chat | `src/chat/formatters.py` | Modificar | `ubicacion` en `/stock`, formatters `/full`, `/fabrica`, `/metricas_bot` (`RF-02`, `RF-09`) |
| Dominio Chat | `src/chat/intent_parser.py`, `role_help.py`, `__init__.py` | Modificar | Fachadas retrocompatibles delegando a nuevos módulos (`RF-01`, `RF-03`) |
| Persistencia | `src/orders/schema.py` | Modificar | Migración idempotente `v4 -> v5`: tabla `chat_bot_eventos` e índices (`RF-09`) |
| Persistencia | `src/orders/chat_analytics_repo.py` | Nuevo | Registro, feedback `util/no_util`, sanitización y métricas agregadas (`RF-09`) |
| Persistencia | `src/orders/store.py`, `src/orders/__init__.py` | Modificar | Composición de `ChatAnalyticsRepository` vía `DelegadoAtributo` (`RF-09`) |
| UI Flet | `src/ui/components/floating_chat.py` | Modificar | Íconos completos (`STOREFRONT`, `RECEIPT_LONG`, `ANALYTICS`, `SECURITY`) (`RF-01`) |
| UI Flet | `src/ui/components/floating_chat_handlers.py` | Nuevo | Handlers operativos (`/full`, `/fabrica`, `/backup` QA-safe, `/metricas_bot`, etc.) (`RF-02`, `RF-05`, `RF-09`) |
| UI Flet | `src/ui/components/floating_chat_intents.py` | Modificar | Orquestador delgado `< 220` líneas conectando motor, estado, grounding, fallback y analítica (`RF-01..RF-10`) |
| UI Flet | `src/ui/controllers/chat_controller.py` | Modificar | Burbujas con botones rápidos + feedback `👍/👎` + `preparar_handoff_chat_equipo` (`RF-08`, `RF-09`, `RF-10`) |
| UI Flet | `src/ui/dialogs/analytics_chatbot_card.py`, `analytics_metricas.py` | Nuevo / Modificar | Tarjeta compacta de Analítica del Chatbot en Métricas y Rendimiento (`RF-09`) |
| Documentación | `README.md`, `src/README.md`, `MEMORY.md`, `Documentacion/procedimientos/rol_*.py` | Modificar | Documentar nuevos comandos, flujo guiado, handoff y analítica (`Principio VI`) |
| Pruebas | `tests/test_chatbot_flow_v2.py`, `tests/test_internal_chat.py` | Nuevo / Modificar | Cobertura integral de los 7 escenarios + regresión SoD y SQLite (`RF-01..RF-10`) |

---

## 4. Modelo de Datos y Migraciones SQLite

- **Base afectada:** `pedidos.sqlite3` (`OrderStore`)
- **Versión `PRAGMA user_version`:** `v4 -> v5` (`ORDERS_SCHEMA_VERSION = 5`)
- **Tabla nueva (`chat_bot_eventos`):**
  ```sql
  CREATE TABLE IF NOT EXISTS chat_bot_eventos (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      usuario TEXT NOT NULL DEFAULT '',
      rol TEXT NOT NULL,
      intencion TEXT NOT NULL,
      confianza REAL NOT NULL DEFAULT 0.0,
      resultado TEXT NOT NULL,
      turnos INTEGER NOT NULL DEFAULT 1,
      latencia_ms INTEGER NOT NULL DEFAULT 0,
      feedback TEXT NOT NULL DEFAULT '' CHECK (feedback IN ('', 'util', 'no_util')),
      consulta_muestra TEXT NOT NULL DEFAULT '',
      created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  );
  ```
- **Índices:**
  - `idx_chat_bot_eventos_created ON chat_bot_eventos(created_at DESC)`
  - `idx_chat_bot_eventos_rol_resultado ON chat_bot_eventos(rol, resultado)`
  - `idx_chat_bot_eventos_intencion ON chat_bot_eventos(intencion, resultado)`
- **Idempotencia y compatibilidad hacia atrás:** `MigrationStep(5, ...)` utiliza exclusivamente `CREATE TABLE IF NOT EXISTS` y `CREATE INDEX IF NOT EXISTS`, garantizando ejecución segura sobre bases nuevas y existentes sin alterar tablas de pedidos ni inventario.

---

## 5. Contratos e Interfaces (Protocols / Repositorios)

- **`IntentClassifierProtocol` (`src/chat/protocols.py`):**
  ```python
  class IntentClassifierProtocol(Protocol):
      def classify(self, mensaje: str, rol: str = "") -> IntentMatch: ...
  ```
- **`OrderStore` / `ChatAnalyticsRepository`:**
  - `registrar_evento_chatbot(usuario, rol, intencion, confianza, resultado, turnos=1, latencia_ms=0, consulta_muestra="") -> int`
  - `actualizar_feedback_chatbot(evento_id: int, feedback: str) -> bool` (valida `feedback in {"util", "no_util"}`)
  - `obtener_metricas_chatbot(dias: int = 30) -> dict[str, Any]` (devuelve `total_interacciones`, `tasa_reconocimiento`, `tasa_fallback`, `tasa_escalamiento`, `tasa_utilidad`, `total_feedback`, `por_rol`, `por_intencion`, `fallback_por_rol`, `escalamiento_por_intencion`, `top_sin_cobertura`)
- **Aislamiento de secretos en `consulta_muestra`:** Solo se persiste cuando `resultado` inicia con `fallback_` o es `escalado`; pasa por sanitización de fórmulas (`sanitizar_texto_plano`), enmascarado de patrones tipo token/API key/password (`sk_`, `Bearer`, `token=`, `pass=`) y truncado a 180 caracteres.

---

## 6. Seguridad, Concurrencia y Resiliencia

- **Control de acceso (SoD):** Toda intención resuelta (ya sea por `/comando`, lenguaje natural o estado multi-turno) pasa por `validar_permiso_intencion(rol, intencion)` basado en la lista blanca `allowed_roles` de `intent_registry.py` ANTES de invocar handlers o queries. El grounding en `FICHAS_AYUDA_BOTONES` usa `listar_fichas_por_rol(rol)` que es fail-closed por diseño.
- **Confirmación de operaciones:** `/simular` nunca se ejecuta en el primer turno; guarda una confirmación pendiente acotada al usuario actual y se descarta ante cualquier otro comando, `/limpiar` o cambio de usuario.
- **Resiliencia en analítica:** Si por algún motivo un mock o entorno sin `registrar_evento_chatbot` invoca el chat, la capa UI degrada de forma segura sin interrumpir la respuesta al usuario (registrando `logger.warning` en caso de `OSError`/`sqlite3.Error`, nunca `except: pass`).

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo de test objetivo |
| :--- | :--- | :--- |
| Escenario 1 (`RF-01` SoD fail-closed + bypass `/reposicion`) | Seguridad / Unitario | `tests/test_chatbot_flow_v2.py` |
| Escenario 2 (`RF-02` `/full`, `/fabrica`, `ubicacion`, `/backup` QA) | Integración | `tests/test_chatbot_flow_v2.py` |
| Escenario 3 (`RF-03` scoring y desambiguación lenguaje natural) | Unitario | `tests/test_chatbot_flow_v2.py` + `tests/test_internal_chat.py` |
| Escenario 4 (`RF-04` grounding en Centro de Ayuda + SoD) | Integración | `tests/test_chatbot_flow_v2.py` |
| Escenario 5 (`RF-05`, `RF-06` confirmación `/simular` + multi-turno `/stock`) | Integración | `tests/test_chatbot_flow_v2.py` |
| Escenario 6 (`RF-07`, `RF-08` fallback 4 capas + handoff editable) | Integración | `tests/test_chatbot_flow_v2.py` |
| Escenario 7 (`RF-09` SQLite `v5`, sanitización, feedback y `/metricas_bot` SoD) | Integración / Seguridad | `tests/test_chatbot_flow_v2.py` |
| Regresión cierre determinista SQLite y gobernanza SDD | Regresión CI | `tests/test_sqlite_closing.py`, `tests/test_sdd_governance.py` |

**Comandos de verificación requeridos:**
- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests`
- `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`

---

## 8. Riesgos y Plan de Rollback

- **Riesgos identificados y mitigación:**
  - *Regresión en frases probadas por `tests/test_internal_chat.py`:* mitigado manteniendo fachadas retrocompatibles en `src/chat/intent_parser.py` y ejecutando `tests/test_internal_chat.py` en cada paso.
  - *Crecimiento de archivos UI:* mitigado separando `floating_chat_handlers.py`, `floating_chat_intents.py` y `analytics_chatbot_card.py` estrictamente por debajo de 260 líneas.
  - *Colisión entre `ayuda_procedimiento` y comandos operativos:* mitigado dando mayor prioridad a comandos `/` exactos y exigiendo marcadores de consulta procedimental (`"como"`, `"donde"`, `"pasos"`, `"guia"`, `"funciona"`) para enrutar a `ayuda_procedimiento`.
- **Plan de rollback:** La migración `v5` solo agrega la tabla independiente `chat_bot_eventos` sin modificar columnas ni tablas existentes. Si se requiere revertir el código, las bases `pedidos.sqlite3` siguen 100% operativas sin pérdida de pedidos ni stock.

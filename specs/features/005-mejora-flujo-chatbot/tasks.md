# Desglose de Tareas: 005 - Mejora Integral del Flujo Conversacional del Chatbot Interno

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Completed` *(Pending | In Progress | Completed)*

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Fundamentos, Esquema y Contratos

- [x] **T-01** `[RF-03, RF-09]` Crear contratos `IntentMatch`, `IntentClassifierProtocol` y estructuras tipadas del flujo en `src/chat/protocols.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q src/chat/protocols.py`
- [x] **T-02** `[RF-01, RF-02]` Implementar fuente única de verdad de intenciones, matriz SoD *allow-list* (`fail-closed`), chips, comandos e íconos en `src/chat/intent_registry.py` y migrar `src/chat/role_help.py` a fachada retrocompatible
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/chat/intent_registry.py src/chat/role_help.py`
- [x] **T-03** `[RF-09]` Agregar migración SQLite idempotente `v4 -> v5` (`chat_bot_eventos` + índices) en `src/orders/schema.py`, crear `src/orders/chat_analytics_repo.py` con sanitización anti-secretos y componerlo en `src/orders/store.py` y `src/orders/__init__.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sqlite_closing.py tests/test_internal_chat.py -q -p no:cacheprovider`

## Fase B · Motor de Intenciones, Grounding, Estado Multi-turno y Fallback/Handoff

- [x] **T-04** `[RF-03, RF-07]` Implementar clasificador ponderado determinista `LocalIntentClassifier` + extracción de entidades + triggers de escalamiento en `src/chat/intent_engine.py`, y delegar `src/chat/intent_parser.py` como fachada retrocompatible
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_internal_chat.py -q -p no:cacheprovider`
- [x] **T-05** `[RF-04]` Implementar puente de *grounding* al catálogo oficial `FICHAS_AYUDA_BOTONES` con citación explícita y filtro SoD en `src/chat/knowledge_grounding.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q src/chat/knowledge_grounding.py`
- [x] **T-06** `[RF-05, RF-06]` Implementar máquina de estado conversacional acotada (`max_turns=5`, *slot filling*, selección de resultados, confirmación pendiente e historial para *handoff*) en `src/chat/conversation_state.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q src/chat/conversation_state.py`
- [x] **T-07** `[RF-07, RF-08]` Implementar motor de fallback en 4 capas anti-bucle y constructor de *handoff* contextual editable para Chat de Equipo en `src/chat/fallback_handoff.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q src/chat/fallback_handoff.py`
- [x] **T-08** `[RF-02, RF-09]` Ampliar `src/chat/formatters.py` (`ubicacion` en `/stock`, formatters para `/full`, `/fabrica`, `/metricas_bot` y cierre de `/pedidos` contextual al rol) y actualizar exportaciones en `src/chat/__init__.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_internal_chat.py -q -p no:cacheprovider`

## Fase C · Interfaz de Usuario (Flet)

- [x] **T-09** `[RF-01, RF-02, RF-05, RF-09]` Crear `src/ui/components/floating_chat_handlers.py` con los handlers operativos (`/full`, `/fabrica`, `/backup` QA-safe con `get_data_dir()`, `/metricas_bot`, `/pedidos` por rol, etc.) y completar `_ICONOS_CHAT` en `src/ui/components/floating_chat.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/ui/components/floating_chat.py src/ui/components/floating_chat_handlers.py`
- [x] **T-10** `[RF-01..RF-10]` Refactorizar `src/ui/components/floating_chat_intents.py` (`< 220` líneas) y extender `src/ui/controllers/chat_controller.py` con burbujas interactivas (acciones sugeridas, confirmación Sí/No, botón abrir pantalla, escalamiento con borrador editable en Chat Equipo y feedback `👍/👎`)
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/ui/components/floating_chat_intents.py src/ui/controllers/chat_controller.py`
- [x] **T-11** `[RF-09]` Crear tarjeta compacta `src/ui/dialogs/analytics_chatbot_card.py` e integrarla en `src/ui/dialogs/analytics_metricas.py` (panel de *Métricas y Rendimiento* para `administrador`)
  - **Verificación:** `.\.venv\Scripts\python.exe -m ruff check src/ui/dialogs/analytics_chatbot_card.py src/ui/dialogs/analytics_metricas.py`

## Fase D · Pruebas Automatizadas

- [x] **T-12** `[RF-01..RF-10]` Crear `tests/test_chatbot_flow_v2.py` cubriendo los 7 escenarios Given/When/Then (SoD fail-closed + bypass `/reposicion`, `/full` y `/fabrica`, `ubicacion` en `/stock`, `/backup` QA-safe, scoring sin colisiones, grounding con Centro de Ayuda y SoD, confirmación `/simular`, multi-turno `/stock`, fallback 4 capas + handoff editable, persistencia SQLite v5 + sanitización + feedback + `/metricas_bot` SoD)
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_chatbot_flow_v2.py tests/test_internal_chat.py -v -p no:cacheprovider`

## Fase E · Refactorización Modular, Documentación y Cierre de Calidad

- [x] **T-13** Refactorización modular anti-monolito: revisar todos los archivos nuevos y modificados asegurando SRP, composición pura, límites de líneas (`< 300` en diálogos y componentes UI), cero `try/except: pass` en backend/core/datos y retrocompatibilidad
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sdd_governance.py tests/test_sqlite_closing.py -q -p no:cacheprovider`
- [x] **T-14** Actualizar `README.md`, `src/README.md`, `MEMORY.md` y fichas en `Documentacion/procedimientos/rol_*.py` si amerita (regenerando PDFs correspondientes y validando `compileall -q Documentacion`)
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q Documentacion`
- [x] **T-15** Ejecutar puertas de CI completas (`ruff check src tests`, `compileall -q src tests`, `pytest tests/ -q -p no:cacheprovider`)
  - **Verificación:** 0 errores de lint, compilación limpia y suite completa en verde
- [x] **T-16** Ejecutar auditoría `sdd-verify`, marcar `tasks.md` y `plan.md` como `Completed` y actualizar `spec.md` y `specs/features/README.md` a `Implemented`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_sdd_governance.py -q -p no:cacheprovider`

---

## Registro de Desviaciones o Notas de Implementación

- Se extrajeron `src/chat/intent_rules.py` (tablas declarativas de reglas) y `src/ui/components/floating_chat_operational.py` (consultas operativas) durante el pase de refactorización modular (T-13) para mantener todos los módulos cohesivos y por debajo de 300 líneas en UI.
- Se preservó el alias retrocompatible `_validar_permiso_intencion` en `src/ui/components/floating_chat_intents.py` para compatibilidad con `tests/test_rol_despachador.py`.

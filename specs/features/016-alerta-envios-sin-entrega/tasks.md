# Desglose de Tareas: 016 - Alerta y Recordatorio de Envíos Despachados sin Confirmación de Entrega

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Completed`

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Fundamentos, Esquema y Configuración

- [x] **T-01** `[RF-02, RF-03, RF-14, RF-15, RF-16]` *(Dominio puro de umbrales y niveles: defaults, lectura desde configuración, validación y etiquetas legibles)* — Archivo(s): `src/orders/envio_alertas.py`
  - **Verificación:** `validar_umbrales` rechaza `<= 0`, `> MAX_UMBRAL_HORAS` y `critico <= alerta`; `clasificar_nivel(80, UmbralesSinEntrega(72, 120))` → `"alerta"` y `clasificar_nivel(130, ...)` → `"critico"`; el módulo no importa `flet` ni `sqlite3`.

- [x] **T-02** `[RF-01, RF-07]` *(Migración aditiva v10: columnas de demora informada en `pedido_envios` + índice de detección)* — Archivo(s): `src/orders/schema.py`
  - **Verificación:** `MigrationStep(10, ...)` agrega `demora_motivo`, `demora_estimada_at`, `demora_registrada_at`, `demora_por` y `idx_pedido_envios_sin_entrega`; aplicar dos veces no falla ni duplica columnas.

- [x] **T-03** `[RF-02, RF-15]` *(Defaults de umbrales de envíos sin entrega en la configuración de alertas)* — Archivo(s): `src/integrations/email_sender.py`
  - **Verificación:** `CONFIG_EMAIL_DEFECTO["alertas"]` expone `horas_sla_sin_entrega=72` y `horas_sla_sin_entrega_critico=120`; una configuración previa sin esas claves sigue cargando con los defaults.

## Fase B · Dominio, Persistencia, API y Alertas

- [x] **T-04** `[RF-01, RF-05, RF-09, RF-10, RF-11]` *(Consulta de solo lectura de envíos despachados sin entrega, con nivel único, exclusión de demoras vigentes y marca de envíos mixtos)* — Archivo(s): `src/orders/order_events_repo.py`
  - **Verificación:** devuelve solo `estado_envio='despachado'` con `entregado_at=''`; excluye pedidos `anulado`/`devuelto` y envíos `entregado`/`cancelado`; aplica demora futura; `pedido_con_envios_activos` es `True` si el pedido tiene otro envío `pendiente`/`armado`; cada `envio_id` aparece una sola vez.

- [x] **T-05** `[RF-07, RF-13]` *(Demora logística informada en `BEGIN IMMEDIATE` con motivo/fecha obligatorios, evento y auditoría)* — Archivo(s): `src/orders/fulfillment_repo.py`, `src/orders/store.py`
  - **Verificación:** rol `administrador`/`despachador`; envío debe estar `despachado`; rechaza motivo vacío, fecha pasada o no parseable; escribe `pedido_eventos` `DEMORA_LOGISTICA_INFORMADA` y `logs_auditoria` `REGISTRAR_DEMORA_LOGISTICA`; los métodos quedan expuestos por `DelegadoAtributo`.

- [x] **T-06** `[RF-04, RF-16]` *(Bloque "envíos despachados sin entrega" en el resumen diario, con conteo por nivel y mensaje explícito sin casos)* — Archivo(s): `src/alertas_programadas.py`
  - **Verificación:** con casos, el cuerpo muestra nivel, pedido, cliente, envío y horas; suma al `total_alertas`; sin casos imprime "sin envíos pendientes de confirmación"; un fallo de la consulta no aborta el resto del resumen.

- [x] **T-07** `[RF-08]` *(Tipo de aviso `recordatorio_entrega` con plantilla que incluye pedido, envío, logística, guía, bultos y días)* — Archivo(s): `src/orders/customer_notifications.py`
  - **Verificación:** `construir_mensaje_cliente_oms(..., tipo_aviso="recordatorio_entrega")` devuelve asunto/cuerpo/WhatsApp; guía vacía se muestra como "guía pendiente"; `registrar_notificacion_cliente_oms` registra `CLIENTE_NOTIFICADO`.

- [x] **T-08** `[RF-05, RF-06, RF-07]` *(Endpoints de bandeja y demora con esquemas Pydantic y roles exactos)* — Archivo(s): `src/api/v1/despacho.py`, `src/api/schemas.py`
  - **Verificación:** `GET /api/v1/despacho/envios/sin-entrega` responde `total`, `por_nivel` y filas; `POST /api/v1/despacho/envios/{id}/demora` valida rol y cuerpo; un rol no autorizado recibe `403`; un envío inexistente/estado inválido recibe `409`.

- [x] **T-09** `[RF-05, RF-06, RF-07, RF-08, RF-11, RF-14]` *(Bandeja Flet: filtro por nivel, orden por antigüedad, acciones entrega/demora/recordatorio y etiquetas accesibles)* — Archivo(s): `src/ui/dialogs/dlg_envios_sin_entrega.py`
  - **Verificación:** lista las filas de la consulta; el nivel se comunica por texto además de color; registrar entrega reutiliza `avanzar_estado_envio`; demora abre formulario con motivo y fecha; recordatorio muestra borrador sin enviar; operable por teclado.

- [x] **T-10** `[RF-05, RF-14]` *(Exponer la bandeja en el coordinador, la fachada y el menú por rol, con kill switch)* — Archivo(s): `src/ui/dialogs/__init__.py`, `src/ui/controllers/dialog_coordinator.py`, `src/flet_gui.py`, `src/ui/components/sidebar_sections.py`, `src/ui/components/admin_operations_bar.py`
  - **Verificación:** `mostrar_envios_sin_entrega` queda reexportado y accesible; visible para `administrador`, `operador`, `despachador` y `consulta`; con `STOCKAGENT_UI_ENVIOS_SIN_ENTREGA=0` la entrada no aparece.

- [x] **T-11** `[RF-03, RF-12]` *(Campos de umbral temprano/crítico en la configuración SMTP, validación y auditoría del cambio)* — Archivo(s): `src/ui/dialogs/dlg_smtp.py`, `src/ui/dialogs/smtp_views.py`, `src/integrations/email_sender.py`
  - **Verificación:** solo `administrador` edita; un valor inválido bloquea el guardado y conserva la configuración previa; un cambio válido registra `UMBRALES_SIN_ENTREGA_ACTUALIZADOS` con valor anterior y nuevo.

- [x] **T-12** `[RF-07, RF-08, RF-11]` *(Mostrar demora vigente y acceso al recordatorio desde el detalle de envíos)* — Archivo(s): `src/ui/dialogs/historial_envios_widget.py`
  - **Verificación:** un envío con demora muestra motivo y fecha estimada; un envío despachado sin entrega ofrece "recordar entrega"; un envío con otros envíos activos se marca como entrega parcial.

## Fase C · Pruebas Automatizadas

- [x] **T-13** `[RF-01, RF-02, RF-05, RF-09, RF-10, RF-11, RF-16]` *(Tests de dominio y consulta: clasificación, escalamiento, exclusiones, demora vencida, envíos mixtos y resumen sin casos)* — Archivo(s): `tests/test_oms_envios_sin_entrega.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_oms_envios_sin_entrega.py -v`

- [x] **T-14** `[RF-03, RF-07, RF-12, RF-13]` *(Tests de acciones: demora válida/inválida, auditoría, cambio de umbral y entrega desde la bandeja)* — Archivo(s): `tests/test_oms_envios_sin_entrega.py`
  - **Verificación:** idem T-13; incluye segunda entrega concurrente rechazada y ausencia de duplicados.

- [x] **T-15** `[RF-05, RF-06, RF-07]` *(Tests de API y SoD: bandeja, demora, entrega y roles no autorizados)* — Archivo(s): `tests/test_oms_envios_sin_entrega.py`
  - **Verificación:** idem T-13; `consulta`/`picker` no ejecutan acciones; la respuesta expone nivel y horas.

- [x] **T-16** `[RF-04, RF-08, RF-14]` *(Tests de plantilla de recordatorio y composición UI/kill switch)* — Archivo(s): `tests/test_oms_envios_sin_entrega.py`
  - **Verificación:** idem T-13; el borrador no se envía automáticamente y el kill switch no rompe la construcción.

## Fase D · Refactorización, Documentación y Cierre de Calidad

- [x] **T-17** *(Refactorización modular anti-monolito: extraer helpers cohesivos, mantener `dlg_envios_sin_entrega.py` `< 300` líneas y sin ciclos de importación)*
  - **Verificación:** revisión manual + `ruff check` sin hallazgos nuevos.

- [x] **T-18** *(Actualizar `README.md` y las fichas `Documentacion/procedimientos/rol_administrador.py` y `rol_despachador.py`; regenerar los PDF correspondientes)* — Archivo(s): `README.md`, `Documentacion/procedimientos/rol_administrador.py`, `Documentacion/procedimientos/rol_despachador.py`
  - **Verificación:** la documentación describe bandeja, demora informada y recordatorio manual; `compileall -q Documentacion` sin errores.

- [x] **T-19** *(Puertas de CI de Python)*
  - **Verificación:** `ruff check src tests` y `compileall -q src tests` limpios; `pytest tests/ -q -p no:cacheprovider` en verde.

- [x] **T-20** *(Auditoría `sdd-verify` y actualización de estados: `tasks.md` → `Completed`, `plan.md` → `Completed`, `spec.md`/catálogo → `Implemented`)*
  - **Verificación:** checklist 1:1 entre `RF-01`…`RF-16`, los 11 escenarios, los tests y el código, sin faltantes.

---

## Registro de Desviaciones o Notas de Implementación

> Registrar aquí cualquier ajuste menor respecto a `plan.md` descubierto durante la ejecución (si cambia el alcance funcional, actualizar primero `spec.md`).

- **T-09/T-17:** la bandeja se dividió en `dlg_envios_sin_entrega.py` (diálogo y acciones, 236 líneas) y `envios_sin_entrega_views.py` (tarjeta y formulario de demora) para mantener los diálogos `< 300` líneas; además se validan motivo y fecha en el cliente antes de llamar al repositorio.
- **T-11/T-17:** el diálogo de umbrales se extrajo de `dlg_smtp.py` a `src/ui/dialogs/smtp_umbrales.py` (con la vista en `smtp_views.py`) porque el módulo SMTP superaba el límite de 300 líneas; `dlg_smtp.py` lo reexporta para conservar la API pública.
- **T-16:** se agregó `test_sidebar_respeta_kill_switch` para cubrir la visibilidad del menú bajo el kill switch y `test_bandeja_ver_pedido_y_demora_resalta_campos` para el acceso 1-clic y la validación visible del formulario de demora (RF-05/RF-14).

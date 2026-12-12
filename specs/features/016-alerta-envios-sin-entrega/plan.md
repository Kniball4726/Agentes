# Plan Técnico: 016 - Alerta y Recordatorio de Envíos Despachados sin Confirmación de Entrega

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed`
- **Fecha:** 2026-12-10
- **ADRs relacionados:** `Ninguno` (lectura sobre `pedido_envios`, migración aditiva v10 y reutilización del motor de alertas existente; sin excepciones a la constitución)

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** la detección es **de solo lectura** sobre `pedido_envios` + `pedidos`. La demora informada se persiste con una migración aditiva e idempotente `v9 -> v10` (`PRAGMA user_version` y `PRAGMA table_info`) y se escribe con `BEGIN IMMEDIATE` dentro de `FulfillmentRepository`. Registrar entrega reutiliza la transacción existente de `avanzar_estado_envio`, sin abrir una segunda ruta de estados.
- [x] **Principio II (IAM / SoD / Seguridad):** el rol se valida en el repositorio/servicio (no solo en la UI). Configurar umbrales exige `administrador`; declarar demora admite `administrador` y `despachador`; registrar entrega usa exactamente los roles del flujo vigente (`despachador`, `operador`, `administrador`). Cada demora, recordatorio y cambio de umbral se audita con usuario y fecha. El recordatorio se genera como borrador y no se envía solo.
- [x] **Principio III (Composición Pura):** la clasificación de niveles y la validación de umbrales viven en un módulo puro (`src/orders/envio_alertas.py`) sin Flet ni SQLite. El repositorio de eventos gana una consulta sin cambiar sus contratos. La UI solo compone y presenta. No se crean ciclos (`src/orders` no importa `src/ui`).
- [x] **Principio IV (Aislamiento Prod/QA):** los umbrales se leen de `email_config.json` del ambiente activo vía `resolver_data_dir_para_raiz(application_root())`; los tests usan bases y `tmp_path`, nunca `data/` ni `Descuentos/`.
- [x] **Principio V (Offline / PWA / Flutter):** la bandeja es Flet nativa; el cliente móvil no cambia en esta feature. La consulta queda disponible por `/api/v1/` para futuras superficies sin lógica duplicada.
- [x] **Principio VI (Calidad y SOP):** matriz de pruebas por escenario, comandos de CI y actualización de `README.md` + fichas `administrador` y `despachador` con regeneración de PDF.

**Resultado:** sin excepciones que requieran ADR.

---

## 2. Resumen de Diseño Técnico

El tramo post-despacho se resuelve con **una consulta de solo lectura** y **una acción transaccional acotada** (demora informada). No se agrega un motor de notificaciones nuevo: el bloque se suma al resumen diario existente y la bandeja consume la misma consulta, garantizando que ambos muestren los mismos números (`RF-15`).

```text
[Config] email_config.json · alertas.horas_sla_sin_entrega{,_critico}
      │
      ├──► [Dominio puro] src/orders/envio_alertas.py
      │        validar_umbrales / clasificar_nivel / horas_efectivas / texto_nivel
      │
      ├──► [Repositorio] OrderEventsRepository.listar_envios_despachados_sin_entrega()
      │        JOIN pedido_envios → pedidos  (estado_envio='despachado', entregado_at='')
      │        + demora: si demora_estimada_at > now → excluido; si venció → antigüedad real
      │        + flag pedido_con_envios_activos (otros pendiente/armado)
      │
      ├──► [Acción] FulfillmentRepository.registrar_demora_logistica()
      │        BEGIN IMMEDIATE: valida rol/estado/motivo/fecha → UPDATE + evento + auditoría
      │
      ├──► [Acción] avanzar_estado_envio(id, 'entregado')  ← flujo vigente reutilizado
      │
      ├──► [Resumen] alertas_programadas.construir_resumen()  → bloque nuevo
      │
      ├──► [Recordatorio] customer_notifications (tipo 'recordatorio_entrega')
      │
      ├──► [UI Flet] dlg_envios_sin_entrega.py + entrada en barra admin / sidebar
      │
      └──► [API v1] GET /despacho/envios/sin-entrega + POST /envios/{id}/demora
```

**Decisiones de diseño:**

- **Unidad de alerta = envío.** La consulta agrupa por `pedido_envios.id`, no por pedido. Un pedido con un envío entregado y otro despachado sin entrega aparece una sola vez por el envío afectado.
- **Nivel único por envío (`RF-10`):** se calcula `crítico` si `horas >= umbral_critico`, si no `alerta`; nunca se emiten dos filas.
- **Demora informada sin cambiar estado (`RF-07`):** se agregan columnas `demora_motivo`, `demora_estimada_at`, `demora_registrada_at`, `demora_por` a `pedido_envios`. Mientras `demora_estimada_at` esté en el futuro, la consulta excluye el envío. Al vencer, vuelve a la bandeja con la antigüedad **real desde `despachado_at`** (regla del spec §7), no desde la demora.
- **Umbrales consistentes (`RF-15`):** una sola función `leer_umbrales_sin_entrega(config)` usada por resumen y bandeja.
- **Recordatorio (`RF-08`):** nuevo tipo de aviso `recordatorio_entrega` en `customer_notifications.py`; se registra con `registrar_notificacion_cliente_oms`, que ya audita `CLIENTE_NOTIFICADO`.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Dominio puro | `src/orders/envio_alertas.py` | Nuevo | `UMBRAL_*`, `leer_umbrales_sin_entrega`, `validar_umbrales`, `clasificar_nivel`, `texto_nivel`, `formatear_antiguedad` (`RF-02`, `RF-03`, `RF-14`, `RF-15`, `RF-16`) |
| Persistencia | `src/orders/order_events_repo.py` | Modificar | `listar_envios_despachados_sin_entrega(horas_alerta, horas_critico, limit, ahora)` + mapeo con `pedido_con_envios_activos` (`RF-01`, `RF-05`, `RF-09`, `RF-10`, `RF-11`) |
| Persistencia | `src/orders/fulfillment_repo.py` | Modificar | `registrar_demora_logistica(envio_id, motivo, fecha_estimada, usuario, rol)` en `BEGIN IMMEDIATE`; limpieza de demora cuando se registra entrega (`RF-07`, `RF-13`) |
| Persistencia | `src/orders/schema.py` | Modificar | Migración aditiva `v10`: columnas de demora en `pedido_envios` + índice `(estado_envio, despachado_at)` |
| Persistencia | `src/orders/store.py` | Modificar | Exponer `listar_envios_despachados_sin_entrega` y `registrar_demora_logistica` por `DelegadoAtributo` |
| Configuración | `src/integrations/email_sender.py` | Modificar | Defaults `horas_sla_sin_entrega=72` y `horas_sla_sin_entrega_critico=120` bajo `alertas` |
| Alertas | `src/alertas_programadas.py` | Modificar | Bloque "ENVÍOS DESPACHADOS SIN ENTREGA" con conteo por nivel y detalle de los más antiguos; suma al `total_alertas` (`RF-04`, `RF-16`) |
| Notificaciones | `src/orders/customer_notifications.py` | Modificar | Tipo `recordatorio_entrega`, etiqueta y plantilla con pedido/envío/logística/guía/bultos/días (`RF-08`) |
| API REST v1 | `src/api/v1/despacho.py`, `src/api/schemas.py` | Modificar | `GET /despacho/envios/sin-entrega` y `POST /despacho/envios/{id}/demora` con esquemas Pydantic y roles exactos (`RF-05`, `RF-06`, `RF-07`) |
| UI Flet | `src/ui/dialogs/dlg_envios_sin_entrega.py` | Nuevo | Bandeja filtrable por nivel, orden por antigüedad, acciones entrega/demora/recordatorio, indicador de envíos mixtos (`RF-05`, `RF-06`, `RF-07`, `RF-08`, `RF-11`, `RF-14`) |
| UI Flet | `src/ui/dialogs/__init__.py`, `src/ui/controllers/dialog_coordinator.py`, `src/flet_gui.py` | Modificar | Reexportar y exponer `mostrar_envios_sin_entrega` (`RF-05`) |
| UI Flet | `src/ui/components/sidebar_sections.py`, `src/ui/components/admin_operations_bar.py` | Modificar | Entrada "Envíos sin entrega" para `administrador`, `operador`, `despachador`, `consulta` (`RF-05`, `RF-14`) |
| UI Flet | `src/ui/dialogs/dlg_smtp.py`, `src/ui/dialogs/smtp_views.py` | Modificar | Campos de umbral temprano/crítico con validación y guardado auditado (`RF-03`, `RF-12`) |
| UI Flet | `src/ui/dialogs/historial_envios_widget.py` | Modificar | Mostrar demora vigente y botón "recordar entrega" (`RF-07`, `RF-08`, `RF-11`) |
| Documentación SOP | `README.md`, `Documentacion/procedimientos/rol_administrador.py`, `rol_despachador.py` | Modificar | Bandeja, demora informada y recordatorio manual |
| Pruebas | `tests/test_oms_envios_sin_entrega.py` | Nuevo | Dominio, repositorio, API y composición UI |

**No se modifica:** máquina de estados (`state_machine.py`), transiciones de `pedido_envios`, stock, `assets/`, `stockagent_mobile/`.

---

## 4. Modelo de Datos y Migraciones SQLite

- **Base afectada:** `pedidos.sqlite3`
- **Versión `PRAGMA user_version`:** `v9 -> v10`
- **Cambios:** `pedido_envios` gana cuatro columnas aditivas:
  - `demora_motivo TEXT NOT NULL DEFAULT ''`
  - `demora_estimada_at TEXT NOT NULL DEFAULT ''` (ISO `YYYY-MM-DD`)
  - `demora_registrada_at TEXT NOT NULL DEFAULT ''`
  - `demora_por TEXT NOT NULL DEFAULT ''`
- **Índice:** `idx_pedido_envios_sin_entrega ON pedido_envios(estado_envio, despachado_at)`.
- **Idempotencia:** `MigrationStep(10, ...)` inspecciona `PRAGMA table_info(pedido_envios)` antes de cada `ALTER TABLE`, igual patrón que `_crear_esquema_split_backorders_v7`. Ejecutar dos veces no falla ni duplica columnas.
- **Compatibilidad:** filas existentes quedan con `demora_* = ''`, comportamiento idéntico al actual (sin demora). No se reescriben datos históricos.
- **Auditoría:** se reutilizan `logs_auditoria` y `pedido_eventos`; no se crean tablas de auditoría nuevas.

**Nota de coordinación de versiones:** 017 usará `v11`, 019 `v12` y 018 `v13` según el orden de implementación acordado (016 → 017 → 019 → 018 → 020). Si el orden cambia, cada feature debe tomar la siguiente versión libre al momento de implementar.

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

### Dominio puro — `src/orders/envio_alertas.py`

```python
UMBRAL_SIN_ENTREGA_HORAS = 72
UMBRAL_SIN_ENTREGA_CRITICO_HORAS = 120
MAX_UMBRAL_HORAS = 24 * 60

@dataclass(frozen=True)
class UmbralesSinEntrega:
    alerta: int
    critico: int

def leer_umbrales_sin_entrega(config_alertas: Mapping[str, Any]) -> UmbralesSinEntrega: ...
def validar_umbrales(alerta: int, critico: int) -> list[str]: ...   # vacía = válido
def clasificar_nivel(horas: float, umbrales: UmbralesSinEntrega) -> str: ...  # "alerta" | "critico"
def texto_nivel(nivel: str) -> str: ...                              # "Alerta temprana" | "Crítico"
```

### Repositorio — `OrderEventsRepository`

```python
def listar_envios_despachados_sin_entrega(
    self,
    horas_sla: int = UMBRAL_SIN_ENTREGA_HORAS,
    limit: int = 100,
    *,
    nivel: str | None = None,          # "alerta" | "critico" | None
    ahora: datetime | None = None,
    horas_critico: int | None = None,
) -> list[dict[str, Any]]: ...
```

Cada fila devuelve: `envio_id`, `pedido_id`, `nota_pedido`, `cliente`, `numero_envio`, `bultos`, `logistica`, `numero_guia`, `despachado_at`, `horas_espera`, `nivel`, `demora_motivo`, `demora_estimada_at`, `pedido_con_envios_activos` (bool).

### Repositorio — `FulfillmentRepository`

```python
def registrar_demora_logistica(
    self,
    envio_id: int,
    *,
    motivo: str,
    fecha_estimada: str,       # YYYY-MM-DD obligatoria
    usuario: str,
    rol: str,                  # administrador | despachador
) -> dict[str, Any]: ...
```

Reglas: envío existente, `estado_envio == 'despachado'`, motivo no vacío (mín. 3, máx. 300), `fecha_estimada` parseable y **posterior a hoy**; registra `pedido_eventos` `DEMORA_LOGISTICA_INFORMADA` y auditoría `REGISTRAR_DEMORA_LOGISTICA`. Idempotente por envío (sobrescribe la demora vigente y audita el cambio).

### API REST v1 (`src/api/v1/despacho.py`)

| Método | Ruta | Roles | Respuesta |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/despacho/envios/sin-entrega` | `administrador`, `operador`, `despachador`, `consulta` | `EnviosSinEntregaResponse` (`total`, `por_nivel`, `envios[]`) |
| `POST` | `/api/v1/despacho/envios/{envio_id}/demora` | `administrador`, `despachador` | `EnvioSinEntregaResponse` actualizado |

- `RegistrarDemoraRequest { motivo: str, fecha_estimada: date }`
- Registrar entrega sigue usando `POST /api/v1/despacho/envios/{envio_id}/estado` con `nuevo_estado="entregado"` (`RF-06`), sin cambios de contrato.

### Eventos de auditoría

| Acción | Cuándo | Detalle mínimo |
| :--- | :--- | :--- |
| `REGISTRAR_DEMORA_LOGISTICA` | Al declarar demora | envío, pedido, motivo, fecha estimada, usuario |
| `CLIENTE_NOTIFICADO` (tipo `recordatorio_entrega`) | Al generar el borrador | canal, envío, días transcurridos |
| `UMBRALES_SIN_ENTREGA_ACTUALIZADOS` | Al guardar umbrales | valor anterior, valor nuevo, usuario |
| `ESTADO_ENVIO_PARCIAL` | Al registrar entrega desde la bandeja | ya existente; no se duplica |

---

## 6. Seguridad, Concurrencia y Resiliencia

- **SoD:** la consulta acepta `consulta` (solo lectura). Demora: `administrador`/`despachador` validado en `registrar_demora_logistica` y en el endpoint. Entrega: roles del flujo vigente. Umbrales: solo `administrador` (UI + validación en el guardado).
- **Concurrencia:** `registrar_demora_logistica` y la entrega usan `BEGIN IMMEDIATE`; si el envío ya no está `despachado`, se rechaza con mensaje de estado actualizado (escenario 7). La bandeja no cachea: cada refresco consulta la base.
- **Validación de umbrales:** `validar_umbrales` rechaza `<= 0`, `> MAX_UMBRAL_HORAS` y `critico <= alerta`; el guardado no modifica el JSON si hay errores y audita solo el cambio efectivo.
- **Resiliencia del resumen:** el bloque nuevo se calcula dentro de `construir_resumen`; si la consulta lanza, se captura y se informa "no se pudo calcular" sin abortar el resto del resumen (consistente con el estilo actual de `alertas_programadas`).
- **Privacidad:** la bandeja no expone documento ni datos de contacto; solo cliente, guía y logística ya visibles en el pedido.
- **Kill switch:** `STOCKAGENT_UI_ENVIOS_SIN_ENTREGA=0` oculta la entrada de UI; el resumen y la API siguen disponibles (no hay cambio de datos).

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo objetivo |
| :--- | :--- | :--- |
| 1 · Detección y clasificación (`RF-01`, `RF-02`, `RF-05`) | Unitario repositorio + dominio | `tests/test_oms_envios_sin_entrega.py` |
| 2 · Escalamiento a crítico sin duplicar (`RF-02`, `RF-10`) | Unitario repositorio | idem |
| 3 · Registrar entrega desde alerta (`RF-06`, `RF-09`) | Integración con SQLite temporal | idem |
| 4 · Demora informada (`RF-07`, `RF-13`) | Integración + auditoría | idem |
| 5 · Demora sin motivo/fecha inválida (`RF-07`) | Unitario de validación | idem |
| 6 · Recordatorio al cliente (`RF-08`, `RF-13`) | Unitario de plantilla + evento | idem |
| 7 · Entrega concurrente (`RF-09`, `RF-10`) | Integración: segunda acción rechazada | idem |
| 8 · Pedido con envíos mixtos (`RF-11`) | Unitario repositorio (`pedido_con_envios_activos`) | idem |
| 9 · Umbral inválido (`RF-03`, `RF-12`) | Unitario `validar_umbrales` + guardado | idem |
| 10 · Rol no autorizado (`RF-06`, `RF-12`) | API/seguridad | idem |
| 11 · Sin casos pendientes (`RF-16`) | Unitario resumen | idem |

**Pruebas clave:**

- Envío `despachado` con `entregado_at=''` y 80 h → `nivel="alerta"`; con 130 h → `nivel="critico"` y una sola fila.
- Envío `entregado`, `cancelado` o pedido `anulado`/`devuelto` → no aparece.
- Demora con `fecha_estimada` futura → excluido; demora vencida → reaparece con antigüedad desde `despachado_at`.
- `registrar_demora_logistica` sin motivo, con fecha pasada o rol `operador` → `OrderValidationError` y sin cambios.
- Registrar entrega desde la bandeja ejecuta `avanzar_estado_envio` y el envío desaparece.
- `construir_resumen` incluye el bloque y, sin casos, el texto "sin envíos pendientes de confirmación".
- La migración v10 se aplica dos veces sin error y sin duplicar columnas.
- Ningún test escribe en `data/` ni `Descuentos/`.

**Comandos de verificación requeridos:**

- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests`
- `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`
- No aplica `tsc` (no se toca `assets/`) ni `flutter` (no se toca `stockagent_mobile/`).

---

## 8. Riesgos y Plan de Rollback

| Riesgo | Probabilidad | Mitigación |
| :--- | :--- | :--- |
| Duplicar la fila cuando el envío escala de alerta a crítico | Media | La consulta agrupa por `envio_id` y calcula un único `nivel`; test explícito de escalamiento. |
| Demora informada "esconde" un envío para siempre | Media | Fecha obligatoria y futura; al vencer vuelve a la bandeja con antigüedad real. |
| Umbrales distintos entre resumen y bandeja | Baja | Una sola función `leer_umbrales_sin_entrega` y una sola consulta. |
| Consulta lenta con muchos envíos | Baja | Índice `(estado_envio, despachado_at)`, `LIMIT` acotado (máx. 500) y cálculo de horas en Python sobre filas filtradas. |
| Cambio de umbral concurrente con una bandeja abierta | Baja | La bandeja relee la configuración al refrescar; no se reescribe historial. |
| Migración v10 choca con otra feature | Baja | `PRAGMA table_info` idempotente y coordinación de versiones documentada en §4. |

**Plan de rollback:**

1. `STOCKAGENT_UI_ENVIOS_SIN_ENTREGA=0` oculta la entrada de UI sin desplegar código.
2. Retiro completo: eliminar `src/orders/envio_alertas.py`, `src/ui/dialogs/dlg_envios_sin_entrega.py` y `tests/test_oms_envios_sin_entrega.py`; revertir el bloque de `alertas_programadas.py`, los endpoints y las entradas de menú.
3. La migración v10 es aditiva: las columnas de demora quedan con `''` y no afectan consultas previas. No se borran datos.

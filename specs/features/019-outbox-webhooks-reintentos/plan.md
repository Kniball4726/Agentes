# Plan Técnico: 019 - Entrega Confiable de Webhooks (Outbox, Reintentos y Dead-Letter)

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Draft`
- **Fecha:** 2026-12-10
- **ADRs relacionados:** `Ninguno` (outbox transaccional en `pedidos.sqlite3`, migración aditiva v12 y worker propio; sin excepciones a la constitución)

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** la outbox vive en `pedidos.sqlite3` con migración aditiva e idempotente `v11 -> v12` (`PRAGMA user_version`, `CREATE TABLE IF NOT EXISTS`). Encolar es una transacción corta `BEGIN IMMEDIATE`; cada intento HTTP se ejecuta **fuera** de la transacción de negocio (`RF-15`). La entrega se persiste antes de enviar (`RF-01`).
- [x] **Principio II (IAM / SoD / Seguridad):** solo `administrador` opera la cola y reintenta; `master` queda fuera por constitución. Se conservan anti-SSRF (`validar_url_externa_segura`), HMAC (`firmar_payload_hmac`), TLS estricto, sin redirecciones, timeout y secreto cifrado. Nunca se registran secretos en `ultimo_error`.
- [x] **Principio III (Composición Pura):** la outbox es un módulo de infraestructura independiente (`src/webhook_outbox.py`) que no importa `src/ui` ni `src/orders`; usa `sqlite_connection` y rutas del ambiente. `webhook_manager` solo encola y despierta al worker. Sin ciclos: `src/orders` ya importa `webhook_manager` de forma diferida y la outbox no lo importa.
- [x] **Principio IV (Aislamiento Prod/QA):** la base se resuelve con `resolver_data_dir_para_raiz(application_root())`; los tests inyectan `db_path` en `tmp_path` y nunca envían HTTP real.
- [x] **Principio V (Offline / PWA / Flutter):** no aplica cambio móvil. El worker es un hilo de fondo del servidor, igual patrón que `PlanificadorAlertas`.
- [x] **Principio VI (Calidad y SOP):** matriz de pruebas sin HTTP real, CI y actualización de `README.md` + ficha `administrador` con PDF.

**Resultado:** sin excepciones que requieran ADR.

---

## 2. Resumen de Diseño Técnico

Se reemplaza el `fire-and-forget` por un **outbox transaccional** con worker de reintentos. El contrato de eventos no cambia (`EVENTOS_DISPONIBLES` intacto); solo se agrega un identificador estable para deduplicación en el receptor (`RF-18`).

```text
[Origen: UI / Orders]
      │  despachar_evento_webhook(evento, datos, clave_idempotencia=...)
      ▼
[webhook_manager] ── encolar (BEGIN IMMEDIATE, < 100 ms) ──► [pedidos.sqlite3]
      │                                                        webhook_eventos
      │                                                        webhook_entregas (1 por webhook)
      └── despertar() no bloqueante ──► [Worker thread]
                                             │ cada 15 s / al despertar
                                             ├─ reclamar lote (lock_token + lock_hasta)
                                             ├─ _enviar_http_detallado (anti-SSRF + HMAC)
                                             ├─ clasificar: enviado | transitorio | permanente
                                             ├─ transitorio → pendiente + backoff
                                             └─ agotado → dead-letter visible
                                                   │
[UI admin] ◄── panel de salud / dead-letter / reintento manual ──┘
```

**Decisiones de diseño:**

- **Dos tablas:** `webhook_eventos` guarda el payload una sola vez por evento (con `clave_idempotencia` opcional), y `webhook_entregas` una fila por webhook destino. Esto permite estados independientes por destino y evita duplicar el JSON.
- **Identificador estable (`RF-02`):** `webhook_eventos.id` es un UUID4 generado al encolar; se incluye en el payload como `event_id`. Los reintentos reutilizan el mismo.
- **Deduplicación (`RF-07`):** si el llamador provee `clave_idempotencia`, un índice único parcial evita crear un segundo evento para la misma clave; si no la provee, cada generación es un evento nuevo (no se inventan colisiones por payload).
- **Clasificación (`RF-04`, `RF-05`):** 2xx → `enviado`; `408`, `429`, `5xx`, timeout, DNS, red y error de conexión → `transitorio`; resto de `4xx`, URL inválida y payload sobredimensionado → `permanente`. `Retry-After` de 429 se respeta dentro del máximo configurado.
- **Backoff:** `espera = min(espera_base * 2 ** (intentos - 1), espera_max)` con `espera_base=60 s` y `espera_max=24 h`; máximo 5 intentos. Todo configurable sin migración.
- **Concurrencia (`RF-17`):** reclamo atómico con `UPDATE ... WHERE id IN (SELECT ... estado='pendiente' ...)` dentro de `BEGIN IMMEDIATE`, asignando `lock_token` único y `lock_hasta`. Un `en_curso` con lock vencido vuelve a `pendiente` al inicio de cada ciclo (`RF-16`).
- **Pausa (`RF-08`):** al desactivar un webhook, sus pendientes pasan a `pausado`; al reactivarlo vuelven a `pendiente` salvo que excedan la retención. Al eliminarlo, pasan a `huerfano` (`RF-09`).
- **Degradación segura:** si la outbox no puede persistir (base bloqueada o corrupta), se registra el error y se cae al despacho directo actual para no perder el evento, dejando traza en el log. La persistencia normal es la ruta principal.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Persistencia · Esquema | `src/orders/schema.py` | Modificar | Migración aditiva `v12`: tablas e índices de outbox (`RF-01`, `RF-02`, `RF-03`, `RF-07`, `RF-16`, `RF-17`) |
| Infra · Outbox | `src/webhook_outbox.py` | Nuevo | `encolar_evento`, `reclamar_lote`, `marcar_resultado`, `listar_entregas`, `resumen_salud`, `reintentar_manual`, `purgar`, `clasificar_resultado` (`RF-01`…`RF-14`) |
| Infra · Configuración | `src/webhook_outbox_config.py` | Nuevo | Lectura/escritura de `data/webhook_outbox_config.json` (intentos, backoff, retención) |
| Infra · Worker | `src/webhook_outbox_worker.py` | Nuevo | Hilo periódico, recuperación de locks, pausa/reanudación, purga (`RF-04`, `RF-06`, `RF-08`, `RF-16`, `RF-17`) |
| Infra · Webhooks | `src/webhook_manager.py` | Modificar | `despachar_evento_webhook` encola y despierta; `_enviar_http_detallado` devuelve código/error/`Retry-After`; `_enviar_http` conserva la tupla por compatibilidad (`RF-14`, `RF-18`) |
| Infra · Webhooks | `src/webhook_manager.py` | Modificar | `guardar_webhook`/`eliminar_webhook` notifican a la outbox para pausar/reanudar/huerfanizar (`RF-08`, `RF-09`) |
| Arranque | `src/server_app/flet_patch.py` | Modificar | `iniciar_worker_outbox()` junto a `iniciar_planificador()` |
| Alertas | `src/alertas_programadas.py` | Modificar | Bloque breve "Webhooks en dead-letter: N" sin alterar el resto del resumen |
| API REST v1 | `src/api/v1/oms.py` (nuevo) o `sistema.py`, `src/api/schemas.py` | Modificar | `GET /api/v1/webhooks/salud` y `POST /api/v1/webhooks/entregas/{id}/reintentar` con rol `administrador` (`RF-10`, `RF-11`, `RF-12`) |
| UI Flet | `src/ui/dialogs/dlg_webhook_outbox.py` | Nuevo | Panel de salud, filtros, detalle de error, dead-letter y reintento manual (`RF-10`, `RF-11`, `RF-12`) |
| UI Flet | `src/ui/dialogs/__init__.py`, `dialog_coordinator.py`, `flet_gui.py`, `sidebar_sections.py` | Modificar | Exponer "Cola de Webhooks" para `administrador` (`RF-10`, `RF-11`) |
| Documentación SOP | `README.md`, `Documentacion/procedimientos/rol_administrador.py` | Modificar | Cola, reintentos y dead-letter |
| Pruebas | `tests/test_webhook_outbox.py` | Nuevo | Encolado, clasificación, backoff, locks, reinicio, purga, roles |
| Pruebas | `tests/test_webhook_manager.py` | Modificar | Ajustar al encolado y aislar la base de outbox a `tmp_path` |

**No se modifica:** `EVENTOS_DISPONIBLES`, payloads de eventos existentes, `src/orders/fulfillment_repo.py` (sigue llamando `despachar_evento_webhook`), stock, `assets/`, `stockagent_mobile/`.

---

## 4. Modelo de Datos y Migraciones SQLite

- **Base afectada:** `pedidos.sqlite3`
- **Versión `PRAGMA user_version`:** `v11 -> v12`
- **Tablas nuevas:**

```sql
CREATE TABLE IF NOT EXISTS webhook_eventos (
    id TEXT PRIMARY KEY,                       -- uuid4 hex, estable entre reintentos
    evento TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    clave_idempotencia TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS webhook_entregas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    evento_id TEXT NOT NULL REFERENCES webhook_eventos(id) ON DELETE CASCADE,
    webhook_id TEXT NOT NULL,
    url TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (
        estado IN ('pendiente','en_curso','enviado','fallido','agotado','pausado','huerfano')
    ),
    intentos INTEGER NOT NULL DEFAULT 0,
    ultimo_error TEXT NOT NULL DEFAULT '',
    ultimo_intento_at TEXT NOT NULL DEFAULT '',
    proximo_intento_at TEXT NOT NULL DEFAULT '',
    lock_token TEXT NOT NULL DEFAULT '',
    lock_hasta TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (evento_id, webhook_id)
);

CREATE INDEX IF NOT EXISTS idx_webhook_entregas_pendientes
    ON webhook_entregas(estado, proximo_intento_at);
CREATE INDEX IF NOT EXISTS idx_webhook_entregas_webhook
    ON webhook_entregas(webhook_id, estado);
CREATE UNIQUE INDEX IF NOT EXISTS idx_webhook_eventos_clave
    ON webhook_eventos(clave_idempotencia)
    WHERE clave_idempotencia != '';
```

- **Idempotencia:** `MigrationStep(12, ...)` usa `CREATE TABLE/INDEX IF NOT EXISTS`, seguro en reejecución.
- **Compatibilidad:** sin datos previos de outbox; las entregas históricas no existían. `webhooks.json` conserva su formato de lista.
- **Configuración (`data/webhook_outbox_config.json`):**

```json
{
  "max_intentos": 5,
  "espera_base_segundos": 60,
  "espera_max_segundos": 86400,
  "reintento_manual_max": 5,
  "retencion_enviados_dias": 30,
  "retencion_agotados_dias": 90,
  "worker_intervalo_segundos": 15,
  "lock_segundos": 120
}
```

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

### Infra — `src/webhook_outbox.py`

```python
ESTADOS_ENTREGA: tuple[str, ...] = (
    "pendiente", "en_curso", "enviado", "fallido", "agotado", "pausado", "huerfano",
)

@dataclass(frozen=True)
class ResultadoIntento:
    ok: bool
    codigo: int | None
    mensaje: str
    retry_after_segundos: int | None = None

def encolar_evento(
    evento: str,
    datos: Mapping[str, Any],
    *,
    clave_idempotencia: str = "",
    destinos: Sequence[Mapping[str, Any]] | None = None,
    db_path: Path | str | None = None,
) -> list[int]: ...

def clasificar_resultado(resultado: ResultadoIntento) -> str: ...  # "enviado"|"transitorio"|"permanente"

def reclamar_lote(limit: int = 20, *, db_path: Path | str | None = None) -> list[dict[str, Any]]: ...
def marcar_resultado(entrega_id: int, resultado: ResultadoIntento, *, db_path=...) -> dict[str, Any]: ...
def listar_entregas(*, webhook_id=None, estado=None, desde=None, hasta=None, limit=200, db_path=None) -> list[dict]: ...
def resumen_salud(*, db_path=None) -> list[dict[str, Any]]: ...
def reintentar_manual(entrega_id: int, *, usuario: str, rol: str, db_path=None) -> dict[str, Any]: ...
def pausar_por_webhook(webhook_id: str, *, db_path=None) -> int: ...
def reanudar_por_webhook(webhook_id: str, *, db_path=None) -> int: ...
def huerfanizar_por_webhook(webhook_id: str, *, db_path=None) -> int: ...
def purgar(*, ahora=None, db_path=None) -> dict[str, int]: ...
```

### Worker — `src/webhook_outbox_worker.py`

```python
class WorkerOutboxWebhooks(threading.Thread):
    def detener(self) -> None: ...
    def run(self) -> None: ...           # ciclo + recuperación de locks

def iniciar_worker_outbox() -> None: ...
def detener_worker_outbox() -> None: ...   # usado por tests
def despertar() -> None: ...               # señal no bloqueante tras encolar
```

### `src/webhook_manager.py`

```python
def despachar_evento_webhook(
    evento: str,
    datos: dict[str, Any],
    *,
    clave_idempotencia: str = "",       # NUEVO, opcional y retrocompatible
) -> None: ...                          # encola + despierta; fallback directo si la outbox falla

def _enviar_http_detallado(url, payload, *, secreto="") -> ResultadoIntento: ...
def _enviar_http(url, payload, *, secreto="") -> tuple[bool, str]: ...  # se mantiene
```

Payload enviado (contrato sin cambios + identificador):

```json
{
  "event": "PEDIDO_ENTREGADO",
  "timestamp": "2026-12-10 12:00:00",
  "event_id": "8f14e45fceea167a5a36dedd4bea2543",
  "data": { "...": "sin cambios" }
}
```

### API REST v1

| Método | Ruta | Rol | Respuesta |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/webhooks/salud` | `administrador` | salud por webhook + conteos por estado |
| `GET` | `/api/v1/webhooks/entregas` | `administrador` | lista filtrable (`webhook_id`, `estado`, `desde`, `hasta`) |
| `POST` | `/api/v1/webhooks/entregas/{id}/reintentar` | `administrador` | entrega reiniciada + auditoría |

### Eventos de auditoría

| Acción | Cuándo | Detalle mínimo |
| :--- | :--- | :--- |
| `WEBHOOK_REINTENTO_MANUAL` | Reintento desde panel/API | entrega, webhook, evento, usuario, intentos previos |
| `WEBHOOK_CONFIG_ACTUALIZADA` | Cambio de parámetros | valores anteriores/nuevos, usuario |
| `WEBHOOK_PURGA` | Purga programada | enviados/agotados eliminados |

---

## 6. Seguridad, Concurrencia y Resiliencia

- **SoD:** `listar_entregas`, `resumen_salud` y `reintentar_manual` exigen `administrador` en API y servicio. La outbox no otorga permisos sobre pedidos.
- **Anti-SSRF y HMAC (`RF-14`):** cada intento revalida URL con `validar_url_externa_segura(resolver_dns=True)` y firma con el secreto descifrado; se conserva `NoRedirectHandler`, TLS estricto y `timeout=8`. Los secretos nunca se escriben en `ultimo_error` (se recorta y se sanea).
- **Concurrencia (`RF-17`):** reclamo atómico en `BEGIN IMMEDIATE` con `lock_token = uuid4().hex` y `lock_hasta`. Solo el worker que ganó el `UPDATE` envía. La recuperación de locks vencidos vuelve a `pendiente` con `intentos` intactos.
- **Reinicio (`RF-16`):** al arrancar, el worker convierte `en_curso` con lock vencido en `pendiente`. Las entregas ya `enviado` no se vuelven a tocar.
- **Pausa/reanudación (`RF-08`, `RF-09`):** `guardar_webhook`/`eliminar_webhook` invocan `pausar_por_webhook`/`reanudar_por_webhook`/`huerfanizar_por_webhook`. Los `huerfano` se muestran con URL vacía y no se envían.
- **Purga (`RF-13`):** diaria; elimina solo `enviado`/`agotado` vencidos y nunca `pendiente`/`en_curso`/`pausado`.
- **Resiliencia del encolado:** si la base falla, `despachar_evento_webhook` registra `logger.exception` y despacha directo en un hilo (comportamiento anterior). No se usa `except: pass`.
- **Observabilidad:** `resumen_salud` devuelve último éxito, fallos consecutivos, pendientes, agotados y edad del pendiente más antiguo; el resumen diario muestra el conteo de dead-letter.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo objetivo |
| :--- | :--- | :--- |
| 1 · Entrega exitosa (`RF-01`, `RF-02`, `RF-03`) | Integración SQLite + HTTP fake | `tests/test_webhook_outbox.py` |
| 2 · Fallo transitorio y reintento (`RF-04`, `RF-06`) | Unitario clasificación + backoff | idem |
| 3 · Error permanente (`RF-05`) | Unitario clasificación | idem |
| 4 · Proceso interrumpido (`RF-16`) | Integración: lock vencido → pendiente | idem |
| 5 · Webhook desactivado (`RF-08`) | Integración pausa/reanudación | idem |
| 6 · Webhook eliminado (`RF-09`) | Integración huerfanización | idem |
| 7 · Reintento manual (`RF-11`) | Integración + auditoría | idem |
| 8 · Duplicado (`RF-07`, `RF-02`) | Unicidad `(evento_id, webhook_id)` + clave idempotente | idem |
| 9 · Rol no autorizado (`RF-11`) | API/seguridad | idem |
| 10 · Retención (`RF-13`) | Unitario `purgar` con fechas | idem |
| 11 · Payload y SSRF (`RF-14`) | Unitario con URL inválida y payload grande | idem |

**Pruebas clave:**

- `encolar_evento` con dos webhooks suscritos crea 2 entregas con el mismo `evento_id` y un solo payload.
- Reencolar con la misma `clave_idempotencia` no crea un segundo evento; devuelve las entregas existentes.
- `clasificar_resultado`: 200/204 → `enviado`; 400/401/403/404/422 → `permanente`; 408/429/500/503/timeout/DNS → `transitorio`.
- 429 con `Retry-After: 120` programa `proximo_intento_at` según ese valor (tope configurado).
- `reclamar_lote` con dos llamadas concurrentes entrega filas disjuntas.
- `en_curso` con `lock_hasta` vencido vuelve a `pendiente`; `enviado` no se reenvía.
- `reintentar_manual` sobre `enviado` → rechazado; sobre `agotado` → vuelve a `pendiente` y audita.
- `purgar` elimina enviados > 30 días y agotados > 90 días, conserva pendientes.
- No se realiza HTTP real: `_enviar_http_detallado` se inyecta como fake.
- `tests/test_webhook_manager.py` se actualiza para parchear `_ruta_outbox_db()` a `tmp_path`.
- Ningún test escribe en `data/` ni `Descuentos/`.

**Comandos de verificación requeridos:**

- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests`
- `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`
- No aplica `tsc` ni `flutter`.

---

## 8. Riesgos y Plan de Rollback

| Riesgo | Probabilidad | Mitigación |
| :--- | :--- | :--- |
| El worker envía dos veces por carrera de locks | Baja | Reclamo atómico con `lock_token` y `lock_hasta`; test de concurrencia. |
| La outbox crece sin límite | Media | Purga diaria configurable; índices por estado/fecha; panel muestra pendientes y agotados. |
| Un error permanente se reintenta por clasificación laxa | Baja | Tabla explícita de códigos; test por cada familia (2xx, 4xx, 408/429, 5xx, red). |
| Cambiar `despachar_evento_webhook` rompe llamadas existentes | Media | Parámetro nuevo opcional, firma retrocompatible; `tests/test_webhook_manager.py` ajustado; fallback directo. |
| Migración v12 choca con otra feature | Baja | `IF NOT EXISTS` y coordinación de versiones (§4). |
| `ultimo_error` filtra secretos | Baja | Se guarda solo código/motivo HTTP; se sanea y recorta a 500 caracteres. |

**Plan de rollback:**

1. `STOCKAGENT_WEBHOOK_OUTBOX=0` hace que `despachar_evento_webhook` use el despacho directo anterior sin tocar la base.
2. Retiro completo: eliminar `src/webhook_outbox*.py`, `src/ui/dialogs/dlg_webhook_outbox.py`, `tests/test_webhook_outbox.py`; revertir `despachar_evento_webhook`, el arranque del worker y las entradas de menú.
3. Las tablas `webhook_eventos`/`webhook_entregas` pueden quedar vacías sin afectar el funcionamiento previo; no se borran datos de negocio.

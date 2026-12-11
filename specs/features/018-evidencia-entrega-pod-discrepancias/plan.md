# Plan Técnico: 018 - Evidencia de Entrega (POD) y Discrepancias de Bultos

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Draft`
- **Fecha:** 2026-12-10
- **ADRs relacionados:** `Ninguno` (evidencia inmutable en `pedido_envios`, tabla de discrepancias con migración aditiva v13 y contrato móvil existente)

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** la transición a `entregado`, el guardado de evidencia y el alta de la discrepancia ocurren en **una sola transacción** `BEGIN IMMEDIATE` (`RF-07`, `RF-04`). Migración aditiva e idempotente `v12 -> v13` con `PRAGMA table_info` + `CREATE TABLE IF NOT EXISTS`.
- [x] **Principio II (IAM / SoD / Seguridad):** registrar evidencia valida roles del flujo de despacho en el repositorio; resolver discrepancias es **exclusivo de `administrador`** y se valida en el repositorio, no solo en la UI. Todo texto libre se sanea contra XSS, fórmulas y caracteres de control (`RF-16`). La evidencia es inmutable: una corrección se agrega como nota auditada.
- [x] **Principio III (Composición Pura):** la validación/sanitización de evidencia vive en un módulo sin Flet (`src/orders/pod_helpers.py`); `FulfillmentRepository` orquesta la transacción. La UI consume; no decide permisos.
- [x] **Principio IV (Aislamiento Prod/QA):** bases del ambiente activo; tests con SQLite temporal y `tmp_path`, sin tocar `data/` ni `Descuentos/`.
- [x] **Principio V (Offline / PWA / Flutter):** el cliente móvil usa el mismo contrato `/api/v1/`, con campos nuevos opcionales que pasan a obligatorios para `entregado`. Objetivos táctiles de 48 dp, teclado numérico para bultos y almacenamiento cifrado ya existente; no se agregan colas nuevas.
- [x] **Principio VI (Calidad y SOP):** matriz de pruebas, CI de Python y Flutter, y actualización de `README.md` + fichas `administrador`, `operador` y `despachador` con PDF.

**Resultado:** sin excepciones que requieran ADR.

---

## 2. Resumen de Diseño Técnico

La entrega deja de ser un cambio de estado sin prueba y pasa a ser un **acto documentado e inmutable** con una consecuencia separada: si los bultos no coinciden, se crea una discrepancia que **no bloquea** el cierre (`RF-04`, `RF-07`).

```text
[UI escritorio]  dlg_entrega_evidencia.py ─┐
[UI móvil]       dispatch_tab.dart ────────┼──► POST /api/v1/despacho/envios/{id}/entrega
[API v1]         EvidenciaEntregaRequest ──┘
                                              │
                                              ▼
                       FulfillmentRepository.registrar_entrega_con_evidencia()
                       BEGIN IMMEDIATE
                         ├─ valida estado == 'despachado' (RF-13)
                         ├─ sanitiza receptor/documento/observación (RF-16)
                         ├─ UPDATE pedido_envios: entregado + evidencia
                         ├─ si bultos_recibidos != bultos_declarados → INSERT discrepancia (RF-04)
                         ├─ recalcular_estado_pedido_en_tx (no bloquea por discrepancia)
                         └─ evento ENTREGA_CON_EVIDENCIA + auditoría
                                              │
              ┌───────────────────────────────┼───────────────────────────┐
              ▼                               ▼                           ▼
   historial_envios_widget        dlg_discrepancias.py          alertas_programadas
   (evidencia visible)            (bandeja admin + resolver)    (conteo de pendientes)
```

**Decisiones de diseño:**

- **Evidencia en `pedido_envios`, no en tabla aparte.** Son datos 1:1 con el envío, inmutables y de lectura frecuente. `bultos_recibidos` es `NULL` para envíos heredados (sin evidencia), lo que permite distinguir "sin evidencia" de "0 bultos".
- **Discrepancia en tabla propia.** Permite estado, resolución y auditoría sin reescribir la evidencia. `UNIQUE(envio_id)` garantiza una sola discrepancia por envío (no se duplica si se reintenta).
- **No bloquea el cierre:** la transición a `entregado` se completa siempre; la discrepancia queda `pendiente`. El pedido recalcula su ciclo con la lógica existente y no queda retenido por el faltante.
- **Contrato móvil:** se agrega `POST /api/v1/despacho/envios/{envio_id}/entrega` con `EvidenciaEntregaRequest`. Se mantiene `POST /envios/{id}/estado` para `despachado`/`armado`/`cancelado`; si recibe `entregado` **sin evidencia**, responde `422` con mensaje claro. El móvil se actualiza en la misma feature para enviar la evidencia.
- **Sanitización:** `sanitizar_texto_evidencia` elimina caracteres de control, recorta longitudes, normaliza espacios y deja el texto plano; la exportación usa `sanitizar_fila_excel` para neutralizar fórmulas. Flet no interpreta HTML, y la API devuelve JSON, por lo que no hay ejecución de XSS.
- **Inmutabilidad:** no hay endpoint de edición de evidencia. Una corrección se registra como `pedido_eventos` `NOTA_CORRECCION_EVIDENCIA` con usuario y fecha.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Dominio puro | `src/orders/pod_helpers.py` | Nuevo | `TIPOS_RESOLUCION`, `validar_evidencia`, `sanitizar_texto_evidencia`, `calcular_diferencia`, `requiere_observacion` (`RF-01`…`RF-06`, `RF-16`) |
| Persistencia | `src/orders/fulfillment_repo.py` | Modificar | `registrar_entrega_con_evidencia`, `listar_discrepancias`, `resolver_discrepancia`, `obtener_discrepancia_por_envio`; delega `avanzar_estado_envio` en un helper común (`RF-01`…`RF-09`, `RF-13`, `RF-14`) |
| Persistencia | `src/orders/schema.py` | Modificar | Migración aditiva `v13`: columnas POD en `pedido_envios` + tabla `pedido_envio_discrepancias` + índices |
| Persistencia | `src/orders/store.py` | Modificar | Exponer los métodos nuevos por `DelegadoAtributo` |
| API REST v1 | `src/api/v1/despacho.py`, `src/api/schemas.py` | Modificar | `POST /envios/{id}/entrega`, `GET /despacho/discrepancias`, `POST /despacho/discrepancias/{id}/resolver`; campos POD en `EnvioParcialResponse` (`RF-08`, `RF-09`, `RF-12`, `RF-15`) |
| UI Flet | `src/ui/dialogs/dlg_entrega_evidencia.py` | Nuevo | Formulario receptor/documento/bultos/observación, comparación con bultos declarados y validación visual (`RF-01`…`RF-06`) |
| UI Flet | `src/ui/dialogs/dlg_discrepancias.py` | Nuevo | Bandeja admin con filtros y resolución (`RF-08`, `RF-09`) |
| UI Flet | `src/ui/dialogs/historial_envios_widget.py`, `historial_detalle.py` | Modificar | Mostrar evidencia y estado de discrepancia; abrir formulario si el envío está despachado (`RF-11`) |
| UI Flet | `src/ui/dialogs/__init__.py`, `dialog_coordinator.py`, `flet_gui.py`, `sidebar_sections.py`, `admin_operations_bar.py` | Modificar | Exponer entrega y bandeja de discrepancias según rol (`RF-08`, `RF-11`) |
| Alertas | `src/alertas_programadas.py` | Modificar | Conteo de discrepancias pendientes en el resumen (`RF-10`) |
| Móvil Flutter | `stockagent_mobile/lib/models/oms_models.dart` | Modificar | Campos POD + estado de discrepancia en `PartialShipment` (`RF-11`, `RF-12`) |
| Móvil Flutter | `stockagent_mobile/lib/services/api_oms_extension.dart` | Modificar | `registrarEntregaConEvidencia(envioId, ...)` contra `/api/v1/` (`RF-12`) |
| Móvil Flutter | `stockagent_mobile/lib/screens/tabs/dispatch_tab.dart` | Modificar | Formulario móvil con teclado numérico, 48 dp y validación (`RF-01`, `RF-02`, `RF-06`, `RF-12`) |
| Documentación SOP | `README.md`, `Documentacion/procedimientos/rol_administrador.py`, `rol_operador.py`, `rol_despachador.py` | Modificar | Evidencia de entrega y resolución de discrepancias |
| Pruebas | `tests/test_oms_pod_discrepancias.py`, `tests/test_api_pod.py` | Nuevo | Dominio, transacción, discrepancias, API y roles |
| Pruebas | `tests/test_oms_split_backorders.py`, `tests/test_api_v1.py` | Modificar | Entregas existentes ahora requieren evidencia en el endpoint de envío |
| Pruebas Flutter | `stockagent_mobile/test/oms_pod_test.dart` | Nuevo | Parseo del modelo y envío de evidencia |

**No se modifica:** máquina de estados, cálculo de bultos declarados, asignación FIFO, stock físico, `assets/`.

---

## 4. Modelo de Datos y Migraciones SQLite

- **Base afectada:** `pedidos.sqlite3`
- **Versión `PRAGMA user_version`:** `v12 -> v13`
- **Columnas nuevas en `pedido_envios`** (aditivas, `NULL`/`''` para filas heredadas):

```sql
ALTER TABLE pedido_envios ADD COLUMN receptor TEXT NOT NULL DEFAULT '';
ALTER TABLE pedido_envios ADD COLUMN receptor_documento TEXT NOT NULL DEFAULT '';
ALTER TABLE pedido_envios ADD COLUMN bultos_recibidos INTEGER DEFAULT NULL;
ALTER TABLE pedido_envios ADD COLUMN observacion_entrega TEXT NOT NULL DEFAULT '';
ALTER TABLE pedido_envios ADD COLUMN evidencia_registrada_at TEXT NOT NULL DEFAULT '';
```

- **Tabla nueva:**

```sql
CREATE TABLE IF NOT EXISTS pedido_envio_discrepancias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    envio_id INTEGER NOT NULL REFERENCES pedido_envios(id) ON DELETE CASCADE,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    bultos_declarados INTEGER NOT NULL CHECK (bultos_declarados >= 1),
    bultos_recibidos INTEGER NOT NULL CHECK (bultos_recibidos >= 0),
    diferencia INTEGER NOT NULL,
    observacion TEXT NOT NULL DEFAULT '',
    estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'resuelta')),
    tipo_resolucion TEXT NOT NULL DEFAULT '',
    comentario_resolucion TEXT NOT NULL DEFAULT '',
    resuelto_por TEXT NOT NULL DEFAULT '',
    resuelto_at TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (envio_id)
);
CREATE INDEX IF NOT EXISTS idx_pedido_envio_discrepancias_estado
    ON pedido_envio_discrepancias(estado, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_pedido_envio_discrepancias_pedido
    ON pedido_envio_discrepancias(pedido_id, id ASC);
```

- **Idempotencia:** `MigrationStep(13, ...)` verifica `PRAGMA table_info(pedido_envios)` antes de cada `ALTER` y usa `IF NOT EXISTS` en tabla/índices.
- **Compatibilidad:** envíos entregados antes de la feature quedan con `bultos_recibidos IS NULL` y `evidencia_registrada_at=''`; se muestran como "sin evidencia registrada" (`RF-11`, caso borde).
- **Nota de coordinación:** 016 usa v10, 017 v11, 019 v12 y esta feature v13 según el orden acordado. Si el orden cambia, tomar la siguiente versión libre.

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

### Dominio puro — `src/orders/pod_helpers.py`

```python
TIPOS_RESOLUCION: tuple[str, ...] = (
    "faltante_confirmado", "error_conteo", "reposicion_enviada", "devolucion_rma",
)
MAX_RECEPTOR = 80
MIN_RECEPTOR = 2
MAX_DOCUMENTO = 40
MAX_OBSERVACION = 500
MAX_COMENTARIO_RESOLUCION = 500

@dataclass(frozen=True)
class EvidenciaEntrega:
    receptor: str
    documento: str
    bultos_recibidos: int
    observacion: str

def validar_evidencia(
    evidencia: Mapping[str, Any], bultos_declarados: int
) -> tuple[EvidenciaEntrega, list[str]]: ...   # (normalizada, errores)

def calcular_diferencia(bultos_declarados: int, bultos_recibidos: int) -> int: ...
def requiere_observacion(bultos_declarados: int, bultos_recibidos: int) -> bool: ...
def sanitizar_texto_evidencia(valor: Any, maximo: int) -> str: ...
```

### Repositorio — `FulfillmentRepository`

```python
def registrar_entrega_con_evidencia(
    self,
    envio_id: int,
    evidencia: Mapping[str, Any],
    *,
    usuario: str,
    rol: str,                      # administrador | operador | despachador
) -> dict[str, Any]: ...           # envío + discrepancia (o None) + pedido_estado_ciclo

def obtener_discrepancia_por_envio(self, envio_id: int) -> dict[str, Any] | None: ...

def listar_discrepancias(
    self,
    *,
    estado: str | None = "pendiente",
    cliente: str | None = None,
    desde: str | None = None,
    hasta: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]: ...

def resolver_discrepancia(
    self,
    discrepancia_id: int,
    *,
    tipo: str,
    comentario: str,
    usuario: str,
    rol: str,                      # solo administrador
) -> dict[str, Any]: ...
```

Reglas de `registrar_entrega_con_evidencia`:

1. Envío existente; si `estado_envio == 'entregado'` → `OrderValidationError("ya registrado")` (`RF-13`).
2. Si `estado_envio != 'despachado'` → rechazo (`RF-13`).
3. `bultos_declarados = pedido_envios.bultos`; validar evidencia contra ese valor.
4. `receptor` obligatorio (2–80), documento opcional (≤40), `bultos_recibidos >= 0`, observación obligatoria si hay diferencia o 0 bultos (`RF-05`).
5. `UPDATE pedido_envios` con estado, `entregado_at`, `entregado_por`, evidencia y `evidencia_registrada_at`.
6. Si `diferencia != 0` → `INSERT pedido_envio_discrepancias` (estado `pendiente`); si ya existe por reintento, no duplica (`UNIQUE`).
7. `registrar_evento_pedido_en_tx` `ENTREGA_CON_EVIDENCIA` y auditoría `REGISTRAR_ENTREGA_EVIDENCIA` con diferencia.
8. `recalcular_estado_pedido_en_tx`; la discrepancia no altera el ciclo.

`resolver_discrepancia`: solo `administrador`; valida `tipo` en `TIPOS_RESOLUCION` y comentario obligatorio (3–500); rechaza si `estado == 'resuelta'` informando quién y cuándo (`RF-09`); actualiza estado, tipo, comentario, usuario y fecha; registra `DISCREPANCIA_RESUELTA` + auditoría. No se puede sobrescribir.

### API REST v1

| Método | Ruta | Roles | Cuerpo / Respuesta |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/despacho/envios/{envio_id}/entrega` | `despachador`, `operador`, `administrador` | `EvidenciaEntregaRequest` → `EnvioParcialResponse` + `discrepancia` |
| `GET` | `/api/v1/despacho/discrepancias` | `administrador`, `operador`, `consulta` | filtros `estado`, `cliente`, `desde`, `hasta`, `limit` |
| `POST` | `/api/v1/despacho/discrepancias/{id}/resolver` | `administrador` | `ResolverDiscrepanciaRequest` → discrepancia resuelta |

```python
class EvidenciaEntregaRequest(BaseModel):
    receptor: str = Field(..., min_length=2, max_length=80)
    documento: str = Field("", max_length=40)
    bultos_recibidos: int = Field(..., ge=0)
    observacion: str = Field("", max_length=500)

class DiscrepanciaResponse(BaseModel):
    id: int
    envio_id: int
    pedido_id: int
    bultos_declarados: int
    bultos_recibidos: int
    diferencia: int
    observacion: str = ""
    estado: str
    tipo_resolucion: str = ""
    comentario_resolucion: str = ""
    resuelto_por: str = ""
    resuelto_at: str = ""
    created_at: str = ""

class ResolverDiscrepanciaRequest(BaseModel):
    tipo: Literal["faltante_confirmado", "error_conteo", "reposicion_enviada", "devolucion_rma"]
    comentario: str = Field(..., min_length=3, max_length=500)
```

`EnvioParcialResponse` gana `receptor`, `receptor_documento`, `bultos_recibidos: Optional[int]`, `observacion_entrega`, `evidencia_registrada_at`, `discrepancia_estado`.

### Eventos de auditoría

| Acción | Cuándo | Detalle mínimo |
| :--- | :--- | :--- |
| `REGISTRAR_ENTREGA_EVIDENCIA` | Al confirmar entrega | envío, pedido, bultos declarados/recibidos, diferencia |
| `DISCREPANCIA_RESUELTA` | Al resolver | discrepancia, tipo, comentario, usuario |
| `NOTA_CORRECCION_EVIDENCIA` | Corrección posterior | campo, motivo, usuario |

---

## 6. Seguridad, Concurrencia y Resiliencia

- **SoD:** registrar evidencia exige `despachador`/`operador`/`administrador`; resolver exige `administrador`. La regla "quien registra no resuelve" se cumple por rol y se audita. Validación en repositorio y API, no solo en UI.
- **Concurrencia (`RF-13`):** toda la operación ocurre en `BEGIN IMMEDIATE`; dos entregas simultáneas → la segunda ve `estado='entregado'` y recibe aviso sin duplicar evidencia ni discrepancia. El `UNIQUE(envio_id)` en discrepancias es la última barrera.
- **Atomicidad (`RF-07`):** si falla el `INSERT` de la discrepancia, se revierte la entrega completa (misma transacción). El pedido nunca queda entregado sin su discrepancia.
- **Sanitización (`RF-16`):** se eliminan caracteres de control (excepto salto de línea en observación), se normalizan espacios y se recortan longitudes. Al exportar, `sanitizar_fila_excel` neutraliza fórmulas. No se interpreta HTML en ninguna superficie.
- **Lectura heredada:** `bultos_recibidos IS NULL` indica "sin evidencia"; la UI lo muestra explícitamente y no calcula diferencias.
- **Móvil:** el mismo endpoint y validaciones; el formulario usa `keyboardType: TextInputType.number` para bultos, botones de 48 dp y mensajes de error asociados. La app no inventa estados: si el servidor rechaza, muestra el motivo.
- **Kill switch:** `STOCKAGENT_UI_POD=0` oculta los formularios nuevos; la API sigue exigiendo evidencia para `entregado` (no se degrada la integridad).

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo objetivo |
| :--- | :--- | :--- |
| 1 · Entrega sin discrepancia (`RF-01`, `RF-03`, `RF-07`) | Integración SQLite | `tests/test_oms_pod_discrepancias.py` |
| 2 · Faltante de bultos (`RF-04`, `RF-05`, `RF-07`) | Integración | idem |
| 3 · Falta de observación (`RF-05`) | Unitario `validar_evidencia` | idem |
| 4 · Cero bultos recibidos (`RF-05`, `RF-06`) | Unitario + integración | idem |
| 5 · Resolución de discrepancia (`RF-09`, `RF-14`) | Integración + auditoría | idem |
| 6 · Doble resolución (`RF-09`) | Integración: rechazo | idem |
| 7 · Entrega duplicada (`RF-13`) | Integración: segunda entrega rechazada | idem |
| 8 · Envío no despachado (`RF-13`) | Integración: rechazo | idem |
| 9 · Rol no autorizado (`RF-15`) | API/seguridad | `tests/test_api_pod.py` |
| 10 · Texto malicioso (`RF-16`) | Unitario sanitización | `tests/test_oms_pod_discrepancias.py` |
| 11 · Visibilidad en detalle (`RF-11`) | Composición UI + modelo Flutter | `tests/test_oms_pod_discrepancias.py`, `stockagent_mobile/test/oms_pod_test.dart` |

**Pruebas clave:**

- Entrega con 3/3 → sin discrepancia; con 2/3 y observación → discrepancia `pendiente` con `diferencia=-1`.
- 0 bultos sin observación → error; con observación → discrepancia.
- `bultos_recibidos=-1` o decimal → error de validación.
- Segunda entrega del mismo envío → `OrderValidationError` y sin nueva fila.
- Envío `armado` → rechazo; el estado no cambia.
- Resolver como `despachador` → rechazo; como `administrador` → resuelta y auditoría; segunda resolución → rechazo con usuario/fecha.
- Sanitización: `=SUM(A1)` y `<script>` se guardan como texto; la exportación no los interpreta.
- Migración v13 aplicada dos veces sin error; envíos heredados con `bultos_recibidos IS NULL`.
- La discrepancia no cambia el ciclo del pedido a un estado que impida el cierre.
- Flutter: `PartialShipment.fromJson` parsea evidencia y discrepancia; el servicio envía el cuerpo correcto.

**Comandos de verificación requeridos:**

- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests`
- `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`
- `cd stockagent_mobile && flutter analyze --no-fatal-infos --no-fatal-warnings`
- `cd stockagent_mobile && flutter test`
- No aplica `tsc` (no se toca `assets/`).

---

## 8. Riesgos y Plan de Rollback

| Riesgo | Probabilidad | Mitigación |
| :--- | :--- | :--- |
| Clientes móviles antiguos intentan entregar sin evidencia | Media | La app se actualiza en la misma feature; el error `422` es explícito y la versión anterior puede seguir despachando (`despachado`) sin entregar. |
| Evidencia duplicada por doble clic | Media | `BEGIN IMMEDIATE` + estado `entregado` + `UNIQUE(envio_id)`; botón deshabilitado mientras envía. |
| Discrepancia bloquea el cierre por error de lógica | Baja | La transición se completa antes de insertar la discrepancia y el recálculo de ciclo no la consulta. Test explícito. |
| Texto libre con fórmulas en exportaciones | Baja | `sanitizar_texto_evidencia` + `sanitizar_fila_excel`; test con `=`, `+`, `-`, `@`. |
| Migración v13 choca con otra feature | Baja | `PRAGMA table_info` + `IF NOT EXISTS`; versiones coordinadas en §4. |
| Datos heredados confundidos con "0 bultos" | Baja | `bultos_recibidos` nullable; la UI distingue "sin evidencia" de cero. |

**Plan de rollback:**

1. `STOCKAGENT_UI_POD=0` oculta los formularios y la bandeja; las entregas nuevas por API requieren evidencia (no hay pérdida de integridad).
2. Retiro completo: eliminar `src/orders/pod_helpers.py`, `dlg_entrega_evidencia.py`, `dlg_discrepancias.py`, `tests/test_oms_pod_discrepancias.py`, `tests/test_api_pod.py` y el test Flutter; revertir los endpoints y campos móviles.
3. Migración v13 aditiva: columnas con `NULL`/`''` y tabla de discrepancias vacía; no se borran datos históricos.

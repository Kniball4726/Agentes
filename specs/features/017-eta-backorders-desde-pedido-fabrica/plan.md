# Plan Técnico: 017 - ETA de Backorders Alimentada por el Pedido a Fábrica

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Draft`
- **Fecha:** 2026-12-10
- **ADRs relacionados:** `Ninguno` (configuración JSON del ambiente, migración aditiva v11 y orquestación dentro de la confirmación de la feature 015)

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** la ETA se actualiza en una sola transacción `BEGIN IMMEDIATE` sobre `pedido_backorders` con migración aditiva idempotente `v10 -> v11`. La atomicidad con la planilla se resuelve con **compensación explícita**: la generación escribe primero el Excel temporal, luego aplica la ETA, y ante cualquier fallo posterior ejecuta la compensación que restaura los valores anteriores. Si falla la generación del Excel, nunca se toca la ETA (`RF-16`, escenario 8).
- [x] **Principio II (IAM / SoD / Seguridad):** la configuración de plazos y la actualización masiva exigen `administrador` validado en el servicio y en el repositorio, no solo en la UI. Cada cambio guarda valor anterior, valor nuevo, origen, usuario y fecha. El aviso al cliente es un borrador manual y auditado.
- [x] **Principio III (Composición Pura):** tres piezas separadas: cálculo puro (`replenishment_eta.py`), configuración (`eta_config.py`) y orquestación (`eta_backorders_service.py`). `src/stock` no importa `src/ui`; la generación recibe la actualización como **callback inyectado**, de modo que `pedido_fabrica_generacion.py` sigue sin depender del dominio de backorders.
- [x] **Principio IV (Aislamiento Prod/QA):** la configuración vive en `data/oms_config.json` del ambiente activo (`resolver_data_dir_para_raiz(application_root())`); los tests usan `tmp_path` y bases temporales.
- [x] **Principio V (Offline / PWA / Flutter):** la UI es Flet nativa; el móvil solo consume la ETA resultante por el contrato existente de backorders. No se agrega lógica móvil.
- [x] **Principio VI (Calidad y SOP):** matriz de pruebas, CI y actualización de `README.md` + fichas `administrador` y `operador` con PDF.

**Resultado:** sin excepciones que requieran ADR.

---

## 2. Resumen de Diseño Técnico

La feature conecta dos circuitos que hoy están separados: la confirmación del pedido a fábrica (015) y los backorders abiertos (007). La confirmación ya es el punto donde el administrador decide **qué** se pide; este plan agrega **cuándo llega** y lo propaga a los clientes afectados.

```text
[Config] data/oms_config.json · eta
   { plazo_reposicion_dias, plazo_por_producto: {SKU: días}, usar_dias_habiles }
        │
        ├──► [Dominio puro] src/orders/replenishment_eta.py
        │       validar_plazo / resolver_plazo(sku) / calcular_eta / decidir_eta
        │
        ├──► [Lectura] BackorderRepository.listar_backorders_abiertos_por_skus()
        │       + previsualizar_impacto_eta()  → backorders, clientes, fecha, omitidos
        │
        ├──► [Escritura] BackorderRepository.actualizar_eta_masiva()
        │       BEGIN IMMEDIATE · por SKU: conserva si la nueva es anterior (RF-08)
        │       devuelve ResultadoEta con compensación
        │
        ├──► [Orquestación] src/orders/eta_backorders_service.py
        │       aplicar_eta_backorders(...) -> ResultadoEta (con .compensar())
        │
        ├──► [Generación 015] generar_pedido_fabrica_confirmado(..., aplicar_eta=callable)
        │       Excel temporal → aplicar_eta → auditoría → os.replace
        │       except: compensar() + unlink temporal
        │
        ├──► [UI] pedido_fabrica_revision.py (vista previa de impacto + checkbox)
        │        dlg_eta_config.py (plazos global/por producto)
        │
        └──► [Avisos] customer_notifications · borrador agrupado por pedido
```

**Decisiones de diseño:**

- **El plazo es configuración, no un campo por pedido.** Se guarda en JSON porque es global con overrides por SKU; no requiere migrar el catálogo de productos. La resolución `SKU -> producto -> global` es una función pura.
- **Días corridos por defecto; días hábiles opcional.** En modo hábiles se excluyen sábados y domingos. No se incorpora calendario de feriados en esta feature (se documenta el criterio); si el negocio lo necesita, se agrega como lista en la configuración sin cambiar contratos.
- **Nunca empeorar (`RF-08`):** `decidir_eta(actual, calculada)` devuelve `(eta_final, accion)` con `accion ∈ {actualizada, conservada, marcada_revisar}`. Una ETA previa no interpretable se reemplaza y se deja constancia en auditoría.
- **Atomicidad por compensación (`RF-16`):** la ETA se aplica después de generar el Excel temporal; la compensación revierte exactamente los backorders tocados. Es la única forma determinista de combinar un archivo y una transacción SQLite sin un coordinador distribuido.
- **Avisos agrupados (`RF-12`):** el servicio devuelve los backorders actualizados agrupados por `pedido_id`; la UI arma un solo borrador por pedido con `construir_mensaje_cliente_oms(tipo="backorder", backorders=...)`, que ya agrupa productos.
- **Reconfirmación idempotente (`RF-14`):** si la fecha calculada coincide con la vigente, no se cuenta como cambio ni se genera aviso.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Dominio puro | `src/orders/replenishment_eta.py` | Nuevo | `validar_plazo`, `resolver_plazo`, `calcular_eta`, `decidir_eta`, `PazoInvalido` (`RF-01`, `RF-02`, `RF-03`, `RF-08`, `RF-09`) |
| Configuración | `src/orders/eta_config.py` | Nuevo | Lectura/escritura atómica de `data/oms_config.json` (`eta`), defaults, validación y normalización por SKU (`RF-01`, `RF-02`) |
| Persistencia | `src/orders/backorder_repo.py` | Modificar | `listar_backorders_abiertos_por_skus`, `actualizar_eta_masiva`, mapeo de `eta_origen`/`eta_actualizada_at`/`eta_cobertura` (`RF-06`, `RF-07`, `RF-08`, `RF-10`, `RF-11`, `RF-14`, `RF-15`) |
| Persistencia | `src/orders/schema.py` | Modificar | Migración aditiva `v11`: columnas de origen y cobertura de ETA en `pedido_backorders` |
| Persistencia | `src/orders/store.py` | Modificar | Exponer los métodos nuevos por `DelegadoAtributo` |
| Orquestación | `src/orders/eta_backorders_service.py` | Nuevo | `previsualizar_impacto_eta`, `aplicar_eta_backorders`, `ResultadoEta.compensar()` (`RF-04`, `RF-05`, `RF-06`, `RF-07`, `RF-10`, `RF-12`, `RF-15`, `RF-16`) |
| Generación 015 | `src/stock/pedido_fabrica_generacion.py` | Modificar | Parámetro opcional `aplicar_eta` y compensación ante fallo (`RF-16`) |
| UI · Confirmación | `src/ui/dialogs/dlg_pedido_fabrica.py`, `pedido_fabrica_revision.py`, `pedido_fabrica_filas.py` | Modificar | Panel de impacto ETA, checkbox "actualizar ETA", resumen de avisos (`RF-04`, `RF-05`, `RF-12`) |
| UI · Configuración | `src/ui/dialogs/dlg_eta_config.py` | Nuevo | Edición de plazo global, overrides por SKU y modo días hábiles (`RF-01`, `RF-02`) |
| UI · Backorders | `src/ui/dialogs/dlg_backorders.py`, `historial_envios_widget.py` | Modificar | Mostrar origen/última actualización de ETA y botón de configuración para admin (`RF-13`) |
| API REST v1 | `src/api/v1/despacho.py`, `src/api/schemas.py` | Modificar | Exponer `eta_origen`, `eta_actualizada_at`, `eta_cobertura` en `BackorderResponse` (`RF-13`) |
| Documentación SOP | `README.md`, `Documentacion/procedimientos/rol_administrador.py`, `rol_operador.py` | Modificar | Plazos, impacto en backorders y aviso manual |
| Pruebas | `tests/test_oms_eta_backorders.py` | Nuevo | Dominio, config, repositorio, servicio, generación y UI |

**No se modifica:** cálculo de reposición (`replenishment.py`), asignación FIFO, máquina de estados, stock físico, `assets/`, `stockagent_mobile/`.

---

## 4. Modelo de Datos y Migraciones SQLite

- **Base afectada:** `pedidos.sqlite3`
- **Versión `PRAGMA user_version`:** `v10 -> v11`
- **Cambios en `pedido_backorders`:**
  - `eta_origen TEXT NOT NULL DEFAULT ''` → `manual` | `pedido_fabrica`
  - `eta_actualizada_at TEXT NOT NULL DEFAULT ''` (ISO `YYYY-MM-DD HH:MM:SS`)
  - `eta_cobertura TEXT NOT NULL DEFAULT ''` → `completa` | `parcial`
- **Índice:** se reutiliza `idx_pedido_backorders_fifo (product_code, estado, created_at, id)`; no se requiere uno nuevo.
- **Idempotencia:** `MigrationStep(11, ...)` verifica `PRAGMA table_info(pedido_backorders)` antes de cada `ALTER TABLE`.
- **Compatibilidad:** ETAs históricas quedan con `eta_origen=''` y se muestran como "manual (heredada)". No se reescribe la ETA existente.

**Configuración (`data/oms_config.json`)** — no es esquema SQLite:

```json
{
  "eta": {
    "plazo_reposicion_dias": 15,
    "usar_dias_habiles": false,
    "plazo_por_producto": { "SKU-123": 30 }
  }
}
```

- Escritura atómica: archivo temporal + `os.replace`.
- Lectura tolerante: archivo ausente o JSON inválido → defaults; no rompe la confirmación.
- Aislamiento: siempre vía `resolver_data_dir_para_raiz(application_root())`, nunca ruta fija.

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

### Dominio puro — `src/orders/replenishment_eta.py`

```python
PLAZO_DEFAULT_DIAS = 15
PLAZO_MIN_DIAS = 1
PLAZO_MAX_DIAS = 365
ACCIONES_ETA: tuple[str, ...] = ("actualizada", "conservada", "marcada_revisar")

@dataclass(frozen=True)
class PlazoConfig:
    global_dias: int
    por_producto: Mapping[str, int]
    usar_dias_habiles: bool = False

def validar_plazo(dias: Any) -> int: ...          # lanza PazoInvalido
def resolver_plazo(sku: str, config: PlazoConfig) -> int: ...
def calcular_eta(confirmacion: date, plazo_dias: int, *, dias_habiles: bool = False) -> date: ...
def decidir_eta(actual: str, calculada: date) -> tuple[str, str]: ...  # (eta_final, accion)
```

### Configuración — `src/orders/eta_config.py`

```python
def ruta_config_oms() -> Path: ...
def cargar_config_eta() -> PlazoConfig: ...
def guardar_config_eta(config: PlazoConfig, *, usuario: str) -> None: ...  # valida y audita
```

### Repositorio — `BackorderRepository`

```python
def listar_backorders_abiertos_por_skus(self, skus: Iterable[str]) -> list[dict[str, Any]]: ...

def actualizar_eta_masiva(
    self,
    cambios: Sequence[Mapping[str, Any]],   # {backorder_id, eta_anterior, eta_nueva, accion, cobertura}
    *,
    origen: str = "pedido_fabrica",
    referencia: str = "",                   # nombre de la planilla o id de generación
    usuario: str,
    rol: str,                               # administrador
) -> dict[str, Any]: ...
```

Devuelve `{actualizados, conservados, revisar, omitidos, por_pedido}`. En una sola transacción `BEGIN IMMEDIATE`; revalida que cada backorder siga abierto (`RF-15`); registra `pedido_eventos` `ETA_BACKORDER_ACTUALIZADA` por pedido afectado y un asiento de auditoría agregado.

### Orquestación — `src/orders/eta_backorders_service.py`

```python
@dataclass(frozen=True)
class ImpactoEta:
    fecha_estimada: date
    backorders: int
    clientes: int
    por_sku: tuple[dict[str, Any], ...]
    omitidos: tuple[str, ...]

@dataclass
class ResultadoEta:
    actualizados: int
    conservados: int
    revisar: int
    omitidos: int
    borradores: tuple[dict[str, Any], ...]   # {pedido_id, nota_pedido, cliente, backorders}
    compensar: Callable[[], None]

def previsualizar_impacto_eta(
    order_store: Any,
    cantidades: Mapping[str, int],           # solo SKU con cantidad > 0
    *,
    config: PlazoConfig | None = None,
    ahora: date | None = None,
) -> ImpactoEta: ...

def aplicar_eta_backorders(
    order_store: Any,
    cantidades: Mapping[str, int],
    *,
    usuario: str,
    rol: str,
    referencia: str = "",
    config: PlazoConfig | None = None,
    ahora: date | None = None,
) -> ResultadoEta: ...
```

### Generación 015 — `src/stock/pedido_fabrica_generacion.py`

```python
def generar_pedido_fabrica_confirmado(
    ...,
    aplicar_eta: Callable[[Mapping[str, int]], Callable[[], None]] | None = None,  # NUEVO
) -> Path: ...
```

Secuencia: Excel temporal → `compensar = aplicar_eta(cantidades_norm)` → auditoría → `os.replace`. Cualquier excepción posterior ejecuta `compensar()` antes de propagar.

### API REST v1

No se agregan endpoints. `BackorderResponse` gana tres campos opcionales (`eta_origen`, `eta_actualizada_at`, `eta_cobertura`) manteniendo compatibilidad hacia atrás.

### Eventos de auditoría

| Acción | Cuándo | Detalle mínimo |
| :--- | :--- | :--- |
| `CONFIG_ETA_ACTUALIZADA` | Al guardar plazos | plazo global, overrides, usuario |
| `ETA_BACKORDERS_ACTUALIZADA` | Al aplicar la confirmación | referencia, plazo, SKU, ETA anterior→nueva, cobertura, usuario |
| `ETA_BACKORDER_CONSERVADA` | Cuando la calculada es anterior | SKU, ETA vigente, ETA calculada, motivo "revisar" |
| `CLIENTE_NOTIFICADO` | Al generar cada borrador | tipo `backorder`, pedido, canal |

---

## 6. Seguridad, Concurrencia y Resiliencia

- **SoD:** `guardar_config_eta` y `actualizar_eta_masiva` exigen `rol == "administrador"` (validado en el servicio, no solo en la UI). Los avisos usan `ROLES_AVISO_CLIENTE` ya existente.
- **Concurrencia:** la lectura de impacto y la escritura son transacciones separadas; entre ambas, `actualizar_eta_masiva` revalida estado abierto de cada backorder y omite los cerrados (`RF-15`). Dos confirmaciones simultáneas no duplican cambios porque la segunda recalcula y solo registra diferencias.
- **Atomicidad y compensación:** la ETA se aplica **después** de escribir el Excel temporal. Si `registrar_auditoria` o `os.replace` fallan, `compensar()` restaura las ETAs previas y audita `ETA_BACKORDERS_REVERTIDA`; el temporal se elimina. Si falla la escritura del Excel, no se aplica ETA (`RF-16`).
- **Idempotencia (`RF-14`):** `decidir_eta` compara fechas ISO; igualdad → `conservada`, sin auditoría de cambio ni borrador.
- **Config corrupta:** JSON inválido → defaults y log; nunca bloquea la generación. Guardar valida `1 <= días <= 365`.
- **Privacidad:** los borradores no se envían automáticamente; se generan en memoria y solo se registran cuando el usuario los marca como enviados.
- **Kill switch:** `STOCKAGENT_UI_ETA_BACKORDERS=0` oculta el panel de impacto y fuerza `aplicar_eta=None`, restaurando el flujo de 015 sin desplegar código.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo objetivo |
| :--- | :--- | :--- |
| 1 · Actualización exitosa (`RF-01`, `RF-03`, `RF-06`, `RF-11`) | Integración con SQLite temporal | `tests/test_oms_eta_backorders.py` |
| 2 · Vista previa de impacto (`RF-04`) | Unitario de servicio | idem |
| 3 · Producto excluido (`RF-07`) | Unitario + integración | idem |
| 4 · ETA vigente más temprana (`RF-08`) | Unitario `decidir_eta` | idem |
| 5 · Cobertura parcial (`RF-10`) | Integración (`eta_cobertura='parcial'`) | idem |
| 6 · Actualización desactivada (`RF-05`) | Generación con `aplicar_eta=None` | idem |
| 7 · Backorder cerrado durante la revisión (`RF-15`) | Integración concurrente | idem |
| 8 · Fallo de generación (`RF-16`) | Generación con `stock_manager` que falla → ETA intacta | idem |
| 9 · Plazo inválido (`RF-02`) | Unitario `validar_plazo` + config | idem |
| 10 · Rol no autorizado (`RF-17`) | Seguridad de servicio/repositorio | idem |

**Pruebas clave:**

- `calcular_eta` con días corridos y hábiles (viernes + 1 día hábil → lunes).
- `resolver_plazo` prioriza el override por SKU sobre el global (aunque sea mayor).
- `decidir_eta("2026-12-20", date(2026,12,15))` → conserva `2026-12-20` y `accion="marcada_revisar"`.
- `decidir_eta("", calculada)` → actualiza; `decidir_eta(misma_fecha, calculada)` → conserva sin cambio.
- `actualizar_eta_masiva` solo toca backorders abiertos de SKU con cantidad > 0; excluye cantidad 0.
- Fallo de `stock_manager.generar_pedido_sugerido_fabrica` → ninguna ETA cambia y no queda temporal.
- Fallo posterior a la ETA (auditoría/`os.replace`) → `compensar()` restaura los valores y audita la reversión.
- La migración v11 se aplica dos veces sin error.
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
| La compensación no cubre un caso y deja ETAs aplicadas sin planilla | Baja | La ETA se aplica después del Excel temporal y la compensación restaura valores exactos; test de fallo en auditoría y en `os.replace`. |
| Override por SKU con SKUs inexistentes o duplicados | Media | Se normaliza a mayúsculas y se valida contra el catálogo al guardar; SKUs desconocidos se ignoran con aviso. |
| ETA manual escrita en texto libre no comparable | Media | Si no parsea, se trata como "sin ETA", se reemplaza y se deja constancia en auditoría. |
| Ventana entre aplicar ETA y `os.replace` | Baja | Compensación y auditoría de reversión; ventana de milisegundos y sin efecto en stock. |
| Configuración JSON editada a mano con valores inválidos | Media | `cargar_config_eta` valida y cae a defaults; el guardado desde UI valida antes de escribir. |
| Días hábiles sin feriados reales | Media | Se documenta que solo excluye fines de semana; la lista de feriados queda como extensión futura sin cambiar contratos. |

**Plan de rollback:**

1. `STOCKAGENT_UI_ETA_BACKORDERS=0` desactiva la actualización sin desplegar código.
2. Retiro completo: eliminar `src/orders/replenishment_eta.py`, `eta_config.py`, `eta_backorders_service.py`, `src/ui/dialogs/dlg_eta_config.py` y `tests/test_oms_eta_backorders.py`; revertir el parámetro `aplicar_eta` y las columnas expuestas en la API.
3. Migración v11 aditiva: las columnas quedan vacías y no afectan el comportamiento previo. `data/oms_config.json` puede borrarse sin pérdida de datos de negocio.

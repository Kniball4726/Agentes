# Plan Técnico: 020 - Tablero de Salud del Ciclo OMS (KPIs y Tendencias)

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Draft`
- **Fecha:** 2026-12-10
- **ADRs relacionados:** `Ninguno` (consultas de solo lectura sobre el historial de eventos; sin migraciones; degradación controlada si falta 018)

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** el tablero es **100 % de solo lectura**; no crea, modifica ni migra esquemas. Todas las consultas usan `sqlite_connection` sobre la base del ambiente activo, con agregaciones SQL y cálculo estadístico en Python puro.
- [x] **Principio II (IAM / SoD / Seguridad):** solo `administrador` y `consulta` acceden; se valida en API y en el servicio, no solo en la UI. La exportación se sanitiza contra fórmulas y se audita con usuario, período, filtros y filas. Las métricas son agregadas: no exponen datos personales ni permiten segmentar por persona.
- [x] **Principio III (Composición Pura):** el cálculo estadístico vive en `src/orders/oms_kpi_metrics.py` (sin SQLite ni Flet); el repositorio solo devuelve series; el servicio compone. La UI presentadora no calcula indicadores. Sin ciclos.
- [x] **Principio IV (Aislamiento Prod/QA):** las consultas usan la base del ambiente activo; los tests construyen bases temporales con datasets conocidos.
- [x] **Principio V (Offline / PWA / Flutter):** el tablero es Flet nativo y no se incluye en el cliente móvil; el modo web usa el mismo endpoint `/api/v1/`.
- [x] **Principio VI (Calidad y SOP):** definiciones deterministas y testeables, CI y actualización de `README.md` + fichas `administrador` y `consulta` con PDF.

**Resultado:** sin excepciones que requieran ADR.

---

## 2. Resumen de Diseño Técnico

El tablero convierte el historial que ya existe (`pedidos`, `pedido_eventos`, `pedido_envios`, `pedido_backorders`) en métricas comparables. No agrega datos: **lee, agrega y explica**.

```text
[UI] dlg_kpi_oms.py ── período (7/30/90/personalizado) ─┐
[API] GET /api/v1/oms/kpis ─────────────────────────────┼──► oms_kpi_service.construir_tablero()
                                                        │         │
                                                        │         ├─ oms_kpi_repo (SQL agregado, solo lectura)
                                                        │         │     volumen · etapas · envíos · backorders
                                                        │         │     SLA · sin entrega · discrepancias (018)
                                                        │         └─ oms_kpi_metrics (puro)
                                                        │               mediana · p90 · comparación · muestra
                                                        ▼
                                             [Exportación] kpi_exporter → CSV sanitizado + auditoría
```

**Decisiones de diseño:**

- **Una sola pasada por etapa, con la primera entrada.** Para cada pedido y cada estado se toma `MIN(created_at)` de `pedido_eventos` (`RF-18`). Un retroceso administrativo no duplica tiempos ni volumen.
- **Mediana y p90, no promedio (`RF-02`).** Percentil por interpolación lineal, documentado; con muestra 0 la tarjeta dice "sin datos suficientes" (`RF-12`). Siempre se muestra `n`.
- **Período por fecha local e inclusiva (`RF-19`).** `desde` y `hasta` se interpretan como fechas locales `AAAA-MM-DD`; el filtro SQL usa `date(created_at, 'localtime')`.
- **Comparación contra el período anterior (`RF-10`).** El servicio calcula el rango anterior de igual duración y devuelve variación absoluta y relativa; si el anterior no tiene muestra, la variación se marca "sin base".
- **Definiciones visibles (`RF-11`).** `DEFINICIONES_KPI` es un catálogo inmutable (denominador, exclusiones, unidad) que la UI muestra en un panel expandible y que la exportación incluye como filas de metadatos.
- **Degradación si falta 018 (`RF-09`).** Antes de consultar discrepancias se verifica `sqlite_master`; si la tabla no existe, la métrica queda `disponible=False` y el resto del tablero funciona.
- **Volumen coherente con el panel de jornada (`RF-03`, escenario 10).** "Despachados" y "entregados" se cuentan por primera entrada a ese estado en el período, la misma semántica que usa el panel; cualquier diferencia se explica en `DEFINICIONES_KPI`.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Dominio puro | `src/orders/oms_kpi_metrics.py` | Nuevo | `Metrica`, `mediana`, `percentil`, `comparar_periodos`, `calcular_resumen_etapas`, `DEFINICIONES_KPI` (`RF-02`, `RF-10`, `RF-11`, `RF-12`) |
| Persistencia | `src/orders/oms_kpi_repo.py` | Nuevo | Consultas agregadas de volumen, etapas, envíos, backorders, SLA, sin entrega y discrepancias (`RF-02`…`RF-09`, `RF-17`, `RF-18`, `RF-19`) |
| Orquestación | `src/orders/oms_kpi_service.py` | Nuevo | `PeriodoKPI`, `construir_tablero`, rango anterior, disponibilidad de 018, fecha de cálculo (`RF-01`, `RF-09`, `RF-10`, `RF-16`) |
| Exportación | `src/orders/kpi_exporter.py` | Nuevo | CSV sanitizado con período/filtros en el nombre + auditoría (`RF-13`, `RF-14`) |
| Persistencia | `src/orders/store.py` | Modificar | Exponer `construir_tablero_oms` por `DelegadoAtributo` |
| API REST v1 | `src/api/v1/oms.py`, `src/api/v1/router.py`, `src/api/schemas.py` | Nuevo / Modificar | `GET /api/v1/oms/kpis` y `GET /api/v1/oms/kpis/export.csv` con rol `administrador`/`consulta` (`RF-01`, `RF-13`, `RF-15`, `RF-16`) |
| UI Flet | `src/ui/dialogs/dlg_kpi_oms.py` | Nuevo | Selector de período, tarjetas, comparación, definiciones, refresco y exportación (`RF-01`, `RF-10`…`RF-14`, `RF-16`, `RF-20`) |
| UI Flet | `src/ui/components/panels.py` o `src/ui/components/kpi_oms_cards.py` | Nuevo | Tarjetas reutilizables con valor, unidad, muestra y estado "sin datos" (`RF-02`, `RF-12`, `RF-20`) |
| UI Flet | `src/ui/dialogs/__init__.py`, `dialog_coordinator.py`, `flet_gui.py`, `sidebar_sections.py` | Modificar | Exponer "Tablero OMS" para `administrador` y `consulta` (`RF-01`, `RF-15`) |
| Documentación SOP | `README.md`, `Documentacion/procedimientos/rol_administrador.py`, `rol_consulta.py` | Modificar | Métricas, definiciones y exportación |
| Pruebas | `tests/test_oms_kpis.py` | Nuevo | Métricas puras + datasets SQLite conocidos |
| Pruebas | `tests/test_api_oms_kpis.py` | Nuevo | Endpoints, roles y exportación auditada |

**No se modifica:** máquina de estados, alertas SLA, cálculo de backorders, stock, `assets/`, `stockagent_mobile/`. **Sin migraciones SQLite.**

---

## 4. Modelo de Datos y Migraciones SQLite

**Sin cambios en esquemas SQLite.**

- **Fuentes de lectura:** `pedidos`, `pedido_items`, `pedido_eventos`, `pedido_envios`, `pedido_envio_items`, `pedido_backorders`, `logs_auditoria` y —si existe— `pedido_envio_discrepancias` (018).
- **Semántica de etapas:** primera transición registrada a `reservado`, `armado`, `despachado`, `entregado` por pedido (`MIN(created_at)` en `pedido_eventos` agrupado por `pedido_id, estado_nuevo`). El inicio del ciclo total es `pedidos.created_at`.
- **Exclusiones:** pedidos `anulado` no entran en tiempos ni cumplimiento; sí en el volumen de anulados (`RF-17`). Pedidos sin estado de ciclo se excluyen de las métricas que lo requieren y se informa el total excluido (caso borde).
- **Idempotencia:** las consultas no escriben; refrescar el tablero produce el mismo resultado para el mismo rango, salvo datos nuevos.
- **Rendimiento:** índices existentes `idx_pedido_eventos_pedido`, `idx_pedidos_sla_estancados`, `idx_pedido_envios_pedido` y `idx_pedido_backorders_*` cubren los filtros principales. Se limita el período a 366 días y se documenta.

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

### Dominio puro — `src/orders/oms_kpi_metrics.py`

```python
UNIDADES_KPI: tuple[str, ...] = ("pedidos", "horas", "porcentaje", "envios", "unidades")

@dataclass(frozen=True)
class Metrica:
    clave: str
    etiqueta: str
    valor: float | None
    unidad: str
    muestra: int
    disponible: bool = True
    variacion_abs: float | None = None
    variacion_pct: float | None = None

    @property
    def suficiente(self) -> bool: ...   # muestra > 0 y valor is not None

def mediana(valores: Sequence[float]) -> float | None: ...
def percentil(valores: Sequence[float], p: float) -> float | None: ...   # interpolación lineal
def comparar_periodos(actual: float | None, anterior: float | None) -> tuple[float | None, float | None]: ...
def calcular_resumen_etapas(series: Mapping[str, Sequence[float]]) -> dict[str, Metrica]: ...
```

`DEFINICIONES_KPI: Mapping[str, str]` documenta para cada clave: denominador, exclusiones y unidad.

### Repositorio — `src/orders/oms_kpi_repo.py`

```python
class OmsKpiRepository:
    def __init__(self, connect_fn: OrderConnectFn) -> None: ...

    def volumen_periodo(self, desde: str, hasta: str) -> dict[str, int]: ...
    def series_tiempos_etapa(self, desde: str, hasta: str) -> dict[str, list[float]]: ...
    def envios_por_pedido(self, desde: str, hasta: str) -> dict[str, Any]: ...
    def backorders_periodo(self, desde: str, hasta: str) -> dict[str, Any]: ...
    def cumplimiento_sla(self, desde: str, hasta: str, horas_umbral: int) -> dict[str, Any]: ...
    def envios_sin_entrega(self, desde: str, hasta: str, ahora: datetime | None = None) -> dict[str, Any]: ...
    def discrepancias_pendientes(self) -> dict[str, Any]: ...   # disponible=False si falta la tabla
```

Cada método devuelve datos crudos (conteos, listas de horas, muestras); **no** calcula medianas ni compara períodos.

### Orquestación — `src/orders/oms_kpi_service.py`

```python
PERIODOS_PRESET: dict[str, int] = {"7d": 7, "30d": 30, "90d": 90}

@dataclass(frozen=True)
class PeriodoKPI:
    desde: str
    hasta: str
    anterior_desde: str
    anterior_hasta: str

@dataclass
class TableroOMS:
    periodo: PeriodoKPI
    metricas: dict[str, Metrica]
    definiciones: Mapping[str, str]
    calculado_at: str
    discrepancias_disponibles: bool

def resolver_periodo(
    preset: str | None = None,
    desde: str | None = None,
    hasta: str | None = None,
    *,
    hoy: date | None = None,
) -> PeriodoKPI: ...                    # valida rango invertido y máximo 366 días

def construir_tablero(
    order_store: Any,
    periodo: PeriodoKPI,
    *,
    horas_umbral_sla: int = 48,
) -> TableroOMS: ...
```

### Exportación — `src/orders/kpi_exporter.py`

```python
@dataclass(frozen=True)
class ResultadoExportacionKPI:
    contenido: bytes
    nombre_archivo: str          # tablero_oms_<desde>_<hasta>.csv
    media_type: str
    total_filas: int
    filtros: Mapping[str, str]

def exportar_tablero_csv(
    order_store: Any,
    tablero: TableroOMS,
    *,
    exportado_por: str,
) -> ResultadoExportacionKPI: ...   # sanitiza celdas + registra OMS_KPI_EXPORTADO
```

### API REST v1

| Método | Ruta | Roles | Respuesta |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/oms/kpis` | `administrador`, `consulta` | `TableroKpiResponse` (período, métricas, definiciones, `calculado_at`) |
| `GET` | `/api/v1/oms/kpis/export.csv` | `administrador`, `consulta` | `text/csv` con `Content-Disposition` y nombre identificable |

### Eventos de auditoría

| Acción | Cuándo | Detalle mínimo |
| :--- | :--- | :--- |
| `OMS_KPI_EXPORTADO` | Al generar el CSV | usuario, período, filtros, filas, nombre de archivo |

No se audita la simple consulta del tablero (solo lectura sin efecto).

---

## 6. Seguridad, Concurrencia y Resiliencia

- **SoD:** `administrador` y `consulta` acceden; `operador`, `despachador`, `picker` y `master` quedan fuera. Validación en el endpoint y en el servicio; la UI solo oculta la entrada.
- **Solo lectura:** ninguna consulta usa `BEGIN IMMEDIATE` ni escribe; no hay locks de escritura. El tablero puede refrescarse en paralelo con la operación.
- **Sanitización de exportación (`RF-13`):** cada celda pasa por `sanitizar_celda_excel` (neutraliza `=`, `+`, `-`, `@`); el CSV se escribe con `csv.writer` y `encoding="utf-8-sig"`.
- **Degradación (`RF-09`):** la tarjeta de discrepancias verifica `sqlite_master`; si falta 018, devuelve `disponible=False` y la UI muestra "no habilitada".
- **Rendimiento:** agregaciones SQL con `GROUP BY` y `MIN`; máximo 366 días; UI con tarjetas apilables y sin reconstrucción por tecla. Si una consulta supera el tiempo esperado, se captura y la tarjeta muestra "no disponible" sin romper el tablero.
- **Exactitud y coherencia:** un dataset de prueba con casos conocidos valida mediana, p90, exclusiones de anulados y primera entrada por etapa. La comparación con el panel de jornada se testea para el mismo rango de un día.
- **Accesibilidad (`RF-20`):** navegación por teclado, foco visible, contraste AA, unidades explícitas y estado "sin datos" comunicado por texto además del color.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo objetivo |
| :--- | :--- | :--- |
| 1 · Vista por defecto (`RF-01`, `RF-02`, `RF-07`) | Integración con SQLite temporal | `tests/test_oms_kpis.py` |
| 2 · Cambio de período (`RF-01`, `RF-10`) | Unitario `resolver_periodo` + comparación | idem |
| 3 · Sin datos (`RF-12`) | Unitario `Metrica.suficiente` | idem |
| 4 · Pedidos anulados (`RF-17`) | Integración dataset con anulados | idem |
| 5 · Retroceso administrativo (`RF-18`) | Integración con eventos repetidos | idem |
| 6 · Exportación (`RF-13`, `RF-14`) | Unitario exportador + auditoría | idem |
| 7 · Rol no autorizado (`RF-15`) | API/seguridad | `tests/test_api_oms_kpis.py` |
| 8 · Feature 018 no disponible (`RF-09`) | Integración sin tabla | `tests/test_oms_kpis.py` |
| 9 · Pantalla compacta (`RF-20`) | Composición UI | `tests/test_oms_kpis.py` |
| 10 · Coherencia con panel (`RF-02`, `RF-03`) | Integración comparativa | idem |

**Pruebas clave:**

- `percentil([1,2,3,4], 90)` da el valor interpolado esperado; `mediana` de lista par e impar.
- `resolver_periodo("30d", hoy=2026-12-10)` → `2026-11-11..2026-12-10` y anterior `2026-10-12..2026-11-10`.
- Rango invertido → `OrderValidationError`; rango > 366 días → rechazo.
- Dataset: pedido con eventos `armado → despachado → armado → despachado → entregado` cuenta una vez por etapa con la primera entrada.
- Anulado antes del despacho no entra en tiempos ni SLA, sí en volumen de anulados.
- Backorder creado antes del período y asignado dentro cuenta como asignado, no como creado.
- `exportar_tablero_csv` neutraliza fórmulas, incluye período en el nombre y audita `OMS_KPI_EXPORTADO` con filas.
- Sin tabla `pedido_envio_discrepancias` → `discrepancias_disponibles=False` y sin excepción.
- Un día coincide con `obtener_metricas_dashboard(hoy, hoy)` para despachados.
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
| Métricas que no coinciden con el panel de jornada | Media | Misma semántica de primera entrada y test comparativo para un día; definiciones visibles explican exclusiones. |
| Consultas lentas con 10.000 pedidos | Media | Agregaciones SQL, índices existentes, límite de 366 días y tarjetas que degradan individualmente. |
| Percentil mal interpretado con muestras chicas | Media | Se muestra `n` junto al valor y "sin datos suficientes" con muestra 0; definición de p90 visible. |
| Dependencia de 018 rompe el tablero | Baja | Verificación de `sqlite_master` + `disponible=False`. |
| Exportación con fórmulas o caracteres peligrosos | Baja | `sanitizar_celda_excel` por celda y test con `=`, `+`, `-`, `@`. |
| Datos heredados sin estado de ciclo | Baja | Se excluyen de las métricas que lo requieren y se informa el total excluido. |

**Plan de rollback:**

1. `STOCKAGENT_UI_KPI_OMS=0` oculta el tablero y sus exportaciones sin desplegar código.
2. Retiro completo: eliminar `src/orders/oms_kpi_metrics.py`, `oms_kpi_repo.py`, `oms_kpi_service.py`, `kpi_exporter.py`, `src/api/v1/oms.py`, `src/ui/dialogs/dlg_kpi_oms.py`, `tests/test_oms_kpis.py` y `tests/test_api_oms_kpis.py`; quitar la entrada de menú y el `DelegadoAtributo`.
3. Sin migraciones ni datos nuevos que revertir: el historial de pedidos, eventos y auditoría permanece intacto.

# Desglose de Tareas: 020 - Tablero de Salud del Ciclo OMS (KPIs y Tendencias)

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Pending`

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Dominio Puro

- [ ] **T-01** `[RF-02, RF-10, RF-11, RF-12]` *(Módulo puro de métricas: mediana, percentil con interpolación lineal, comparación entre períodos, catálogo de definiciones y estado "sin datos")* — Archivo(s): `src/orders/oms_kpi_metrics.py`
  - **Verificación:** `mediana([1,2,3]) == 2` y `mediana([1,2,3,4]) == 2.5`; `percentil([1,2,3,4], 90)` devuelve el valor interpolado esperado; `comparar_periodos(None, 5) == (None, None)`; `Metrica(muestra=0).suficiente is False`; `DEFINICIONES_KPI` cubre todas las claves expuestas; el módulo no importa `flet` ni `sqlite3`.

## Fase B · Persistencia, Orquestación y API

- [ ] **T-02** `[RF-02, RF-03, RF-04, RF-05, RF-06, RF-07, RF-08, RF-09, RF-17, RF-18, RF-19]` *(Repositorio de solo lectura: volumen, series de tiempos por primera entrada de etapa, envíos por pedido, backorders, cumplimiento SLA, envíos sin entrega y discrepancias con detección de tabla)* — Archivo(s): `src/orders/oms_kpi_repo.py`
  - **Verificación:** cada método usa `sqlite_connection` y no escribe; `series_tiempos_etapa` toma `MIN(created_at)` por `pedido_id`/`estado_nuevo`; los anulados se excluyen de tiempos; `discrepancias_pendientes` devuelve `disponible=False` si `sqlite_master` no tiene la tabla; filtros de fecha con `date(created_at, 'localtime')`.

- [ ] **T-03** `[RF-01, RF-09, RF-10, RF-16]` *(Servicio del tablero: resolución de período con validación, rango anterior de igual duración, composición de métricas y fecha de cálculo)* — Archivo(s): `src/orders/oms_kpi_service.py`
  - **Verificación:** `resolver_periodo("30d", hoy=date(2026,12,10))` → `2026-11-11..2026-12-10` y anterior `2026-10-12..2026-11-10`; rango invertido o mayor a 366 días lanza `OrderValidationError`; `construir_tablero` devuelve todas las métricas con `variacion_abs`/`variacion_pct` y `discrepancias_disponibles`.

- [ ] **T-04** `[RF-13, RF-14]` *(Exportación CSV sanitizada con período/filtros en el nombre, definiciones incluidas y auditoría)* — Archivo(s): `src/orders/kpi_exporter.py`
  - **Verificación:** el nombre de archivo contiene `desde` y `hasta`; cada celda pasa por `sanitizar_celda_excel` (`=`, `+`, `-`, `@` neutralizados); se escribe `utf-8-sig`; registra `OMS_KPI_EXPORTADO` con usuario, período, filtros y filas.

- [ ] **T-05** `[RF-01, RF-13]` *(Exponer el tablero en `OrderStore` y endpoints de consulta y exportación con roles `administrador`/`consulta`)* — Archivo(s): `src/orders/store.py`, `src/api/v1/oms.py`, `src/api/v1/router.py`, `src/api/schemas.py`
  - **Verificación:** `construir_tablero_oms` queda accesible por `DelegadoAtributo`; `GET /api/v1/oms/kpis` y `GET /api/v1/oms/kpis/export.csv` responden con el período y las métricas; roles fuera de `administrador`/`consulta` reciben `403`.

## Fase C · Interfaz Flet

- [ ] **T-06** `[RF-01, RF-02, RF-10, RF-12, RF-20]` *(Tarjetas reutilizables de KPI con valor, unidad, muestra, variación y estado "sin datos suficientes")* — Archivo(s): `src/ui/components/kpi_oms_cards.py`
  - **Verificación:** cada tarjeta muestra valor y unidad; con `muestra == 0` muestra "sin datos suficientes" por texto además de color; la variación indica "sin base" cuando no hay período anterior; operable por teclado con foco visible.

- [ ] **T-07** `[RF-01, RF-10, RF-11, RF-13, RF-14, RF-16, RF-20]` *(Tablero: selector 7/30/90/personalizado, tarjetas, definiciones desplegables, refresco y exportación)* — Archivo(s): `src/ui/dialogs/dlg_kpi_oms.py`
  - **Verificación:** cambiar período recalcula y muestra el rango; el panel de definiciones explica denominador y exclusiones; exportar usa el servicio y muestra el nombre del archivo; un error de consulta deja el tablero usable mostrando "no disponible" en esa tarjeta.

- [ ] **T-08** `[RF-01, RF-15]` *(Exponer el tablero en el coordinador, la fachada y el menú para `administrador` y `consulta`, con kill switch)* — Archivo(s): `src/ui/dialogs/__init__.py`, `src/ui/controllers/dialog_coordinator.py`, `src/flet_gui.py`, `src/ui/components/sidebar_sections.py`
  - **Verificación:** `mostrar_tablero_oms` queda reexportado y accesible; solo lo ven `administrador` y `consulta`; con `STOCKAGENT_UI_KPI_OMS=0` la entrada no aparece.

## Fase D · Pruebas Automatizadas

- [ ] **T-09** `[RF-02, RF-03, RF-10, RF-12, RF-17, RF-18]` *(Tests de métricas puras y datasets SQLite conocidos: mediana/p90, primera entrada por etapa, anulados y comparación)* — Archivo(s): `tests/test_oms_kpis.py`
  - **Verificación:** `.\\.venv\\Scripts\\python.exe -m pytest tests/test_oms_kpis.py -v`

- [ ] **T-10** `[RF-01, RF-09, RF-13, RF-14, RF-20]` *(Tests de período, degradación sin 018, exportación auditada, sanitización y coherencia con el panel de jornada)* — Archivo(s): `tests/test_oms_kpis.py`
  - **Verificación:** idem T-09; sin tabla de discrepancias el tablero se construye con `discrepancias_disponibles=False`; un día coincide con `obtener_metricas_dashboard(hoy, hoy)` para despachados.

- [ ] **T-11** `[RF-01, RF-13, RF-15, RF-16]` *(Tests de API y SoD: consulta, exportación, roles no autorizados y `Content-Disposition`)* — Archivo(s): `tests/test_api_oms_kpis.py`
  - **Verificación:** `.\\.venv\\Scripts\\python.exe -m pytest tests/test_api_oms_kpis.py -v`; `operador`, `despachador`, `picker` y `master` reciben `403`.

## Fase E · Refactorización, Documentación y Cierre de Calidad

- [ ] **T-12** *(Refactorización modular anti-monolito: separar métricas, repositorio, servicio y exportación; mantener `dlg_kpi_oms.py` `< 300` líneas y sin ciclos)*
  - **Verificación:** revisión manual + `ruff check` sin hallazgos nuevos.

- [ ] **T-13** *(Actualizar `README.md` y las fichas `Documentacion/procedimientos/rol_administrador.py` y `rol_consulta.py`; regenerar los PDF)* — Archivo(s): `README.md`, `Documentacion/procedimientos/rol_administrador.py`, `Documentacion/procedimientos/rol_consulta.py`
  - **Verificación:** se documentan métricas, definiciones, períodos y exportación; `compileall -q Documentacion` sin errores.

- [ ] **T-14** *(Puertas de CI de Python)*
  - **Verificación:** `ruff check src tests` y `compileall -q src tests` limpios; `pytest tests/ -q -p no:cacheprovider` en verde.

- [ ] **T-15** *(Auditoría `sdd-verify` y actualización de estados: `tasks.md` → `Completed`, `plan.md` → `Completed`, `spec.md`/catálogo → `Implemented`)*
  - **Verificación:** checklist 1:1 entre `RF-01`…`RF-20`, los 10 escenarios, los tests y el código, sin faltantes.

---

## Registro de Desviaciones o Notas de Implementación

> Registrar aquí cualquier ajuste menor respecto a `plan.md` descubierto durante la ejecución (si cambia el alcance funcional, actualizar primero `spec.md`).

- *(Sin desviaciones)*

# Plan Técnico: 022 - Barra Buscadora de Pedidos en el Panel Principal del Operador

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed`
- **Fecha:** `2026-12-16`
- **ADRs relacionados:** `Ninguno` (consulta de solo lectura sobre esquema existente `pedidos.sqlite3` v11 y composición UI modular sin excepciones a la constitución)

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** Consulta de solo lectura sobre `pedidos.sqlite3` abriendo conexiones exclusivamente con `sqlite_connection` vía `OrderCoreRepository._connect()`. No requiere migración de esquema (`ORDERS_SCHEMA_VERSION` permanece en `11`), reutiliza índices existentes (`idx_pedidos_cliente`, `idx_pedidos_fecha`, `idx_pedidos_turno`, `idx_pedidos_armador`, `idx_pedidos_estado`, `nota_pedido COLLATE NOCASE`) y no muta inventario ni `Productos.xlsx`.
- [x] **Principio II (IAM / SoD / Seguridad):** Validación de rol tanto en dominio (`validar_rol_busqueda_panel_operador` en `src/orders/order_search.py`, lanzando `AuthorizationError` para roles no autorizados) como en el montaje/controlador UI (`operador`). Consulta SQLite 100% parametrizada con escape explícito de comodines `LIKE ? ESCAPE '\'` y límite acotado de longitud (`120` chars) y filas (`<= 100`, default `50`). Las acciones lanzadas desde los resultados delegan en los flujos ya protegidos y auditados (`mostrar_detalle_pedido_modal`, `mostrar_dialogo_editar_pedido`, `mostrar_dialogo_ajuste_bultos_express`, `imprimir_rotulos_pedido`).
- [x] **Principio III (Composición Pura):** Separación estricta en módulos cohesivos y grafo acíclico (`src/orders/order_search.py` puro sin Flet ni SQLite → `OrderCoreRepository.buscar_pedidos` expuesto por `DelegadoAtributo` en `OrderStore` → `src/ui/components/operador_order_search.py` + `src/ui/dashboard/busqueda_operador_view.py`). No se engrosa `panels.py` ni se rompe el límite modular de diálogos (`< 300` líneas). Se preservan intactas las firmas públicas existentes (`mostrar_historial_pedidos` recibe `termino_inicial: str = ""` opcional).
- [x] **Principio IV (Aislamiento Prod/QA):** Toda consulta pasa por `interfaz.order_store` (resuelto mediante `src/core/environment.py` y `src/paths.py`). Todas las pruebas nuevas corren en `tmp_path` con bases temporales aisladas, sin tocar `data/` ni `Descuentos/`.
- [x] **Principio V (Offline / PWA / Flutter):** Respeta tokens del sistema de diseño (`src/ui/design/`, `src/ui/components/card_styles.py`, contraste WCAG AA en tema claro/oscuro, `clip_behavior=ANTI_ALIAS`, layout responsive desktop/tablet/móvil) y despacho thread-safe al event loop de Flet 1.0.5 Web mediante `ejecutar_en_loop_ui` (`src/ui/thread_safe_ui.py`) desde el `Debouncer`. No afecta `assets/` ni `stockagent_mobile/`.
- [x] **Principio VI (Calidad y SOP):** Matriz de pruebas cubriendo los 10 escenarios Given/When/Then, puertas CI (`ruff`, `compileall`, `pytest`) y actualización de `README.md`, `src/ui/help/catalog_entries.py` y `Documentacion/procedimientos/rol_operador.py` (+ `Manual_Operador.pdf`).

**Resultado:** Cumple los 6 principios constitucionales sin excepciones ni necesidad de ADR.

---

## 2. Resumen de Diseño Técnico

La funcionalidad se diseña en **tres capas desacopladas** para garantizar velocidad, modularidad y cero regresiones en el dashboard:

```text
[UI · panels.py] construir_panel_informes_actividad (solo rol == 'operador')
       │
       ├──► [UI · components/operador_order_search.py]
       │        Barra buscadora (TextField + Debouncer 250ms + ejecutar_en_loop_ui)
       │        Selector alcance ("Todos" | "Turno actual") + Botón "Limpiar" + "Abrir en Historial"
       │        Estado en interfaz._buscador_pedidos_operador_estado (preservado entre refrescos)
       │        Alterna visibilidad: término vacío → 2 tarjetas | término activo → panel resultados
       │
       ├──► [UI · dashboard/busqueda_operador_view.py]
       │        Renderizado de tarjetas de resultado (Syncfusion Cards) y estado vacío
       │        Acciones: Detalle (clic), Editar, Ajuste bultos (turno), Rótulos QR
       │
       ├──► [Dominio puro · orders/order_search.py]
       │        normalizar_termino_busqueda / escapar_like_sqlite / extraer_fecha_iso_desde_termino
       │        validar_rol_busqueda_panel_operador / ResultadoBusquedaPedidos
       │
       └──► [Persistencia · orders/order_core_repo.py → OrderStore]
                OrderStore.buscar_pedidos(termino, solo_turno_actual=..., incluir_anulados=..., limit=50)
                SQLite parametrizado LIKE ? ESCAPE '\' + COUNT(*) + LIMIT
```

**Decisiones clave de arquitectura:**

1. **Búsqueda en SQLite en lugar de filtrado en memoria de los últimos 400 pedidos:** `OrderCoreRepository.buscar_pedidos` consulta directamente `pedidos.sqlite3` con `COUNT(*)` + `LIMIT 50` y `LIKE ? ESCAPE '\'`. Así el operario encuentra pedidos históricos antiguos más allá de los 400 recientes sin cargar cientos de objetos en RAM en cada pulsación.
2. **Normalización pura de fechas locales (`DD/MM/AAAA` → `AAAA-MM-DD`):** En `src/orders/order_search.py`, si el término contiene o corresponde a una fecha en formato argentino (`16/12/2026` o `16/12`), se genera un patrón auxiliar ISO (`2026-12-16` o `-12-16`) que se compara contra `created_at` y `fecha_retiro`, logrando paridad total con *Historial de Pedidos* (`RF-02`).
3. **Despacho thread-safe del `Debouncer` en Flet 1.0.5 Web:** Dado que `src/ui/components/debounce.py` utiliza `threading.Timer`, la ejecución diferida de la búsqueda y actualización de controles Flet se envuelve obligatoriamente en `ejecutar_en_loop_ui(interfaz.page, ...)` (`src/ui/thread_safe_ui.py`) para evitar condiciones de carrera en `FletApp.__send_queue` / `Session.patch_control`.
4. **Cero duplicación visual y altura equilibrada:** Cuando la barra está vacía, el contenedor de resultados queda `visible=False` y el contenedor de las dos tarjetas queda `visible=True`. Al ingresar una búsqueda activa, se invierte la visibilidad inmediatamente debajo de la barra. En escritorio, `altura_tarjetas_actividad_desktop` descuenta el alto de la barra (~64 px) solo para `operador` (cuando el feature flag está activo), manteniendo el balance visual al redimensionar en `ResponsiveController.al_redimensionar`.
5. **Reinicio seguro por sesión y preservación en refrescos:** El estado de búsqueda guarda el `username` propietario; si el usuario cambia o cierra sesión, se descarta automáticamente. Durante refrescos normales del dashboard (`actualizar_estado_dashboard`), si existe búsqueda activa se invoca el callback `interfaz._refrescar_buscador_operador()` para mantener los resultados frescos tras editar o dar de baja un pedido (`RF-10`).
6. **Kill switch operativo:** La variable de entorno `STOCKAGENT_UI_BUSCADOR_PEDIDOS_OPERADOR` (por defecto `"1"`) permite desactivar instantáneamente la barra en caliente (`"0"`) restaurando el panel exacto anterior.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Dominio puro | `src/orders/order_search.py` | Nuevo | `ResultadoBusquedaPedidos`, `normalizar_termino_busqueda`, `escapar_like_sqlite`, `extraer_fecha_iso_desde_termino`, `validar_rol_busqueda_panel_operador` (`RF-02`, `RF-08`, `RF-09`, `RF-12`) |
| Persistencia / Repos | `src/orders/order_core_repo.py`, `src/orders/store.py`, `src/orders/__init__.py` | Modificar | `OrderCoreRepository.buscar_pedidos(...)`, delegación en `OrderStore` vía `DelegadoAtributo` y reexportación de `ResultadoBusquedaPedidos` (`RF-02`, `RF-03`, `RF-08`, `RF-09`, `RF-12`) |
| UI Flet (Buscador) | `src/ui/components/operador_order_search.py` | Nuevo | Widget de barra buscadora, alcance `Todos`/`Turno actual`, debounce thread-safe (`ejecutar_en_loop_ui`), manejo de estado por usuario, alternancia con las dos tarjetas y kill switch (`RF-01`, `RF-03`, `RF-04`, `RF-05`, `RF-08`, `RF-10`, `RF-11`) |
| UI Flet (Resultados) | `src/ui/dashboard/busqueda_operador_view.py`, `src/ui/dashboard/__init__.py` | Nuevo / Modificar | Renderizado Syncfusion de tarjetas de resultados, badges de estado/`Turno actual`, acciones rápidas (detalle, editar, bultos express, QR) y placeholder vacío (`RF-06`, `RF-07`, `RF-08`, `RF-09`, `RF-11`) |
| UI Flet (Dashboard) | `src/ui/components/panels.py`, `src/ui/dashboard_presenter.py` | Modificar | Montar el buscador encima de las dos tarjetas solo para `operador`, ajustar `altura_tarjetas_actividad_desktop` y disparar `_refrescar_buscador_operador` en refrescos del turno (`RF-01`, `RF-05`, `RF-10`, `RF-11`) |
| UI Flet (Historial) | `src/ui/dialogs/historial_vista.py`, `src/ui/controllers/dialog_coordinator.py` | Modificar | Aceptar `termino_inicial: str = ""` opcional en `mostrar_historial_pedidos` para continuidad desde "Abrir en Historial" (`RF-08`) |
| Ayuda interactiva | `src/ui/help/catalog_entries.py` | Modificar | Agregar ficha de ayuda del buscador rápido de pedidos para rol `operador` (`RF-01`) |
| Documentación SOP | `README.md`, `Documentacion/procedimientos/rol_operador.py`, `Documentacion/Manual_Operador.pdf` | Modificar | Documentar la barra buscadora del panel principal del operador |
| Pruebas | `tests/test_operador_order_search.py` | Nuevo | Tests unitarios, integración SQLite, SoD, aislamiento Prod/QA y composición UI Flet (`RF-01`..`RF-12`) |

**No se modifica:** `src/orders/schema.py` (sin migración), `src/orders/state_machine.py`, `src/inventory/`, `src/api/v1/`, `assets/`, `stockagent_mobile/`.

---

## 4. Modelo de Datos y Migraciones SQLite

**Sin cambios en esquemas SQLite.** (`ORDERS_SCHEMA_VERSION = 11` se mantiene intacta).

- **Base consultada (solo lectura):** `pedidos.sqlite3` (tabla `pedidos`).
- **Columnas consultadas:** `_COLUMNAS_SELECT_PEDIDO` (las mismas usadas por `OrderCoreRepository.map_pedido`).
- **Cláusula de filtrado parametrizada:**
  - Coincidencia con `ESCAPE '\'` sobre:
    - `nota_pedido LIKE ? ESCAPE '\' COLLATE NOCASE`
    - `numero_pedido LIKE ? ESCAPE '\' COLLATE NOCASE`
    - `cliente LIKE ? ESCAPE '\' COLLATE NOCASE`
    - `logistica LIKE ? ESCAPE '\' COLLATE NOCASE`
    - `armador LIKE ? ESCAPE '\' COLLATE NOCASE`
    - `numero_guia LIKE ? ESCAPE '\' COLLATE NOCASE`
    - `nombre_archivo LIKE ? ESCAPE '\' COLLATE NOCASE`
    - `fecha_retiro LIKE ? ESCAPE '\' COLLATE NOCASE`
    - `created_at LIKE ? ESCAPE '\'`
    - *(si aplica fecha local detectada)* `OR created_at LIKE ? ESCAPE '\' OR fecha_retiro LIKE ? ESCAPE '\'`
  - Alcance `solo_turno_actual=True`: agrega `AND cierre_id IS NULL AND estado != 'anulado'`.
  - Alcance `incluir_anulados=False`: agrega `AND estado != 'anulado'`.
- **Orden y paginación:** `ORDER BY created_at DESC, id DESC LIMIT ?`.
- **Conteo total:** `SELECT COUNT(*) AS total FROM pedidos WHERE ...` dentro de la misma conexión de solo lectura para mantener consistencia entre `total` y `pedidos`.

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

### Dominio puro — `src/orders/order_search.py`

```python
MAX_TERMINO_BUSQUEDA_CHARS = 120
DEFAULT_LIMIT_BUSQUEDA_PEDIDOS = 50
MAX_LIMIT_BUSQUEDA_PEDIDOS = 100
ROLES_BUSQUEDA_PANEL_OPERADOR: frozenset[str] = frozenset({"operador"})

@dataclass(frozen=True)
class ResultadoBusquedaPedidos:
    pedidos: tuple[Pedido, ...]
    total: int
    termino_normalizado: str
    solo_turno_actual: bool
    truncado: bool

def normalizar_termino_busqueda(termino: str | None) -> str: ...
def escapar_like_sqlite(texto: str) -> str: ...
def extraer_fecha_iso_desde_termino(termino: str) -> str | None: ...
def validar_rol_busqueda_panel_operador(rol: str | None) -> None: ...
```

### Repositorio / Fachada — `OrderCoreRepository` y `OrderStore`

```python
def buscar_pedidos(
    self,
    termino: str,
    *,
    solo_turno_actual: bool = False,
    incluir_anulados: bool = True,
    limit: int = 50,
    rol: str | None = None,
) -> ResultadoBusquedaPedidos: ...
```

- Si `rol` se provee explícitamente y pertenece a un rol segregado (`master`, `picker`), lanza `AuthorizationError` (`src/core/exceptions.py`, `status_code=403`, `code="ORDER_SEARCH_FORBIDDEN"`).
- Si `termino` normalizado queda vacío, devuelve inmediatamente `ResultadoBusquedaPedidos(pedidos=(), total=0, termino_normalizado="", solo_turno_actual=solo_turno_actual, truncado=False)` sin consultar la base.
- `limit` se acota al rango `[1, MAX_LIMIT_BUSQUEDA_PEDIDOS]`.

### UI Flet — Contratos de composición

- `construir_bloque_buscador_operador(interfaz: Any, contenedor_tarjetas: ft.Control) -> ft.Control`:
  - Verifica `usuario_actual.role == "operador"` y kill switch `STOCKAGENT_UI_BUSCADOR_PEDIDOS_OPERADOR != "0"`. Si no cumple, devuelve `contenedor_tarjetas` sin envoltorio.
  - Registra `interfaz._refrescar_buscador_operador` (callable sin argumentos) para que `dashboard_presenter.py` actualice resultados si hay búsqueda activa.
- `mostrar_historial_pedidos(interfaz: Any, _evento: ft.Event | None = None, *, termino_inicial: str = "") -> None`:
  - Firma retrocompatible: si `termino_inicial` viene con texto, pre-rellena `controlador.campo_busqueda.value` y filtra inmediatamente al abrir el modal.

### Códigos de error y eventos de auditoría

- **Excepciones:** `AuthorizationError` (`src/core/exceptions.py`) ante intentos de consulta con rol segregado (`master`/`picker`).
- **Eventos de auditoría nuevos:** Ninguno requerido para consultas de solo lectura; las acciones posteriores (editar pedido, ajustar bultos, desarmar/eliminar) conservan sus eventos existentes (`MODIFICAR_PEDIDO`, `ANULAR_PEDIDO`, `ELIMINAR_PEDIDO`).

---

## 6. Seguridad, Concurrencia y Resiliencia

- **Control de acceso (SoD):**
  - En UI: `construir_panel_informes_actividad` y `construir_bloque_buscador_operador` verifican `usuario_actual.role == "operador"`. Los roles `master`, `picker`, `administrador`, `despachador` y `consulta` nunca reciben este componente.
  - En dominio/repositorio: `buscar_pedidos(..., rol=rol)` rechaza explícitamente `master` y `picker` con `AuthorizationError`.
  - Sobre pedidos `anulado`: se ocultan/deshabilitan botones de edición, ajuste de bultos y rótulos QR, evitando operaciones inválidas según la máquina de estados OMS.
- **Sanitización y prevención de abusos:**
  - Escape de `\`, `%` y `_` con `ESCAPE '\'` en `LIKE` para que `%_%` no matchee toda la tabla.
  - Truncado de entrada a `120` caracteres y tope duro de `100` resultados (`50` en UI).
  - Consultas siempre parametrizadas (`?`), sin interpolación de strings de usuario en SQL.
- **Concurrencia y estabilidad Flet Web:**
  - Lecturas SQLite WAL no bloquean escrituras concurrentes de otros operarios ni del cierre de jornada.
  - Callbacks de `Debouncer` despachados vía `ejecutar_en_loop_ui(interfaz.page, ...)` para evitar mutaciones concurrentes de controles Flet desde hilos secundarios.
  - Cancelación limpia del `Debouncer` al limpiar la búsqueda o reconstruir el panel para evitar ejecuciones huérfanas sobre controles desmontados.
- **Aislamiento de sesiones:**
  - El estado en memoria (`_buscador_pedidos_operador_estado`) se vincula al `username` actual; ante cambio de cuenta se reinicia automáticamente a término vacío y alcance `Todos`.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo de test objetivo |
| :--- | :--- | :--- |
| Escenario 1 (`RF-01`, `RF-05`) · Ubicación y estado inicial operador | UI / Composición | `tests/test_operador_order_search.py` |
| Escenario 2 (`RF-02`, `RF-03`, `RF-05`, `RF-06`) · Búsqueda multicampo turno + histórico | Integración SQLite + UI | `tests/test_operador_order_search.py` |
| Escenario 3 (`RF-02`) · Búsqueda por fecha `DD/MM/AAAA` y `AAAA-MM-DD` | Unitario + Integración SQLite | `tests/test_operador_order_search.py` |
| Escenario 4 (`RF-03`, `RF-09`) · Alcance `Turno actual` vs. `Todos` | Integración SQLite + UI | `tests/test_operador_order_search.py` |
| Escenario 5 (`RF-04`, `RF-05`) · Limpiar búsqueda restaura dos tarjetas | UI / Estado | `tests/test_operador_order_search.py` |
| Escenario 6 (`RF-06`, `RF-07`, `RF-10`) · Acciones rápidas, pedido anulado y refresco conservando búsqueda | UI / Integración | `tests/test_operador_order_search.py` |
| Escenario 7 (`RF-08`) · Límite 50 + total real + `mostrar_historial_pedidos(termino_inicial=...)` | Integración SQLite + UI | `tests/test_operador_order_search.py` |
| Escenario 8 (`RF-09`) · Escape de `%`, `_`, `\` y estado vacío | Unitario + Integración SQLite | `tests/test_operador_order_search.py` |
| Escenario 9 (`RF-01`, `RF-12`) · SoD otros roles y rechazo `master`/`picker` | Seguridad / Permisos | `tests/test_operador_order_search.py` |
| Escenario 10 (`RF-12`) · Aislamiento Prod vs. QA + kill switch `=0` + cambio de usuario | Aislamiento / Regresión | `tests/test_operador_order_search.py` |

**Comandos de verificación requeridos (al implementar):**
- `.\.venv\Scripts\python.exe -m ruff check src tests`
- `.\.venv\Scripts\python.exe -m compileall -q src tests`
- `.\.venv\Scripts\python.exe -m pytest tests/test_operador_order_search.py tests/test_sdd_governance.py tests/test_sqlite_closing.py -q -p no:cacheprovider`
- `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`

---

## 8. Riesgos y Plan de Rollback

- **Riesgos identificados y mitigación:**
  1. *Condición de carrera en Flet Web por `threading.Timer` del `Debouncer`*: Mitigado usando `ejecutar_en_loop_ui(interfaz.page, ...)` y cancelando timers pendientes al limpiar o reconstruir el shell.
  2. *Desajuste de altura vertical en pantallas de escritorio pequeñas (`1366×768`)*: Mitigado descontando el alto de la barra en `altura_tarjetas_actividad_desktop` con piso seguro (`>= 320–340 px`) y verificando comportamiento en `ResponsiveController.al_redimensionar`.
  3. *Búsqueda lenta si el usuario escribe 1 sola letra con miles de pedidos*: Mitigado exigiendo `>= 2` caracteres en `on_change` (1 carácter solo al confirmar con `Enter`), debounce de `250 ms` y `LIMIT 50`.
  4. *Cierre determinista de conexiones SQLite*: Mitigado usando exclusivamente `self._connect()` en `OrderCoreRepository` y validado por `tests/test_sqlite_closing.py`.
- **Plan de rollback:**
  - **Inmediato sin despliegue:** definir `STOCKAGENT_UI_BUSCADOR_PEDIDOS_OPERADOR=0` en `.env` y reiniciar el servidor; el panel del operador vuelve inmediatamente a renderizar las dos tarjetas originales sin tocar datos.
  - **Rollback de código:** revertir el commit de la feature. Al no existir migraciones SQLite ni cambios de contratos destructivos, el rollback es 100% limpio y sin pérdida de datos.

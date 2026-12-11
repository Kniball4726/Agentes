# Plan Técnico: 015 - Revisión y Ajuste del Pedido a Fábrica antes de Generar la Planilla

- **Spec asociada:** [`./spec.md`](./spec.md)
- **Estado:** `Completed`
- **Fecha:** 2026-12-10
- **ADRs relacionados:** `Ninguno` (cambio contenido en `src/stock`, `src/inventory` y `src/ui`; sin excepciones a la constitución)

---

## 1. Validación contra la Constitución (`specs/constitution.md`)

- [x] **Principio I (SQLite-First / Transaccionalidad):** No hay cambio de esquema ni migración: la auditoría reutiliza `logs_auditoria` mediante `order_store.registrar_auditoria(...)`. No se leen ni escriben tablas nuevas. La escritura del archivo Excel es de sistema de archivos, no transaccional; se compensa con escritura a temporal + `os.replace` luego de auditar (ver §6).
- [x] **Principio II (IAM / SoD / Seguridad):** el rol se valida del lado servidor con `interfaz.exigir_roles("administrador")` **y** en la función de servicio (`generar_pedido_fabrica_confirmado` exige `usuario` no vacío y un `rol` verificado por el llamador; la UI no es la única barrera). Cada generación con ajustes exige observación, usuario y marca temporal, y queda en auditoría. `master` queda fuera por constitución.
- [x] **Principio III (Composición Pura):** se agregan dos módulos en `src/stock` sin dependencias nuevas: uno **puro** (`pedido_fabrica_revision.py`, sin Flet ni SQLite) y uno de **orquestación** (`pedido_fabrica_generacion.py`) que recibe `stock_manager` y `order_store` por inyección. No se importa `src/ui` desde dominios ni se crean ciclos. Errores tipados nuevos en `src/core/exceptions.py`.
- [x] **Principio IV (Aislamiento Prod/QA):** la ruta de salida se sigue resolviendo con `stock_manager.generar_pedido_sugerido_fabrica(...)`, que ya usa `ruta_excel_base` resuelta por entorno. El servicio no compone rutas absolutas por su cuenta; solo acepta un `ruta_salida` opcional. Los tests usan `tmp_path`.
- [x] **Principio V (Offline / PWA / Flutter):** no aplica PWA ni Flutter. La UI es Flet nativa, responsive y sin red.
- [x] **Principio VI (Calidad y SOP):** matriz de pruebas por escenario, comandos de CI y actualización de `README.md` + `Documentacion/procedimientos/rol_administrador.py` con regeneración del PDF vía `Documentacion/procedimientos/runner.py`.

**Resultado:** sin excepciones que requieran ADR.

---

## 2. Resumen de Diseño Técnico

El flujo actual es `clic → calcular → escribir Excel → diálogo de éxito`. Se invierte a **`clic → calcular → vista previa editable → confirmar → escribir Excel + auditar → diálogo de éxito`**.

Tres piezas nuevas, separadas por responsabilidad:

```text
[UI] dlg_pedido_fabrica.py            (entrada + rol + kill switch)
        │
        ├── construir_revision() ──────────────► [Dominio puro] pedido_fabrica_revision.py
        │     (líneas, totales, huella,           LineaRevision / RevisionPedidoFabrica
        │      validación de cantidades)          validar_cantidades / calcular_huella
        │
        └── confirmar ─────────────────────────► [Orquestación] pedido_fabrica_generacion.py
              generar_pedido_fabrica_confirmado()   recalcula → verifica huella →
                                                    Excel a temporal → auditoría → replace
                                                          │
                                                          ├── stock_manager.generar_pedido_sugerido_fabrica(
                                                          │       cantidades_confirmadas=...)
                                                          │         └── replenishment.generar_pedido_sugerido_fabrica_excel(
                                                          │                 cantidad_pedir_override=...)
                                                          └── order_store.registrar_auditoria(...)
```

**Por qué encaja:**

- `pedido_fabrica_revision.py` es **puro y testeable sin Flet** (totales, diferencias, validación, huella). Es donde vive toda la regla de negocio de cantidades.
- `pedido_fabrica_generacion.py` concentra el efecto secundario (archivo + auditoría) y la compensación ante fallo, en un único lugar reutilizable por la UI y por tests.
- `replenishment.generar_pedido_sugerido_fabrica_excel` gana un parámetro **opcional** `cantidad_pedir_override`; sin él, el comportamiento y el archivo son **idénticos** a hoy (retrocompatible).
- La UI queda como capa de presentación: no calcula totales ni decide permisos por sí sola.

**Detección de datos desactualizados (RF-15):** la vista previa guarda una huella SHA-256 de `(codigo, stock, minimo, maximo, sugerida, backorder)` por línea. Al confirmar, el servicio recalcula el análisis, vuelve a calcular la huella y compara: si cambió, lanza `PedidoFabricaDesactualizadoError` y la UI ofrece recalcular.

**Escritura atómica archivo + auditoría:** se escribe a un nombre temporal en el mismo directorio, se registra la auditoría, y recién entonces `os.replace` al nombre final. Si la auditoría falla, se borra el temporal: nunca existe una planilla sin su registro.

---

## 3. Impacto por Capa y Archivos a Modificar / Crear

| Capa | Ruta(s) | Tipo de cambio | Responsabilidad / Requisitos cubiertos |
| :--- | :--- | :--- | :--- |
| Core · Excepciones | `src/core/exceptions.py` | Modificar | `PedidoFabricaError(StockError)` y `PedidoFabricaDesactualizadoError(PedidoFabricaError)` (`RF-14`, `RF-15`) |
| Stock · Dominio puro | `src/stock/pedido_fabrica_revision.py` | Nuevo | `LineaRevision`, `RevisionPedidoFabrica`, `construir_revision`, `validar_cantidades`, `calcular_huella`, `lineas_ajustadas` (`RF-02`, `RF-03`, `RF-05`, `RF-06`, `RF-07`, `RF-11`, `RF-14`, `RF-18`) |
| Stock · Orquestación | `src/stock/pedido_fabrica_generacion.py` | Nuevo | `generar_pedido_fabrica_confirmado(...)`, recálculo, verificación de huella, escritura temporal + auditoría + `os.replace` (`RF-08`, `RF-10`, `RF-12`, `RF-13`, `RF-15`) |
| Stock · Excel | `src/stock/replenishment.py` | Modificar | Parámetro opcional `cantidad_pedir_override` en `generar_pedido_sugerido_fabrica_excel`; total desde cantidades efectivas (`RF-10`) |
| Inventario · Fachada | `src/inventory/manager.py` | Modificar | Pasar `cantidades_confirmadas` desde `generar_pedido_sugerido_fabrica` manteniendo la firma actual (`RF-10`) |
| UI · Entrada | `src/ui/dialogs/dlg_pedido_fabrica.py` | Modificar | Rol, kill switch, apertura de la vista previa y diálogo de éxito extraído (`RF-01`, `RF-04`, `RF-16`, `RF-18`) |
| UI · Vista previa | `src/ui/dialogs/pedido_fabrica_revision.py` | Nuevo | Diálogo con tabla, campos de cantidad, totales, observación y acciones confirmar/cancelar (`RF-01`…`RF-09`, `RF-12`, `RF-17`, `RF-18`) |
| UI · Filas y validación visual | `src/ui/dialogs/pedido_fabrica_filas.py` | Nuevo | Widget de fila, control de cantidad numérica y marcado de error por línea (`RF-05`, `RF-06`, `RF-14`, `RF-17`) |
| UI · Exportaciones | `src/ui/dialogs/__init__.py` | Modificar | Reexportar la entrada y el diálogo de éxito sin romper imports existentes |
| Documentación SOP | `README.md`, `Documentacion/procedimientos/rol_administrador.py` | Modificar | Describir la revisión previa y la observación obligatoria (`RF-12`) |
| Pruebas | `tests/test_pedido_fabrica_revision.py` | Nuevo | Dominio puro + orquestación + UI de composición |

**No se modifica:** `src/auth/`, `src/api/`, `src/orders/` (solo se consume `registrar_auditoria`), `src/products/`, esquemas SQLite, `assets/`, `stockagent_mobile/`.

---

## 4. Modelo de Datos y Migraciones SQLite

**Sin cambios en esquemas SQLite.**

- **Auditoría:** se reutiliza la tabla existente `logs_auditoria (id, usuario, accion, detalle, created_at)` vía `order_store.registrar_auditoria(usuario, accion, detalle)`.
- **Acción registrada:** `PEDIDO_FABRICA_GENERADO`.
- **Detalle (texto estructurado, sin secretos):** `productos=<n> | sugerido=<u> | confirmado=<u> | ajustes=<k> | observacion=<texto> | archivo=<nombre.xlsx> | lineas=<cod:de->a,...>`.
- **Persistencia del sugerido vs. confirmado:** no requiere tabla nueva; el archivo Excel se genera con las cantidades confirmadas y el detalle de auditoría conserva la comparación por línea ajustada. Las líneas sin ajuste no se listan (se reconstruyen desde la sugerencia vigente).

**Idempotencia:** regenerar el pedido crea un archivo nuevo (misma convención de nombre que hoy, con sufijo numérico si el timestamp colisiona) y una entrada de auditoría nueva. No se sobrescriben archivos de generaciones previas.

---

## 5. Contratos e Interfaces (API / Protocols / Eventos)

No se agregan endpoints `/api/v1/`.

### Dominio puro — `src/stock/pedido_fabrica_revision.py`

```python
@dataclass(frozen=True)
class LineaRevision:
    codigo: str
    nombre: str
    stock: int
    minimo: int
    maximo: int
    sugerida: int
    estado: str
    backorder: int
    confirmada: int

    @property
    def excluida(self) -> bool: ...      # confirmada == 0

    @property
    def ajustada(self) -> bool: ...      # confirmada != sugerida

@dataclass(frozen=True)
class RevisionPedidoFabrica:
    lineas: tuple[LineaRevision, ...]
    total_sugerido: int
    total_confirmado: int
    huella: str

    @property
    def hay_ajustes(self) -> bool: ...
    @property
    def productos(self) -> int: ...     # líneas con confirmada > 0
    @property
    def diferencia(self) -> int: ...    # total_confirmado - total_sugerido
    @property
    def lineas_ajustadas(self) -> tuple[LineaRevision, ...]: ...

def construir_revision(
    items: Sequence[Mapping[str, Any]],
    cantidades: Mapping[str, int] | None = None,
) -> RevisionPedidoFabrica: ...

def validar_cantidades(
    revision: RevisionPedidoFabrica,
    *,
    max_linea: int = MAX_CANTIDAD_LINEA,
    max_total: int = MAX_TOTAL_UNIDADES,
) -> list[str]: ...                      # lista de mensajes legibles; vacía = válido

def calcular_huella(items: Sequence[Mapping[str, Any]]) -> str: ...
```

### Orquestación — `src/stock/pedido_fabrica_generacion.py`

```python
def recolectar_items_pedido_fabrica(
    stock_manager: Any,
    *,
    solo_criticos: bool = True,
) -> tuple[list[dict[str, Any]], str]:
    """Devuelve (items enriquecidos con backorders, huella del análisis)."""

def generar_pedido_fabrica_confirmado(
    *,
    stock_manager: Any,
    order_store: Any,
    usuario: str,
    cantidades: Mapping[str, int],
    observacion: str,
    huella_esperada: str,
    ruta_salida: Path | str | None = None,
) -> Path: ...
```

### Cambios retrocompatibles

```python
# src/stock/replenishment.py
def generar_pedido_sugerido_fabrica_excel(
    analisis: List,
    ruta_excel_base: Path,
    ruta_salida: Path | str | None = None,
    cantidad_pedir_override: Mapping[str, int] | None = None,   # NUEVO, opcional
) -> Path: ...

# src/inventory/manager.py
def generar_pedido_sugerido_fabrica(
    self,
    ruta_salida: Path | str | None = None,
    solo_criticos: bool = True,
    backorders_por_sku: dict[str, int] | None = None,
    cantidades_confirmadas: Mapping[str, int] | None = None,    # NUEVO, opcional
) -> Path: ...
```

### Errores (`src/core/exceptions.py`)

- `PedidoFabricaError(StockError)` → `codigo="PEDIDO_FABRICA_INVALIDO"` (cantidades fuera de rango, pedido vacío, observación faltante).
- `PedidoFabricaDesactualizadoError(PedidoFabricaError)` → `codigo="PEDIDO_FABRICA_DESACTUALIZADO"` (huella distinta entre apertura y confirmación).

### Eventos de auditoría

| Acción | Cuándo | Detalle mínimo |
| :--- | :--- | :--- |
| `PEDIDO_FABRICA_GENERADO` | Al confirmar la planilla | productos, sugerido, confirmado, ajustes, observación, archivo, líneas ajustadas |

**No** se audita la apertura de la vista previa ni la cancelación (no hay efecto y evita ruido forense).

---

## 6. Seguridad, Concurrencia y Resiliencia

- **Control de acceso (SoD):**
  - UI: se mantiene `interfaz.exigir_roles("administrador")` en la entrada.
  - Servicio: `generar_pedido_fabrica_confirmado` rechaza `usuario` vacío y **exige** que el llamador haya validado el rol; la UI es la única entrada hoy, pero la función no asume autorización implícita y documenta el contrato.
  - `master` queda fuera explícitamente (la verificación de rol ya lo excluye).
- **Concurrencia / datos desactualizados:** huella SHA-256 del análisis. Si no coincide al confirmar → `PedidoFabricaDesactualizadoError`; la UI muestra "los datos de stock cambiaron" con la opción *Recalcular y continuar* (vuelve a abrir la vista previa) o *Cancelar*.
- **Colisión de nombres:** convención actual `Pedido_Fabrica_<YYYYmmdd_HHMMSS>.xlsx`; si el archivo existe, se agrega `_2`, `_3`, … antes de la extensión. No se sobrescribe ninguna generación previa.
- **Escritura atómica:**

  ```text
  1. Excel → <nombre>_tmp_<pid>.xlsx   (mismo directorio)
  2. order_store.registrar_auditoria(...)   (transacción corta, commits propios)
  3. os.replace(tmp, final)
  4. except: tmp.unlink(missing_ok=True); raise
  ```

  Resultado: no puede quedar una planilla sin auditoría, ni auditoría sin archivo (si el `replace` falla, se borra el temporal y se propaga el error).
- **Manejo de errores:** la UI captura `PedidoFabricaError` y muestra el mensaje; cualquier excepción inesperada se registra con `logger.exception` (nunca `except: pass`).
- **Resiliencia del formulario:** ante fallo de generación se conservan las cantidades ingresadas y la observación para reintentar sin recalcular.
- **Kill switch:** `STOCKAGENT_UI_PEDIDO_FABRICA_REVISION=0` restaura el flujo actual (generar directo) sin desplegar código.

---

## 7. Estrategia de Pruebas y Verificación

| Escenario de `spec.md` | Tipo de test | Archivo objetivo |
| :--- | :--- | :--- |
| 1 · Revisión sin ajustes (`RF-01`, `RF-02`, `RF-03`, `RF-08`, `RF-10`) | Unitario de dominio + servicio con fakes | `tests/test_pedido_fabrica_revision.py` |
| 2 · Ajuste con observación (`RF-05`, `RF-07`, `RF-11`, `RF-12`, `RF-13`) | Unitario de dominio + auditoría del servicio | idem |
| 3 · Exclusión de producto (`RF-06`) | Unitario de dominio | idem |
| 4 · Ajuste sin observación (`RF-12`) | Unitario de validación | idem |
| 5 · Cancelación (`RF-09`) | Servicio: no se llama a generar ni a auditar | idem |
| 6 · Rol no autorizado (`RF-04`) | UI: `exigir_roles` falso no abre la vista previa | idem |
| 7 · Cantidad inválida (`RF-14`) | Unitario de `validar_cantidades` | idem |
| 8 · Datos desactualizados (`RF-15`) | Servicio: huella distinta → `PedidoFabricaDesactualizadoError` | idem |
| 9 · Sin productos (`RF-18`) | Dominio + UI: revisión vacía no permite confirmar | idem |
| 10 · Pantalla compacta (`RF-17`) | Composición: el diálogo construye filas y acciones sin error | idem |

**Pruebas clave:**

- `construir_revision` con `cantidades=None` deja `confirmada == sugerida` y `hay_ajustes is False`.
- `construir_revision` con override calcula totales, `diferencia` y `lineas_ajustadas` correctos, incluido un producto llevado a 0 (`excluida`).
- `validar_cantidades` rechaza negativos, no enteros, `> max_linea` y total `> max_total`, y acepta límites exactos.
- `calcular_huella` es estable ante reordenamiento de la misma lista y cambia si cambia cualquier campo relevante.
- `generar_pedido_fabrica_confirmado` con fakes: escribe exactamente en `tmp_path`, registra `PEDIDO_FABRICA_GENERADO` con los totales correctos y no deja archivos `*_tmp_*`.
- Si `registrar_auditoria` lanza, el archivo final no existe (compensación verificada).
- `generar_pedido_sugerido_fabrica_excel` sin `cantidad_pedir_override` produce el mismo contenido que antes (regresión de columnas y total).
- Con `STOCKAGENT_UI_PEDIDO_FABRICA_REVISION=0` la entrada sigue generando directo (regresión del kill switch).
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
| El parámetro opcional `cantidad_pedir_override` altera el Excel cuando no se usa | Baja | Test de regresión que compara la salida sin override; el parámetro por defecto es `None` y el código toma `cantidad_sugerida_pedir`. |
| Vista previa con cientos de productos y la UI se vuelve lenta | Media | `ft.ListView` virtualizada con filas compactas; no se reconstruye la tabla en cada tecla (solo se actualiza el total). |
| Ventana entre auditar y `os.replace` | Baja | Si el proceso muere en el medio, queda un `_tmp_` huérfano sin planilla final; limpieza de `_tmp_*` más antiguos que 1 hora al abrir la vista previa. |
| Doble clic en "Generar planilla" duplica archivo y auditoría | Media | Bandera `_en_curso` en el botón (patrón ya usado en `pedidos_crear.py`) y `disabled` mientras se ejecuta. |
| El análisis cambia por otra sesión y se genera una planilla vieja | Media | Huella + `PedidoFabricaDesactualizadoError` + recálculo explícito. |
| Auditoría con observación libre (texto del usuario) | Baja | Se recorta a un máximo de 500 caracteres y se sanea antes de persistir; no se interpreta como HTML. |

**Plan de rollback:**

1. `STOCKAGENT_UI_PEDIDO_FABRICA_REVISION=0` restaura el comportamiento actual sin desplegar código.
2. Retiro completo: eliminar `src/stock/pedido_fabrica_revision.py`, `src/stock/pedido_fabrica_generacion.py`, `src/ui/dialogs/pedido_fabrica_revision.py`, `src/ui/dialogs/pedido_fabrica_filas.py`, revertir los parámetros opcionales y borrar `tests/test_pedido_fabrica_revision.py`.
3. Sin migraciones ni datos que revertir: `logs_auditoria` conserva entradas históricas válidas.

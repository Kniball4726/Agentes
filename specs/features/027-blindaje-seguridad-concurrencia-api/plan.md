# Plan Técnico: 027 - Blindaje de Seguridad, SoD, Concurrencia y Rendimiento en API y OMS

- **Spec de referencia:** [spec.md](./spec.md)
- **Estado:** `Completed`
- **Fecha:** `2026-12-18`

---

## 1. Validación contra la Constitución Técnica

| Principio (`specs/constitution.md`) | Cumplimiento | Notas / Decisiones |
| :--- | :--- | :--- |
| **I. SQLite-First, WAL y cierre determinista** | Cumple | Sin migración de esquema (`ORDERS_SCHEMA_VERSION=12`, `PRODUCTS_SCHEMA_VERSION=4` intactas). Todas las transacciones usan `sqlite_connection` + `BEGIN IMMEDIATE` en una sola conexión atómica. |
| **II. IAM / SoD y Seguridad por defecto** | Cumple | Se reemplaza `require_roles` (bypass `master`) y `get_current_user` sin rol por `require_exact_roles` en rutas operativas. Se añade `X-Doc-Token` en mapa + limpieza de URL, rate-limiting acotado y saneamiento de errores 500/503. |
| **III. Arquitectura modular por composición** | Cumple | Nuevo módulo cohesivo `src/api/rate_limit.py`, extracción de helper de comparativa en `src/api/v1/inventario.py`, y sin nuevos monolitos ni dependencias cíclicas. |
| **IV. Aislamiento Prod vs. QA** | Cumple | Ninguna ruta toca `data/` ni `Descuentos/` reales; todos los tests corren con `tmp_path` y stores aislados. |
| **V. Resiliencia offline, PWA y Móvil** | Cumple | Compatibilidad total de contratos JSON de `/api/v1/` con `stockagent_mobile/` y `assets/js/clientes_mapa.js` validado con `tsc --noEmit`. |
| **VI. Calidad verificable, auditoría y SOP** | Cumple | Pruebas unitarias e integración dedicadas en `tests/test_security_concurrency_hardening.py`, actualización de `pytest.ini`, `README.md`, `MEMORY.md` y CI completo en verde. |

---

## 2. Arquitectura y Mapeo de Requisitos (`RF-XX` → Código)

| Requisito | Archivos afectados | Diseño técnico |
| :--- | :--- | :--- |
| `RF-01` | `src/orders/fulfillment_repo.py`, `src/orders/order_core_repo.py`, `src/orders/backorder_repo.py` | Consolidar cantidades por `pedido_item_id` en `crear_envio_parcial`; en `cancelar_linea_pedido`, calcular `comprometido_abierto = max(0, asig - desp)` y limitar `cancelable = sol - canc - max(desp, asig)` con mensaje claro; en `actualizar_datos_pedido`, mover lectura+diff+`UPDATE` (solo columnas modificadas) a una única transacción `BEGIN IMMEDIATE`; en `eliminar_pedido`, usar `BEGIN IMMEDIATE`, bloquear si `ciclo in ("despachado", "parcialmente_despachado", "entregado")` y registrar auditoría dentro de la transacción; corregir las 17 cadenas mojibake en `backorder_repo.py`. |
| `RF-02` | `src/api/deps.py`, `src/api/v1/auth.py`, `src/api/v1/despacho.py`, `src/api/v1/productos.py`, `src/api/v1/inventario.py`, `src/api/v1/escaner.py`, `src/api/v1/escaner_planes.py`, `src/api/v1/documentos.py`, `src/server_app/protected_docs_routes.py` | Convertir dependencias y handlers con I/O síncrono de `async def` a `def` para delegar automáticamente su ejecución al threadpool de AnyIO en FastAPI/Starlette sin bloquear el event loop. |
| `RF-03` | `src/api/v1/despacho.py`, `src/api/v1/productos.py`, `src/api/v1/inventario.py`, `src/api/v1/clientes_mapa.py` | Aplicar `require_exact_roles` en rutas operativas (`despacho`, `productos`, `inventario`), mantener `("administrador", "master")` en `/despacho/compensaciones`, extraer `_construir_comparativa_items` en `inventario.py` y devolver mensaje seguro en HTTP 500 registrando `logger.exception`, capturar `RuntimeError` -> 503 en `actualizar_config_mapa` y alinear `PUT /{cliente_id}/coordenadas` con `_require_mapa_write_access`. |
| `RF-04` | `src/api/rate_limit.py` (nuevo), `src/api/v1/auth.py`, `src/api/v1/clientes_mapa.py`, `src/api/v1/despacho.py`, `src/api/v1/inventario.py`, `src/server_app/middleware.py` | Crear `SlidingWindowRateLimiter` (thread-safe con `threading.Lock`, ventana configurable, poda de timestamps vencidos y cota `max_keys` LRU/FIFO) con alias `_ip_attempts` en `auth.py` para retrocompatibilidad de tests. Aplicar a `login`, `geocodificar-lote`, `ruta`, `escanear-lote` y `finalizar`. Podar `_RegistroConexionesMiddleware._ultimo_aviso` al superar `1024` entradas o entradas con antigüedad `> 600s`. |
| `RF-05` | `src/api/v1/clientes_mapa.py`, `assets/js/clientes_mapa.js` | Aceptar `X-Doc-Token` (Header) en `_resolver_usuario_mapa` con fallback a `?dt=` (Query). En `clientes_mapa.js`, capturar `dt`, limpiar `dt` de `window.location` vía `window.history.replaceState` conservando `theme`, y usar helper `apiFetch` que envía `X-Doc-Token` por cabecera sin incluir `dt` en query strings. |
| `RF-06` | `src/products/catalog_read_repo.py`, `src/products/store.py`, `src/api/v1/productos.py`, `src/api/v1/despacho.py`, `src/api/v1/clientes_mapa.py`, `pytest.ini` | Soportar `limit`/`offset` opcionales en `CatalogReadRepository.list_products` (SQL `LIMIT ? OFFSET ?`) y `offset` en `buscar_productos`, `listar_reservas`, `despacho/pedidos` y `clientes/mapa` (con topes seguros y defaults retrocompatibles). Batch-cargar `obtener_items_pedidos_lote` en `escanear_despacho_lote`. Fijar `asyncio_default_fixture_loop_scope = function` en `pytest.ini`. |

---

## 3. Contratos y Retrocompatibilidad

- Todos los payloads de respuesta JSON de `/api/v1/` mantienen exactamente los mismos campos obligatorios y defaults, por lo que `stockagent_mobile/` sigue funcionando sin cambios obligatorios.
- `GET /api/v1/productos/buscar`, `/productos/reservas`, `/despacho/pedidos` y `/clientes/mapa` agregan parámetros opcionales `offset` (default `0`) y `limit` con defaults compatibles con los clientes existentes.
- `src/api/v1/clientes_mapa.py` acepta tanto `X-Doc-Token` (preferente) como `?dt=` (retrocompatible).
- `src/api/v1/auth.py` preserva `_ip_attempts` con método `.clear()` para pruebas existentes.

---

## 4. Estrategia de Pruebas

- Nueva suite dedicada `tests/test_security_concurrency_hardening.py` cubriendo los 6 escenarios Given/When/Then:
  1. Duplicado de `pedido_item_id` en `crear_envio_parcial` y bloqueo de cancelación sobre unidades comprometidas en envío abierto.
  2. Edición atómica de campos distintos en `actualizar_datos_pedido`, bloqueo de `eliminar_pedido` post-despacho y auditoría UTF-8 limpia en `backorder_repo.py`.
  3. Verificación estática/runtime de endpoints síncronos (`not inspect.iscoroutinefunction(...)`), matriz SoD estricta (bloqueo `master` en rutas operativas, acceso en administrativas) y saneamiento de HTTP 500 en `/inventario/finalizar` + HTTP 503 en `/clientes/mapa/config`.
  4. Rate-limiting 429 + poda de memoria en `SlidingWindowRateLimiter` y poda de `_RegistroConexionesMiddleware._ultimo_aviso`.
  5. Autenticación de mapa vía `X-Doc-Token` + verificación en `assets/js/clientes_mapa.js` de `history.replaceState` y header `X-Doc-Token`.
  6. Paginación `limit`/`offset` en `productos`, `reservas`, `despacho/pedidos` y `clientes/mapa`, más batching en `escanear-lote`.
- Puertas CI completas: `ruff check src tests`, `compileall -q src tests`, `pytest tests/ -q -p no:cacheprovider`, `tsc --noEmit -p tsconfig.json` y `tsconfig.sw.json`.

---

## 5. Riesgos y Rollback

- **Riesgo 1:** Algún test legado de API podría llamar a `/despacho/pedidos` o `/productos/*` como `master` o `picker`. *Mitigación:* Ya se auditaron los tests existentes y se correrá la suite completa de `913+` tests.
- **Riesgo 2:** El recorte `limit` en `/clientes/mapa` no debe truncar inesperadamente depósitos con cientos de clientes si el mapa espera verlos todos. *Mitigación:* Usar default generoso `limit=1000` (máx. `2000`) y `offset=0`, manteniendo el comportamiento actual en depósitos PyME mientras evita respuestas sin tope.
- **Rollback:** Al no haber migración de esquema SQLite, cualquier cambio puede revertirse limpiamente a nivel de código sin tocar bases de datos.

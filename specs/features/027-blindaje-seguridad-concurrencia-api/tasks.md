# Checklist de Implementación: 027 - Blindaje de Seguridad, SoD, Concurrencia y Rendimiento en API y OMS

- **Spec:** [spec.md](./spec.md)
- **Plan:** [plan.md](./plan.md)
- **Estado:** `Completed`

---

## Fase A · Integridad Transaccional OMS y UTF-8

- [x] **`T-01` `[RF-01]`:** Consolidar `pedido_item_id` duplicados en `crear_envio_parcial` y bloquear cancelación de unidades comprometidas en envíos abiertos en `cancelar_linea_pedido` (`src/orders/fulfillment_repo.py`).
- [x] **`T-02` `[RF-01]`:** Unificar lectura+diff+`UPDATE` selectivo dentro de un único `BEGIN IMMEDIATE` en `actualizar_datos_pedido` y blindar `eliminar_pedido` con `BEGIN IMMEDIATE`, validación de estado post-despacho y auditoría atómica (`src/orders/order_core_repo.py`).
- [x] **`T-03` `[RF-01]`:** Corregir todas las cadenas UTF-8 con mojibake en `src/orders/backorder_repo.py`.

## Fase B · Desbloqueo Event Loop, SoD Estricto y Rate-Limiting

- [x] **`T-04` `[RF-04]`:** Crear `src/api/rate_limit.py` (`SlidingWindowRateLimiter` thread-safe con poda por TTL y tope de claves) e integrarlo en `src/api/v1/auth.py` (preservando `_ip_attempts`), `clientes_mapa.py`, `despacho.py` e `inventario.py`; agregar poda acotada en `_RegistroConexionesMiddleware._ultimo_aviso` (`src/server_app/middleware.py`).
- [x] **`T-05` `[RF-02, RF-03]`:** Convertir dependencias y endpoints con I/O síncrono de `async def` a `def` (`src/api/deps.py`, `auth.py`, `despacho.py`, `productos.py`, `inventario.py`, `escaner.py`, `escaner_planes.py`, `documentos.py`, `src/server_app/protected_docs_routes.py`).
- [x] **`T-06` `[RF-03]`:** Aplicar `require_exact_roles` en rutas operativas de `despacho.py`, `productos.py` e `inventario.py`; extraer helper de comparativa y sanear HTTP 500 en `inventario.py`; capturar `RuntimeError` -> 503 en `actualizar_config_mapa` y alinear `PUT /{cliente_id}/coordenadas` en `clientes_mapa.py`.

## Fase C · Token `X-Doc-Token`, Paginación y Optimización de Consultas

- [x] **`T-07` `[RF-05]`:** Aceptar `X-Doc-Token` en `src/api/v1/clientes_mapa.py` (manteniendo fallback `?dt=`) y actualizar `assets/js/clientes_mapa.js` para limpiar `?dt=` vía `history.replaceState` y enviar `X-Doc-Token` en headers de `fetch`.
- [x] **`T-08` `[RF-06]`:** Implementar `limit`/`offset` en SQL para `CatalogReadRepository.list_products` (`src/products/catalog_read_repo.py`, `src/products/store.py`) y paginación `offset`/`limit` en `productos.py`, `despacho.py` y `clientes_mapa.py`; batch-cargar ítems en `escanear_despacho_lote` y fijar `asyncio_default_fixture_loop_scope = function` en `pytest.ini`.

## Fase D · Refactorización Modular, Pruebas y Verificación SDD

- [x] **`T-09` `[RF-01..RF-06]`:** Crear `tests/test_security_concurrency_hardening.py` cubriendo todos los escenarios Given/When/Then de `spec.md`.
- [x] **`T-10` `[Refactor]`:** Pase obligatorio de refactorización modular sobre todo el código nuevo y modificado (SRP, funciones cohesivas, contratos retrocompatibles).
- [x] **`T-11` `[CI & Docs]`:** Ejecutar puertas completas (`ruff`, `compileall`, `pytest`, `tsc`), evaluar/actualizar `README.md` y `MEMORY.md`, y ejecutar auditoría `sdd-verify` marcando la feature `Implemented`.

---

## Registro de Desviaciones

- *(Sin desviaciones registradas.)*

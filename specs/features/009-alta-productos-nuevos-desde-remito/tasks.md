# Desglose de Tareas: 009 - Alta Guiada de Productos Nuevos desde Remito de Pedido

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Completed`

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Persistencia de Catálogo

- [x] **T-01** `[RF-04]` Agregar método transaccional `add_product_at_end(...)` (con `BEGIN IMMEDIATE` y `closing(self._connect())`) en `ProductCatalogWriteRepo` y su delegación en `ProductStore` para soportar el caso borde de catálogo inicialmente vacío sin romper `add_product_after(...)` — Archivo(s): `src/products/catalog_write_repo.py`, `src/products/store.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q src/products`

## Fase B · Servicio de Dominio, SoD, Auditoría y Notificaciones

- [x] **T-02** `[RF-01, RF-06, RF-07]` Implementar `ProductoDetectadoRemito` y `detectar_productos_no_catalogados(datos_doc, product_store)` con normalización de códigos (`normalizar_codigo`), consolidación de duplicados del mismo remito y clasificación `nuevo` vs `inactivo` — Archivo(s): `src/inventory/remito_catalog_onboarding.py`
  - **Verificación:** Cubierto por pruebas unitarias en `tests/test_remito_catalog_onboarding.py`
- [x] **T-03** `[RF-03, RF-04, RF-06, RF-07, RF-08, RF-09]` Implementar `SolicitudProductoRemito`, `ResultadoAltaRemito` y `procesar_alta_productos_desde_remito(...)` con validación SoD (`operador`/`administrador` -> `InvalidRoleError`), sanitización (`sanitizar_celda_excel`), idempotencia ante carrera, inserción en posición elegida (o al final si catálogo vacío), reactivación de inactivos, sincronización segura a Excel, auditoría (`ALTA_PRODUCTO_REMITO` / `REACTIVACION_PRODUCTO_REMITO`) y notificación al `administrador` (`alta_producto_remito`) — Archivo(s): `src/inventory/remito_catalog_onboarding.py`, `src/inventory/__init__.py`
  - **Verificación:** Cubierto por pruebas unitarias/integración en `tests/test_remito_catalog_onboarding.py`

## Fase C · Interfaz de Usuario Flet

- [x] **T-04** `[RF-02, RF-03, RF-05, RF-07]` Crear el modal modular `< 300` líneas `mostrar_dialogo_alta_productos_remito(...)` con tarjetas por código (badge Nuevo/Inactivo, checkbox, descripción editable, stock inicial sugerido `0` editable `>= 0` o stock actual en inactivos, buscador interactivo de producto de referencia para posición en catálogo, botón Confirmar y botón Omitir) — Archivo(s): `src/ui/dialogs/dlg_remito_alta_productos.py`
  - **Verificación:** `< 300` líneas + pruebas UI en `tests/test_remito_catalog_onboarding.py`
- [x] **T-05** `[RF-01, RF-04, RF-05]` Integrar la detección y apertura del modal en `SelectorComprobantePedido.seleccionar_comprobante()` tras descartar duplicados y parsear PDF/Excel (excluyendo DOCX sin código), asegurando que al omitir o confirmar el formulario de pedido permanezca intacto y reutilice los productos recién creados/reactivados — Archivo(s): `src/ui/dialogs/pedidos_crear_componentes.py`
  - **Verificación:** Pruebas de integración en `tests/test_remito_catalog_onboarding.py` y `tests/test_client_code_and_order_fields.py`

## Fase D · Pruebas Automatizadas

- [x] **T-06** `[RF-01..RF-09]` Crear batería completa `tests/test_remito_catalog_onboarding.py` cubriendo los 8 escenarios de `spec.md` (alta exitosa + descuento posterior en pedido, selección parcial y omisión, consolidación + carrera concurrencia, SoD 4 roles bloqueados, aislamiento Prod vs QA, validación y sanitización anti-fórmulas, reactivación de inactivos, inserción exacta en posición elegida y flujo UI del modal) — Archivo(s): `tests/test_remito_catalog_onboarding.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_remito_catalog_onboarding.py -v -p no:cacheprovider`

## Fase E · Refactorización Modular, Documentación y Cierre de Calidad

- [x] **T-07** Revisión y pase de refactorización modular (SRP, helpers cohesivos, diálogos `< 300` líneas, sin ciclos, sin `try/except: pass` en backend)
  - **Verificación:** Revisión de conteo de líneas y `.\.venv\Scripts\python.exe -m ruff check src tests`
- [x] **T-08** Actualizar `README.md`, `Documentacion/procedimientos/rol_operador.py`, `Documentacion/procedimientos/rol_administrador.py` y regenerar los PDFs `Manual_Operador.pdf` y `Manual_Administrador.pdf`; verificar `compileall -q Documentacion` — Archivo(s): `README.md`, `Documentacion/procedimientos/rol_operador.py`, `Documentacion/procedimientos/rol_administrador.py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m compileall -q Documentacion` y PDFs regenerados
- [x] **T-09** Ejecutar puertas de CI completas: `ruff check src tests`, `compileall -q src tests` y `pytest tests/ -q -p no:cacheprovider`
  - **Verificación:** 0 errores de lint/sintaxis y 100% de tests en verde
- [x] **T-10** Ejecutar auditoría `sdd-verify`, marcar `spec.md`, `plan.md`, `tasks.md` y `specs/features/README.md` como `Implemented` / `Completed` y actualizar `MEMORY.md` si aplica
  - **Verificación:** Matriz 1:1 completa de `RF-01..RF-09`

---

## Registro de Desviaciones o Notas de Implementación

- *(Sin desviaciones)*

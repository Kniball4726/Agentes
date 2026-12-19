# Especificación Funcional: 027 - Blindaje de Seguridad, SoD, Concurrencia y Rendimiento en API y OMS

- **ID:** `027-blindaje-seguridad-concurrencia-api`
- **Estado:** `Implemented`
- **Autor:** Equipo StockAgent
- **Fecha:** `2026-12-18`
- **Módulos / Superficies estimadas:** `Backend OMS / SQLite` · `API REST v1` · `Servidor Web / Middleware` · `UI Web Mapa` · `CI / Pytest`

---

## 1. Resumen y Problema a Resolver

La auditoría integral de seguridad y escalabilidad de StockAgent identificó brechas concretas en el núcleo operativo sin necesidad de migrar el stack actual (SQLite WAL + FastAPI + Flet):

1. **Integridad transaccional y concurrencia OMS:**
   - Al crear un envío parcial con ítems repetidos, la validación previa contra el saldo podía permitir sobre-asignación y sobrescritura de `cantidad_asignada`.
   - Al cancelar unidades de una línea con envío parcial pendiente, no se impedía cancelar unidades ya comprometidas en ese envío abierto.
   - Al editar metadatos de un pedido, la lectura y escritura ocurrían en transacciones separadas (riesgo de pérdida silenciosa de cambios concurrentes), y la baja física carecía de bloqueo inmediato, validación de estado y auditoría atómica.
   - Mensajes de error y auditoría de backorders contenían cadenas UTF-8 corruptas (mojibake).
2. **Bloqueo del bucle de eventos (`asyncio`) bajo concurrencia:**
   - Endpoints críticos de autenticación (PBKDF2 600.000 iteraciones), despacho, inventario, productos, escáner y documentos se ejecutaban como corrutinas `async` haciendo I/O síncrono en el hilo principal, bloqueando WebSockets y sesiones simultáneas.
3. **Inconsistencias de Segregación de Funciones (SoD) y exposición de credenciales/errores:**
   - Listado y detalle de pedidos en despacho carecían de filtro explícito de rol, y varios endpoints operativos mantenían un bypass implícito para `master`.
   - El token efímero del Mapa de Clientes quedaba visible en la barra de direcciones y en query strings de cada petición.
   - El cierre de inventario exponía excepciones internas en HTTP 500, y faltaba protección por rate-limiting en rutas costosas y poda acotada en cachés en memoria.
4. **Escalabilidad de listados:**
   - Búsquedas y listados sin paginación real ni carga en lote podían crecer en memoria y consultas SQL conforme aumentan pedidos, productos y clientes.

---

## 2. Alcance

### Incluido (In Scope)

- Blindaje transaccional de envíos parciales, cancelación por línea, edición concurrente y baja física de pedidos, más corrección UTF-8 en mensajes/auditoría de backorders.
- Ejecución no bloqueante de operaciones síncronas (PBKDF2, SQLite, Excel y filesystem) en el pool de hilos de la API y rutas protegidas.
- Enforcement SoD estricto (allow-list explícita sin bypass de `master` en operaciones) en endpoints de despacho, productos, inventario y mapa de clientes, además de saneamiento de errores HTTP 500/503.
- Limitador de tasa por IP modular, thread-safe y con poda de memoria acotada para login y rutas pesadas, más poda acotada en el middleware de actividad de conexiones.
- Transporte preferente del token efímero del Mapa de Clientes por cabecera HTTP dedicadas y limpieza automática del parámetro en la barra de direcciones del navegador.
- Paginación con `offset` y límites seguros en listados clave, carga en lote en escaneo masivo de despacho y eliminación del warning de configuración de `pytest-asyncio`.

### Excluido explícitamente (Out of Scope)

- Migración de SQLite a PostgreSQL o arquitectura multi-worker con Redis.
- Cambios en la app móvil Flutter (`stockagent_mobile/`) o implementación de features planificadas independientes (`017`–`020`).

---

## 3. Roles e IAM / Segregación de Funciones (SoD)

| Rol | Acceso en API Operativa (`despacho`, `productos`, `inventario`) | Acceso en `compensaciones` / `api-keys` / `mapa/config` | Acceso en Mapa de Clientes (`X-Doc-Token` / sesión) |
| :--- | :--- | :--- | :--- |
| `master` | **Denegado (403)** en lectura/escritura operativa de pedidos, stock, escaneo e inventario | **Permitido** en `/auth/api-keys`, `/despacho/compensaciones` y `/clientes/mapa/config` | **Denegado (403)** en lectura/escritura operativa de clientes del mapa |
| `administrador` | **Permitido** en pedidos, devoluciones RMA, productos, reservas, inventario y despacho | **Permitido** en `/despacho/compensaciones` y `/clientes/mapa/config`; **Denegado (403)** en `/auth/api-keys` | **Lectura y escritura** (geocodificar, editar dirección y coordenadas) |
| `operador` | **Permitido** en pedidos, despacho, productos, reservas e inventario; **Denegado (403)** en devolución RMA y compensaciones | **Denegado (403)** | **Lectura y escritura** (geocodificar, editar dirección y coordenadas) |
| `picker` | **Permitido** en productos/reservas/lotes/escaner guiado; **Denegado (403)** en listado/detalle de pedidos de despacho e inventario físico | **Denegado (403)** | **Denegado (403)** |
| `despachador` | **Permitido** en listado/detalle/escaneo de despacho; **Denegado (403)** en productos e inventario | **Denegado (403)** | **Solo lectura** (mapa y rutas) |
| `consulta` | **Solo lectura** en listado/detalle de despacho y consulta de productos/reservas; **Denegado (403)** en mutaciones | **Denegado (403)** | **Solo lectura** (mapa y rutas) |

---

## 4. Requisitos Funcionales

- **`RF-01` · Integridad transaccional OMS y textos UTF-8 limpios:**
  - Al crear un envío parcial, ítems repetidos del mismo renglón se consolidan antes de validar el saldo disponible para evitar sobre-asignación.
  - Al cancelar parcialmente una línea, solo se permite cancelar unidades libres no despachadas ni comprometidas en envíos parciales activos.
  - La edición de metadatos de pedido se ejecuta íntegramente dentro de una transacción inmediata única actualizando solo los campos efectivamente modificados; la eliminación física bloquea pedidos ya despachados/entregados y registra la auditoría atómicamente.
  - Todos los mensajes de error, eventos y auditoría de backorders se persisten en UTF-8 válido sin mojibake.
- **`RF-02` · Ejecución no bloqueante del bucle de eventos:**
  - Las rutas de autenticación, despacho, productos, inventario, escáner, documentos y descargas protegidas no bloquean el event loop de `asyncio` al ejecutar PBKDF2, SQLite o acceso a disco.
- **`RF-03` · Enforcement SoD estricto y saneamiento de respuestas de error:**
  - Todos los endpoints operativos de despacho, productos e inventario validan explícitamente los roles autorizados (sin bypass implícito para `master`).
  - Los fallos internos en cierre de inventario responden HTTP 500 con mensaje seguro sin exponer detalles técnicos internos.
  - El ajuste manual de coordenadas en mapa acepta la misma autenticación de escritura que las demás acciones del mapa, y los fallos de servicio externo al ubicar el depósito responden HTTP 503 controlado.
- **`RF-04` · Rate-limiting acotado por IP y poda de memoria:**
  - Un limitador de tasa reutilizable protege login, geocodificación en lote, cálculo de rutas, escaneo en lote de despacho y cierre de inventario, podando entradas vencidas y acotando el tamaño máximo en memoria.
  - El registro de actividad de conexiones del servidor poda periódicamente clientes inactivos para evitar crecimiento ilimitado de memoria.
- **`RF-05` · Protección del token efímero en la vista web del Mapa de Clientes:**
  - La API del mapa acepta el token efímero mediante cabecera HTTP dedicada (manteniendo compatibilidad con parámetro de consulta existente).
  - La interfaz web del mapa limpia el parámetro del token de la barra de direcciones al cargar (preservando el parámetro de tema) y envía el token únicamente por cabecera HTTP en todas las llamadas a la API.
- **`RF-06` · Paginación eficiente, eliminación de N+1 y limpieza de CI:**
  - Los listados de productos, reservas, pedidos de despacho y clientes de mapa admiten paginación con `offset` y tope seguro de `limit`, delegando el recorte de catálogo a SQL.
  - El escaneo masivo de despacho resuelve ítems de pedidos en lote sin consultas N+1, y la configuración de `pytest` fija explícitamente el scope de loop asíncrono sin warnings de deprecación.

---

## 5. Criterios de Aceptación (Given / When / Then)

### Escenario 1 · Protección contra sobre-asignación y sobre-cancelación en envíos parciales (`RF-01`)
- **Dado** un pedido con una línea de 5 unidades solicitadas,
- **Cuando** se intenta crear un envío parcial pasando la misma línea duplicada (`3` + `3`),
- **Entonces** el sistema consolida la solicitud en `6` unidades y rechaza la operación por saldo insuficiente sin persistir el envío.
- **Y cuando** se crea un envío parcial válido de `3` unidades (abierto) y se intenta cancelar `4` unidades de la línea,
- **Entonces** el sistema rechaza la cancelación por existir unidades comprometidas en envíos activos, permitiendo cancelar únicamente las `2` unidades libres.

### Escenario 2 · Edición atómica, baja protegida y UTF-8 limpio en backorders (`RF-01`)
- **Dado** un pedido activo y modificaciones parciales de campos distintos,
- **Cuando** se actualiza un campo puntual (`bultos` o `numero_guia`),
- **Entonces** la lectura, validación, actualización y auditoría ocurren en una única transacción inmediata sin sobrescribir cambios previos de otros campos, y la baja física rechaza pedidos despachados/entregados (salvo permiso/estado compatible) manteniendo textos UTF-8 limpios en backorders.

### Escenario 3 · Event loop libre en API y SoD estricto sin bypass de `master` (`RF-02`, `RF-03`)
- **Dado** el router API v1 con usuarios de los 6 roles,
- **Cuando** `master` intenta acceder a `GET /api/v1/despacho/pedidos`, `POST /api/v1/despacho/escanear`, `POST /api/v1/despacho/pedidos/{id}/devolucion`, `GET/POST /api/v1/productos/...` o `/api/v1/inventario/...`,
- **Entonces** recibe HTTP `403` (SoD), mientras conserva acceso `200` a `/api/v1/auth/api-keys`, `/api/v1/despacho/compensaciones` y `/api/v1/clientes/mapa/config`.
- **Y cuando** se inspeccionan los handlers de endpoints con I/O síncrono (`login`, `despacho`, `productos`, `inventario`, `escaner`, `documentos`),
- **Entonces** son funciones síncronas ejecutadas fuera del event loop `asyncio`, y un error inesperado en `/inventario/finalizar` devuelve HTTP `500` genérico sin filtrar detalles internos.

### Escenario 4 · Rate-limiting con poda y límite de memoria (`RF-04`)
- **Dado** múltiples solicitudes consecutivas desde la misma IP a `/auth/login`, `/clientes/geocodificar-lote`, `/clientes/{id}/ruta`, `/despacho/escanear-lote` o `/inventario/finalizar`,
- **Cuando** se supera el cupo configurado en la ventana de tiempo,
- **Entonces** la API responde HTTP `429`, y las entradas expiradas o excedentes se podan automáticamente para acotar el uso de memoria.

### Escenario 5 · Token efímero del Mapa de Clientes por cabecera `X-Doc-Token` (`RF-05`)
- **Dado** un usuario con rol autorizado que abre `/mapa-clientes?dt=<token>&theme=dark`,
- **Cuando** la página inicializa y consulta `/api/v1/clientes/mapa` o ejecuta acciones de escritura/ruta,
- **Entonces** la API valida el token recibido en la cabecera `X-Doc-Token` (manteniendo soporte retrocompatible a `?dt=`), y el script cliente limpia `dt` de la URL con `history.replaceState` preservando `theme=dark`.

### Escenario 6 · Paginación `offset`/`limit` y consultas sin N+1 (`RF-06`)
- **Dado** múltiples productos, reservas, pedidos y clientes registrados,
- **Cuando** se consultan los listados con `limit` y `offset`,
- **Entonces** se devuelven exclusivamente las ventanas solicitadas respetando los topes máximos, y `escanear-lote` resuelve ítems en lote sin consultas individuales repetitivas.

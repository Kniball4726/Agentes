# Especificación Funcional: 024 - Rediseño de StockAgent Móvil como Terminal Lector Operativo

- **ID:** `024-movil-terminal-lector-operativo`
- **Estado:** `In Progress`
- **Autor:** Equipo StockAgent
- **Fecha:** `2026-12-17`
- **Módulos / Superficies estimadas:** `Flutter Móvil (stockagent_mobile)` · `API REST v1 (Backend)` · `Inventario / Auditoría` · `Documentación SOP`

---

## 1. Resumen y Problema a Resolver

Actualmente, la aplicación móvil (**StockAgent Móvil**) reproduce múltiples pantallas administrativas y de seguimiento del sistema de escritorio/web: **Inventario en Vivo**, **Despacho y Entregas** (con envíos parciales, cambios de estado manuales y detalle RMA), **Consulta de Catálogo** completa (con pestañas multi-zona y lotes FEFO) y **Monitor OMS** (pedidos estancados y backorders).

En la operación diaria del depósito, el celular o colector rinde al máximo como **terminal de lectura y pistoleo rápido** (cámara o lector láser Bluetooth/USB HID), mientras que la administración de pedidos, reportes, métricas e inspecciones RMA pertenecen a la versión Web/Escritorio. Al mismo tiempo, las 5 operaciones cotidianas de piso basadas en escaneo de stock (**Carga de productos**, **Mercado Libre**, **Mercado Full**, **Entradas rápidas** y **Salidas rápidas**) hoy no existen como flujos nativos en el cliente móvil.

Esta funcionalidad rediseña **StockAgent Móvil** como un **Terminal Lector Operativo** enfocado exclusivamente en lectura/escaneo:
1. **Carga de Productos (Ingreso de mercadería / fábrica + asociación de código de barras)**
2. **Mercado Libre (Descuento por escaneo)**
3. **Mercado Full (Descuento por escaneo)**
4. **Entradas Rápidas (+ Stock con motivo obligatorio)**
5. **Salidas Rápidas (- Stock con motivo obligatorio)**
6. **Despacho QR (Escaneo de rótulos de bultos en muelle)**
7. **Ver Stock (Consulta rápida de solo lectura por escaneo)**
8. **Control Guiado Mercado Full (Picking guiado contra planilla activa)**
9. **Control de Ingreso de Fábrica (Verificación guiada contra remito de fábrica)**

---

## 2. Propuesta de Funcionamiento (Experiencia del Usuario en Depósito)

### Pantalla principal y selección de modo
Al iniciar sesión (conservando conexión HTTPS/TOFU, indicador `ONLINE / OFFLINE` y *Modo Lector Láser*), el usuario visualiza un **Hub de Modos Lectores** filtrado estrictamente por su rol (SoD), con botones grandes (`>= 48dp`) y color/ícono distintivo permanente en cabecera para evitar errores de operación:

| Modo | Señal visual | Roles habilitados | Comportamiento operativo |
| :--- | :--- | :--- | :--- |
| **1. Carga de Productos** | Azul (`+ Stock`) | `administrador`, `operador`, `picker` | Escanea productos existentes, suma por unidad o lotes rápidos (`+1`, `+12`, `+24`, `+36`, `+48`, `+60`), permite asociar código de barras a un SKU existente (`administrador`/`operador`) y confirma ingreso atómico disparando backorders FIFO. |
| **2. Mercado Libre** | Ámbar (`- Stock`) | `administrador`, `operador`, `picker` | Escaneo acumulativo de paquetes ML → revisión rápida → confirmación en lote. Advierte visualmente si algún SKU queda en `<= 0`, pero **permite confirmar** para no frenar paquetes físicos ya despachados. |
| **3. Mercado Full** | Índigo (`- Stock`) | `administrador`, `operador`, `picker` | Escaneo acumulativo de unidades/bultos Full → revisión rápida → confirmación en lote. Advierte visualmente si algún SKU queda en `<= 0`, pero **permite confirmar**. |
| **4. Entrada Rápida** | Verde (`+ Stock`) | `administrador`, `operador`, `picker` | Exige motivo tipificado obligatorio (*Devolución de Cliente*, *Movimiento Interno*, *Sobrante de Inventario*, *Muestra / Ingreso Especial*), observación opcional y soporta **pistoleo continuo**. |
| **5. Salida Rápida** | Rojo/Naranja (`- Stock`) | `administrador`, `operador`, `picker` | Exige motivo tipificado obligatorio (*Rotura / Merma*, *Muestra Comercial*, *Uso Interno*, *Devolución a Proveedor*, *Faltante de Inventario*), advierte si el saldo proyectado queda en `<= 0`, observación opcional y soporta **pistoleo continuo**. |
| **6. Despacho QR** | Cian / Teal (`QR`) | `despachador`, `operador`, `administrador` | Lector dedicado para escanear rótulos QR de bultos/envíos en muelle (sin pantallas densas de gestión manual OMS/RMA), manteniendo verificación bulto por bulto y cola offline FIFO de despacho. |
| **7. Ver Stock** | Gris neutro (`Solo lectura`) | `administrador`, `operador`, `picker`, `despachador`, `consulta` | Acceso liviano para escanear un código de barras o SKU y consultar al instante nombre, código, stock físico/disponible y ubicación, sin acciones de escritura. |
| **8. Control Mercado Full** | Índigo oscuro (`CONTROL FULL`) | `picker`, `administrador`, `operador` | Conserva el *Picking Guiado Mercado Full* de escritorio: lista planes activos/pendientes, muestra progreso y checklist por SKU, valida cada código escaneado contra el plan y permite **Cierre Parcial** o **Finalizar y Descontar Full**. |
| **9. Control Ingreso Fábrica** | Azul petróleo (`CONTROL FÁBRICA`) | `picker`, `administrador`, `operador` | Conserva el *Control de Ingreso de Fábrica* de escritorio: lista remitos de fábrica activos/pendientes, valida bultos/SKUs escaneados contra cantidades esperadas y permite **Cierre Parcial** o **Finalizar y Sumar Stock** (con asignación FIFO de backorders). |

---

## 3. Alcance

### Incluido (In Scope)

- Rediseño de **StockAgent Móvil** hacia una interfaz limpia de **Terminal Lector** con los 5 modos de stock + **Despacho QR** (solo lector de rótulos) + **Ver Stock** (consulta rápida de solo lectura), habilitados según rol SoD.
- Retiro de las pantallas administrativas y densas de la app móvil: *Inventario en Vivo* (comparativa masiva), pestaña de gestión completa de *Despacho y Entregas* (envíos parciales manuales, detalle RMA, reversión manual), *Catálogo* con edición multi-zona/lotes FEFO y *Monitor OMS* (estancados/backorders).
- Nuevas operaciones de servidor dedicadas para los 5 modos de stock (`Carga de Productos`, `Mercado Libre`, `Mercado Full`, `Entrada Rápida`, `Salida Rápida`) + catálogo dinámico de motivos tipificados.
- Reutilización directa de los contratos existentes de servidor para **Despacho QR**, **Asociación de código de barras a SKU existente** y **Consulta de producto por barcode/SKU**.
- Consistencia atómica SQLite + sincronización diferida a `Productos.xlsx`, historial de movimientos, auditoría forense, webhooks y asignación FIFO automática de backorders en ingresos.
- Cola offline FIFO cifrada/aislada por usuario con identificador único `client_tx_id` anti-duplicados tanto para los 5 modos de stock como para Despacho QR.
- Conservación íntegra de seguridad móvil: HTTPS + Certificate Pinning (TOFU), token cifrado por hardware, cierre automático ante `401`, modo claro/oscuro alto contraste, modo lector láser HID y OTA SHA-256.
- Actualización de `README.md`, `stockagent_mobile/DESACOPLAMIENTO.md` y manuales SOP por rol impactados.

### Excluido explícitamente (Out of Scope)

- Creación de productos nuevos desde cero en el celular (las altas de catálogo permanecen en Web/Escritorio o desde remito en Feature `009`).
- Eliminación o recorte de funciones en la versión **Web / Escritorio** o ruptura de contratos de servidor existentes (`/api/v1/despacho`, `/api/v1/inventario`, `/api/v1/productos`).
- Carga de archivos PDF/Excel/DOCX, edición de pedidos mayoristas, inspección RMA, gestión IAM o reportes gerenciales en móvil.
- Cambios en esquemas de base de datos o incorporación de servicios externos (Redis, etc.).

---

## 4. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Sin acceso operativo en el terminal móvil.** | Por constitución (Principio II), `master` administra IAM, auditoría e infraestructura y **nunca** opera pedidos ni altera inventario contable. El servidor rechaza cualquier operación de stock/despacho para `master`. |
| `administrador` | **Acceso a los 5 modos de stock + asociación barcode + Despacho QR + Ver Stock.** | Toda operación queda auditada con usuario, rol, origen móvil, motivo/observación e idempotencia. |
| `operador` | **Acceso a los 5 modos de stock + asociación barcode + Despacho QR + Ver Stock.** | Mismo alcance operativo que en Web/Desktop; 100% auditado. |
| `picker` | **Acceso a los 5 modos de stock + Ver Stock.** | No accede a Despacho QR ni a asociación de códigos de barras; 100% auditado. |
| `despachador` | **Acceso exclusivo a Despacho QR + Ver Stock (solo lectura).** | No accede a entradas, salidas, ML, Full ni carga de productos; mantiene regla bulto por bulto (`armado` → `despachado`). |
| `consulta` | **Acceso exclusivo a Ver Stock (solo lectura).** | Jamás puede confirmar movimientos que alteren stock ni estados de despacho. |
| Sin sesión | **Sin acceso.** | Todas las operaciones exigen sesión autenticada válida sobre HTTPS. |

**Regla SoD:** Cada permiso se valida obligatoriamente en el servidor antes de ejecutar la acción; filtrar tarjetas en el Hub móvil es solo una guía visual.

---

## 5. Requisitos Funcionales

- **RF-01 (Hub de Terminal Lector filtrado por rol):** Al iniciar sesión, la app móvil debe presentar únicamente los modos lectores habilitados para el rol autenticado (`Carga de Productos`, `Mercado Libre`, `Mercado Full`, `Entrada Rápida`, `Salida Rápida`, `Despacho QR`, `Ver Stock`), retirando las pestañas de *Inventario en Vivo*, gestión OMS/RMA de *Despacho*, gestión FEFO/multi-zona de *Catálogo* y *Monitor OMS*. Para `master`, la app debe informar que su rol no opera en el terminal lector.
- **RF-02 (Control de acceso SoD en servidor):** El servidor debe validar roles exactos en cada operación: `administrador`/`operador`/`picker` para los 5 modos de stock; `administrador`/`operador` para asociar código de barras; `despachador`/`operador`/`administrador` para Despacho QR; y cualquier rol operativo/`consulta` (no `master`) para Ver Stock. Todo rol no autorizado debe ser rechazado con error de permisos sin alterar datos.
- **RF-03 (Resolución ágil de productos por barcode o SKU):** Escanear con cámara, lector láser HID o ingresar texto manual debe resolver el producto por código de barras (incluyendo variantes normalizadas) o SKU, mostrando nombre, código y stock actual. Un código inexistente debe disparar alerta visual y sonora/háptica de error sin perder la lista acumulada ni el foco del lector.
- **RF-04 (Modo Carga de Productos + asociación de barcode):** Debe permitir escanear productos existentes, sumar cantidades con atajos de lote (`+1`, `+12`, `+24`, `+36`, `+48`, `+60`) o ajuste manual `- / +`, ofrecer la vinculación rápida de código de barras a un SKU existente (`administrador`/`operador`), confirmar el ingreso atómico disparando asignación FIFO de backorders y sincronizando el catálogo.
- **RF-05 (Modo Mercado Libre con advertencia no bloqueante):** Debe acumular lecturas de paquetes ML por SKU, permitir ajustar/quitar líneas antes de confirmar, mostrar advertencia visual clara si algún SKU quedará con stock `<= 0` **permitiendo confirmar igualmente**, y aplicar el descuento atómico bajo canal Mercado Libre.
- **RF-06 (Modo Mercado Full con advertencia no bloqueante):** Debe acumular lecturas de unidades/bultos Full por SKU, permitir ajustar/quitar líneas antes de confirmar, mostrar advertencia visual clara si algún SKU quedará con stock `<= 0` **permitiendo confirmar igualmente**, y aplicar el descuento atómico bajo canal Mercado Full.
- **RF-07 (Modo Entrada Rápida con motivo obligatorio):** Debe exigir un motivo tipificado servido por el backend y observación opcional, soportar carga unitaria o **pistoleo continuo**, incrementar el stock atómicamente y registrar movimiento + auditoría.
- **RF-08 (Modo Salida Rápida con motivo obligatorio y alerta de quiebre):** Debe exigir un motivo tipificado servido por el backend y observación opcional, soportar carga unitaria o **pistoleo continuo**, advertir preventivamente si el saldo proyectado queda en `<= 0`, descontar atómicamente y registrar movimiento + auditoría.
- **RF-09 (Modo Despacho QR simplificado):** Debe operar como lector dedicado de rótulos QR de bultos/envíos en muelle (usando el flujo de escaneo QR vigente y respetando la verificación bulto por bulto de `despachador`), con feedback visual/sonoro inmediato y cola offline FIFO de despacho, sin pantallas de gestión manual OMS/RMA.
- **RF-10 (Modo Ver Stock de solo lectura):** Debe permitir escanear cualquier código de barras o SKU para mostrar nombre, código, stock físico/disponible y ubicación de estantería en modo estrictamente de solo lectura, sin controles de modificación.
- **RF-11 (Idempotencia y cola offline FIFO aislada por usuario):** Cada operación de stock o despacho confirmada desde móvil debe incluir un identificador único de transacción. Ante pérdida de Wi-Fi, las operaciones se encolan en disco aisladas por usuario (`username`) y se sincronizan en orden FIFO al reconectar, garantizando que reintentos jamás dupliquen movimientos.
- **RF-12 (Ergonomía, trazabilidad forense, seguridad y aislamiento Prod/QA):** Objetivos táctiles `>= 48dp`, cabecera de modo con color distintivo, transferencia explícita de `FocusNode` para lectores HID, auditoría forense completa con origen móvil, aislamiento total Prod vs. QA, HTTPS/TOFU, token cifrado en hardware y OTA SHA-256 intactos.
- **RF-13 (Paridad Picker · Control Guiado Mercado Full e Ingreso de Fábrica):** Para `picker`, `operador` y `administrador`, el terminal móvil debe conservar los flujos guiados de escritorio contra planes ya cargados: seleccionar plan activo/pendiente, ver barra de progreso y checklist por SKU, registrar escaneos por barcode o SKU con feedback inmediato (válido, no pertenece al plan o cantidad excedida), ajustar cantidades controladas y ejecutar **Cierre Parcial** o **Cierre Final** acreditando/descontando únicamente el delta verificado.

---

## 6. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Hub filtrado por rol (`RF-01`, `RF-02`)
- **Dado (Given):** Usuarios con roles `operador`, `picker`, `despachador`, `consulta` y `master`.
- **Cuando (When):** Inician sesión en StockAgent Móvil.
- **Entonces (Then):**
  - `operador` y `administrador` ven los 5 modos de stock + **Despacho QR** + **Ver Stock**.
  - `picker` ve los 5 modos de stock + **Ver Stock** (sin Despacho QR).
  - `despachador` ve únicamente **Despacho QR** + **Ver Stock**.
  - `consulta` ve únicamente **Ver Stock**.
  - `master` recibe aviso de segregación de funciones sin acceso operativo.

### Escenario 2: Carga de Productos con FIFO y asociación de barcode (`RF-03`, `RF-04`, `RF-12`)
- **Dado (Given):** Existe `A01` (stock `10`, con backorder pendiente) y `B02` sin código de barras asignado.
- **Cuando (When):** Un `operador` en **Carga de Productos** suma `+24` a `A01`, confirma, y vincula un código EAN-13 a `B02`.
- **Entonces (Then):** `A01` incrementa su stock disparando la asignación FIFO de backorders con auditoría móvil, y `B02` queda reconocible inmediatamente al escanear su nuevo EAN-13.

### Escenario 3: Mercado Libre y Mercado Full con advertencia de stock `<= 0` (`RF-05`, `RF-06`)
- **Dado (Given):** `A01` tiene stock `2` y un `picker` escanea `3` unidades en **Mercado Libre** (o **Mercado Full**).
- **Cuando (When):** Revisa la lista acumulada y decide confirmar el descuento.
- **Entonces (Then):** La app muestra advertencia visual clara de quiebre (`2 → -1`), permite confirmar sin bloquear el despacho físico, descuenta las `3` unidades y registra movimiento y auditoría del canal correspondiente.

### Escenario 4: Entrada y Salida Rápida con motivo obligatorio (`RF-07`, `RF-08`)
- **Dado (Given):** Un `operador` en **Salida Rápida** escanea `A01` por `2` unidades.
- **Cuando (When):** Intenta confirmar sin motivo; luego elige *Rotura / Merma / Dañado* y confirma.
- **Entonces (Then):** El primer intento es bloqueado exigiendo motivo; el segundo descuenta `2` unidades y persiste motivo y observación sanitizada en movimientos y auditoría.

### Escenario 5: Despacho QR en muelle para Despachador (`RF-09`)
- **Dado (Given):** Un `despachador` inicia sesión en móvil y existe un pedido armado con rótulo QR.
- **Cuando (When):** Entra a **Despacho QR** y escanea el código QR del bulto.
- **Entonces (Then):** Se valida el bulto y se despacha respetando las reglas bulto por bulto existentes, sin mostrar pestañas de inventario ni edición manual OMS/RMA.

### Escenario 6: Ver Stock de solo lectura para Consulta (`RF-10`, `RF-02`)
- **Dado (Given):** Un usuario con rol `consulta` entra en **Ver Stock**.
- **Cuando (When):** Escanea el código de barras de `A01`.
- **Entonces (Then):** Visualiza código, nombre, stock físico/disponible y ubicación sin botones de edición, y cualquier intento directo de llamar a los endpoints de modificación de stock es rechazado por el servidor (`403`).

### Escenario 7: Corte de Wi-Fi, cola offline FIFO e idempotencia (`RF-11`)
- **Dado (Given):** Un `operador` confirma una **Entrada Rápida** de `+5` unidades sin conexión Wi-Fi.
- **Cuando (When):** Se recupera la conexión y se sincroniza la cola (incluso si el envío se reintenta con el mismo identificador de transacción).
- **Entonces (Then):** El servidor aplica `+5` **una sola vez**, devuelve respuesta idempotente ante reintentos y limpia la cola local del usuario.

### Escenario 8: Protección SoD, lector láser HID y aislamiento QA (`RF-02`, `RF-03`, `RF-12`)
- **Dado (Given):** Un servidor en modo QA Sandbox y una sesión con *Modo Lector Láser* activo.
- **Cuando (When):** Se escanea un código inexistente seguido de uno válido, o un rol no autorizado intenta escribir stock.
- **Entonces (Then):** El código inexistente alerta sin perder foco ni lista; el rol no autorizado recibe `403`; y toda escritura afecta exclusivamente al ambiente activo (QA jamás toca Producción).

---

## 7. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos / Stock:** Confirmaciones atómicas con idempotencia por identificador de transacción y sincronización diferida segura con `Productos.xlsx`.
- **Seguridad y Auditoría:** Control SoD estricto en servidor; HTTPS + TOFU; `AndroidKeyStore`; aislamiento offline por `username`; sanitización de observaciones; registro forense en `logs_auditoria` y `stock_movements`.
- **Rendimiento / UX:** Respuesta de lectura `< 250 ms` en LAN; soporte fluido de ráfagas HID; botones `>= 48dp`; alto contraste claro/oscuro.
- **Documentación SOP:** **Sí.** Actualizar `README.md`, `stockagent_mobile/DESACOPLAMIENTO.md` y las fichas/PDFs de `rol_operador.py`, `rol_picker.py`, `rol_administrador.py`, `rol_despachador.py` y `rol_consulta.py`.

---

## 8. Decisiones Confirmadas

> **Decisiones aprobadas por el usuario (2026-12-17):**

- [x] **Decisión 1 (`1 = A`) · Alcance de Carga de Productos:** Sumar stock a productos existentes (unidades/lotes) + asociación rápida de código de barras a un SKU existente (`administrador`/`operador`); sin creación de productos nuevos desde el celular.
- [x] **Decisión 2 (`2 = B`) · Despacho QR:** Mantener **Despacho QR** como 6.° modo lector dedicado en móvil para `despachador`, `operador` y `administrador` (sin pantallas manuales OMS/RMA).
- [x] **Decisión 3 (`3 = A`) · Ver Stock:** Incluir acceso liviano **Ver Stock (solo lectura)** para escanear barcode/SKU y ver stock y ubicación (disponible también para `consulta`).
- [x] **Decisión 4 (`4 = A`) · Quiebre en ML / Full:** Mostrar advertencia visual de stock insuficiente (`<= 0`) pero **permitir confirmar** para no frenar paquetes físicos ya despachados.
- [x] **Decisión 5 · Paridad del rol `picker` con escritorio:** El `picker` en móvil conserva **Control Guiado Mercado Full** y **Control de Ingreso de Fábrica** (contra planes activos/pendientes, con cierre parcial y cierre final), además de los 5 modos lectores de stock y *Ver Stock*.

*(Sin bloqueantes `[NEEDS CLARIFICATION]` abiertos; lista para ejecución en `tasks.md`.)*

---

## 9. Criterio de Definición de Hecho (DoD)

- [ ] Todos los escenarios de aceptación verificados con pruebas automatizadas Python (`pytest`) y Flutter (`flutter test`).
- [ ] Cumplimiento validado contra `specs/constitution.md`.
- [ ] Controles de CI en verde (`ruff`, `compileall`, `pytest`, `flutter analyze`, `flutter test`).
- [ ] Documentación operativa (`README.md`, `DESACOPLAMIENTO.md` y manuales por rol) actualizada.

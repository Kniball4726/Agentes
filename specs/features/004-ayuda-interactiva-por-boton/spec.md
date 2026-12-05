# Especificación Funcional: 004 - Ayuda Interactiva por Botón (Modo Inspector `?`, Centro de Ayuda por Rol y Tooltips)

- **ID:** `004-ayuda-interactiva-por-boton`
- **Estado:** `Implemented` *(Draft | Approved | Planned | In Progress | Implemented | Superseded)*
- **Autor:** `Equipo StockAgent`
- **Fecha:** `2026-12-04`
- **Módulos / Superficies estimadas:** `UI Flet (Header, Sidebar Vertical y Horizontal, Accesos Rápidos, Paleta F2, Diálogo Interactivo de Ayuda) / Documentación`

---

## 1. Resumen y Problema a Resolver

Aunque StockAgent cuenta con manuales PDF oficiales por rol (`Manual_Operador.pdf`, `Manual_Administrador.pdf`, `Manual_Master.pdf`, `Manual_Picker.pdf`, `Manual_Despachador.pdf` y `Manual_Consulta.pdf`), los usuarios que trabajan en depósito o capacitación necesitan consultar rápidamente **qué hace un botón específico y cómo usarlo paso a paso** sin abandonar la pantalla actual ni buscar páginas dentro de un PDF extenso.

Esta funcionalidad incorpora un sistema de **Ayuda Interactiva por Botón** directamente dentro de la interfaz de StockAgent con tres mecanismos complementarios:
1. **Modo Inspector "¿Qué hace este botón?" (`?` en el encabezado):** mientras está activado, hacer clic sobre cualquier botón del menú lateral, menú horizontal o botonera de acceso rápido **no ejecuta la operación**, sino que abre su ficha SOP interactiva con pasos numerados, advertencias SoD y un botón **"Ejecutar ahora"**.
2. **Centro de Ayuda Interactiva por Rol:** modal buscable en tiempo real que lista exclusivamente los botones habilitados para el rol del usuario, permitiendo leer la ficha de cualquiera o ejecutarlo directamente.
3. **Tooltips descriptivos en el menú:** cada botón de navegación muestra una síntesis inmediata de su función (y atajo si aplica) al pasar el cursor, respetando los tooltips dinámicos de contadores pendientes (como *Cierre de Jornada*).

## 2. Alcance

### Incluido (In Scope)
- Catálogo unificado de fichas interactivas de ayuda que cubra el 100% de los botones de navegación y accesos rápidos habilitados para los **6 roles oficiales** (`master`, `administrador`, `operador`, `picker`, `despachador`, `consulta`).
- Botón alternador **Modo Ayuda Interactiva (`?`)** en el encabezado superior (versión escritorio y móvil), con indicador visual claro de estado activo/inactivo y aviso al usuario.
- Interceptación segura de clics en sidebar vertical, sidebar horizontal y accesos rápidos cuando el Modo Inspector `?` está activo, abriendo la ficha SOP interactiva sin disparar la acción operativa.
- Ficha modal interactiva con: nombre del botón, sección/módulo, atajo (si aplica), propósito funcional, pasos numerados, resultado esperado, advertencias SoD y botones **"Ejecutar ahora"**, **"Guía completa"**, **"Manual PDF"** y **"Cerrar"**.
- Al pulsar **"Ejecutar ahora"** desde una ficha interactiva, el sistema cierra el diálogo, desactiva automáticamente el Modo Inspector `?` (para evitar re-interceptación) y ejecuta el comando correspondiente.
- **Centro de Ayuda Interactiva** accesible desde la sección *HERRAMIENTAS* del menú lateral/horizontal, desde la Paleta de Comandos (`F2` / `Ctrl+K`) y desde el botón *"Guía completa"* de cualquier ficha.
- Tooltips descriptivos en botones del menú lateral sin sobreescribir el tooltip dinámico de *Cierre de Jornada*.

### Excluido explícitamente (Out of Scope)
- Edición de textos de ayuda desde la UI por usuarios finales.
- Cambios en esquemas SQLite o nuevos endpoints `/api/v1/`.
- Tour paso a paso con *spotlight* sobre la app móvil Flutter (`stockagent_mobile/`).

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Permitido** (Modo `?`, Centro de Ayuda y tooltips sobre botones exclusivos de `master` y herramientas comunes) | No visualiza fichas de botones operativos de pedidos, stock físico ni despacho. |
| `administrador` | **Permitido** (botones de supervisión, analítica, inventario, usuarios operativos y herramientas) | No visualiza fichas exclusivas de `master` (*Registro de Auditoría*, *Restaurar documentos*, *Gestión de Claves API*, *Configuración SMTP/Telegram*). |
| `operador` | **Permitido** (botones de pedidos, fábrica, ML/Full, inventario en vivo, cierre, informes y herramientas) | Solo accede a fichas de sus propios comandos; sin exposición de funciones administrativas o Master. |
| `picker` | **Permitido** (ola de picking, ML/Full, ingresos/egresos rápidos, fábrica y herramientas) | Solo accede a fichas autorizadas para `picker`. |
| `despachador` | **Permitido** (Despacho QR/manual y herramientas del despachador) | Solo accede a fichas autorizadas para `despachador`. |
| `consulta` | **Permitido** (Centro de Reportes, Historial de Pedidos, Abrir/Compartir informes y herramientas) | Solo lectura; sin exposición de comandos de escritura ni administración. |

---

## 4. Requisitos Funcionales

- **RF-01 (Catálogo completo y SoD-estricto por botón):** El sistema debe mantener un catálogo estructurado de fichas de ayuda (`nombre`, `sección`, `resumen`, `propósito`, `pasos`, `resultado`, `advertencias`, `roles_permitidos`, `atajo`) cubriendo el 100% de los botones reales de menú y accesos rápidos de los 6 roles, devolviendo `None` si un rol solicita una ficha que no le corresponde por SoD.
- **RF-02 (Resolución flexible por alias y normalización):** El catálogo debe resolver variaciones de tildes, mayúsculas/minúsculas y etiquetas cortas de accesos rápidos (ej. `"Usuarios"` -> `"Gestionar usuarios"`, `"Auditoría"` -> `"Registro de Auditoría"`, `"Cargar Pedido"` -> `"Cargar / Armar Pedido"`, `"Entrada"` -> `"Ingreso de Mercadería"`, `"Salida"` -> `"Egreso de Mercadería"`, `"Descontar ML"` -> `"Descontar Mercado Libre"`, `"Full"` -> `"Preparar Mercado Full"`).
- **RF-03 (Modo Inspector `?` en el encabezado):** El encabezado (escritorio y móvil) debe incluir un botón `?` para activar/desactivar el Modo Ayuda Interactiva con estado visual diferenciado y notificación de estado.
- **RF-04 (Interceptación segura de clics en Modo Inspector `?`):** Cuando el Modo Ayuda Interactiva esté activo, hacer clic en cualquier botón del menú lateral, barra horizontal o acceso rápido debe abrir su ficha interactiva **sin ejecutar la acción subyacente**; cuando esté inactivo, los botones deben ejecutarse normalmente sin cambios de comportamiento.
- **RF-05 (Ficha interactiva con ejecución directa):** La ficha modal de un botón debe mostrar su propósito, pasos numerados, resultado y advertencias SoD, y ofrecer el botón **"Ejecutar ahora"** que cierra el modal, desactiva el Modo Inspector `?` y dispara el comando real del botón.
- **RF-06 (Centro de Ayuda Interactiva buscable por rol):** Todos los roles deben poder abrir el Centro de Ayuda Interactiva (desde *HERRAMIENTAS*, Paleta `F2` o desde cualquier ficha), filtrar en vivo sus botones habilitados por texto libre, abrir cualquier ficha o ejecutar el comando si corresponde.
- **RF-07 (Tooltips informativos sin romper contadores dinámicos):** Los botones del menú lateral deben recibir tooltips descriptivos del catálogo acorde al rol, preservando el tooltip dinámico de pedidos pendientes en *Cierre de Jornada*.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Cobertura 100% de botones y segregación SoD del catálogo (`RF-01`, `RF-02`)
- **Dado (Given):** Un usuario autenticado en cualquiera de los 6 roles oficiales (`master`, `administrador`, `operador`, `picker`, `despachador`, `consulta`).
- **Cuando (When):** Se consultan las fichas para todos los botones visibles en su menú lateral y accesos rápidos, y además se consulta una ficha exclusiva de otro rol (ej. `operador` pidiendo `"Restaurar documentos"` o `"Registro de Auditoría"`, o `master` pidiendo `"Cargar / Armar Pedido"`).
- **Entonces (Then):**
  - Cada botón visible de su rol tiene ficha válida con propósito y al menos 1 paso numerado.
  - Cualquier consulta de ficha fuera de su rol devuelve `None` (denegación SoD) y nunca aparece en `listar_fichas_por_rol(rol)`.

### Escenario 2: Modo Inspector `?` intercepta clics sin ejecutar la acción (`RF-03`, `RF-04`)
- **Dado (Given):** Un usuario `operador` activa el Modo Inspector `?` en el encabezado.
- **Cuando (When):** Hace clic en el botón `"Cargar / Armar Pedido"` o en el acceso rápido `"Entrada"`.
- **Entonces (Then):**
  - El callback real del formulario NO se ejecuta.
  - Se despliega el diálogo modal con la ficha interactiva correspondiente a ese botón.

### Escenario 3: Botón "Ejecutar ahora" desactiva el modo inspector y ejecuta el comando (`RF-05`)
- **Dado (Given):** El usuario tiene abierta la ficha interactiva de `"Ver Stock"` tras haberla abierto con el Modo Inspector `?` activo.
- **Cuando (When):** Presiona **"Ejecutar ahora"**.
- **Entonces (Then):**
  - Se cierra el diálogo de ayuda, el Modo Inspector `?` vuelve a estado inactivo y se ejecuta `mostrar_ver_stock` una única vez.

### Escenario 4: Centro de Ayuda Interactiva filtra en vivo respetando SoD (`RF-06`)
- **Dado (Given):** Un usuario `administrador` abre el Centro de Ayuda Interactiva y escribe `"stock"` en el buscador.
- **Cuando (When):** Se refresca la lista de fichas.
- **Entonces (Then):**
  - Solo se muestran fichas coincidentes autorizadas para `administrador` (ej. *Ver Stock*, *Comparativa Stock Físico*, *Ajustar Stock / Fábrica*), sin exponer fichas exclusivas de `master` (*Registro de Auditoría*, *Restaurar documentos*).

### Escenario 5: Modo normal intacto y tooltips del menú (`RF-04`, `RF-07`)
- **Dado (Given):** El Modo Inspector `?` está desactivado (estado inicial por defecto).
- **Cuando (When):** Se construye el menú lateral para `operador` y el usuario hace clic en `"Ver Stock"`.
- **Entonces (Then):**
  - El botón posee tooltip descriptivo del catálogo, el botón `"Cierre de Jornada"` conserva su tooltip de pedidos pendientes, y el clic ejecuta directamente `mostrar_ver_stock`.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Límite modular estricto (`test_sdd_governance.py`):** El nuevo diálogo `src/ui/dialogs/dlg_ayuda_interactiva.py` debe mantenerse estrictamente **`< 300` líneas** (idealmente `< 220`), delegando catálogo y modo inspector a `src/ui/help/`.
- **Composición pura:** Cero crecimiento innecesario en `src/flet_gui.py`; toda la lógica vive en `src/ui/help/` y `src/ui/dialogs/dlg_ayuda_interactiva.py`.
- **Resiliencia UI:** Compatible con modo claro y modo oscuro, escritorio y viewport móvil (`ancho_adaptable`).
- **Documentación:** Mencionar la nueva Ayuda Interactiva por Botón (`?`) en `README.md` y `src/README.md`.

---

## 7. Criterio de Definición de Hecho (DoD)

- [x] Todos los escenarios de aceptación (1 a 5) verificados con pruebas automatizadas herméticas.
- [x] Cumplimiento validado contra `specs/constitution.md` y `tests/test_sdd_governance.py` (`dlg_ayuda_interactiva.py < 300` líneas).
- [x] Controles de CI en verde (`ruff check src tests`, `compileall`, `pytest tests/ -q -p no:cacheprovider`).
- [x] Documentación (`README.md` y `src/README.md`) actualizada.

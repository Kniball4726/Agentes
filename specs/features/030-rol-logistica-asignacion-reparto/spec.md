# Especificación Funcional: 030 - Rol Dedicado Logística y Delegación Exclusiva de Asignación de Reparto

- **ID:** `030-rol-logistica-asignacion-reparto`
- **Estado:** `Implemented`
- **Autor:** Equipo StockAgent
- **Fecha:** `2026-12-18`
- **Dependencia directa:** Evoluciona la Feature `029` (`029-rol-cadete-separado-y-geofence-entrega`)
- **Módulos / Superficies estimadas:** `IAM / Roles` · `Reparto y Despacho` · `UI Web Flet + Mapa Web HTTPS` · `App Móvil Flutter` · `Documentación SOP`

---

## 1. Resumen y Problema a Resolver

La Feature `029` separó las entregas en local (`despachador`) del reparto externo en calle (`cadete`) e incorporó geofencing auditado. Sin embargo, la asignación, reasignación y desasignación de pedidos `Domicilio` y `Transporte` a cadetes permaneció bajo el rol `administrador`.

En operación diaria, delegar la coordinación de tráfico y última milla obliga hoy a otorgar permisos completos de `administrador` (gestión de usuarios, backups, catálogo, ajustes de stock y analítica gerencial) a quien solo coordina repartos.

Esta especificación crea el **8° rol oficial: `logistica`** y le delega de forma **exclusiva** (Segregación de Funciones estricta — **Opción B**) la facultad operativa de asignar, reasignar y desasignar pedidos `Domicilio`/`Transporte` a cadetes activos, manteniendo al `administrador` en rol de **supervisión de solo lectura**, recepción de alertas y configuración global del mapa/geofence.

---

## 2. Alcance

### Incluido (In Scope)

- Incorporación oficial del **8° rol de usuario: `logistica`**, creable, editable y desactivable desde Gestión de Usuarios por `master` y `administrador` (enmienda constitucional vía ADR).
- **Delegación exclusiva de asignación de reparto a `logistica` (SoD estricto):**
  - Únicamente el rol `logistica` puede asignar, reasignar o desasignar pedidos `Domicilio` y `Transporte` a usuarios activos con rol `cadete`.
  - El rol `administrador` pasa a **supervisión de solo lectura** sobre asignaciones de reparto y seguimiento GPS en vivo; cualquier intento de mutar asignaciones desde `administrador` u otros roles es rechazado en el servidor (`403`) y auditado.
  - `administrador` conserva la facultad de gestionar cuentas de usuario (incluyendo `logistica` y `cadete`), recibir alertas de entregas/excepciones y configurar el depósito y radio de geofence (`50–1000 m`).
- **Capacidades operativas del rol `logistica`:**
  - Consola principal y menú lateral minimalistas enfocados en coordinación de última milla: **Asignar Reparto** (panel principal directo), **Mapa de Clientes con GPS en vivo de cadetes** (incluyendo edición de direcciones, coordenadas manuales y geocodificación de clientes), **Envíos sin entrega** (consulta + declarar demora logística), **Historial de Pedidos** (solo lectura para verificar remitos/logísticas), **Chat Interno**, **Ayuda Interactiva** y **Manual de Uso**.
  - Recepción inmediata de avisos de entrega confirmada y alertas destacadas de **excepción fuera de radio** en **Chat Equipo** (junto con `administrador`).
  - Operación 100% Web/escritorio: en la **App Móvil Flutter**, el rol `logistica` queda bloqueado por SoD (al igual que `master`).
- **Aislamiento estricto de `logistica` (lo que NO puede hacer):**
  - No puede modificar stock, catálogo, precios ni hacer ingresos/egresos de mercadería.
  - No puede cargar, editar, anular ni desarmar pedidos ni cerrar jornadas.
  - No puede gestionar usuarios, claves API, backups ni ver la auditoría forense de `master`.
  - No puede operar entregas físicas en local (exclusivas de `despachador`) ni aceptar/confirmar entregas en calle (exclusivas de `cadete`).
- **Documentación SOP y gobernanza:** nuevo `Manual_Logistica.pdf`, actualización de `Manual_Administrador.pdf`, `Manual_Cadete.pdf`, matriz de 8 roles en la Constitución (ADR), Centro de Ayuda Interactiva y chatbot SoD.

### Excluido explícitamente (Out of Scope)

- Edición de inventario, creación de remitos o cierre de jornada desde `logistica`.
- Algoritmo automático de ruteo multi-parada (TSP) o asignación automática sin intervención humana.
- Cambio en la separación ya vigente entre `despachador` (entregas en local) y `cadete` (entregas externas `Domicilio`/`Transporte`).

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD · 8 Roles)

| Rol | Asignar / Reasignar / Desasignar Reparto (`Domicilio`/`Transporte`) | Supervisión Asignaciones y GPS en Vivo | Entrega Local vs. Calle | Administración / Stock / Auditoría |
| :--- | :--- | :--- | :--- | :--- |
| `master` | Bloqueado (`403`). | Sin acceso operativo. | Bloqueado. | IAM (incluye `logistica`), auditoría forense, backups, config global de mapa. |
| `administrador` | **Bloqueado (`403` · SoD estricto Opción B).** | **Solo lectura** (consulta asignaciones, ve GPS en vivo, recibe campanita + Chat Equipo y configura radio geofence). | Solo lectura de despacho. | Gestión de stock, catálogo, usuarios operativos (`logistica`/`cadete`/etc.) y backups. |
| `logistica` | **Único rol habilitado** para asignar, reasignar y desasignar pedidos `Domicilio`/`Transporte` a cadetes activos. | **Completo** (panel de asignaciones, GPS en vivo de cadetes en mapa, envíos sin entrega, demoras logísticas y avisos en Chat Equipo). | Bloqueado (`403` en entrega local y en confirmación de entrega de cadete). | Sin acceso a stock, carga/anulación de pedidos, usuarios ni auditoría forense. |
| `operador` | Bloqueado (`403`). | Sin acceso a GPS de cadetes. | Prepara/arma pedidos. | Sin acceso a asignación ni entrega. |
| `picker` | Bloqueado (`403`). | Sin acceso. | Picking / E-commerce / Fábrica. | Movimientos de stock autorizados. |
| `despachador` | Bloqueado (`403`). | Sin acceso a GPS de cadetes. | **Único rol** para entregas en local (`Centro de distribución`, `Comisionista`, `Mabel`, `Canje`). | Solo lectura de mapa. |
| `cadete` | Bloqueado (`403`). | Ve solo sus propias paradas asignadas. | **Único rol** para aceptar por QR y entregar `Domicilio`/`Transporte` con geofencing. | Sin acceso a stock ni clientes ajenos. |
| `consulta` | Bloqueado (`403`). | Sin acceso a GPS de cadetes. | Solo lectura general. | Solo lectura de stock e informes. |

---

## 4. Requisitos Funcionales

- **RF-01 (Alta y gobernanza del 8° rol `logistica`):** El sistema debe incorporar el rol `logistica`, permitir su creación/edición/desactivación por `master` y `administrador`, y migrar bases de usuarios existentes de forma idempotente sin pérdida de datos.
- **RF-02 (Exclusividad SoD de asignación para `logistica`):** Solo un usuario activo con rol `logistica` puede asignar, reasignar o desasignar pedidos precargados (`Domicilio` o `Transporte`) a usuarios activos con rol `cadete`. Todo intento de mutación por `administrador` u otro rol debe rechazarse en el servidor con `403` y registrarse en auditoría.
- **RF-03 (Supervisión en solo lectura para `administrador`):** El `administrador` conserva acceso de solo lectura a la lista de cadetes, asignaciones de reparto y ubicaciones GPS en vivo en el mapa, además de la configuración del depósito y radio de geofence (`50–1000 m`), sin botones ni permisos de escritura sobre asignaciones.
- **RF-04 (Visibilidad GPS en vivo, edición de direcciones en mapa y coordinación para `logistica`):** El rol `logistica` puede consultar el listado de cadetes activos con su carga, visualizar sus posiciones GPS en vivo en el Mapa de Clientes, editar direcciones/coordenadas manuales y geocodificar clientes en el mapa, consultar la bandeja de Envíos sin entrega y registrar demoras logísticas informadas.
- **RF-05 (Notificaciones inmediatas de entrega y excepciones a `logistica` y `administrador`):** Al confirmarse una entrega normal o una entrega con excepción fuera de radio por parte de un `cadete`, el aviso inmediato (incluyendo alerta destacada de excepción) debe llegar por Chat Equipo tanto a los usuarios `logistica` activos como a los `administrador` activos (manteniendo la campanita interna para `administrador`).
- **RF-06 (Interfaz Web Flet dedicada para `logistica`):** Al iniciar sesión con rol `logistica`, el usuario accede a un menú lateral y panel principal minimalistas orientados a **Asignación de Reparto**, **Mapa de Clientes (con GPS de cadetes)**, **Envíos sin entrega**, **Historial de Pedidos (solo lectura)**, **Chat Interno**, **Ayuda Interactiva** y **Manual de Uso**, sin exposición de módulos de inventario, carga de pedidos, usuarios ni backups.
- **RF-07 (Segregación de `logistica` en Chatbot, ACL documental y App Móvil):**
  - El chatbot de `logistica` habilita únicamente consultas de pedidos/estancados, coordinación por `/equipo` y guías de su rol (sin stock, simulación, backup ni auditoría).
  - La política ACL documental habilita `Manual_Logistica.pdf` para `logistica`, `administrador` y `master` (bloqueando catálogo maestro Excel, informes confidenciales y manuales ajenos).
  - La App Móvil respeta la matriz SoD del rol `logistica` bloqueando operaciones de stock, despacho QR local y reparto en calle.
- **RF-08 (Documentación SOP y aislamiento Prod vs. QA):** Generar `Manual_Logistica.pdf`, actualizar `Manual_Administrador.pdf` y `Manual_Cadete.pdf`, actualizar fichas de ayuda interactiva y mantener aislamiento total entre Producción y QA Sandbox.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1 · Migración e incorporación del rol `logistica` (`RF-01`)
- **Dado** una base de usuarios existente con los 7 roles previos,
- **Cuando** inicia el sistema y un `administrador` crea la cuenta `log_01` con rol `logistica`,
- **Entonces** la migración conserva las cuentas previas y `log_01` queda activa con rol `logistica`.

### Escenario 2 · Delegación exclusiva SoD — `logistica` asigna, `administrador` supervisa en solo lectura (`RF-02`, `RF-03`)
- **Dado** `log_01` (`logistica`), `admin_01` (`administrador`), `cadete_01` (`cadete`), un pedido `P-DOM` (`Domicilio`) y un pedido `P-COM` (`Comisionista`),
- **Cuando** `log_01` asigna `P-DOM` a `cadete_01`,
- **Entonces** la asignación se crea y queda auditada;
- **Y cuando** `log_01` intenta asignar `P-COM` a `cadete_01`, es rechazado por logística;
- **Y cuando** `admin_01` intenta asignar, reasignar o desasignar `P-DOM`,
- **Entonces** el servidor responde `403` con registro de denegación SoD en auditoría, mientras `admin_01` sí puede consultar en solo lectura las asignaciones, el listado de cadetes y el GPS en vivo.

### Escenario 3 · GPS en vivo en Mapa de Clientes y notificaciones duales (`RF-04`, `RF-05`)
- **Dado** `cadete_01` en reparto activo reportando ubicación GPS y confirmando una entrega con excepción fuera de radio,
- **Cuando** `log_01` y `admin_01` consultan el Mapa de Clientes,
- **Entonces** ambos visualizan el marcador GPS en vivo de `cadete_01` (mientras `operador`, `despachador` y `consulta` siguen sin acceso a GPS);
- **Y cuando** `cadete_01` cierra la entrega con excepción,
- **Entonces** tanto `log_01` como `admin_01` reciben la alerta destacada en Chat Equipo (y `admin_01` en su campanita), sin filtrarla a `operador` ni `picker`.

### Escenario 4 · Aislamiento operativo de `logistica` (`RF-06`, `RF-07`)
- **Dado** una sesión autenticada de `log_01` (`logistica`),
- **Cuando** intenta acceder a ajustes de stock, escáner móvil de depósito, entrega en local, aceptación/entrega de cadete, gestión de usuarios, backups o auditoría forense,
- **Entonces** todas esas acciones son bloqueadas con `403` y no aparecen en su menú lateral ni en su chatbot.

### Escenario 5 · Documentación SOP, ACL y aislamiento QA (`RF-08`)
- **Dado** el ambiente QA Sandbox,
- **Cuando** `log_01` asigna pedidos de prueba y consulta `Manual_Logistica.pdf`,
- **Entonces** no se alteran datos de Producción, `Manual_Logistica.pdf` es accesible para `logistica`, `administrador` y `master` (y denegado para `operador`, `picker`, `despachador`, `cadete` y `consulta`).

---

## 6. Decisiones Confirmadas

- **Opción B (SoD estricto):** La asignación, reasignación y desasignación de pedidos `Domicilio`/`Transporte` a cadetes pasa a ser **100% exclusiva del rol `logistica`**; `administrador` conserva supervisión de solo lectura, notificaciones y configuración del radio de geofence.
- **Mapa de Clientes:** `logistica` tiene permisos de **edición de direcciones, coordenadas manuales y geocodificación** de clientes (además de GPS en vivo de cadetes).
- **App Móvil Flutter:** `logistica` queda bloqueado en el Terminal Lector Móvil (operación 100% Web/escritorio).

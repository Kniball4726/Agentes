# Especificación Funcional: 029 - Rol Dedicado Cadete, Separación de Despachador en Local y Geofencing Auditado de Entrega

- **ID:** `029-rol-cadete-separado-y-geofence-entrega`
- **Estado:** `Implemented`
- **Autor:** Equipo StockAgent
- **Fecha:** `2026-12-18`
- **Dependencia directa:** Evoluciona la Feature `028` (`028-reparto-cadete-qr-mapa-entrega`)
- **Módulos / Superficies estimadas:** `IAM / Roles` · `Backend OMS y Reparto` · `UI Web Flet + Mapa Web HTTPS` · `App Móvil Flutter` · `Documentación SOP`

---

## 1. Resumen y Problema a Resolver

La Feature `028` incorporó el circuito completo de reparto en calle (asignación múltiple, aceptación por QR, mapa de paradas, GPS en vivo y notificación inmediata al administrador), pero reutilizando el rol `despachador` para los cadetes. En la operación diaria del depósito eso mezcla dos funciones distintas:

- El **despachador en local** atiende únicamente entregas y cambios de condición dentro del local/muelle para retiros y canales no domiciliarios (`Centro de distribución`, `Comisionista`, `Mabel`, `Canje`).
- El **cadete en calle** (conectado mediante red privada segura Tailscale) debe operar con un rol propio, ver **únicamente los pedidos asignados a su usuario** y recibir exclusivamente pedidos de logística externa (**`Domicilio`** o **`Transporte`**).
- Además, al llegar al domicilio del cliente (tanto desde la **Web en el celular** como desde la **App Móvil**), el botón **Registrar Entrega** debe activarse automáticamente por cercanía GPS (**geofencing**), con un mecanismo de **excepción auditada** para evitar bloqueos reales cuando el cliente carece de coordenadas o la señal GPS deriva en ciudad.

Esta especificación separa formalmente los roles `despachador` y `cadete`, restringe la operación por tipo de logística en todo el sistema e incorpora el geofencing auditado tanto en Web como en la App Móvil.

---

## 2. Alcance

### Incluido (In Scope)

- Incorporación oficial del **7° rol de usuario: `cadete`**, administrable desde Gestión de Usuarios por `master` y `administrador` (con actualización de la matriz SoD institucional).
- **Separación estricta de responsabilidades entre `cadete` y `despachador`:**
  - **`cadete`:** único rol habilitado para recibir asignaciones de reparto en calle, consultar sus paradas asignadas, aceptarlas por QR, compartir ubicación GPS en reparto y registrar entregas finales.
  - **`despachador`:** dedicado exclusivamente a entrega y cambio de condición en local de pedidos con logística distinta a `Domicilio` y `Transporte` (`Centro de distribución`, `Comisionista`, `Mabel`, `Canje`). No recibe asignaciones de reparto externo ni puede entregar o cambiar condición de pedidos `Domicilio` o `Transporte`.
- **Restricción de asignación por logística y rol:**
  - Exclusivamente el **`administrador`** puede asignar, reasignar o desasignar pedidos a un `cadete` activo.
  - Solo se permite asignar a un `cadete` pedidos cuya logística sea **`Domicilio`** o **`Transporte`**. Cualquier otra logística debe ser rechazada en el servidor y excluida de la lista seleccionable.
  - Cada `cadete` visualiza **únicamente los pedidos asignados a su propia cuenta** (en listado, aceptación QR, mapa web y app móvil).
- **Activación del botón "Registrar Entrega" por cercanía GPS (Geofencing) con Excepción Auditada:**
  - Radio de proximidad configurable por `administrador` (valor por defecto: **`200 metros`**, rango permitido `50 m` a `1000 m`).
  - Cuando el cadete se acerca a la dirección geolocalizada del cliente dentro del radio configurado, el botón **Registrar Entrega** se habilita automáticamente mostrando la distancia actual en metros.
  - Mientras el cadete está fuera del radio, si el cliente no tiene coordenadas o si el dispositivo no logra obtener señal GPS, el botón estándar permanece deshabilitado e informa la distancia/motivo, ofreciendo la acción secundaria **"Registrar entrega con excepción"** que exige un **motivo obligatorio** (mínimo 5 caracteres).
  - La validación de distancia y motivo se ejecuta **también en el servidor** (nunca solo en la interfaz). Cada entrega guarda la distancia real calculada, coordenadas del cierre, precisión GPS y, en caso de excepción, dispara una alerta específica al `administrador` (campanita + Chat Equipo + auditoría).
- **Cobertura en ambas superficies (`Web` y `App Móvil Flutter`):**
  - **Web (Flet + Mapa Web por HTTPS sobre Tailscale):** panel dedicado para `cadete` con sus pedidos asignados, mapa de sus paradas y botón **Registrar Entrega** controlado en vivo por geolocalización del navegador (HTTPS) + flujo de excepción auditada.
  - **App Móvil Flutter:** migración del acceso *Reparto y Entregas* del rol `despachador` al rol `cadete`, evaluación en vivo de geofencing al confirmar cada parada, flujo de excepción auditada y soporte offline preservando coordenadas, distancia y motivo de excepción al sincronizar.
- **Documentación SOP y ayuda interactiva:** nuevo `Manual_Cadete.pdf`, actualización de `Manual_Despachador.pdf` y `Manual_Administrador.pdf`, fichas del Centro de Ayuda y actualización de la matriz de 7 roles.

### Excluido explícitamente (Out of Scope)

- Captura obligatoria de foto, firma digital o DNI del receptor (permanece en el alcance de la Feature `018`).
- Optimización automática de orden de ruta multi-parada (*Travelling Salesman*).
- Exposición pública del servidor sin Tailscale/VPN.
- Modificación de stock, catálogo, precios, remitos o clientes por parte de `cadete` o `despachador`.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD · 7 Roles)

| Rol | Reparto Externo (`Domicilio` / `Transporte`) | Entrega en Local (`Centro de distribución`, `Comisionista`, `Mabel`, `Canje`) | Mapa y Geofence |
| :--- | :--- | :--- | :--- |
| `master` | Sin acceso operativo; consulta auditoría forense y gestiona cuentas IAM (incluyendo `cadete`). | Sin acceso operativo. | Solo configuración global del mapa (sin datos operativos ni GPS en vivo). |
| `administrador` | **Único rol que asigna/reasigna/desasigna pedidos `Domicilio`/`Transporte` a un `cadete` activo**; ve tracking GPS en vivo y recibe notificaciones y alertas de excepción fuera de radio. | Supervisión solo lectura de despacho y gestión administrativa. | Configura depósito y radio de geofence (`50–1000 m`); ve clientes y cadetes en vivo. |
| `operador` | Prepara y carga pedidos; **no** asigna cadetes ni ve GPS en vivo. | Sin acceso al módulo exclusivo de entrega en local. | Gestión de clientes y direcciones en el mapa (sin GPS de cadetes). |
| `picker` | Sin acceso. | Sin acceso. | Sin acceso. |
| `despachador` | **Bloqueado (403):** no puede entregar ni cambiar la condición de pedidos `Domicilio`/`Transporte`, ni recibir asignaciones de reparto. | **Único rol operativo** que escanea/entrega y cambia condición de pedidos en local (`Centro de distribución`, `Comisionista`, `Mabel`, `Canje`). | Mapa de Clientes en modo solo lectura (sin GPS de cadetes ni registro de entregas externas). |
| `cadete` | Ve **solo sus pedidos asignados** (`Domicilio`/`Transporte`), los acepta por QR, comparte GPS en reparto y registra entrega en destino (por geofence o excepción auditada) desde Web y App Móvil. | **Bloqueado (403):** sin acceso a pedidos de local ni al módulo de despacho de local. | Ve en mapa **únicamente sus propias paradas asignadas** + depósito + navegación externa + botón de entrega por cercanía GPS. |
| `consulta` | Solo lectura de estado general. | Solo lectura de estado general. | Mapa de Clientes solo lectura (sin GPS de cadetes). |

---

## 4. Requisitos Funcionales

- **RF-01 (Alta y gobernanza del rol `cadete`):** El sistema debe reconocer oficialmente el rol `cadete` (7° rol), permitir su creación/edición/desactivación por `master` y `administrador`, y migrar de forma idempotente bases de usuarios existentes sin perder cuentas previas.
- **RF-02 (Asignación exclusiva de `administrador` restringida por logística):** El `administrador` solo puede asignar a un usuario con rol `cadete` activo pedidos no anulados ni entregados cuya logística sea **`Domicilio`** o **`Transporte`**. Cualquier intento sobre otra logística o hacia un usuario que no sea `cadete` debe rechazarse en backend con error claro.
- **RF-03 (Aislamiento total de `despachador` para entregas en local):** El `despachador` solo puede visualizar en su cola operativa, entregar y cambiar condición de pedidos cuya logística sea distinta de `Domicilio` y `Transporte`. Todo intento del `despachador` por cambiar estado o entregar un pedido `Domicilio`/`Transporte` (vía UI o API) debe rechazarse con error de permisos SoD y auditarse.
- **RF-04 (Visibilidad estrictamente acotada por cadete):** Un usuario `cadete` solo puede listar, consultar, ver en el mapa, aceptar por QR o confirmar entrega de pedidos asignados activamente a su propia cuenta. Cualquier acceso a pedidos de otro cadete o sin asignar debe responder acceso denegado (`403`) y registrarse en auditoría.
- **RF-05 (Configuración del radio de geofence):** El `administrador` debe poder consultar y ajustar el radio de proximidad para entrega (`radio_entrega_metros`, por defecto `200 m`, mínimo `50 m`, máximo `1000 m`) desde la configuración del mapa, auditando cada cambio.
- **RF-06 (Activación automática de "Registrar Entrega" por cercanía GPS en Web y App Móvil):**
  - Mientras el cadete visualiza una parada aceptada en la **Web** (navegador móvil sobre HTTPS) o en la **App Móvil**, el cliente lee la ubicación GPS actual y calcula la distancia al cliente.
  - Cuando la distancia es menor o igual al radio configurado, habilita el botón principal **Registrar Entrega** indicando *"En destino (a X m)"*.
  - Cuando la distancia supera el radio, el cliente no tiene coordenadas o no hay señal GPS disponible, mantiene deshabilitado el botón estándar mostrando la causa/distancia y habilita la opción secundaria **"Registrar con excepción"**.
- **RF-07 (Validación server-side de geofencing y excepción auditada):**
  - Al confirmar una entrega, el cliente envía las coordenadas actuales del cadete (si existen), su precisión estimada y, si aplica, la marca de excepción con motivo obligatorio.
  - El servidor recalcula la distancia contra las coordenadas del cliente:
    - Si está dentro del radio configurado, registra la entrega como **verificada en destino** guardando coordenadas, precisión y distancia en metros.
    - Si está fuera del radio, el cliente no tiene coordenadas o no se recibió GPS, **rechaza** la confirmación normal salvo que incluya **excepción con motivo obligatorio** (`>= 5` caracteres).
    - Ante una excepción válida, registra la entrega marcándola como **excepción auditada** (`fuera_de_radio` / `sin_coordenadas_cliente` / `sin_gps`), guarda el motivo y distancia real, registra evento en auditoría y envía una **alerta destacada al `administrador`** en campanita y Chat Equipo.
- **RF-08 (Vista Web operativa para `cadete` sobre Tailscale HTTPS):** Al iniciar sesión en la Web con rol `cadete`, el usuario accede a un panel y menú lateral minimalistas exclusivos con sus pedidos asignados (pendientes de aceptación y en reparto), aceptación rápida, acceso al mapa filtrado solo a sus paradas con geofencing en vivo y acceso a su manual (`Manual_Cadete.pdf`), sin exposición de módulos de stock, pedidos generales ni clientes ajenos.
- **RF-09 (Paridad en App Móvil Flutter y operación offline):** En la app móvil, el módulo *Reparto y Entregas* pasa a ser exclusivo de `cadete` (y *Despacho QR* queda para entregas en local de `despachador` / `operador` / `administrador`). El geofencing y la excepción auditada funcionan también en modo offline: al perder señal en destino, la app guarda la entrega con las coordenadas capturadas en ese instante, distancia, hora real y motivo de excepción (si hubo), sincronizando de forma idempotente al recuperar conexión.
- **RF-10 (Documentación SOP, ayuda y aislamiento Prod vs. QA):** Generar `Manual_Cadete.pdf` (accesible por `cadete` y `administrador`), actualizar `Manual_Despachador.pdf` y `Manual_Administrador.pdf`, actualizar fichas de ayuda interactiva y asegurar aislamiento total entre Producción y QA Sandbox.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1 · Alta de `cadete` y separación estricta de logísticas (`RF-01`, `RF-02`, `RF-03`)
- **Dado** un usuario `cadete_01` con rol `cadete`, un usuario `desp_01` con rol `despachador`, un pedido `P-DOM` con logística `Domicilio`, un pedido `P-TRA` con logística `Transporte` y un pedido `P-COM` con logística `Comisionista`,
- **Cuando** el `administrador` intenta asignar `P-DOM` y `P-TRA` a `cadete_01`,
- **Entonces** ambas asignaciones se crean correctamente;
- **Y cuando** el `administrador` intenta asignar `P-COM` a `cadete_01` o asignar `P-DOM` a `desp_01`,
- **Entonces** el servidor rechaza la operación indicando la restricción de logística / rol;
- **Y cuando** `desp_01` intenta entregar o cambiar condición de `P-DOM` o `P-TRA`, recibe `403`, mientras sí puede despachar/entregar `P-COM`.

### Escenario 2 · Aislamiento total entre cadetes en Web y App Móvil (`RF-04`, `RF-08`)
- **Dado** `P-DOM` asignado a `cadete_01` y `P-TRA` asignado a `cadete_02`,
- **Cuando** `cadete_01` consulta sus asignaciones o abre el Mapa de Reparto,
- **Entonces** ve únicamente `P-DOM` (y su cliente asociado), jamás `P-TRA`; y si intenta aceptar o cerrar `P-TRA` vía API recibe `403` con registro de auditoría.

### Escenario 3 · Activación automática por geofencing dentro del radio (`RF-05`, `RF-06`, `RF-07`)
- **Dado** un radio configurado de `200 m` y `P-DOM` aceptado por `cadete_01` con cliente ubicado en `(-34.6037, -58.3816)`,
- **Cuando** la ubicación GPS de `cadete_01` se encuentra a `650 m` del cliente,
- **Entonces** el botón principal **Registrar Entrega** permanece deshabilitado indicando la distancia (`650 m`), y una confirmación sin excepción enviada al servidor es rechazada;
- **Y cuando** `cadete_01` llega a `85 m` del cliente,
- **Entonces** el botón **Registrar Entrega** se habilita automáticamente y al confirmar el servidor registra la entrega verificada en destino (`distancia = 85 m`) y notifica inmediatamente al `administrador`.

### Escenario 4 · Excepción auditada fuera de radio o sin GPS/coordenadas (`RF-06`, `RF-07`)
- **Dado** `cadete_01` frente al domicilio de `P-DOM` con deriva de GPS (`420 m`) o con un cliente sin coordenadas cargadas,
- **Cuando** intenta confirmar con excepción sin motivo (o con menos de 5 caracteres),
- **Entonces** el servidor rechaza la solicitud;
- **Y cuando** ingresa un motivo válido (ej. *"GPS impreciso dentro de galería comercial"*),
- **Entonces** la entrega se registra como **excepción auditada**, se persiste el motivo y la distancia real, y el `administrador` recibe una notificación destacada en la campanita y en Chat Equipo advirtiendo la excepción.

### Escenario 5 · Cierre con geofence/excepción offline en App Móvil (`RF-09`)
- **Dado** `cadete_01` en la App Móvil sin cobertura de datos al llegar a `90 m` del domicilio de `P-DOM`,
- **Cuando** confirma la entrega offline a las `15:10` y recupera Tailscale a las `15:18`,
- **Entonces** la app guarda las coordenadas del instante de entrega (`90 m`), sincroniza una sola vez al reconectar preservando la hora real (`15:10`) y valida la entrega en el servidor sin duplicados.

### Escenario 6 · Aislamiento Producción vs. QA y manuales SOP (`RF-10`)
- **Dado** el sistema en modo QA Sandbox,
- **Cuando** un `cadete` de prueba registra entregas y excepciones,
- **Entonces** no se alteran pedidos, notificaciones ni auditoría de Producción, y `Manual_Cadete.pdf` está disponible para `cadete` y `administrador` (bloqueado para roles ajenos según ACL).

---

## 6. Puntos a Confirmar antes de Planificar (`sdd-plan`)

- Sin ambigüedades bloqueantes: se confirma reutilizar y migrar la base ya construida en `028` hacia el rol dedicado `cadete`, dejando `radio_entrega_metros = 200 m` por defecto (editable por `administrador` entre `50` y `1000 m`).

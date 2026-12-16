# Especificación Funcional: 022 - Barra Buscadora de Pedidos en el Panel Principal del Operador

- **ID:** `022-buscador-pedidos-panel-operador`
- **Estado:** `Implemented`
- **Autor:** Equipo StockAgent
- **Fecha:** `2026-12-16`
- **Módulos / Superficies estimadas:** `Backend` (consulta de pedidos) · `UI Flet` (panel principal del operador e historial) · `Documentación SOP`

---

## 1. Resumen y Problema a Resolver

En la pantalla principal del rol **Operador**, debajo de los indicadores de jornada y los accesos rápidos, el usuario trabaja con **dos tarjetas principales**:

1. **Pedidos preparados del turno** (pedidos activos pendientes de cierre de jornada).
2. **Pedidos armados por fecha** (resumen histórico agrupado por día).

Actualmente, cuando un operario necesita ubicar rápidamente un pedido puntual —para verificar su estado, revisar artículos, ajustar bultos, editar datos o reimprimir rótulos QR— debe desplazarse manualmente por la lista del turno o abandonar la pantalla principal para abrir la ventana modal de *Historial de Pedidos* y filtrar allí. Cuando la jornada acumula decenas de remitos o cuando el cliente consulta por un pedido armado en días previos, esta fricción ralentiza la atención operativa diaria.

Esta funcionalidad incorpora una **barra buscadora de pedidos dedicada directamente encima de las dos tarjetas** en la vista principal del rol **Operador**, permitiendo localizar pedidos del turno actual o del histórico completo en segundos y ejecutar sobre ellos las acciones operativas autorizadas sin salir del panel principal.

---

## 2. Alcance

### Incluido (In Scope)

- Barra buscadora de pedidos ubicada **directamente encima de las dos tarjetas** (*Pedidos preparados del turno* y *Pedidos armados por fecha*) en el panel principal del rol `operador`, tanto en escritorio como en pantallas móviles/estrechas.
- Búsqueda parcial, insensible a mayúsculas/minúsculas y tolerante a espacios sobre los datos clave del pedido: remito/nota de pedido, número de pedido, cliente, logística, armador, número de guía, nombre de archivo y fecha (`DD/MM/AAAA` o `AAAA-MM-DD`).
- Selector compacto de alcance dentro de la barra para alternar entre **Todos** (turno actual + histórico completo, por defecto) y **Turno actual** (solo pedidos activos pendientes de cierre).
- Ejecución reactiva con retardo breve (*debounce*) al escribir, envío inmediato con `Enter` y botón visible de limpieza (`×`) para restaurar instantáneamente las dos tarjetas originales.
- Vista de resultados de búsqueda sin duplicación: mientras hay una búsqueda activa, el panel de resultados ocupa la zona inferior debajo de la barra; al limpiar la búsqueda, reaparecen las dos tarjetas exactamente como estaban.
- Acciones rápidas desde cada resultado respetando permisos de `operador` y reglas del ciclo OMS: abrir ficha detallada, editar pedido (cuando corresponde), ajustar bultos en turno actual y reimprimir rótulos QR.
- Límite seguro de resultados mostrados en el panel principal (50 pedidos), indicador del total encontrado y acceso directo **"Abrir en Historial"** con el término de búsqueda precargado para ver todos los resultados o realizar acciones en lote.
- Actualización de la guía operativa del rol `operador` y entrada en el Centro de Ayuda interactivo.

### Excluido explícitamente (Out of Scope)

- Búsqueda por texto libre dentro del detalle interno de artículos línea por línea (SKU/descripción individual de renglones); se mantiene acotado a metadatos de cabecera del pedido para respuesta instantánea.
- Acciones en lote (despacho masivo o impresión de rótulos por selección múltiple) dentro de la barra del panel principal: esas operaciones siguen centralizadas en *Historial de Pedidos*.
- Cambios en las pantallas de otros roles (`master`, `administrador`, `picker`, `despachador`, `consulta`), en endpoints `/api/v1/`, en el escáner PWA o en la aplicación móvil Flutter.
- Creación, eliminación o modificación de esquemas o tablas de base de datos.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | **Sin acceso.** No visualiza la barra ni resultados de pedidos. | Segregación estricta: `master` no opera ni consulta pedidos operativos en jornada. |
| `administrador` | **Sin cambio en su panel.** Mantiene su panel de seguimiento y analítica propios; sigue utilizando *Historial de Pedidos*. | No requiere duplicar buscadores en su vista analítica. |
| `operador` | **Acceso completo a la barra buscadora y sus acciones rápidas.** | Solo ejecuta acciones ya autorizadas para `operador` (ver detalle, editar pedidos no anulados, ajustar bultos del turno, reimprimir rótulos QR). Cualquier edición posterior sigue registrándose en la bitácora de auditoría existente. |
| `picker` | **Sin acceso.** No visualiza la barra ni resultados de pedidos. | Segregación estricta: `picker` opera picking/stock/ML y no accede a pedidos armados. |
| `despachador` | **Sin cambio en su panel.** Mantiene su módulo dedicado de despacho con sus propios filtros. | — |
| `consulta` | **Sin cambio en su panel.** Mantiene su panel ejecutivo 2×2 con buscador propio de solo lectura. | — |
| Sin sesión | **Sin acceso.** | Todo acceso exige sesión autenticada válida. |

**Regla SoD:** la verificación de rol se aplica también en la lógica de consulta y acciones asociadas, no únicamente ocultando controles visuales. Buscar pedidos es una operación de solo lectura que no altera stock ni estados.

---

## 4. Requisitos Funcionales

- **RF-01 (Ubicación y exclusividad de rol):** El sistema debe mostrar una barra buscadora de pedidos directamente encima de las dos tarjetas (*Pedidos preparados del turno* y *Pedidos armados por fecha*) exclusivamente cuando el usuario autenticado tenga rol `operador`.
- **RF-02 (Búsqueda multicampo):** El sistema debe buscar pedidos por coincidencia parcial, insensible a mayúsculas/minúsculas y tolerante a espacios extremos o repetidos, sobre: nota de pedido/remito, número de pedido, cliente, logística, armador, número de guía, nombre de archivo y fecha (reconociendo tanto `DD/MM/AAAA` como `AAAA-MM-DD`).
- **RF-03 (Alcance Todos vs. Turno actual):** La barra debe incluir un selector compacto para elegir entre **Todos** (turno actual + histórico completo, activo por defecto) y **Turno actual** (solo pedidos activos pendientes de cierre de jornada).
- **RF-04 (Búsqueda reactiva, confirmación y limpieza):** El sistema debe ejecutar la búsqueda automáticamente tras una breve pausa al escribir (a partir de 2 caracteres) o de inmediato al presionar `Enter` (desde 1 carácter), y proveer un botón de limpieza (`×`) que borre el término y restablezca de inmediato la vista normal de las dos tarjetas.
- **RF-05 (Zona de resultados sin duplicación):** Cuando el campo de búsqueda esté vacío, las dos tarjetas del operador deben mostrarse completas y sin alteraciones. Cuando exista una búsqueda activa, el panel de resultados debe mostrarse debajo de la barra reemplazando temporalmente la zona de las dos tarjetas, ordenado del pedido más reciente al más antiguo.
- **RF-06 (Datos visibles e indicadores de estado):** Cada resultado debe mostrar: remito/nota, número de pedido (cuando exista), cliente, fecha y hora de creación, bultos, logística, etiqueta legible de estado operativo/despacho (`ARMADO`, `DESPACHADO`, `PARCIAL`, `ENTREGADO`, `DEVUELTO`, `ANULADO`, etc.) y un distintivo claro cuando el pedido pertenezca al **Turno actual**.
- **RF-07 (Acciones rápidas coherentes con SoD y OMS):** Sobre cada resultado encontrado, el operario debe poder:
  - abrir el detalle completo del pedido al hacer clic sobre el resultado;
  - abrir la edición del pedido desde una acción dedicada cuando el pedido no esté anulado;
  - reimprimir rótulos QR directamente cuando el pedido tenga al menos 1 bulto y no esté anulado;
  - abrir el ajuste rápido de bultos al tocar la insignia de bultos en pedidos activos del turno actual.
- **RF-08 (Límite seguro y enlace a Historial pre-filtrado):** El panel de resultados debe mostrar hasta 50 coincidencias e informar el total real encontrado (por ejemplo, *"Mostrando 50 de 124 pedidos"*). La barra debe ofrecer una acción **"Abrir en Historial"** que abra la ventana de *Historial de Pedidos* pre-cargada con el término actual.
- **RF-09 (Estado vacío y seguridad de entrada):** Cuando no existan coincidencias, el panel debe mostrar un mensaje claro indicando el término buscado junto a acciones para limpiar o ampliar el alcance a **Todos**. Caracteres especiales (como `%`, `_`, `\`, comillas o signos) deben tratarse como texto literal sin provocar errores ni coincidencias espurias.
- **RF-10 (Conservación de búsqueda tras refresco):** Si el panel del operador se actualiza después de editar un pedido, ajustar bultos o recibir una sincronización de sesión mientras la búsqueda está activa, el sistema debe mantener el término y alcance elegidos y refrescar automáticamente los resultados mostrados.
- **RF-11 (Diseño responsive y accesibilidad):** La barra buscadora y sus resultados deben funcionar sin desbordes en escritorio, tablet y móvil, respetando los temas claro/oscuro, contraste legible y ajuste proporcional de la altura de las dos tarjetas en escritorio.
- **RF-12 (Aislamiento de ambiente Prod/QA):** Toda búsqueda debe consultar exclusivamente los pedidos del ambiente activo (Producción o QA Sandbox) y jamás mezclar registros entre ambientes.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Ubicación y estado inicial para Operador (`RF-01`, `RF-05`)
- **Dado (Given):** Un usuario con rol `operador` inicia sesión en el panel principal.
- **Cuando (When):** Se carga el dashboard con la barra buscadora vacía.
- **Entonces (Then):** La barra buscadora aparece directamente encima de las dos tarjetas (*Pedidos preparados del turno* y *Pedidos armados por fecha*) y ambas tarjetas muestran su contenido completo habitual.

### Escenario 2: Búsqueda de pedido histórico y del turno por remito o cliente (`RF-02`, `RF-03`, `RF-05`, `RF-06`)
- **Dado (Given):** Existen pedidos en el turno actual y pedidos ya cerrados de días anteriores en el sistema.
- **Cuando (When):** El `operador` escribe parte del nombre de un cliente o un número de remito en la barra con el alcance `Todos`.
- **Entonces (Then):** La zona inferior reemplaza temporalmente las dos tarjetas por la lista de resultados coincidentes ordenados del más reciente al más antiguo, mostrando remito, cliente, fecha, bultos, logística, estado y etiqueta `Turno actual` en los que estén pendientes de cierre.

### Escenario 3: Búsqueda por fecha en formato local (`RF-02`)
- **Dado (Given):** Existen pedidos registrados el `15/12/2026`.
- **Cuando (When):** El `operador` escribe `15/12/2026` en la barra buscadora.
- **Entonces (Then):** El sistema devuelve los pedidos creados en esa fecha, de forma equivalente a buscar `2026-12-15`.

### Escenario 4: Filtro por alcance "Turno actual" (`RF-03`, `RF-09`)
- **Dado (Given):** Un cliente tiene 1 pedido armado hoy (pendiente de cierre) y 3 pedidos cerrados de semanas anteriores.
- **Cuando (When):** El `operador` busca el cliente y selecciona el alcance `Turno actual`.
- **Entonces (Then):** Solo se muestra el pedido activo pendiente de cierre; si cambia a `Todos`, aparecen los 4 pedidos.

### Escenario 5: Limpiar búsqueda restaura las dos tarjetas (`RF-04`, `RF-05`)
- **Dado (Given):** El `operador` está visualizando resultados de una búsqueda activa.
- **Cuando (When):** Hace clic en el botón limpiar (`×`) o borra por completo el texto del campo.
- **Entonces (Then):** Se oculta la lista de resultados y vuelven a mostrarse inmediatamente las dos tarjetas (*Pedidos preparados del turno* y *Pedidos armados por fecha*) con sus datos actualizados.

### Escenario 6: Acciones rápidas y restricciones sobre pedidos anulados (`RF-06`, `RF-07`, `RF-10`)
- **Dado (Given):** La búsqueda devuelve un pedido activo del turno actual y un pedido en estado `ANULADO`.
- **Cuando (When):** El `operador` inspecciona ambos resultados y edita el pedido activo.
- **Entonces (Then):** El pedido anulado muestra claramente su insignia `ANULADO` sin acción de edición ni reimpresión de rótulos; el pedido activo permite abrir detalle, editar, ajustar bultos y reimprimir rótulos QR, y al guardar la edición los resultados de la búsqueda se refrescan automáticamente conservando el término ingresado.

### Escenario 7: Truncado a 50 resultados y continuidad en Historial (`RF-08`)
- **Dado (Given):** Existen más de 50 pedidos que coinciden con un mismo criterio de búsqueda.
- **Cuando (When):** El `operador` realiza la búsqueda y luego hace clic en **"Abrir en Historial"**.
- **Entonces (Then):** El panel principal muestra los 50 más recientes indicando el total real encontrado (ej. *"Mostrando 50 de 65 pedidos"*), y al presionar **"Abrir en Historial"** se abre el diálogo de *Historial de Pedidos* pre-filtrado con ese mismo término.

### Escenario 8: Protección de caracteres especiales y estado vacío (`RF-09`)
- **Dado (Given):** Existen pedidos registrados en el sistema.
- **Cuando (When):** El `operador` busca `%_%` o un texto inexistente como `ZZZ-NO-EXISTE`.
- **Entonces (Then):** No se devuelven coincidencias erróneas ni ocurren errores; se muestra un estado vacío legible con el término buscado y botón para limpiar.

### Escenario 9: Segregación de Funciones (SoD) para otros roles (`RF-01`, `RF-12`)
- **Dado (Given):** Un usuario inicia sesión con rol `master`, `picker`, `administrador`, `despachador` o `consulta`.
- **Cuando (When):** Se renderiza su panel principal o se intenta invocar la consulta del panel operador desde un rol segregado (`master` o `picker`).
- **Entonces (Then):** La barra buscadora del operador no aparece en pantalla y cualquier invocación no autorizada de la operación del panel operador es rechazada.

### Escenario 10: Aislamiento entre Producción y QA Sandbox (`RF-12`)
- **Dado (Given):** El entorno QA contiene un remito de prueba que no existe en Producción (y viceversa).
- **Cuando (When):** El `operador` busca ese remito en modo QA.
- **Entonces (Then):** Solo se devuelven pedidos de la base QA activa sin acceder ni exponer pedidos de Producción.

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos / Stock:** La búsqueda es estrictamente de solo lectura; no modifica inventario, estados ni cierres. Cualquier acción posterior invocada desde un resultado delega en los flujos transaccionales y de bloqueo ya existentes.
- **Seguridad y Auditoría:** Consultas parametrizadas con escape explícito de comodines para evitar coincidencias abusivas o inyección; validación estricta de rol en dominio y UI; las acciones de edición/reimpresión disparadas desde resultados mantienen su auditoría habitual.
- **Rendimiento / UX:** Respuesta fluida percibida (`< 150 ms` sobre miles de pedidos locales), *debounce* de `250 ms` para evitar consultas innecesarias tecla a tecla, actualización segura en el hilo principal de interfaz web y diseño responsive en escritorio, tablet y móvil con soporte completo de tema claro y oscuro.
- **Resiliencia operativa:** Disponibilidad de un interruptor de desactivación rápida por variable de entorno en caso de requerir rollback inmediato de la barra sin afectar el resto del panel.
- **Documentación SOP:** **Sí** — requiere actualizar `README.md`, la ficha del rol operador (`Documentacion/procedimientos/rol_operador.py` + `Manual_Operador.pdf`) y el catálogo del Centro de Ayuda interactivo.

---

## 7. Casos Borde y Reglas de Negocio

- **Texto con solo espacios:** Se considera búsqueda vacía; no oculta las dos tarjetas.
- **Un único carácter al escribir:** No dispara búsqueda automática en `on_change` para evitar ruido con cientos de resultados, pero sí permite buscar explícitamente si el operario presiona `Enter` (útil para números de pedido cortos como `7` o `9`).
- **Cambio de usuario o cierre de sesión:** Al cerrar sesión o ingresar otro usuario en la misma instancia, el término y alcance en memoria deben reiniciarse para no filtrar búsquedas de un operario anterior.
- **Redimensionamiento de ventana (desktop ↔ móvil/tablet):** Al reconstruirse el panel por cambio de tamaño o posición del menú lateral, la barra conserva el término activo y adapta su layout sin producir errores de layout ni pérdida de visibilidad.
- **Pedidos sin número de pedido o sin guía:** Los campos opcionales vacíos no impiden coincidir por otros atributos ni producen texto roto (`None`).
- **Compatibilidad de Historial:** Abrir *Historial de Pedidos* desde el menú lateral o desde las tarjetas de fechas sigue funcionando exactamente igual sin término precargado.

---

## 8. Preguntas Abiertas y Supuestos

Sin elementos `[NEEDS CLARIFICATION]` pendientes. Decisiones funcionales confirmadas por el usuario:

- **Comportamiento visual al buscar (confirmado):** Mientras hay una búsqueda activa, el panel de resultados reemplaza temporalmente la zona de las dos tarjetas para evitar duplicar pedidos en pantalla y permitir buscar tanto pedidos del turno actual como históricos; al limpiar la búsqueda, las dos tarjetas reaparecen al instante.
- **Pedidos anulados en alcance `Todos` (confirmado):** Se muestran con insignia roja `ANULADO` (sin botones de edición ni rótulos) para que el operario pueda confirmar rápidamente si un remito ya fue desarmado/anulado; en alcance `Turno actual` se excluyen.

---

## 9. Criterio de Definición de Hecho (DoD)

- [ ] Todos los escenarios de aceptación verificados con pruebas automatizadas.
- [ ] Cumplimiento validado contra `specs/constitution.md`.
- [ ] Controles de CI en verde (`ruff`, `compileall`, `pytest`).
- [ ] Documentación operativa actualizada (`README.md`, ficha/PDF de `operador` y Centro de Ayuda).

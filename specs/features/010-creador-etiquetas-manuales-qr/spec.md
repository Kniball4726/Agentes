# Especificación Funcional: 010 - Módulo Creador de Etiquetas Manuales con Contenido por Caja y QR Grande

- **ID:** `010-creador-etiquetas-manuales-qr`
- **Estado:** `Implemented`
- **Autor:** `Antigravity / Equipo StockAgent`
- **Fecha:** `2026-12-08`
- **Módulos / Superficies estimadas:** `Backend (Generación de Etiquetas PDF / Auditoría) / UI Flet (Operador y Administrador) / Documentación SOP`

---

## 1. Resumen y Problema a Resolver

Actualmente StockAgent genera rótulos automáticamente únicamente a partir de pedidos ya descontados en el historial, sin incluir el detalle específico del contenido físico de cada caja y con un código QR compacto pensado solo como complemento visual.

En la operación diaria de depósito, tanto el **operario** como el **administrador** necesitan con frecuencia confeccionar etiquetas de despacho personalizadas o ad-hoc (por ejemplo para cajas fraccionadas, reempaques, envíos especiales, muestras o bultos donde el transportista/cliente necesita saber exactamente qué contiene cada caja), ingresando manualmente los datos del cliente, el número de remito, la cantidad de bultos y la descripción del contenido, e imprimiendo un **código QR grande y de alta legibilidad** fácil de escanear incluso a distancia o con poca luz.

---

## 2. Alcance

### Incluido (In Scope)
- Nuevo módulo accesible desde el menú lateral y la paleta de comandos (`F2` / `Ctrl+K`) para los roles **`administrador`** y **`operador`**: **"Crear Etiqueta"** (o **"Creador de Etiquetas QR"**).
- Formulario guiado que permite ingresar o seleccionar:
  - **Datos del cliente:** buscador/autocompletado desde clientes registrados o ingreso libre (nombre/razón social, más dirección/localidad/teléfono opcionales si están disponibles o se completan).
  - **Número de remito / referencia** (con opción de buscar/precargar datos desde un pedido existente por número de remito si se desea agilizar).
  - **Cantidad de bultos** (entero `>= 1`, con botones rápidos `+/-` y generación automática de numeración `Caja 1/N`, `Caja 2/N`, ..., `Caja N/N`).
  - **Descripción del contenido de cada caja:** campos individuales por caja (`Caja 1/N`, `Caja 2/N`, ..., `Caja N/N`) con botón rápido para aplicar/copiar una misma descripción general a todas las cajas.
  - **Formatos de impresión seleccionables:** **A4** (2 etiquetas grandes por hoja con QR `>= 4.8 cm`) y **Térmica 100×150 mm** (rollo continuo con QR `>= 4.8 cm`).
  - **Logística / transporte y fecha** (opcionales para enriquecer la etiqueta).
- Generación de documento PDF con **código QR grande, vectorizado y de alta legibilidad** (módulos nítidos con margen de zona silenciosa amplio y contraste negro sobre blanco).
- Apertura/descarga segura del PDF generado mediante el visor documental protegido (y soporte de impresión térmica directa cuando aplique).
- Registro en bitácora de auditoría forense de cada emisión de etiquetas manuales, respetando aislamiento estricto entre Producción y QA Sandbox.
- Actualización de `README.md`, Centro de Ayuda Interactiva y manuales PDF de `operador` y `administrador`.

### Excluido explícitamente (Out of Scope)
- Creación automática de pedidos contables ni descuento de stock al generar una etiqueta manual (esta herramienta es exclusivamente de rotulación y no altera el inventario).
- Modificación de los rótulos automáticos estándar del historial de pedidos existentes (se mantienen intactos).
- Emisión de etiquetas desde los roles `master`, `picker`, `despachador` o `consulta`.
- Cambios en la app móvil Flutter en esta iteración.

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | Sin acceso operativo; audita eventos | Mantiene exclusión operativa SoD. Puede consultar y exportar los eventos de emisión en la auditoría forense. |
| `administrador` | Acceso completo al módulo Creador de Etiquetas | Puede crear e imprimir etiquetas manuales QR; queda auditado con usuario, cliente, remito y bultos. No altera stock ni pedidos. |
| `operador` | Acceso completo al módulo Creador de Etiquetas | Puede crear e imprimir etiquetas manuales QR; queda auditado con usuario, cliente, remito y bultos. No altera stock ni permisos. |
| `picker` | Sin acceso | Opción oculta en UI y rechazada en dominio. |
| `despachador` | Sin acceso a creación (sí puede escanear el QR si el remito corresponde a un pedido) | Opción oculta en UI y rechazada en dominio. |
| `consulta` | Sin acceso (solo lectura) | Opción oculta en UI y rechazada en dominio. |

---

## 4. Requisitos Funcionales

- **RF-01 (Acceso por rol SoD):** El módulo **"Crear Etiqueta"** debe estar disponible en la interfaz (menú lateral, paleta de comandos `F2`/`Ctrl+K` y ayuda interactiva) exclusivamente para `administrador` y `operador`, y la capa de dominio debe validar explícitamente el rol rechazando a `master`, `picker`, `despachador` y `consulta`.
- **RF-02 (Datos de cliente con autocompletado y captura manual):** El formulario debe permitir buscar y seleccionar un cliente existente (precargando su nombre y dirección si la tiene) o escribir manualmente los datos de un cliente nuevo/ocasional, además de permitir precargar rápidamente datos si se busca un número de remito existente.
- **RF-03 (Número de remito, cantidad de bultos y descripción por caja):** El formulario debe exigir cliente, número de remito y cantidad de bultos (`1..100`, límite anti-DoS), generando dinámicamente un campo de descripción por cada caja (`Caja 1/N`, ..., `Caja N/N`) más un control rápido para copiar/aplicar una descripción común a todas las cajas.
- **RF-04 (Código QR grande, legible y compatible con el escáner):** Cada etiqueta generada debe renderizar un **código QR vectorizado de gran tamaño** (`>= 4.8 cm × 4.8 cm`, con zona silenciosa blanca amplia) codificando el formato estándar compatible con el escáner de despacho de StockAgent (`REMITO:<remito>|CLIENTE:<cliente>|BULTO:<i>/<N>|LOGISTICA:<log>|CONTENIDO:<resumen_compacto>`), acotando el resumen incrustado en el QR para conservar baja densidad de módulos y máxima legibilidad.
- **RF-05 (Maquetación clara en A4 y Térmica 100×150 mm):** El usuario puede elegir imprimir en **A4 (2 etiquetas grandes por hoja)** o **Térmica 100×150 mm (1 etiqueta por página de rollo)**, mostrando jerarquía tipográfica nítida: Cliente (y dirección si se informó), Remito, `CAJA i / N`, bloque visual destacado de contenido de la caja y QR grande.
- **RF-06 (Sanitización y límites de seguridad):** Todos los textos libres (cliente, dirección, remito, contenido de caja) deben sanitizarse contra caracteres de control, inyección HTML/XML (ReportLab) y excesos de longitud para impedir desbordamientos visuales o errores de renderizado.
- **RF-07 (Almacenamiento seguro, aislamiento Prod/QA y visualización protegida):** El PDF generado debe guardarse en la carpeta de rótulos del ambiente activo (Producción o QA Sandbox, nunca mezclados) y abrirse/descargarse a través del flujo protegido con token HMAC (`?dt=`) respetando la ACL documental de `rotulos_despacho`.
- **RF-08 (Trazabilidad forense):** Cada emisión de etiquetas manuales debe registrar un evento en la bitácora de auditoría indicando usuario, rol, cliente, remito, cantidad de bultos y formato elegido, sin modificar stock ni crear pedidos ficticios.

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: Creación exitosa de etiquetas multi-bulto con contenido y QR grande (`RF-01`, `RF-02`, `RF-03`, `RF-04`, `RF-05`, `RF-08`)
- **Dado (Given):** Un usuario con rol `operador` o `administrador` abre el módulo **Crear Etiqueta**.
- **Cuando (When):** Completa cliente (`DISTRIBUIDORA NORTE`), remito (`0001-00045678`), `3` bultos, ingresa el detalle de contenido de las cajas y genera el PDF.
- **Entonces (Then):**
  - Se genera un PDF válido en la carpeta de rótulos del ambiente activo con `3` etiquetas (`Caja 1/3`, `Caja 2/3`, `Caja 3/3`).
  - Cada etiqueta incluye los datos del cliente, el número de remito, el contenido correspondiente y un código QR grande (`>= 4.5 cm`).
  - Se registra el evento de auditoría y no se modifica el stock ni la tabla de pedidos.

### Escenario 2: Control de permisos SoD (`RF-01`)
- **Dado (Given):** Un usuario con rol `master`, `picker`, `despachador` o `consulta`.
- **Cuando (When):** Intenta acceder al módulo o invocar el generador de etiquetas manuales.
- **Entonces (Then):** El sistema oculta la opción en la interfaz y rechaza la operación en la capa de dominio con error de autorización, sin generar ningún archivo.

### Escenario 3: Validación de campos obligatorios y caracteres especiales (`RF-03`, `RF-06`)
- **Dado (Given):** Un operario deja vacío el cliente o el remito, o ingresa `0` bultos, o escribe símbolos `<script>&<b>` en la descripción del contenido.
- **Cuando (When):** Intenta generar las etiquetas.
- **Entonces (Then):** El sistema bloquea campos obligatorios faltantes o bultos inválidos con mensaje claro, y escapa/sanitiza cualquier carácter especial en la descripción sin romper la generación del PDF.

### Escenario 4: Aislamiento de ambientes Prod vs. QA (`RF-07`)
- **Dado (Given):** El sistema operando en ambiente `QA Sandbox`.
- **Cuando (When):** Un administrador genera una etiqueta manual.
- **Entonces (Then):** El PDF se guarda exclusivamente en la carpeta de rótulos de QA y nunca escribe en los directorios de Producción.

### Escenario 5: Contenido distinto por caja, botón "Aplicar a todas" y compatibilidad QR con escáner (`RF-03`, `RF-04`, `RF-05`)
- **Dado (Given):** Un operario configura `2` bultos con descripciones distintas (`Caja 1`: "12x Proteína Vainilla", `Caja 2`: "24x Creatina 300g") y genera en formato A4 o Térmica 100×150 mm.
- **Cuando (When):** El sistema construye el payload QR de cada caja y lo evalúa el parser del escáner de despacho.
- **Entonces (Then):** El parser extrae correctamente `remito`, `bulto_num` (`1` y `2`) y `total_bultos` (`2`), y cada etiqueta impresa muestra únicamente el contenido de su propia caja junto al QR grande (`>= 4.8 cm`).

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos / Stock:** Operación 100% no destructiva respecto del inventario y pedidos; solo genera PDF y registra auditoría.
- **Seguridad y Auditoría:** Validación SoD en dominio, escape XML/HTML en todos los textos antes de ReportLab, límite máximo de bultos por emisión (anti-DoS, ej. máx. 100 bultos) y registro en `logs_auditoria`.
- **Rendimiento / UX:** Generación instantánea del PDF (< 1 s para lotes habituales), interfaz adaptable a escritorio y móvil/tablet, con vista clara de bultos.
- **Documentación SOP:** **Sí.** Actualizar `README.md`, el Centro de Ayuda Interactiva y los manuales PDF de `Operador` y `Administrador`.

---

## 7. Casos Borde y Reglas de Negocio

- **Descripciones largas:** Si la descripción del contenido de una caja es extensa, debe ajustarse limpiamente con saltos de línea sin superponerse sobre el código QR ni salirse del margen de la etiqueta (truncando de forma segura el texto incrustado en el QR si hiciera falta para no degradar su legibilidad).
- **Cantidad elevada de bultos:** Limitar a un máximo seguro (ej. `100` bultos por emisión) para prevenir bloqueos de memoria/CPU.
- **Sin impresora térmica conectada:** Si el usuario elige formato térmico y no tiene impresión directa activada (o falla el spooler), el PDF se abre/descarga normalmente en el visor seguro del navegador.

---

## 8. Preguntas Abiertas y Supuestos

> Decisiones confirmadas por el usuario el `2026-12-08`:

- [x] **Descripción del contenido por caja:** Campos individuales por caja (`Caja 1/N`, `Caja 2/N`, ...) con botón rápido para copiar/aplicar una misma descripción común a todas las cajas.
- [x] **Formatos de impresión:** Ambos formatos disponibles al generar: **A4** (2 etiquetas grandes por hoja) y **Térmica 100×150 mm** (rollo continuo).
- [x] **Contenido codificado dentro del código QR:** Formato estándar compatible con el escáner de StockAgent (`REMITO:... | CLIENTE:... | BULTO:i/N | CONTENIDO:...`), manteniendo el texto en el QR compacto para asegurar módulos grandes y lectura inmediata.

---

## 9. Criterio de Definición de Hecho (DoD)

- [x] Todos los escenarios de aceptación verificados con pruebas automatizadas.
- [x] Cumplimiento validado contra `specs/constitution.md`.
- [x] Controles de CI en verde (`ruff`, `compileall`, `pytest`).
- [x] Documentación operativa (`README.md`, ayuda interactiva y manuales de rol) actualizada.

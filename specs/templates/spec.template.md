# Especificación Funcional: [NNN - Nombre de la Funcionalidad]

- **ID:** `NNN-<slug>`
- **Estado:** `Draft` *(Draft | Approved | Planned | In Progress | Implemented | Superseded)*
- **Autor:** `[Nombre]`
- **Fecha:** `YYYY-MM-DD`
- **Módulos / Superficies estimadas:** `[Backend / UI Flet / API v1 / PWA / Flutter Móvil / Documentación SOP]`

---

## 1. Resumen y Problema a Resolver

> Describir brevemente **qué** problema operativo o de negocio se resuelve y **por qué** es necesario.
> **Regla SDD:** Esta sección debe centrarse en el comportamiento esperado para usuarios y negocio, **sin** anticipar clases, tablas SQL ni detalles internos de implementación.

## 2. Alcance

### Incluido (In Scope)
- ...

### Excluido explícitamente (Out of Scope)
- ...

---

## 3. Actores, Roles y Segregación de Funciones (IAM / SoD)

Indicar qué roles pueden interactuar con esta funcionalidad y qué restricciones SoD aplican:

| Rol | Permiso en esta feature | Restricciones SoD / Auditoría |
| :--- | :--- | :--- |
| `master` | *(ej. Sin acceso operativo / Solo auditoría)* | |
| `administrador` | | |
| `operador` | | |
| `picker` | | |
| `despachador` | | |
| `consulta` | | |

---

## 4. Requisitos Funcionales

Numerar cada requisito con un identificador estable (`RF-01`, `RF-02`, ...) para trazarlo en `plan.md`, `tasks.md` y tests.

- **RF-01:** El sistema debe...
- **RF-02:** El sistema debe...

---

## 5. Escenarios y Criterios de Aceptación (Given / When / Then)

### Escenario 1: [Flujo principal exitoso] (`RF-01`)
- **Dado (Given):** ...
- **Cuando (When):** ...
- **Entonces (Then):** ...

### Escenario 2: [Control de permisos / SoD] (`RF-XX`)
- **Dado (Given):** Un usuario con rol `[rol no autorizado]`...
- **Cuando (When):** Intenta...
- **Entonces (Then):** El sistema rechaza la operación con mensaje claro y registra el intento si corresponde.

### Escenario 3: [Caso borde / Error / Concurrencia / Offline] (`RF-XX`)
- **Dado (Given):** ...
- **Cuando (When):** ...
- **Entonces (Then):** ...

---

## 6. Requisitos No Funcionales y Restricciones Operativas

- **Consistencia de datos / Stock:** *(ej. operación atómica, sin doble descuento/restitución, compatibilidad Prod y QA Sandbox)*
- **Seguridad y Auditoría:** *(ej. evento obligatorio en bitácora forense, protección de archivos/tokens, sanitización)*
- **Rendimiento / UX:** *(ej. respuesta < X ms, soporte móvil/responsive, feedback visual o sonoro, modo offline)*
- **Documentación SOP:** *(¿Requiere actualizar `README.md` o manuales PDF en `Documentacion/procedimientos/`? Sí / No)*

---

## 7. Casos Borde y Reglas de Negocio

- ...

---

## 8. Preguntas Abiertas y Supuestos

> Marcar cualquier punto sin resolver con `[NEEDS CLARIFICATION]`. No pasar a `Approved` ni a `plan.md` mientras existan elementos bloqueantes sin responder.

- [ ] `[NEEDS CLARIFICATION]` ...

---

## 9. Criterio de Definición de Hecho (DoD)

- [ ] Todos los escenarios de aceptación verificados con pruebas automatizadas.
- [ ] Cumplimiento validado contra `specs/constitution.md`.
- [ ] Controles de CI en verde (`ruff`, `pytest`, y `tsc` / `flutter analyze` si aplica).
- [ ] Documentación operativa actualizada (si aplica).

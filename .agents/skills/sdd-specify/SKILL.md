---
name: sdd-specify
description: >-
  Use this skill in Phase 1 of Spec-Driven Development when the user wants to define,
  propose, or specify a new feature or functional change in StockAgent before designing
  or coding. Creates or refines specs/features/NNN-<slug>/spec.md.
---

# SDD Fase 1 · Especificar (`sdd-specify`)

Crea una especificación funcional clara, verificable y libre de detalles de implementación en `specs/features/NNN-<slug>/spec.md`.

## Pasos

1. **Determinar el siguiente ID de feature:**
   - Revisar `specs/features/` para encontrar el último prefijo numérico `NNN` (empezando por `001` si no hay features previas).
   - Generar un `<slug>` breve en `kebab-case` (ej. `001-alertas-stock-critico`).
2. **Leer contexto mínimo necesario:**
   - Consultar [`specs/templates/spec.template.md`](../../../specs/templates/spec.template.md) y [`specs/constitution.md`](../../../specs/constitution.md) (solo para verificar matriz de roles SoD y restricciones de negocio relevantes).
   - Inspeccionar `README.md` si la feature extiende un módulo existente de StockAgent.
3. **Redactar `specs/features/NNN-<slug>/spec.md`:**
   - Usar la estructura completa de `spec.template.md`.
   - Enfocarse estrictamente en **qué** necesita el usuario y **por qué** — sin nombrar clases internas, tablas SQL ni endpoints concretos (eso pertenece a `plan.md`).
   - Completar explícitamente la tabla de **Roles e IAM / SoD** (`master`, `administrador`, `operador`, `picker`, `despachador`, `consulta`).
   - Numerar requisitos funcionales (`RF-01`, `RF-02`, ...) y redactar criterios de aceptación verificables en formato **Dado / Cuando / Entonces (Given / When / Then)**, cubriendo flujo principal, permisos SoD y casos borde.
   - Marcar cualquier vacío o ambigüedad con `[NEEDS CLARIFICATION]`.
4. **Actualizar el catálogo:**
   - Registrar la feature en [`specs/features/README.md`](../../../specs/features/README.md) con estado `Draft`.
5. **Cerrar la fase con el usuario:**
   - Si existen elementos `[NEEDS CLARIFICATION]`, preguntar al usuario para resolverlos antes de cambiar el estado a `Approved`.
   - No pasar a `sdd-plan` ni escribir código hasta que el usuario apruebe la especificación.

## Validación de la Fase

- `spec.md` existe en `specs/features/NNN-<slug>/spec.md`.
- No contiene detalles internos de implementación (SQL, nombres de funciones/clases privadas).
- Todos los roles SoD afectados están definidos.
- Cada `RF-XX` tiene al menos un escenario Given/When/Then verificable.
- `specs/features/README.md` está actualizado.

---
description: Reglas operativas del proceso Spec-Driven Development (SDD) en StockAgent.
---

# Regla de Flujo Spec-Driven Development (SDD)

## Separación estricta entre Especificación y Diseño

1. **`spec.md` describe QUÉ y POR QUÉ (nunca CÓMO):**
   - No incluir nombres de clases internas, consultas SQL ni detalles de implementación en `spec.md`.
   - Toda ambigüedad de negocio, permisos SoD o comportamiento de error debe marcarse como `[NEEDS CLARIFICATION]` y resolverse con el usuario antes de pasar a `plan.md`.
2. **`plan.md` describe CÓMO respetando `specs/constitution.md`:**
   - Debe incluir la lista de verificación contra los 6 principios de `specs/constitution.md`.
   - Si una decisión introduce un patrón nuevo transversal o requiere excepción a la constitución, crear primero un ADR en `specs/adrs/ADR-NNNN-<slug>.md`.
3. **`tasks.md` controla la ejecución:**
   - Cada tarea debe ser pequeña, atómica, trazada a uno o más `RF-XX` y acompañada de su verificación concreta.
   - No iniciar codificación de features nuevas sin `spec.md`, `plan.md` y `tasks.md` consistentes.

## Gestión de Cambios durante la Implementación

- Si durante `sdd-implement` cambia el **alcance o comportamiento funcional**, detenerse, actualizar `spec.md` (y `plan.md` / `tasks.md` si corresponde) y recién entonces continuar.
- Si cambia un detalle técnico menor sin afectar requisitos funcionales, registrarlo en la sección *Registro de Desviaciones* de `tasks.md`.

## Trazabilidad y Cierre

- Cada requisito `RF-XX` y cada escenario Given/When/Then de `spec.md` debe tener al menos una prueba automatizada que lo valide.
- Actualizar el índice [`specs/features/README.md`](../../specs/features/README.md) al crear o cambiar el estado de una feature (`Draft` -> `Approved` -> `Planned` -> `In Progress` -> `Implemented`).

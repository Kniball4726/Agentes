---
name: sdd-plan
description: >-
  Use this skill in Phase 2 of Spec-Driven Development after a feature spec.md is approved,
  to design the technical architecture, data migrations, API/Protocol contracts, security
  controls, and test strategy in specs/features/NNN-<slug>/plan.md validated against
  specs/constitution.md.
---

# SDD Fase 2 · Planificar (`sdd-plan`)

Traduce un `spec.md` aprobado en un diseño técnico concreto (`plan.md`) alineado con la arquitectura modular y la constitución de StockAgent.

## Precondiciones

- `specs/features/NNN-<slug>/spec.md` existe y **no** tiene `[NEEDS CLARIFICATION]` bloqueantes sin resolver.
- Si existen dudas funcionales abiertas, volver a `sdd-specify` y aclararlas con el usuario antes de diseñar.

## Pasos

1. **Leer insumos obligatorios:**
   - `specs/features/NNN-<slug>/spec.md`
   - [`specs/constitution.md`](../../../specs/constitution.md)
   - [`specs/templates/plan.template.md`](../../../specs/templates/plan.template.md)
   - Los módulos reales de `src/` (o `stockagent_mobile/` / `assets/`) que se verán afectados, para basar el plan en el código real y no en supuestos.
2. **Ejecutar el chequeo constitucional:**
   - Evaluar la solución propuesta contra los 6 principios de `specs/constitution.md` (SQLite WAL + `sqlite_connection` + `PRAGMA user_version`, IAM/SoD y secretos, composición pura sin ciclos, aislamiento Prod/QA, resiliencia offline/Flutter/PWA, pruebas y SOP).
   - Si la feature requiere una decisión arquitectónica transversal o una excepción justificada, crear un ADR en `specs/adrs/ADR-NNNN-<slug>.md` usando [`specs/templates/adr.template.md`](../../../specs/templates/adr.template.md) y registrarlo en `specs/adrs/README.md`.
3. **Redactar `specs/features/NNN-<slug>/plan.md`:**
   - Mapear explícitamente cada `RF-XX` de `spec.md` a capas, archivos concretos y contratos (`Protocol`, esquemas Pydantic, endpoints `/api/v1/`, eventos de auditoría, excepciones `StockAgentError`).
   - Especificar migraciones SQLite idempotentes (`PRAGMA user_version`) si cambia el esquema.
   - Si hay contratos complejos de API REST o payloads móviles, crear archivos dedicados en `specs/features/NNN-<slug>/contracts/`.
   - Definir la matriz de pruebas que cubre cada escenario Given/When/Then y los comandos de CI aplicables.
   - Documentar riesgos y plan de rollback.
4. **Actualizar estado y pedir revisión:**
   - Actualizar el estado de `spec.md` y [`specs/features/README.md`](../../../specs/features/README.md) cuando el plan quede listo para aprobación.
   - Presentar un resumen conciso del diseño al usuario antes de pasar a `sdd-tasks`.

## Validación de la Fase

- `plan.md` completa las 8 secciones de `plan.template.md`.
- Todos los puntos de la validación contra `specs/constitution.md` están evaluados explícitamente.
- Todos los `RF-XX` de `spec.md` tienen trazabilidad hacia archivos y tests.
- Ningún archivo de producción en `src/`, `assets/` o `stockagent_mobile/` fue modificado en esta fase.

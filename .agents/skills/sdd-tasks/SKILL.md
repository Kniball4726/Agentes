---
name: sdd-tasks
description: >-
  Use this skill in Phase 3 of Spec-Driven Development after plan.md is ready, to break down
  the technical plan into an ordered, atomic, testable implementation checklist in
  specs/features/NNN-<slug>/tasks.md.
---

# SDD Fase 3 · Desglosar Tareas (`sdd-tasks`)

Convierte `plan.md` en una lista ordenada de tareas atómicas y verificables (`tasks.md`) listas para ejecutar en `sdd-implement`.

## Precondiciones

- Existen `specs/features/NNN-<slug>/spec.md` y `specs/features/NNN-<slug>/plan.md` coherentes entre sí.

## Pasos

1. **Leer insumos:**
   - `specs/features/NNN-<slug>/spec.md`
   - `specs/features/NNN-<slug>/plan.md`
   - [`specs/templates/tasks.template.md`](../../../specs/templates/tasks.template.md)
2. **Descomponer el plan en tareas atómicas (`T-01`, `T-02`, ...):**
   - Agrupar por fases ordenadas según dependencias:
     - **Fase A:** Esquemas SQLite, migraciones, modelos, excepciones y `protocols.py`.
     - **Fase B:** Repositorios, servicios de dominio, controles SoD/seguridad, auditoría y API REST `/api/v1/`.
     - **Fase C:** Capa visual Flet (`src/ui/`), PWA (`assets/`) y/o Flutter (`stockagent_mobile/`).
     - **Fase D:** Pruebas automatizadas (unitarias, integración, SoD, casos borde y concurrencia).
     - **Fase E:** Documentación SOP (`README.md` / `Documentacion/procedimientos/` si aplica), puertas de CI y auditoría `sdd-verify`.
   - Cada tarea debe indicar:
     - ID (`T-XX`) y requisitos que cubre (`[RF-XX]`).
     - Archivo(s) exacto(s) a crear o modificar.
     - Criterio o comando de verificación concreto.
3. **Verificar cobertura completa:**
   - Confirmar que **100%** de los requisitos `RF-XX`, archivos listados en `plan.md` y escenarios Given/When/Then estén cubiertos por al menos una tarea.
4. **Guardar y actualizar catálogo:**
   - Escribir `specs/features/NNN-<slug>/tasks.md`.
   - Actualizar el estado de la feature a `Planned` en `spec.md` y [`specs/features/README.md`](../../../specs/features/README.md).

## Validación de la Fase

- `tasks.md` existe y todas las tareas están ordenadas por dependencias sin ciclos.
- Ninguna tarea es excesivamente grande ni ambigua (cada una corresponde a una unidad coherente de cambio).
- Incluye tareas explícitas para tests, puertas de CI (`ruff`, `compileall`, `pytest`, y `tsc`/`flutter` si aplica), documentación (si aplica) y `sdd-verify`.

---
name: sdd-implement
description: >-
  Use this skill in Phase 4 of Spec-Driven Development to execute the tasks in
  specs/features/NNN-<slug>/tasks.md step-by-step, writing code and tests while adhering
  to specs/constitution.md and running StockAgent CI checks.
---

# SDD Fase 4 · Implementar (`sdd-implement`)

Ejecuta `specs/features/NNN-<slug>/tasks.md` de forma ordenada, verificable y trazable contra la especificación.

## Precondiciones

- Existen `spec.md`, `plan.md` y `tasks.md` en `specs/features/NNN-<slug>/`.

## Pasos

1. **Cargar el contexto completo de la feature:**
   - Leer `spec.md`, `plan.md`, `tasks.md` y [`specs/constitution.md`](../../../specs/constitution.md).
   - Actualizar el estado de `spec.md`, `tasks.md` y `specs/features/README.md` a `In Progress`.
2. **Ejecutar tareas en orden (`T-01`, `T-02`, ...):**
   - Implementar una tarea (o un grupo estrictamente acoplado) respetando los invariantes de [`.agents/rules/stockagent-invariants.md`](../../rules/stockagent-invariants.md).
   - Ejecutar la verificación definida en esa tarea (tests dirigidos, `ruff`, etc.).
   - Marcar `[x]` en `tasks.md` **solo** cuando la verificación pase.
3. **Gestionar desviaciones con disciplina:**
   - Si aparece una necesidad que cambia el **comportamiento funcional**, detenerse, actualizar `spec.md` (y `plan.md`/`tasks.md`) con acuerdo del usuario antes de seguir.
   - Si es un ajuste técnico menor dentro del mismo alcance, documentarlo en *Registro de Desviaciones* de `tasks.md`.
4. **Pase obligatorio de refactorización modular (anti-monolito):**
   - Una vez que los tests de la feature pasan en verde, revisar todo el código nuevo y modificado para refactorizar aplicando **modularidad estricta (SRP y composición pura)**.
   - Evitar archivos o funciones monolíticas: extraer servicios, repositorios, validadores y helpers UI cohesivos (respetando `< 300` líneas en diálogos de `src/ui/dialogs/`), preservando contratos públicos, fachadas y compatibilidad con pruebas.
5. **Actualización documental y manuales por rol (si el cambio lo amerita):**
   - Evaluar si la feature modifica botones, flujos operativos, roles SoD, endpoints o arquitectura visible.
   - Si aplica, actualizar `README.md` (y `src/README.md` / `CHANGELOG.md` si corresponde), actualizar las fichas en `Documentacion/procedimientos/rol_<rol>.py` de los roles impactados, regenerar los `Documentacion/Manual_<Rol>.pdf` afectados y verificar `.\.venv\Scripts\python.exe -m compileall -q Documentacion`.
6. **Ejecutar las puertas de calidad completas de StockAgent:**
   - Python lint y sintaxis:
     - `.\.venv\Scripts\python.exe -m ruff check src tests`
     - `.\.venv\Scripts\python.exe -m compileall -q src tests`
   - Suite completa de pruebas Python:
     - `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`
   - Si se modificó `assets/`:
     - `npx --yes -p typescript tsc --noEmit -p tsconfig.json`
     - `npx --yes -p typescript tsc --noEmit -p tsconfig.sw.json`
   - Si se modificó `stockagent_mobile/`:
     - `flutter analyze --no-fatal-infos --no-fatal-warnings` y `flutter test`
7. **Pasar a auditoría final:**
   - Una vez que todas las tareas de implementación, refactorización modular, documentación/manuales y pruebas están en `[x]` y el CI local pasa sin fallos, invocar la verificación descrita en `sdd-verify`.

## Validación de la Fase

- Todas las tareas de código, pruebas y documentación en `tasks.md` están marcadas `[x]`.
- `ruff check src tests`, `compileall` y `pytest` pasan con 0 errores (más `tsc` / `flutter` si aplica).
- No se modificaron archivos reales en `data/` ni `Descuentos/`.

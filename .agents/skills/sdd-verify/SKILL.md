---
name: sdd-verify
description: >-
  Use this skill in Phase 5 of Spec-Driven Development after implementing a feature, to
  audit 1:1 compliance between spec.md, plan.md, tasks.md, code, automated tests,
  specs/constitution.md, and CI gates before marking the feature Implemented.
---

# SDD Fase 5 · Verificar Conformidad (`sdd-verify`)

Realiza una auditoría final objetiva de cumplimiento antes de cerrar una feature.

## Pasos

1. **Matriz de trazabilidad 1:1 (`spec.md` <-> Código <-> Tests):**
   - Leer `specs/features/NNN-<slug>/spec.md`, `plan.md` y `tasks.md`.
   - Para cada requisito `RF-XX` y cada escenario Given/When/Then:
     - Confirmar la implementación real en el código (no asumir).
     - Confirmar la existencia y ejecución exitosa de al menos un test automatizado específico.
2. **Auditoría contra `specs/constitution.md`:**
   - **SQLite:** Confirmar uso de `sqlite_connection` y migración idempotente (`tests/test_sqlite_closing.py` en verde).
   - **IAM / SoD y Seguridad:** Confirmar enforcement en backend/API, ausencia de secretos en texto plano, sanitización y registro en auditoría forense.
   - **Modularidad y anti-monolito:** Confirmar que se aplicó el pase de refactorización modular (archivos y funciones cohesivas bajo SRP/composición pura, sin código monolítico ni ciclos, y diálogos de `src/ui/dialogs/` `< 300` líneas).
   - **Aislamiento Prod/QA:** Confirmar que no existen rutas hardcodeadas a `data/` o `Descuentos/`.
   - **Documentación SOP y Manuales por Rol:** Si la feature impactó flujos visibles, botones, roles o contratos, confirmar que se actualizaron `README.md` (y `src/README.md` si aplica), las fichas afectadas en `Documentacion/procedimientos/rol_*.py` y que se regeneraron los `Documentacion/Manual_<Rol>.pdf` correspondientes (`compileall -q Documentacion` OK).
3. **Verificación de CI local:**
   - Confirmar ejecución limpia de `ruff check src tests`, `compileall`, `pytest`, y `tsc` / `flutter analyze` si se tocaron esas superficies.
   - Revisar `git status` y `git diff --stat` para asegurar que no quedaron archivos temporales ni cambios fuera de alcance.
4. **Emitir veredicto y cerrar estado:**
   - **Si hay brechas:** Reportar cada incumplimiento con archivo/requisito exacto, mantener el estado en `In Progress` y crear/reabrir las tareas faltantes en `tasks.md`.
   - **Si todo cumple 100%:** Marcar la tarea de verificación en `tasks.md` como `[x]`, actualizar `Estado: Implemented` en `spec.md`, `Estado: Completed` en `plan.md` y `tasks.md`, actualizar [`specs/features/README.md`](../../../specs/features/README.md), y registrar en [`MEMORY.md`](../../../MEMORY.md) únicamente los aprendizajes técnicos reutilizables o actualizar la sección *Contexto Activo*.

## Validación de la Fase

- Reporte claro con tabla de cumplimiento por `RF-XX`, resultados de CI y estado final de la feature.
- Ningún `[NEEDS CLARIFICATION]` ni tarea pendiente sin resolver en `specs/features/NNN-<slug>/`.

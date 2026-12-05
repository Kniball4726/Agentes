---
description: Reglas de desarrollo Spec-Driven Development (SDD) e invariantes técnicos para StockAgent.
---

# StockAgent · Guía para Agentes (Spec-Driven Development)

Este repositorio sigue **Spec-Driven Development (SDD)**. Antes de escribir código para cualquier funcionalidad nueva o cambio estructural, la especificación en `specs/` es la fuente de verdad.

## 1. Flujo SDD Obligatorio

Para cambios no triviales, seguir estrictamente las fases usando las skills de `.agents/skills/`:

1. **Especificar (`sdd-specify`)** -> Crear o actualizar `specs/features/NNN-<slug>/spec.md` (qué y por qué, roles SoD, requisitos `RF-XX`, criterios Given/When/Then). Resolver todos los `[NEEDS CLARIFICATION]` antes de avanzar.
2. **Planificar (`sdd-plan`)** -> Validar contra [`specs/constitution.md`](specs/constitution.md) y crear `specs/features/NNN-<slug>/plan.md` (+ `contracts/` o ADR en `specs/adrs/` si aplica).
3. **Desglosar (`sdd-tasks`)** -> Generar `specs/features/NNN-<slug>/tasks.md` con tareas atómicas trazadas a `RF-XX` y pruebas.
4. **Implementar (`sdd-implement`)** -> Ejecutar `tasks.md` en orden, escribiendo código y tests, aplicando refactorización modular anti-monolito, **actualizando `README.md` y los manuales por rol (`Documentacion/procedimientos/rol_*.py` + PDFs) si el cambio lo amerita**, y marcando cada tarea al verificarse.
5. **Verificar (`sdd-verify`)** -> Auditar cumplimiento 1:1 entre `spec.md`, código, tests, documentación (`README.md` y manuales por rol), puertas de CI y `specs/constitution.md`, y marcar la spec como `Implemented`.

> **Excepción para cambios triviales:** Typos, ajustes cosméticos menores o hotfixes aislados de una sola función que no alteran contratos, esquemas SQLite ni permisos IAM/SoD pueden implementarse directamente, manteniendo obligatorias las pruebas y el lint.

## 2. Constitución e Invariantes Clave de StockAgent

La referencia completa está en [`specs/constitution.md`](specs/constitution.md) y [`.agents/rules/stockagent-invariants.md`](.agents/rules/stockagent-invariants.md). Resumen de reglas críticas:

- **SQLite-First y cierre determinista:** Usar siempre `sqlite_connection` (`src/core/sqlite_utils.py`), WAL + `PRAGMA foreign_keys = ON`, y migraciones versionadas idempotentes vía `PRAGMA user_version` (`src/core/sqlite_migrations.py`).
- **IAM / Segregación de Funciones (SoD):** Respetar estrictamente los 6 roles (`master`, `administrador`, `operador`, `picker`, `despachador`, `consulta`). Validar permisos en backend/API, no solo en UI.
- **Seguridad por defecto:** HTTPS activo por defecto, Swagger deshabilitado por defecto, documentos protegidos con sesión/API Key/`?dt=`, secretos cifrados vía `src/secretos.py` (DPAPI/Fernet), sanitización anti-fórmulas/XSS/SSRF y límites anti-DoS en `src/parsers/safe_loader.py`.
- **Composición pura:** Mantener arquitectura modular acíclica (`Protocol`, `DelegadoAtributo`, `AppDependencies`) y excepciones tipadas de `src/core/exceptions.py`. No usar `try/except: pass` en backend/core/datos (`S110`/`S112`).
- **Aislamiento Prod vs. QA:** Resolver siempre rutas mediante `src/core/environment.py` y `src/paths.py`. Nunca mutar `data/` ni `Descuentos/` desde tests.
- **Cliente Móvil Flutter y PWA:** Comunicación exclusiva vía `/api/v1/` con HTTPS/TOFU, almacenamiento cifrado por usuario y colas FIFO offline.

## 3. Puertas de Calidad y Verificación (CI)

Antes de dar por finalizada cualquier implementación, ejecutar los comandos aplicables:

- **Lint y sintaxis Python:**
  - `.\.venv\Scripts\python.exe -m ruff check src tests`
  - `.\.venv\Scripts\python.exe -m compileall -q src tests`
- **Pruebas Python:**
  - `.\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`
- **PWA JS/TS (si se modificó `assets/`):**
  - `npx --yes -p typescript tsc --noEmit -p tsconfig.json`
  - `npx --yes -p typescript tsc --noEmit -p tsconfig.sw.json`
- **Flutter Móvil (si se modificó `stockagent_mobile/`):**
  - `flutter analyze --no-fatal-infos --no-fatal-warnings` y `flutter test` (desde `stockagent_mobile/`)

## 4. Referencias Rápidas

- Guía SDD: [`specs/README.md`](specs/README.md)
- Constitución técnica: [`specs/constitution.md`](specs/constitution.md)
- Plantillas: [`specs/templates/`](specs/templates/)
- Reglas detalladas: [`.agents/rules/sdd-workflow.md`](.agents/rules/sdd-workflow.md), [`.agents/rules/stockagent-invariants.md`](.agents/rules/stockagent-invariants.md)
- Arquitectura del código: [`src/README.md`](src/README.md) y [`stockagent_mobile/DESACOPLAMIENTO.md`](stockagent_mobile/DESACOPLAMIENTO.md)

## 5. Memoria Viva del Proyecto

Mantener [`MEMORY.md`](MEMORY.md) conciso (`< 150` líneas, sin secretos ni duplicación de `specs/constitution.md`). Actualizarlo cuando surjan trampas reales del código, aprendizajes reutilizables o cambios relevantes de estado entre sesiones.

@[Memoria del Proyecto](MEMORY.md)

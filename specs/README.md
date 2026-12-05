# Spec-Driven Development (SDD) · StockAgent

Este directorio contiene la **fuente de verdad funcional y arquitectónica** de **StockAgent**.
En Spec-Driven Development, toda funcionalidad nueva o cambio estructural comienza por una especificación clara y verificable antes de escribir código.

> **Guía visual interactiva:** Abrí [`mapa-mental-sdd.html`](./mapa-mental-sdd.html) en cualquier navegador (100% offline, con modo claro/oscuro, buscador y prompts copiables paso a paso).

---

## Flujo de Trabajo (4 Fases + Verificación)

```mermaid
flowchart LR
    A["1. Specify<br/>spec.md"] -->|Aprobación funcional| B["2. Plan<br/>plan.md + ADR"]
    B -->|Validación Constitución| C["3. Tasks<br/>tasks.md"]
    C --> D["4. Implement<br/>Código + Tests"]
    D --> E["5. Verify<br/>Auditoría 1:1 + CI"]
```

| Fase | Skill en Antigravity | Artefacto | Pregunta que responde |
| :--- | :--- | :--- | :--- |
| **1. Especificar** | `sdd-specify` | `specs/features/NNN-<slug>/spec.md` | **¿Qué** se construye y **por qué**? ¿Cómo se verifica? |
| **2. Planificar** | `sdd-plan` | `specs/features/NNN-<slug>/plan.md` (+ `contracts/` / ADR) | **¿Cómo** se diseña respetando `constitution.md`? |
| **3. Desglosar** | `sdd-tasks` | `specs/features/NNN-<slug>/tasks.md` | **¿En qué pasos atómicos** y ordenados se ejecuta? |
| **4. Implementar** | `sdd-implement` | Código en `src/` / `assets/` / `stockagent_mobile/` + `tests/` | Ejecución incremental tarea por tarea con pruebas. |
| **5. Verificar** | `sdd-verify` | Reporte de conformidad + estado `Implemented` | ¿Cumple 100% los criterios de aceptación, SoD y CI? |

---

## Estructura de Carpetas

```text
specs/
├── README.md                    # Esta guía
├── mapa-mental-sdd.html         # Mapa mental interactivo offline (abrir en navegador)
├── constitution.md              # Principios e invariantes no negociables de StockAgent
├── templates/                   # Plantillas oficiales para nuevos documentos
│   ├── spec.template.md         # Especificación funcional (agnóstica a implementación)
│   ├── plan.template.md         # Plan técnico y contratos
│   ├── tasks.template.md        # Lista atómica de tareas con trazabilidad
│   └── adr.template.md          # Registro de Decisión Arquitectónica (ADR)
├── adrs/                        # Decisiones arquitectónicas transversales (ADR-0001-...)
│   └── README.md
└── features/                    # Especificaciones por funcionalidad (NNN-nombre-corto/)
    └── README.md
```

---

## Convenciones

### Nomenclatura de Features
- Cada funcionalidad vive en `specs/features/NNN-<slug>/`, donde `NNN` es un correlativo de 3 dígitos (`001`, `002`, ...) y `<slug>` usa `kebab-case` en minúsculas (ej. `001-alertas-vencimiento-fefo`).
- Dentro de cada carpeta de feature:
  - `spec.md` *(obligatorio)* — Requisitos funcionales, roles SoD, escenarios Given/When/Then y criterios de aceptación.
  - `plan.md` *(obligatorio antes de codificar)* — Diseño técnico, impacto en SQLite/API/UI/Móvil, estrategia de pruebas y rollback.
  - `tasks.md` *(obligatorio antes de codificar)* — Checklist de implementación trazable a requisitos `RF-XX` y tests.
  - `contracts/` *(opcional)* — Contratos de API REST (`/api/v1/...`), esquemas JSON o migraciones SQL detalladas.

### Estados del Ciclo de Vida
Usar estos valores exactos en la cabecera de cada `spec.md`:
- `Draft` — En redacción o con preguntas abiertas (`[NEEDS CLARIFICATION]`).
- `Approved` — Alcance y criterios de aceptación aprobados; lista para planificar.
- `Planned` — `plan.md` y `tasks.md` completos y validados contra `constitution.md`.
- `In Progress` — Implementación activa siguiendo `tasks.md`.
- `Implemented` — Código, pruebas y CI verdes; verificación `sdd-verify` aprobada.
- `Superseded` / `Archived` — Reemplazada por otra especificación o descartada.

---

## ¿Cuándo es obligatoria una Spec completa?

- **Obligatoria:** nuevas features, cambios en esquemas SQLite (`PRAGMA user_version`), nuevos endpoints `/api/v1/`, modificaciones de roles o permisos IAM/SoD, cambios en flujos críticos de stock/despacho/cierre/FEFO/reservas, integraciones externas o cambios en la app móvil Flutter.
- **No obligatoria (cambio directo con test):** correcciones tipográficas, ajustes menores de estilo sin cambio de comportamiento o hotfixes puntuales de una sola función que no alteran contratos ni permisos (igualmente deben pasar `ruff` y `pytest`).

# Catálogo de Especificaciones de Features

Cada funcionalidad especificada bajo Spec-Driven Development vive en su propia carpeta numerada:

```text
specs/features/NNN-<slug>/
├── spec.md       # Especificación funcional (qué y por qué)
├── plan.md       # Plan técnico (cómo, validado contra constitution.md)
├── tasks.md      # Tareas atómicas trazables a RF-XX y tests
└── contracts/    # (Opcional) Contratos API, esquemas JSON o SQL
```

Para crear una nueva especificación, usá la skill **`sdd-specify`** o copiá las plantillas de [`../templates/`](../templates/).

## Índice de Features

| ID | Feature | Estado | Spec | Plan | Tasks |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `001` | Exportación Filtrada de Auditoría Forense | `Implemented` | [spec.md](./001-exportacion-auditoria-forense/spec.md) | [plan.md](./001-exportacion-auditoria-forense/plan.md) | [tasks.md](./001-exportacion-auditoria-forense/tasks.md) |
| `002` | Control Granular de Acceso por Rol (SoD) en Documentos | `Implemented` | [spec.md](./002-control-acceso-documentos-sod/spec.md) | [plan.md](./002-control-acceso-documentos-sod/plan.md) | [tasks.md](./002-control-acceso-documentos-sod/tasks.md) |
| `003` | Auditoría Forense Persistente de Denegaciones Documentales | `Implemented` | [spec.md](./003-auditoria-denegaciones-documentos/spec.md) | [plan.md](./003-auditoria-denegaciones-documentos/plan.md) | [tasks.md](./003-auditoria-denegaciones-documentos/tasks.md) |
| `004` | Ayuda Interactiva por Botón (Modo Inspector `?` + Centro de Ayuda) | `Implemented` | [spec.md](./004-ayuda-interactiva-por-boton/spec.md) | [plan.md](./004-ayuda-interactiva-por-boton/plan.md) | [tasks.md](./004-ayuda-interactiva-por-boton/tasks.md) |

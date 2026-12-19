# Architecture Decision Records (ADRs)

Este directorio registra las **decisiones arquitectónicas transversales** de StockAgent (o excepciones justificadas a `specs/constitution.md`).

## Convención
- Nombre de archivo: `ADR-NNNN-<slug>.md` (ej. `ADR-0001-estrategia-colas-offline.md`).
- Crear a partir de [`../templates/adr.template.md`](../templates/adr.template.md).

## Índice de ADRs

| ID | Título | Estado | Fecha | Spec relacionada |
| :--- | :--- | :--- | :--- | :--- |
| [ADR-0001](ADR-0001-rol-cadete-separado-y-geofence.md) | Separación de roles `cadete` y `despachador` (7° rol oficial) y geofencing auditado | `Accepted` | `2026-12-18` | [`029-rol-cadete-separado-y-geofence-entrega`](../features/029-rol-cadete-separado-y-geofence-entrega/spec.md) |
| [ADR-0002](ADR-0002-rol-logistica-delegacion-reparto.md) | Incorporación del 8° rol oficial `logistica` y delegación exclusiva de asignación de reparto | `Accepted` | `2026-12-18` | [`030-rol-logistica-asignacion-reparto`](../features/030-rol-logistica-asignacion-reparto/spec.md) |

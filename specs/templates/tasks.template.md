# Desglose de Tareas: [NNN - Nombre de la Funcionalidad]

- **Spec:** [`./spec.md`](./spec.md)
- **Plan:** [`./plan.md`](./plan.md)
- **Estado:** `Pending` *(Pending | In Progress | Completed)*

> **Regla de ejecución:** Completar las tareas en orden respetando dependencias. Marcar `[x]` únicamente cuando el código y su verificación asociada pasen sin errores.

---

## Fase A · Fundamentos, Esquema y Contratos

- [ ] **T-01** `[RF-XX]` *(Descripción concreta)* — Archivo(s): `src/...`
  - **Verificación:** `...`
- [ ] **T-02** `[RF-XX]` *(Migración SQLite / modelos / `protocols.py`)* — Archivo(s): `src/...`
  - **Verificación:** `...`

## Fase B · Lógica de Dominio, Seguridad y API

- [ ] **T-03** `[RF-XX]` *(Repositorios / servicios / reglas SoD y auditoría)* — Archivo(s): `src/...`
  - **Verificación:** `...`
- [ ] **T-04** `[RF-XX]` *(Endpoints `/api/v1/` y esquemas Pydantic, si aplica)* — Archivo(s): `src/api/...`
  - **Verificación:** `...`

## Fase C · Interfaz de Usuario (Flet / PWA / Flutter)

- [ ] **T-05** `[RF-XX]` *(Componentes UI / diálogos / app móvil)* — Archivo(s): `src/ui/...` / `stockagent_mobile/...`
  - **Verificación:** `...`

## Fase D · Pruebas Automatizadas

- [ ] **T-06** `[RF-01..RF-XX]` *(Tests unitarios, integración, SoD y casos borde)* — Archivo(s): `tests/test_...py`
  - **Verificación:** `.\.venv\Scripts\python.exe -m pytest tests/test_...py -v`

## Fase E · Refactorización Modular, Documentación y Cierre de Calidad

- [ ] **T-07** *(Refactorización modular anti-monolito: revisar código nuevo y modificado aplicando SRP/composición pura, extrayendo helpers cohesivos y manteniendo diálogos UI `< 300` líneas sin romper contratos)*
- [ ] **T-08** *(Si el cambio lo amerita: actualizar `README.md`, `src/README.md`, fichas en `Documentacion/procedimientos/rol_*.py` de los roles impactados y regenerar los `Documentacion/Manual_<Rol>.pdf` correspondientes; validar `compileall -q Documentacion`)*
- [ ] **T-09** *(Correr puertas de CI: `ruff`, `compileall`, suite completa `pytest`, y `tsc`/`flutter` si aplica)*
- [ ] **T-10** *(Ejecutar auditoría `sdd-verify` y actualizar estado de `spec.md` a `Implemented`)*

---

## Registro de Desviaciones o Notas de Implementación

> Registrar aquí cualquier ajuste menor respecto a `plan.md` descubierto durante la ejecución (si cambia el alcance funcional, actualizar primero `spec.md`).

- *(Sin desviaciones)*

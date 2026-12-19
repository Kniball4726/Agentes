# ADR-0002: Incorporación del 8° Rol Oficial `logistica` y Delegación Exclusiva de Asignación de Reparto (Opción B)

- **Estado:** `Accepted`
- **Fecha:** `2026-12-18`
- **Autores:** Equipo StockAgent
- **Spec relacionada:** [`../features/030-rol-logistica-asignacion-reparto/spec.md`](../features/030-rol-logistica-asignacion-reparto/spec.md)

---

## 1. Contexto

En [`ADR-0001`](ADR-0001-rol-cadete-separado-y-geofence.md) se formalizaron 7 roles oficiales separando `cadete` (reparto externo `Domicilio`/`Transporte`) de `despachador` (entregas en local), pero la asignación, reasignación y desasignación de repartos permaneció bajo `administrador`.

En operación real, delegar la coordinación diaria de cadetes y hojas de ruta no debe requerir otorgar privilegios de `administrador` (gestión IAM, backups, catálogo, ajustes de stock y reportes ejecutivos).

---

## 2. Decisión

1. **Incorporar `logistica` como 8° rol oficial de StockAgent** en `UserRole` (`src/auth/models.py`), migrando de forma idempotente el `CHECK` de `users` (`AUTH_SCHEMA_VERSION = 5`).
2. **Delegación exclusiva de asignación de reparto (SoD estricto · Opción B):**
   - `POST /api/v1/reparto/asignaciones` y `DELETE /api/v1/reparto/asignaciones/{pedido_id}` pasan a ser **exclusivos del rol `logistica`**.
   - `administrador` conserva acceso de **solo lectura** (`GET /api/v1/reparto/cadetes`, `GET /api/v1/reparto/asignaciones`, `GET /api/v1/reparto/ubicaciones`), la vista de supervisión en Flet (sin botones de mutación) y la configuración del depósito/radio geofence (`maps_config.json`).
   - Todo intento de `administrador` u otro rol por mutar asignaciones de reparto retorna `403` y registra `REPARTO_ACCESO_DENEGADO` en `logs_auditoria`.
3. **Capacidades acotadas de `logistica`:**
   - Consola principal Web/Flet de asignación de reparto (`dlg_asignacion_reparto.py` reutilizable en modo dashboard y diálogo).
   - Mapa de Clientes con GPS en vivo de cadetes (`puede_ver_cadetes = rol in ("administrador", "logistica")`) y permisos de edición de direcciones/coordenadas y geocodificación (`ROLES_ESCRITURA_MAPA = ("administrador", "operador", "logistica")`).
   - Consulta de Envíos sin entrega y registro de demoras logísticas (`registrar_demora_logistica`), Historial de Pedidos en solo lectura, avisos inmediatos en Chat Equipo (junto con `administrador`), `Manual_Logistica.pdf` y chatbot acotado.
   - Bloqueado en la App Móvil Flutter (`isBlockedFromMobileTerminal` incluye `master` y `logistica`).

---

## 3. Consecuencias

- Menor privilegio real: el coordinador de tráfico no accede a stock, remitos editables, backups, usuarios ni auditoría forense.
- Requiere migración automática `AUTH_SCHEMA_VERSION = 5` (cero migración adicional en `pedidos.sqlite3` ni `productos.sqlite3`) y actualización de pruebas de `028`/`029` para ejecutar mutaciones de asignación como `logistica` y verificar el `403` de `administrador`.

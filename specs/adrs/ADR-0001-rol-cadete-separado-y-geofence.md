# ADR-0001: Separación de Roles `cadete` y `despachador` (7° Rol Oficial) y Geofencing Auditado

- **Estado:** `Accepted`
- **Fecha:** `2026-12-18`
- **Autores:** Equipo StockAgent
- **Spec relacionada:** [`../features/029-rol-cadete-separado-y-geofence-entrega/spec.md`](../features/029-rol-cadete-separado-y-geofence-entrega/spec.md)

---

## 1. Contexto

El Principio II de [`specs/constitution.md`](../constitution.md) establecía originalmente 6 roles oficiales (`master`, `administrador`, `operador`, `picker`, `despachador`, `consulta`). En la Feature `028`, el módulo de reparto externo se apoyó temporalmente sobre el rol `despachador`.

En operación real de depósito y calle existen dos funciones estrictamente distintas:
1. **`despachador` (en local/muelle):** entrega y controla pedidos de canales locales (`Centro de distribución`, `Comisionista`, `Mabel`, `Canje`).
2. **`cadete` (en calle vía Tailscale HTTPS):** recibe únicamente pedidos de logística externa (`Domicilio` y `Transporte`) asignados por `administrador`, visualiza exclusivamente sus propias paradas y confirma entrega en destino con validación GPS (**geofencing**) o **excepción auditada**.

Mantener ambos flujos bajo el mismo rol violaba el principio de menor privilegio (SoD), ya que un repartidor externo podía ver/operar pedidos de local y viceversa.

---

## 2. Decisión

1. **Incorporar `cadete` como 7° rol oficial de StockAgent** en `UserRole` (`src/auth/models.py`), migrando de forma idempotente el constraint `CHECK` de `users` (`AUTH_SCHEMA_VERSION = 4`).
2. **Separación estricta por tipo de logística (`src/orders/models.py`):**
   - `LOGISTICAS_CADETE = ("Domicilio", "Transporte")`: exclusivas para asignación a `cadete` por parte de `administrador`; vedadas a `despachador` (HTTP `403` + auditoría).
   - `LOGISTICAS_LOCAL_DESPACHADOR = ("Centro de distribución", "Comisionista", "Mabel", "Canje")`: exclusivas para operación de `despachador` en local; rechazadas al asignar a `cadete`.
3. **Geofencing server-side + excepción auditada (`ORDERS_SCHEMA_VERSION = 14`):**
   - El radio de proximidad (`radio_entrega_metros`, defecto `200 m`, rango `50–1000 m`) se persiste en `maps_config.json` y se valida tanto en UI (Web HTTPS y App Móvil Flutter) como en backend (`src/orders/delivery_geofence.py`).
   - Las entregas fuera de radio, sin GPS o sin coordenadas del cliente exigen `forzar_excepcion=True` y `motivo_excepcion` (`>= 5` caracteres), persisten evidencia en `pedido_asignaciones_reparto` y disparan alerta destacada al `administrador` (campanita + Chat Equipo + auditoría).

---

## 3. Consecuencias

### Positivas
- Segregación de funciones (SoD) limpia entre muelle local y reparto externo por Tailscale.
- Aislamiento estricto por cadete: ningún cadete puede listar ni operar pedidos ajenos.
- Evidencia verificable de entregas en destino y control anti-bloqueo mediante excepción auditada.

### Costos / Trade-offs
- Requiere migración automática idempotente `AUTH_SCHEMA_VERSION = 4` y `ORDERS_SCHEMA_VERSION = 14`.
- Actualización coordinada de ACL documental (`Manual_Cadete.pdf`), chatbot, menú lateral, mapa web, App Móvil Flutter y tests que asumían 6 roles o asignaciones de reparto a `despachador`.

---

## 4. Validación Constitucional

- **Principio I (SQLite-First):** Migraciones versionadas e idempotentes vía `PRAGMA user_version` y `sqlite_connection`.
- **Principio II (IAM/SoD):** Enmienda aprobada explícitamente por este ADR para ampliar de 6 a 7 roles oficiales manteniendo `master` aislado de la operación.
- **Principio III (Modularidad):** Lógica de geofencing aislada en `src/orders/delivery_geofence.py` y capa web en `assets/js/clientes_mapa_geofence.js`.
- **Principio IV (Prod vs. QA):** Configuración `maps_config.json` y SQLite resueltos por ambiente sin contaminación entre Producción y QA.
- **Principio V (Móvil / Web):** Paridad entre Web HTTPS y Flutter con soporte offline FIFO que preserva coordenadas y motivo de excepción.

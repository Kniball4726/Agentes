# Contrato API REST v1 · Feature 028 (Reparto con Cadete)

Prefijo base: `/api/v1/reparto`  
Autenticación: Sesión Bearer (`Authorization: Bearer <token>`) o `X-Token` / `X-API-Key` sobre **HTTPS obligatorio**.  
Excepción acotada: `GET /api/v1/reparto/ubicaciones` admite también `X-Doc-Token` / `?dt=` válido para el recurso `mapa-clientes` **únicamente** cuando el rol del token sea `administrador`.

---

## 1. Endpoints para `administrador` (`require_exact_roles("administrador")`)

### `GET /api/v1/reparto/cadetes`
Lista cuentas activas con rol `despachador` y resumen de su carga actual.

**Respuesta `200 OK`:**
```json
{
  "cadetes": [
    {
      "username": "cadete_01",
      "active": true,
      "pendientes_aceptacion": 2,
      "en_reparto": 3,
      "entregados_hoy": 4,
      "gps_activo": true,
      "ultima_ubicacion_at": "2026-12-18 20:10:00"
    }
  ]
}
```

### `POST /api/v1/reparto/asignaciones`
Asigna (o reasigna antes de entrega) uno o varios pedidos precargados a un cadete `despachador` activo.

**Request:**
```json
{
  "cadete_username": "cadete_01",
  "pedido_ids": [101, 102, 103],
  "nota": "Zona Microcentro turno tarde"
}
```

**Validaciones:**
- `cadete_username` debe existir, estar activo y tener `role == "despachador"`.
- Cada `pedido_id` debe existir, no estar `anulado` y no estar `entregado`.
- Si estaba asignado a otro cadete en estado `pendiente_aceptacion` o `aceptado`, se reasigna atómicamente auditando `REPARTO_REASIGNADO`.

**Respuesta `200 OK`:**
```json
{
  "asignados": [101, 102],
  "reasignados": [103],
  "rechazados": [],
  "cadete_username": "cadete_01"
}
```

### `DELETE /api/v1/reparto/asignaciones/{pedido_id}`
Desasigna un pedido aún no entregado.

**Respuesta `200 OK`:**
```json
{
  "ok": true,
  "pedido_id": 103,
  "mensaje": "Pedido desasignado correctamente."
}
```
**Errores:** `404` si no tiene asignación activa; `409` si ya fue entregado.

### `GET /api/v1/reparto/asignaciones?cadete_username=&estado=&limit=200`
Lista asignaciones actuales filtrables por cadete y estado (`pendiente_aceptacion`, `aceptado`, `entregado`).

### `GET /api/v1/reparto/ubicaciones`
Devuelve la **última posición conocida** de los cadetes con reparto activo. Exclusivo de `administrador`.

**Respuesta `200 OK`:**
```json
{
  "umbral_desactualizado_seg": 180,
  "cadetes": [
    {
      "username": "cadete_01",
      "lat": -34.60372,
      "lng": -58.38159,
      "accuracy_m": 12.5,
      "reported_at": "2026-12-18 20:10:00",
      "pedidos_en_reparto": 3,
      "frescura": "en_vivo"
    }
  ]
}
```
Valores de `frescura`: `"en_vivo"` (antigüedad `<= umbral_desactualizado_seg`) o `"desactualizada"`.

---

## 2. Endpoints para `despachador` (`require_exact_roles("despachador")`)

> **Invariante SoD:** Todas las consultas y mutaciones filtran exclusivamente por `current_user["username"]`. Nunca aceptan `cadete_username` desde el payload del cliente.

### `GET /api/v1/reparto/mis-asignaciones`
Devuelve **únicamente** los pedidos asignados al cadete autenticado (`pendiente_aceptacion` y `aceptado`), datos del depósito y distancia Haversine estimada.

**Respuesta `200 OK`:**
```json
{
  "deposito": {
    "nombre": "Depósito Pasteur",
    "direccion": "Pasteur 731, Buenos Aires, Argentina",
    "lat": -34.60069,
    "lng": -58.40195
  },
  "gps_activo": true,
  "pendientes": [
    {
      "pedido_id": 101,
      "nota_pedido": "R-101",
      "cliente": "Distribuidora Norte",
      "direccion": "Av. Corrientes 1234, CABA",
      "bultos": 2,
      "estado_asignacion": "pendiente_aceptacion",
      "estado_despacho": "armado",
      "lat": -34.60372,
      "lng": -58.38159,
      "tiene_coordenadas": true,
      "distancia_km": 1.89,
      "asignado_at": "2026-12-18 19:50:00",
      "aceptado_at": ""
    }
  ],
  "en_reparto": []
}
```

### `POST /api/v1/reparto/aceptar-lote`
Acepta uno o varios pedidos asignados al cadete autenticado mediante sus IDs o códigos QR escaneados. Rate limit: `20 req/min/IP`.

**Request:**
```json
{
  "client_tx_id": "mob-cadete01-1734561000-a1b2c3",
  "codigos_o_remitos": ["REMITO:R-101|CLIENTE:Distribuidora Norte|BULTO:1/2", "R-102"],
  "pedido_ids": [],
  "accepted_at": "2026-12-18 20:00:15"
}
```

**Comportamiento:**
- Deduplica códigos/IDs que apunten al mismo pedido dentro del mismo lote.
- Rechaza (sin abortar los válidos) aquellos no asignados al cadete, anulados, ya entregados o inexistentes, reportándolos en `rechazados`.
- Los pedidos válidos en `pendiente_aceptacion` pasan atómicamente a `aceptado` (y avanzan `estado_despacho`/`estado_ciclo` a `despachado` si estaban en `armado`).
- Los pedidos asignados **no incluidos** permanecen en `pendiente_aceptacion`.
- Idempotente vía `client_tx_id` en `transacciones_procesadas`.

**Respuesta `200 OK`:**
```json
{
  "ok": true,
  "duplicado_idempotente": false,
  "aceptados": [101, 102],
  "ya_aceptados": [],
  "rechazados": [
    {
      "entrada": "R-999",
      "motivo": "El pedido no está asignado a tu cuenta."
    }
  ],
  "total_en_reparto": 2
}
```

### `POST /api/v1/reparto/pedidos/{pedido_id}/entregar`
Confirma de forma simple la entrega de un pedido aceptado por el cadete autenticado.

**Request:**
```json
{
  "client_tx_id": "mob-cadete01-1734562200-d4e5f6",
  "delivered_at": "2026-12-18 20:22:10"
}
```

**Validaciones:**
- `pedido_id` debe estar asignado al cadete autenticado (`403` + auditoría `REPARTO_ACCESO_DENEGADO` si pertenece a otro cadete).
- Debe estar en estado `aceptado` (`409` si ya fue entregado o sigue en `pendiente_aceptacion`).
- Idempotente vía `client_tx_id`.
- `delivered_at` (opcional, ISO o `YYYY-MM-DD HH:MM:SS`): si falta o es futuro/inválido (> +5 min), usa la hora local del servidor; si proviene de cola offline, preserva la hora real de cierre y señala `sincronizacion_tardia: true` cuando la diferencia supera 5 minutos.

**Efectos colaterales (post-commit SQLite):**
1. Notificación en la campanita de `administrador` (`notification_type="entrega_reparto"`).
2. Mensaje automático en Chat Equipo dirigido a cada `administrador` activo.
3. Si al cadete ya no le quedan pedidos en estado `aceptado`, marca `cadete_ubicaciones.activo = 0`.

**Respuesta `200 OK`:**
```json
{
  "ok": true,
  "duplicado_idempotente": false,
  "pedido_id": 101,
  "nota_pedido": "R-101",
  "entregado_at": "2026-12-18 20:22:10",
  "sincronizacion_tardia": false,
  "gps_detenido_auto": false,
  "notificaciones_admin": {
    "campanita": true,
    "chat_equipo": true
  }
}
```

### `POST /api/v1/reparto/ubicacion`
Reporta la posición GPS actual del cadete mientras tenga entregas activas. Rate limit: `30 req/min/IP`.

**Request:**
```json
{
  "lat": -34.60372,
  "lng": -58.38159,
  "accuracy_m": 14.0,
  "reported_at": "2026-12-18 20:10:00"
}
```

**Validaciones:**
- `lat` en `[-90, 90]`, `lng` en `[-180, 180]`, `accuracy_m >= 0`.
- Si el cadete tiene `0` pedidos en estado `aceptado`, responde `200 OK` con `{"activo": false, "motivo": "sin_repartos_activos"}` y **no** persiste nuevas coordenadas (corte automático por privacidad).

### `POST /api/v1/reparto/ubicacion/detener`
Detiene manualmente el reporte de ubicación (pausa del cadete o cierre de sesión).

**Respuesta `200 OK`:**
```json
{
  "ok": true,
  "activo": false
}
```

---

## 3. Códigos de Error y Auditoría

| HTTP | Condición | Evento en `logs_auditoria` |
| :--- | :--- | :--- |
| `401` | Sin sesión válida o token expirado | — |
| `403` | Rol no permitido o cadete operando pedido ajeno | `REPARTO_ACCESO_DENEGADO` |
| `404` | Pedido o cadete inexistente | — |
| `409` | Pedido anulado, ya entregado o no apto para asignación | — |
| `422` | Coordenadas fuera de rango o payload inválido | — |
| `429` | Exceso de frecuencia en `/ubicacion` o `/aceptar-lote` | — |

Eventos operativos auditados: `REPARTO_ASIGNADO`, `REPARTO_REASIGNADO`, `REPARTO_DESASIGNADO`, `REPARTO_ACEPTADO`, `REPARTO_ENTREGADO`.

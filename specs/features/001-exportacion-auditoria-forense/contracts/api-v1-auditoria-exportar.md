# Contrato API REST v1: Exportación de Auditoría Forense

- **Spec:** [`../spec.md`](../spec.md)
- **Plan:** [`../plan.md`](../plan.md)
- **Endpoint:** `GET /api/v1/auditoria/exportar`
- **Autorización:** `Bearer <token>` / `X-Auth-Token` / `X-API-Key` con rol **exclusivo `master`** (`require_roles("master")`).

---

## 1. Parámetros de Consulta (Query Parameters)

| Parámetro | Tipo | Requerido | Default | Reglas de validación |
| :--- | :--- | :--- | :--- | :--- |
| `formato` | `string` | No | `csv` | Valores válidos: `csv`, `json` (case-insensitive). Cualquier otro valor -> `400`. |
| `fecha_desde` | `string` | No | `None` | Formato estricto `YYYY-MM-DD` (hora local). Si existe `fecha_hasta`, debe cumplirse `fecha_desde <= fecha_hasta`. |
| `fecha_hasta` | `string` | No | `None` | Formato estricto `YYYY-MM-DD` (hora local). |
| `usuario` | `string` | No | `""` | Coincidencia parcial (`LIKE %usuario%`), recortado con `.strip()`. |
| `accion` | `string` | No | `""` | Coincidencia exacta con columna `accion`, recortado con `.strip()`. |
| `texto` | `string` | No | `""` | Coincidencia parcial en `usuario`, `accion` o `detalle`. |
| `limite` | `integer` | No | `1000` | Entero en rango `[1, 10000]`. Fuera de rango -> `400`/`422`. |

---

## 2. Respuestas Exitosas (`200 OK`)

### Cabeceras comunes obligatorias
- `Content-Disposition: attachment; filename="auditoria_forense_YYYYMMDD_HHMMSS.<csv|json>"`
- `Cache-Control: no-store`
- `X-Content-Type-Options: nosniff`
- `X-Audit-Total: <int>`
- `X-Audit-Truncated: <true|false>`
- `X-Audit-SHA256: <64-hex-chars>`

### Formato `csv` (`Content-Type: text/csv; charset=utf-8`)
- Codificación UTF-8 con BOM (`\ufeff`).
- Cabecera fija: `id,fecha_hora,usuario,accion,detalle`
- Todas las celdas de texto pasan por `sanitizar_celda_excel(...)` para neutralizar inyección de fórmulas (`=`, `+`, `-`, `@`, `\t`, `\r`).

### Formato `json` (`Content-Type: application/json; charset=utf-8`)
```json
{
  "metadata": {
    "generado_en": "2026-12-04T19:40:00",
    "exportado_por": "Auditoria",
    "ambiente": "production",
    "filtros": {
      "fecha_desde": "2026-12-01",
      "fecha_hasta": "2026-12-04",
      "usuario": "",
      "accion": "LOGIN",
      "texto": "",
      "limite": 1000
    },
    "total_registros": 2,
    "truncado": false,
    "sha256_eventos": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
  },
  "eventos": [
    {
      "id": 42,
      "fecha_hora": "2026-12-04 19:15:22",
      "usuario": "operario1",
      "accion": "LOGIN",
      "detalle": "Inicio de sesión exitoso"
    }
  ]
}
```

---

## 3. Respuestas de Error

| Código HTTP | Condición | Ejemplo de `detail` |
| :--- | :--- | :--- |
| `400 Bad Request` | Formato no soportado, fecha inválida o `fecha_desde > fecha_hasta` | `"Rango de fechas inválido: fecha_desde no puede ser posterior a fecha_hasta."` |
| `401 Unauthorized` | Sin token / API Key o sesión expirada | `"Se requiere token de autenticación..."` |
| `403 Forbidden` | Usuario autenticado con rol distinto de `master` (`administrador`, `operador`, `picker`, `despachador`, `consulta`) | `"Permisos insuficientes. Se requiere uno de los siguientes roles: master"` |
| `422 Unprocessable Entity` | `limite` no entero o fuera de límites de FastAPI/Query | Detalle estándar FastAPI |

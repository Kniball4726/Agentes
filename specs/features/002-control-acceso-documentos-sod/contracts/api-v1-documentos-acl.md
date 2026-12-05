# Contrato HTTP: Control Granular ACL (SoD) en Documentos e Informes

- **Spec:** [`../spec.md`](../spec.md)
- **Plan:** [`../plan.md`](../plan.md)
- **Endpoints alcanzados:**
  - `GET /api/v1/documentos/ver?p=<ruta>&descargar=<bool>` (y `/api/v1/documentos/visor`, `/api/v1/documentos/ver/{nombre_archivo}`, `/documentos/ver`, `/documentos/visor`, `/documentos/ver/{nombre_archivo}`)
  - `GET /documentacion/{nombre_archivo}` y `GET /docs/{nombre_archivo}`
  - `GET /descargas/informes/{nombre_archivo}`, `GET /descargas/informe/{nombre_archivo}`, `GET /api/v1/informes/descargar/{nombre_archivo}`

---

## 1. Reglas de Autorización (Enforced en Servidor)

1. **Autenticación previa:** `require_document_access` (Bearer token, `X-Auth-Token`, `X-API-Key` o token efímero `?dt=` sincronizado con rol vigente en SQLite). Sin credenciales válidas -> `401 Unauthorized`.
2. **Confinamiento de ambiente:**
   - Si `STOCKAGENT_ENV=production` -> rutas bajo `data_qa/` o `Descuentos_QA/` devuelven `403 Forbidden`.
   - Si `STOCKAGENT_ENV=qa` -> rutas bajo `data/` o `Descuentos/` devuelven `403 Forbidden`.
3. **Política SoD por categoría:**
   - `manual_master` -> solo `master`.
   - `manual_rol:<r>` -> `master`, `administrador` (para manuales operativos `administrador|operador|picker|despachador|consulta`) y el propio rol `<r>`.
   - `manual_general` -> todos los roles oficiales.
   - `documentacion_comercial` -> `master`, `administrador`.
   - `pedidos_archivos` -> `administrador`, `operador`, `despachador`, `consulta`.
   - `informes_operativos` -> `administrador`, `operador`, `picker`, `despachador`, `consulta`.
   - `rotulos_despacho` -> `administrador`, `operador`, `picker`, `despachador`.
   - `catalogo_maestro_excel` -> solo `administrador`.
   - `fabrica` -> `administrador`, `operador`, `picker`.
   - `stock_fisico` -> `administrador`, `operador`, `picker`.
   - `restringido` (incluye `auditoria_exports`) -> denegado (`403`) para todos los roles.

---

## 2. Cabeceras de Seguridad en Respuestas `200 OK`

- `Content-Disposition: inline|attachment; filename="..."; filename*=UTF-8''...`
- `Cache-Control: no-cache, no-store, must-revalidate`
- `X-Content-Type-Options: nosniff`

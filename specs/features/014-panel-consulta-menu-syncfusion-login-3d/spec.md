# Feature 014 · Panel Consulta 2×2 con ACL Fábrica, Rediseño de Menú Syncfusion y Login 3D

- **Estado:** `Implemented`
- **Fecha:** `2026-12-08`
- **Responsable:** Equipo StockAgent

## 1. Problema y Motivación

1. **Rol `consulta` subaprovechado y sin lectura de documentos de Fábrica:** El perfil `consulta` heredaba las 5 tarjetas genéricas del operador y no contaba con una vista ejecutiva clasificada ni autorización de lectura sobre documentos de `Fabrica/` (ingresos y pedidos sugeridos).
2. **Menú lateral/horizontal sin íconos visibles ni jerarquía funcional:** `sidebar.py` ocultaba los íconos de todos los ítems (`btn.icon = None`), el rol `administrador` acumulaba 8 botones rojos planos y tenía duplicado `"Historial de Pedidos"`, y faltaba agrupación funcional clara estilo Syncfusion Buttons (`Primary`, `ButtonGroup`, `Flat + Icon`, `Outline Danger`).
3. **Pantalla de Login estática:** La tarjeta Glassmorphism del login no aprovechaba un fondo 3D liviano de depósito/warehouse en el cliente Web LAN sin CDNs externos.

## 2. Roles e IAM / Segregación de Funciones (SoD)

| Rol | Permisos en esta Feature | Restricciones |
| :--- | :--- | :--- |
| `master` | Menú reorganizado con íconos semánticos y `ButtonGroup` (`Usuarios` \| `Auditoría`) | Sin acceso a documentos operativos |
| `administrador` | Menú clasificado por funciones sin duplicados ni saturación de botones rojos | Mantiene SoD en despacho solo lectura |
| `operador` | Menú funcional con `Primary` (`Cargar Pedido`, `Crear Etiqueta`) + `ButtonGroup` (`Entrada` \| `Salida`) | Sin acceso a gestión IAM |
| `picker` | Menú funcional de Picking/E-Commerce y Movimientos de Stock con íconos semánticos | Solo operaciones de depósito asignadas |
| `despachador` | Menú focalizado con `Primary` (`Despacho`) y herramientas | Sin edición de pedidos ni catálogo |
| `consulta` | **Dashboard 2×2 dedicado** (Pedidos Preparados, Pedidos de Fábrica, Mercado Libre y Mercado Full) con visor de ficha solo lectura y lectura ACL en `fabrica` | **100% solo lectura:** bloqueados `Productos.xlsx`, `Rotulos/`, `Manual_Master.pdf`, `StockFisico/` y auditoría forense |

## 3. Requisitos Funcionales

- **RF-01 (ACL SoD lectura `fabrica` para `consulta`):**
  - Habilitar `consulta` en `POLITICA_ROLES_DOCUMENTOS["fabrica"]` (`src/api/v1/documentos_acl.py`) para permitir la apertura segura de documentos de `Fabrica/` vía `/api/v1/documentos/ver` y rutas protegidas respetando aislamiento Prod vs. QA.
  - Mantener bloqueados para `consulta`: `catalogo_maestro_excel`, `rotulos_despacho`, `stock_fisico`, `manual_master` y `auditoria_exports`.
- **RF-02 (Dashboard 2×2 Dedicado de `consulta`):**
  - Reemplazar las tarjetas heredadas del operador en `consulta` por una vista dedicada con buscador global + filtro de fechas y 4 tarjetas clasificadas estilo Syncfusion: **Pedidos Preparados**, **Pedidos de Fábrica**, **Mercado Libre** y **Mercado Full**.
  - Cada ítem permite abrir una ficha modal 100% solo lectura (SKUs, cantidades, usuario, fecha, estado) y, cuando exista archivo asociado permitido, abrir el documento generado en el visor seguro.
- **RF-03 (Rediseño Modular del Menú estilo Syncfusion Buttons para los 6 Roles):**
  - Centralizar en `src/ui/components/sidebar_button_styles.py` los colores semánticos por categoría y constructores `Primary`, `ButtonGroup`, `Flat + Icon` y `Outline Danger`.
  - Mostrar íconos reales a la izquierda con color semántico en todos los botones del menú lateral vertical y barra horizontal (eliminando `btn.icon = None`).
  - Reorganizar `obtener_secciones_rol` y accesos rápidos para los 6 roles, eliminando duplicados (como `"Historial de Pedidos"` en `administrador`) y manteniendo paridad con la paleta `F2` y la Ayuda Interactiva `?`.
- **RF-04 (Fondo 3D Procedural de Depósito con Three.js en Login Web):**
  - Servir localmente desde `assets/js/` el runtime de Three.js (`three.min.js`) y la escena procedural `warehouse_login_bg.js` (pasillo de nave industrial con racks metálicos `InstancedMesh`, pallets/cajas, autoelevador/AGV autónomo con baliza ámbar, barrido láser rojo y cámara con parallax suave), adaptable automáticamente a tema claro y oscuro.
  - Cumplir estrictamente `_CSP_APP_WEB_LOCAL` (sin CDNs externos en LAN), activar solo durante el login vía puente `localStorage` (`__sa_login_bg_state`) y detener completamente el loop (`setAnimationLoop(null)`) al ingresar al dashboard; fallback limpio sin WebGL o con `prefers-reduced-motion`.

## 4. Criterios de Aceptación (Given / When / Then)

- **Escenario 1 (RF-01 · ACL `consulta` en `Fabrica/`):**
  - **Dado** un usuario autenticado con rol `consulta` en Producción
  - **Cuando** solicita `GET /api/v1/documentos/ver?p=Fabrica/Pedidos_Sugeridos/Pedido_Fabrica.xlsx`
  - **Entonces** recibe `200 OK` con `X-Content-Type-Options: nosniff`, mientras que `Productos.xlsx`, `Rotulos/` y `Manual_Master.pdf` siguen devolviendo `403 Forbidden`.
- **Escenario 2 (RF-02 · Dashboard 2×2 de `consulta`):**
  - **Dado** un usuario `consulta` que inicia sesión en StockAgent
  - **Cuando** se construye su dashboard principal
  - **Entonces** visualiza el buscador global, filtro de fechas y las 4 tarjetas (**Pedidos Preparados**, **Pedidos de Fábrica**, **Mercado Libre**, **Mercado Full**) con apertura de ficha solo lectura y documento asociado.
- **Escenario 3 (RF-03 · Menú Syncfusion con íconos y sin duplicados):**
  - **Dado** cualquiera de los 6 roles en menú lateral vertical o barra horizontal
  - **Cuando** se construyen las secciones y accesos rápidos
  - **Entonces** todos los ítems muestran ícono visible con color semántico, `administrador` no duplica `"Historial de Pedidos"`, y todos los botones tienen cobertura en Ayuda Interactiva `?`.
- **Escenario 4 (RF-04 · Fondo 3D local en Login):**
  - **Dado** el servidor web con CSP local estricta sin Internet
  - **Cuando** se renderiza la pantalla de Login en modo web claro u oscuro
  - **Entonces** `assets/index.html` carga únicamente scripts locales (`assets/js/`), activa la escena 3D con el tema correspondiente y detiene el render loop al entrar al dashboard.

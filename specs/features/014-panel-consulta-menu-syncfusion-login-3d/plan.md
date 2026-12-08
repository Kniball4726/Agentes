# Plan Técnico · Feature 014 · Panel Consulta 2×2, Menú Syncfusion y Login 3D

- **Estado:** `Completed`
- **Spec:** [spec.md](./spec.md)

## 1. Validación contra `specs/constitution.md`

- **IAM / SoD:** `POLITICA_ROLES_DOCUMENTOS["fabrica"]` suma `consulta` exclusivamente para lectura documental; se mantienen bloqueados `catalogo_maestro_excel`, `rotulos_despacho`, `stock_fisico`, `manual_master` y `auditoria_exports`.
- **Seguridad Web / CSP:** El fondo 3D Three.js se sirve 100% desde `assets/js/` sin CDNs externos, respetando `_CSP_APP_WEB_LOCAL`.
- **Modularidad (< 300 líneas por módulo/diálogo UI):**
  - `src/ui/components/sidebar_button_styles.py` (estilos Syncfusion Buttons e íconos semánticos).
  - `src/ui/components/consulta_data_loader.py` (recopilación y clasificación en 4 canales: Pedidos Preparados, Fábrica, Mercado Libre, Mercado Full).
  - `src/ui/components/consulta_dashboard.py` (panel 2×2 responsivo + buscador + filtro de fechas + ficha modal solo lectura).
  - `assets/js/three.min.js` + `assets/js/warehouse_login_bg.js` (escena 3D procedural de depósito adaptable a tema claro/oscuro).

## 2. Arquitectura y Módulos Impactados

1. **Rediseño de Menú Syncfusion (`RF-03`):**
   - `src/ui/components/sidebar_button_styles.py` (nuevo): Colores semánticos por categoría, botones `Primary`, `ButtonGroup`, `Flat + Icon` (ícono izquierdo con tinte semántico + chip contador) y `Outline Danger`.
   - `src/ui/components/sidebar_sections.py`: Clasificación por funciones para los 6 roles, eliminando duplicados en `administrador`, manteniendo compatibilidad con `verificar_pendientes_categoria` y `Ayuda Interactiva ?`.
   - `src/ui/components/sidebar.py`, `sidebar_quick_actions.py`, `sidebar_horizontal.py`: Íconos reales visibles en todos los ítems, `ButtonGroup` (`Entrada` | `Salida`, `Usuarios` | `Auditoría`) y jerarquía `Primary` sin saturación.
   - `src/ui/help/catalog_entries.py`: Garantizar cobertura de alias/fichas para cualquier etiqueta renombrada.
2. **Panel Dedicado de Consulta + ACL Fábrica (`RF-01`, `RF-02`):**
   - `src/api/v1/documentos_acl.py`: Agregar `"consulta"` a `POLITICA_ROLES_DOCUMENTOS["fabrica"]`.
   - `src/ui/components/consulta_data_loader.py` (nuevo): Lectura solo lectura desde `OrderStore` (`pedidos`, `planes_fabrica`, `planes_full`, `cierres_mercado`) + escaneo de archivos permitidos en `Fabrica/`, `Descuentos/` e `informes/`.
   - `src/ui/components/consulta_dashboard.py` (nuevo): Buscador + filtro de fechas + grilla 2×2 estilo Syncfusion Cards + modal de detalle solo lectura con botón seguro **Abrir documento**.
   - `src/ui/components/panels.py` + `src/flet_gui.py`: Renderizar el dashboard dedicado para `consulta` (ocultando las 5 tarjetas heredadas del operador) y refrescarlo al actualizar estado.
3. **Fondo 3D Procedural de Depósito con Three.js (`RF-04`):**
   - `assets/js/three.min.js`: Runtime local de Three.js (sin CDN).
   - `assets/js/warehouse_login_bg.js`: Escena procedural de pasillo industrial con `InstancedMesh` (racks 4 niveles, pallets, cajas, luminarias, AGV autónomo con baliza ámbar, escáner láser rojo, parallax suave y adaptación claro/oscuro).
   - `assets/index.html`: Montaje del `<canvas id="sa-warehouse-bg">` + puente `localStorage` (`__sa_login_bg_state`) con apagado total al iniciar sesión.
   - `src/ui/dialogs/auth_styles.py`, `auth_login.py` y `src/flet_gui.py`: Transparencia de capa exterior en web durante login, señal de tema claro/oscuro y apagado al construir el dashboard.

## 3. Estrategia de Pruebas

- `tests/test_documentos_acl_sod.py`: Validar lectura `200` de `consulta` en `Fabrica/` y `403` en categorías restringidas.
- `tests/test_consulta_dashboard.py` (nuevo): Validar clasificación en las 4 categorías, filtrado por texto/fecha, modo solo lectura y apertura de ficha/documento.
- `tests/test_sidebar_redesign.py` (nuevo) + `tests/test_ayuda_interactiva_botones.py` + `tests/test_flet_gui.py` + `tests/test_manual_labels.py`: Validar íconos visibles, ausencia de duplicados en los 6 roles, `ButtonGroup` y cobertura 100% de Ayuda Interactiva.
- `tests/test_login_warehouse_3d.py` (nuevo): Validar carga 100% local en `assets/index.html` (sin CDN), existencia de `assets/js/three.min.js` y `warehouse_login_bg.js`, puente `__sa_login_bg_state` y transparencia en login.

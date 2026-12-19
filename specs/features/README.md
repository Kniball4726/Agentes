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
| `005` | Mejora Integral del Flujo Conversacional del Chatbot Interno | `Implemented` | [spec.md](./005-mejora-flujo-chatbot/spec.md) | [plan.md](./005-mejora-flujo-chatbot/plan.md) | [tasks.md](./005-mejora-flujo-chatbot/tasks.md) |
| `006` | Blindaje Transaccional OMS, Máquina de Estados, Eventos Atómicos y Alertas SLA | `Implemented` | [spec.md](./006-blindaje-oms-maquina-estados-sla/spec.md) | [plan.md](./006-blindaje-oms-maquina-estados-sla/plan.md) | [tasks.md](./006-blindaje-oms-maquina-estados-sla/tasks.md) |
| `007` | Envíos Parciales (Split Shipments), Cancelación Parcial por Línea y Backorders FIFO | `Implemented` | [spec.md](./007-split-shipments-cancelacion-parcial-backorders/spec.md) | [plan.md](./007-split-shipments-cancelacion-parcial-backorders/plan.md) | [tasks.md](./007-split-shipments-cancelacion-parcial-backorders/tasks.md) |
| `008` | Backorder 1-Clic en Carga, Inspección RMA (Vendible/Cuarentena/Merma) y App Móvil OMS | `Implemented` | [spec.md](./008-backorder-1clic-rma-inspeccion-movil-oms/spec.md) | [plan.md](./008-backorder-1clic-rma-inspeccion-movil-oms/plan.md) | [tasks.md](./008-backorder-1clic-rma-inspeccion-movil-oms/tasks.md) |
| `009` | Alta Guiada de Productos Nuevos desde Remito de Pedido | `Implemented` | [spec.md](./009-alta-productos-nuevos-desde-remito/spec.md) | [plan.md](./009-alta-productos-nuevos-desde-remito/plan.md) | [tasks.md](./009-alta-productos-nuevos-desde-remito/tasks.md) |
| `010` | Módulo Creador de Etiquetas Manuales con Contenido por Caja y QR Grande | `Implemented` | [spec.md](./010-creador-etiquetas-manuales-qr/spec.md) | [plan.md](./010-creador-etiquetas-manuales-qr/plan.md) | [tasks.md](./010-creador-etiquetas-manuales-qr/tasks.md) |
| `011` | Blindaje Operativo OMS (FIFO Unificado, Picking Parcial y QR por Envío) | `Implemented` | [spec.md](./011-blindaje-operativo-oms/spec.md) | [plan.md](./011-blindaje-operativo-oms/plan.md) | [tasks.md](./011-blindaje-operativo-oms/tasks.md) |
| `012` | Inteligencia de SLA y Reposición a Fábrica con Backorders | `Implemented` | [spec.md](./012-inteligencia-sla-reposicion-backorders/spec.md) | [plan.md](./012-inteligencia-sla-reposicion-backorders/plan.md) | [tasks.md](./012-inteligencia-sla-reposicion-backorders/tasks.md) |
| `013` | Comunicación al Cliente en Hitos OMS y Webhooks de Ciclo de Vida | `Implemented` | [spec.md](./013-comunicacion-cliente-webhooks-oms/spec.md) | [plan.md](./013-comunicacion-cliente-webhooks-oms/plan.md) | [tasks.md](./013-comunicacion-cliente-webhooks-oms/tasks.md) |
| `014` | Panel Consulta 2×2 con ACL Fábrica, Rediseño de Menú Syncfusion y Login 3D | `Implemented` | [spec.md](./014-panel-consulta-menu-syncfusion-login-3d/spec.md) | [plan.md](./014-panel-consulta-menu-syncfusion-login-3d/plan.md) | [tasks.md](./014-panel-consulta-menu-syncfusion-login-3d/tasks.md) |
| `015` | Revisión y Ajuste del Pedido a Fábrica antes de Generar la Planilla | `Implemented` | [spec.md](./015-revision-pedido-fabrica-administrador/spec.md) | [plan.md](./015-revision-pedido-fabrica-administrador/plan.md) | [tasks.md](./015-revision-pedido-fabrica-administrador/tasks.md) |
| `016` | Alerta y Recordatorio de Envíos Despachados sin Confirmación de Entrega | `Implemented` | [spec.md](./016-alerta-envios-sin-entrega/spec.md) | [plan.md](./016-alerta-envios-sin-entrega/plan.md) | [tasks.md](./016-alerta-envios-sin-entrega/tasks.md) |
| `017` | ETA de Backorders Alimentada por el Pedido a Fábrica | `Planned` | [spec.md](./017-eta-backorders-desde-pedido-fabrica/spec.md) | [plan.md](./017-eta-backorders-desde-pedido-fabrica/plan.md) | [tasks.md](./017-eta-backorders-desde-pedido-fabrica/tasks.md) |
| `018` | Evidencia de Entrega (POD) y Discrepancias de Bultos | `Planned` | [spec.md](./018-evidencia-entrega-pod-discrepancias/spec.md) | [plan.md](./018-evidencia-entrega-pod-discrepancias/plan.md) | [tasks.md](./018-evidencia-entrega-pod-discrepancias/tasks.md) |
| `019` | Entrega Confiable de Webhooks (Outbox, Reintentos y Dead-Letter) | `Planned` | [spec.md](./019-outbox-webhooks-reintentos/spec.md) | [plan.md](./019-outbox-webhooks-reintentos/plan.md) | [tasks.md](./019-outbox-webhooks-reintentos/tasks.md) |
| `020` | Tablero de Salud del Ciclo OMS (KPIs y Tendencias) | `Planned` | [spec.md](./020-tablero-kpis-oms/spec.md) | [plan.md](./020-tablero-kpis-oms/plan.md) | [tasks.md](./020-tablero-kpis-oms/tasks.md) |
| `021` | Etiquetado por Remito con Trazabilidad de Lotes | `Completed` | [spec.md](./021-etiquetado-remito-trazabilidad/spec.md) | [plan.md](./021-etiquetado-remito-trazabilidad/plan.md) | [tasks.md](./021-etiquetado-remito-trazabilidad/tasks.md) |
| `022` | Barra Buscadora de Pedidos en el Panel Principal del Operador | `Implemented` | [spec.md](./022-buscador-pedidos-panel-operador/spec.md) | [plan.md](./022-buscador-pedidos-panel-operador/plan.md) | [tasks.md](./022-buscador-pedidos-panel-operador/tasks.md) |
| `023` | Selección de Productos y Ajuste de Cantidades a Descontar al Cargar un Remito | `Implemented` | [spec.md](./023-seleccion-productos-descuento-remito/spec.md) | [plan.md](./023-seleccion-productos-descuento-remito/plan.md) | [tasks.md](./023-seleccion-productos-descuento-remito/tasks.md) |
| `024` | Rediseño de StockAgent Móvil como Terminal Lector Operativo | `In Progress` | [spec.md](./024-movil-terminal-lector-operativo/spec.md) | [plan.md](./024-movil-terminal-lector-operativo/plan.md) | [tasks.md](./024-movil-terminal-lector-operativo/tasks.md) |
| `025` | Mapa Interactivo de Clientes con Geolocalización (OpenStreetMap / Leaflet) | `Implemented` | [spec.md](./025-mapa-clientes-geolocalizacion/spec.md) | [plan.md](./025-mapa-clientes-geolocalizacion/plan.md) | [tasks.md](./025-mapa-clientes-geolocalizacion/tasks.md) |
| `026` | Punto del Depósito (Pasteur 731), Distancias y Ruta por Calles en el Mapa de Clientes | `Implemented` | [spec.md](./026-punto-deposito-y-distancias-mapa/spec.md) | [plan.md](./026-punto-deposito-y-distancias-mapa/plan.md) | [tasks.md](./026-punto-deposito-y-distancias-mapa/tasks.md) |
| `027` | Blindaje de Seguridad, SoD, Concurrencia y Rendimiento en API y OMS | `Implemented` | [spec.md](./027-blindaje-seguridad-concurrencia-api/spec.md) | [plan.md](./027-blindaje-seguridad-concurrencia-api/plan.md) | [tasks.md](./027-blindaje-seguridad-concurrencia-api/tasks.md) |
| `028` | Asignación de Reparto a Cadete, Aceptación por Escaneo QR, Mapa de Paradas y Notificación de Entrega | `In Progress` | [spec.md](./028-reparto-cadete-qr-mapa-entrega/spec.md) | [plan.md](./028-reparto-cadete-qr-mapa-entrega/plan.md) | [tasks.md](./028-reparto-cadete-qr-mapa-entrega/tasks.md) |
| `029` | Rol Dedicado Cadete, Separación de Despachador en Local y Geofencing Auditado de Entrega | `Implemented` | [spec.md](./029-rol-cadete-separado-y-geofence-entrega/spec.md) | [plan.md](./029-rol-cadete-separado-y-geofence-entrega/plan.md) | [tasks.md](./029-rol-cadete-separado-y-geofence-entrega/tasks.md) |
| `030` | Rol Dedicado Logística y Delegación Exclusiva de Asignación de Reparto | `Implemented` | [spec.md](./030-rol-logistica-asignacion-reparto/spec.md) | [plan.md](./030-rol-logistica-asignacion-reparto/plan.md) | [tasks.md](./030-rol-logistica-asignacion-reparto/tasks.md) |

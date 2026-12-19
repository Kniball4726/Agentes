"""Esquema SQLite y migraciones idempotentes para el subsistema de pedidos y clientes."""

from __future__ import annotations

from pathlib import Path
import sqlite3

from ..core.sqlite_migrations import MigrationStep, aplicar_migraciones_sqlite

ORDERS_SCHEMA_VERSION = 14

_COLUMNAS_PEDIDO_COMPLETO = (
    "id, nota_pedido, numero_pedido, cliente, bultos, logistica, armador, "
    "tipo_archivo, nombre_archivo, agregado, articulos_descontados, "
    "resumen_items, created_at, estado, fecha_retiro, archivo_descuento, cierre_id"
)

_COLUMNAS_MIGRACION_DESPACHO = (
    ("numero_guia", "TEXT NOT NULL DEFAULT ''"),
    ("estado_despacho", "TEXT NOT NULL DEFAULT 'armado'"),
    ("despachado_at", "TEXT NOT NULL DEFAULT ''"),
    ("despachado_por", "TEXT NOT NULL DEFAULT ''"),
    ("entregado_at", "TEXT NOT NULL DEFAULT ''"),
    ("entregado_por", "TEXT NOT NULL DEFAULT ''"),
    ("canal", "TEXT NOT NULL DEFAULT ''"),
)


def _crear_tablas_base_pedidos(connection: sqlite3.Connection) -> None:
    """Crea tablas e índices base del dominio de pedidos, cierres y planes."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL COLLATE NOCASE UNIQUE,
            activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            codigo TEXT NOT NULL DEFAULT '',
            direccion TEXT NOT NULL DEFAULT ''
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS pedidos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nota_pedido TEXT NOT NULL COLLATE NOCASE UNIQUE,
            numero_pedido TEXT NOT NULL DEFAULT '',
            cliente TEXT NOT NULL,
            bultos INTEGER NOT NULL DEFAULT 1 CHECK (bultos >= 1),
            logistica TEXT NOT NULL CHECK (
                logistica IN (
                    'Domicilio',
                    'Centro de distribución',
                    'Transporte',
                    'Comisionista',
                    'Mabel',
                    'Canje'
                )
            ),
            armador TEXT NOT NULL,
            tipo_archivo TEXT NOT NULL CHECK (tipo_archivo IN ('pdf', 'excel', 'docx')),
            nombre_archivo TEXT NOT NULL,
            agregado INTEGER NOT NULL DEFAULT 0 CHECK (agregado IN (0, 1)),
            articulos_descontados INTEGER NOT NULL DEFAULT 0,
            resumen_items TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            estado TEXT NOT NULL DEFAULT 'descontado' CHECK (estado IN ('descontado', 'anulado')),
            fecha_retiro TEXT NOT NULL DEFAULT '',
            archivo_descuento TEXT NOT NULL DEFAULT '',
            cierre_id INTEGER DEFAULT NULL,
            archivo_hash TEXT NOT NULL DEFAULT '',
            numero_guia TEXT NOT NULL DEFAULT '',
            items_sin_coincidencia TEXT NOT NULL DEFAULT '[]'
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS cierres_jornada (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT NOT NULL,
            cantidad_pedidos INTEGER NOT NULL,
            articulos_totales INTEGER NOT NULL,
            resumen_pedidos TEXT NOT NULL,
            archivo_pdf TEXT NOT NULL DEFAULT '',
            archivo_excel TEXT NOT NULL DEFAULT '',
            archivo_hoja_ruta TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS cierres_mercado (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT NOT NULL,
            tipo_mercado TEXT NOT NULL DEFAULT 'TODOS',
            cantidad_pedidos INTEGER NOT NULL,
            articulos_totales INTEGER NOT NULL,
            resumen_pedidos TEXT NOT NULL,
            archivo_pdf TEXT NOT NULL DEFAULT '',
            archivo_excel TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS planes_mercado_full (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_envio TEXT NOT NULL,
            archivo_excel TEXT NOT NULL,
            creado_por TEXT NOT NULL,
            estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'en_proceso', 'completado', 'cancelado')),
            articulos_totales INTEGER NOT NULL DEFAULT 0,
            articulos_pickeados INTEGER NOT NULL DEFAULT 0,
            articulos_descontados INTEGER NOT NULL DEFAULT 0,
            porcentaje REAL NOT NULL DEFAULT 0.0,
            picker_asignado TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS plan_mercado_full_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id INTEGER NOT NULL REFERENCES planes_mercado_full(id) ON DELETE CASCADE,
            codigo TEXT NOT NULL,
            descripcion TEXT NOT NULL DEFAULT '',
            cantidad_solicitada INTEGER NOT NULL,
            cantidad_pickeada INTEGER NOT NULL DEFAULT 0,
            cantidad_descontada INTEGER NOT NULL DEFAULT 0,
            completado INTEGER NOT NULL DEFAULT 0 CHECK (completado IN (0, 1))
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS planes_ingreso_fabrica (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_remito TEXT NOT NULL,
            archivo_remito TEXT NOT NULL,
            creado_por TEXT NOT NULL,
            estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'en_proceso', 'completado', 'cancelado')),
            articulos_esperados INTEGER NOT NULL DEFAULT 0,
            articulos_controlados INTEGER NOT NULL DEFAULT 0,
            articulos_ingresados INTEGER NOT NULL DEFAULT 0,
            porcentaje REAL NOT NULL DEFAULT 0.0,
            picker_asignado TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS plan_ingreso_fabrica_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id INTEGER NOT NULL REFERENCES planes_ingreso_fabrica(id) ON DELETE CASCADE,
            codigo TEXT NOT NULL,
            descripcion TEXT NOT NULL DEFAULT '',
            cantidad_esperada INTEGER NOT NULL,
            cantidad_controlada INTEGER NOT NULL DEFAULT 0,
            cantidad_ingresada INTEGER NOT NULL DEFAULT 0,
            completado INTEGER NOT NULL DEFAULT 0 CHECK (completado IN (0, 1))
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS cierres_parciales_fabrica (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id INTEGER NOT NULL REFERENCES planes_ingreso_fabrica(id) ON DELETE CASCADE,
            tipo TEXT NOT NULL DEFAULT 'parcial',
            picker TEXT NOT NULL,
            articulos_ingresados INTEGER NOT NULL DEFAULT 0,
            detalle_items TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS cierres_parciales_full (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id INTEGER NOT NULL REFERENCES planes_mercado_full(id) ON DELETE CASCADE,
            tipo TEXT NOT NULL DEFAULT 'parcial',
            picker TEXT NOT NULL DEFAULT '',
            articulos_descontados INTEGER NOT NULL DEFAULT 0,
            detalle_items TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS pedido_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
            codigo TEXT NOT NULL,
            descripcion TEXT NOT NULL,
            cantidad INTEGER NOT NULL
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS logs_auditoria (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT NOT NULL,
            accion TEXT NOT NULL,
            detalle TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS mensajes_chat (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            emisor TEXT NOT NULL,
            destinatario TEXT NOT NULL DEFAULT 'Todos',
            mensaje TEXT NOT NULL,
            leido INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS mensajes_chat_leidos (
            mensaje_id INTEGER NOT NULL REFERENCES mensajes_chat(id) ON DELETE CASCADE,
            usuario TEXT NOT NULL COLLATE NOCASE,
            leido_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (mensaje_id, usuario)
        )
        """
    )
    for ddl in (
        "CREATE INDEX IF NOT EXISTS idx_mensajes_destinatario ON mensajes_chat(destinatario, leido)",
        "CREATE INDEX IF NOT EXISTS idx_mensajes_chat_leidos_usuario ON mensajes_chat_leidos(usuario)",
        "CREATE INDEX IF NOT EXISTS idx_pedidos_estado ON pedidos(estado)",
        "CREATE INDEX IF NOT EXISTS idx_pedidos_cliente ON pedidos(cliente)",
        "CREATE INDEX IF NOT EXISTS idx_pedidos_fecha ON pedidos(created_at)",
    ):
        connection.execute(ddl)


def _migrar_esquemas_y_columnas_pedidos(connection: sqlite3.Connection) -> None:
    """Aplica migraciones de columnas incrementales y restricción CHECK de docx."""
    cols_clientes = {r["name"] for r in connection.execute("PRAGMA table_info(clientes)").fetchall()}
    if "codigo" not in cols_clientes:
        connection.execute("ALTER TABLE clientes ADD COLUMN codigo TEXT NOT NULL DEFAULT ''")
    if "direccion" not in cols_clientes:
        connection.execute("ALTER TABLE clientes ADD COLUMN direccion TEXT NOT NULL DEFAULT ''")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_clientes_codigo ON clientes(codigo)")

    cols_cierres = {r["name"] for r in connection.execute("PRAGMA table_info(cierres_jornada)").fetchall()}
    if "archivo_hoja_ruta" not in cols_cierres:
        connection.execute("ALTER TABLE cierres_jornada ADD COLUMN archivo_hoja_ruta TEXT NOT NULL DEFAULT ''")

    cols_plan_fabrica = {r["name"] for r in connection.execute("PRAGMA table_info(plan_ingreso_fabrica_items)").fetchall()}
    if "cantidad_ingresada" not in cols_plan_fabrica:
        connection.execute("ALTER TABLE plan_ingreso_fabrica_items ADD COLUMN cantidad_ingresada INTEGER NOT NULL DEFAULT 0")

    cols_planes_fabrica = {r["name"] for r in connection.execute("PRAGMA table_info(planes_ingreso_fabrica)").fetchall()}
    if "articulos_ingresados" not in cols_planes_fabrica:
        connection.execute("ALTER TABLE planes_ingreso_fabrica ADD COLUMN articulos_ingresados INTEGER NOT NULL DEFAULT 0")

    _migrar_constraint_docx(connection)
    _migrar_columnas_pedidos(connection)
    _migrar_columnas_full(connection)


def _crear_tablas_concurrencia_y_bultos(connection: sqlite3.Connection) -> None:
    """Crea índices extendidos y tablas de bloqueos, idempotencia y bultos escaneados."""
    for ddl in (
        "CREATE INDEX IF NOT EXISTS idx_pedidos_cierre ON pedidos(cierre_id)",
        "CREATE INDEX IF NOT EXISTS idx_pedidos_estado_despacho ON pedidos(estado_despacho)",
        "CREATE INDEX IF NOT EXISTS idx_pedidos_turno ON pedidos(estado, cierre_id, id DESC)",
        "CREATE INDEX IF NOT EXISTS idx_pedidos_cierre_mercado ON pedidos(cierre_mercado_id)",
        "CREATE INDEX IF NOT EXISTS idx_pedido_items_pedido_id ON pedido_items(pedido_id)",
        "CREATE INDEX IF NOT EXISTS idx_pedidos_archivo_hash ON pedidos(archivo_hash)",
        "CREATE INDEX IF NOT EXISTS idx_planes_full_estado ON planes_mercado_full(estado)",
        "CREATE INDEX IF NOT EXISTS idx_plan_items_plan_id ON plan_mercado_full_items(plan_id)",
        "CREATE INDEX IF NOT EXISTS idx_plan_items_codigo ON plan_mercado_full_items(plan_id, codigo)",
        "CREATE INDEX IF NOT EXISTS idx_cierres_full_plan ON cierres_parciales_full(plan_id)",
        "CREATE INDEX IF NOT EXISTS idx_planes_fabrica_estado ON planes_ingreso_fabrica(estado)",
        "CREATE INDEX IF NOT EXISTS idx_plan_fabrica_items_plan_id ON plan_ingreso_fabrica_items(plan_id)",
        "CREATE INDEX IF NOT EXISTS idx_plan_fabrica_items_codigo ON plan_ingreso_fabrica_items(plan_id, codigo)",
        "CREATE INDEX IF NOT EXISTS idx_cierres_fabrica_plan ON cierres_parciales_fabrica(plan_id)",
        "CREATE INDEX IF NOT EXISTS idx_pedidos_canal ON pedidos(canal)",
    ):
        connection.execute(ddl)

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS pedidos_bloqueos (
            pedido_id INTEGER PRIMARY KEY,
            usuario TEXT NOT NULL,
            bloqueado_at TEXT NOT NULL
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS transacciones_procesadas (
            tx_id TEXT PRIMARY KEY,
            accion TEXT NOT NULL,
            detalle TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS despacho_bultos_escaneados (
            pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
            bulto_num INTEGER NOT NULL CHECK (bulto_num >= 1),
            total_bultos INTEGER NOT NULL CHECK (total_bultos >= 1),
            escaneado_por TEXT NOT NULL DEFAULT '',
            escaneado_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (pedido_id, bulto_num)
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_despacho_bultos_pedido ON despacho_bultos_escaneados(pedido_id)"
    )


def _crear_indices_optimizados_v4(connection: sqlite3.Connection) -> None:
    """Crea índices compuestos, de expresión y parciales para optimizar consultas frecuentes."""
    for ddl in (
        # Optimización de despacho y vistas operativas
        "CREATE INDEX IF NOT EXISTS idx_pedidos_despacho_compuesto ON pedidos(estado, estado_despacho, id DESC)",
        "CREATE INDEX IF NOT EXISTS idx_pedidos_despacho_fecha ON pedidos(estado, estado_despacho, despachado_at DESC, id DESC)",
        "CREATE INDEX IF NOT EXISTS idx_pedidos_despacho_expr ON pedidos(estado, LOWER(COALESCE(estado_despacho, 'armado')), id DESC)",
        "CREATE INDEX IF NOT EXISTS idx_pedidos_armador ON pedidos(armador, created_at DESC)",
        # Índice parcial para cierres de jornada pendientes
        "CREATE INDEX IF NOT EXISTS idx_pedidos_pendientes_cierre ON pedidos(id ASC) WHERE cierre_id IS NULL AND estado = 'descontado'",
        # Logs de auditoría forense
        "CREATE INDEX IF NOT EXISTS idx_logs_auditoria_accion ON logs_auditoria(accion, id DESC)",
        "CREATE INDEX IF NOT EXISTS idx_logs_auditoria_usuario ON logs_auditoria(usuario, id DESC)",
        "CREATE INDEX IF NOT EXISTS idx_logs_auditoria_created ON logs_auditoria(created_at DESC)",
        # Historial de cierres de jornada y cierres de mercado
        "CREATE INDEX IF NOT EXISTS idx_cierres_jornada_created ON cierres_jornada(created_at DESC)",
        "CREATE INDEX IF NOT EXISTS idx_cierres_jornada_usuario ON cierres_jornada(usuario, id DESC)",
        "CREATE INDEX IF NOT EXISTS idx_cierres_mercado_created ON cierres_mercado(created_at DESC)",
    ):
        connection.execute(ddl)


def _crear_tabla_analitica_chatbot_v5(connection: sqlite3.Connection) -> None:
    """Crea tabla e índices idempotentes para la analítica conversacional del chatbot."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS chat_bot_eventos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT NOT NULL DEFAULT '',
            rol TEXT NOT NULL,
            intencion TEXT NOT NULL,
            confianza REAL NOT NULL DEFAULT 0.0,
            resultado TEXT NOT NULL,
            turnos INTEGER NOT NULL DEFAULT 1,
            latencia_ms INTEGER NOT NULL DEFAULT 0,
            feedback TEXT NOT NULL DEFAULT '' CHECK (feedback IN ('', 'util', 'no_util')),
            consulta_muestra TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    for ddl in (
        "CREATE INDEX IF NOT EXISTS idx_chat_bot_eventos_created ON chat_bot_eventos(created_at DESC)",
        "CREATE INDEX IF NOT EXISTS idx_chat_bot_eventos_rol_resultado ON chat_bot_eventos(rol, resultado)",
        "CREATE INDEX IF NOT EXISTS idx_chat_bot_eventos_intencion ON chat_bot_eventos(intencion, resultado)",
    ):
        connection.execute(ddl)


def _crear_esquema_oms_v6(connection: sqlite3.Connection) -> None:
    """Agrega columna `estado_ciclo`, tabla `pedido_eventos`, `tx_compensaciones_pendientes` e índices SLA."""
    cols_pedidos = {r["name"] for r in connection.execute("PRAGMA table_info(pedidos)").fetchall()}
    if "estado_ciclo" not in cols_pedidos:
        connection.execute("ALTER TABLE pedidos ADD COLUMN estado_ciclo TEXT NOT NULL DEFAULT ''")
    connection.execute(
        """
        UPDATE pedidos
        SET estado_ciclo = CASE
            WHEN LOWER(COALESCE(estado, '')) = 'anulado' THEN 'anulado'
            ELSE LOWER(COALESCE(NULLIF(estado_despacho, ''), 'armado'))
        END
        WHERE COALESCE(estado_ciclo, '') = ''
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS pedido_eventos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
            nota_pedido TEXT NOT NULL DEFAULT '',
            tipo_evento TEXT NOT NULL,
            estado_anterior TEXT NOT NULL DEFAULT '',
            estado_nuevo TEXT NOT NULL,
            usuario TEXT NOT NULL DEFAULT 'Sistema',
            rol TEXT NOT NULL DEFAULT '',
            motivo TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS tx_compensaciones_pendientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tx_id TEXT NOT NULL DEFAULT '',
            tipo_operacion TEXT NOT NULL,
            nota_pedido TEXT NOT NULL DEFAULT '',
            items_json TEXT NOT NULL DEFAULT '{}',
            error_detalle TEXT NOT NULL DEFAULT '',
            usuario TEXT NOT NULL DEFAULT 'Sistema',
            estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente', 'resuelta')),
            resuelto_por TEXT NOT NULL DEFAULT '',
            nota_resolucion TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            resolved_at TEXT NOT NULL DEFAULT ''
        )
        """
    )
    for ddl in (
        "CREATE INDEX IF NOT EXISTS idx_pedido_eventos_pedido ON pedido_eventos(pedido_id, id ASC)",
        "CREATE INDEX IF NOT EXISTS idx_pedidos_sla_estancados ON pedidos(estado_ciclo, created_at ASC)",
        "CREATE INDEX IF NOT EXISTS idx_tx_compensaciones_estado ON tx_compensaciones_pendientes(estado, id DESC)",
    ):
        connection.execute(ddl)


def _crear_esquema_split_backorders_v7(connection: sqlite3.Connection) -> None:
    """Agrega trazabilidad por línea en `pedido_items`, envíos parciales (`pedido_envios`) y `pedido_backorders`."""
    cols_items = {r["name"] for r in connection.execute("PRAGMA table_info(pedido_items)").fetchall()}
    for col, ddl_def in (
        ("cantidad_solicitada", "INTEGER NOT NULL DEFAULT 0"),
        ("cantidad_asignada", "INTEGER NOT NULL DEFAULT 0"),
        ("cantidad_despachada", "INTEGER NOT NULL DEFAULT 0"),
        ("cantidad_cancelada", "INTEGER NOT NULL DEFAULT 0"),
        ("estado_linea", "TEXT NOT NULL DEFAULT 'pendiente'"),
    ):
        if col not in cols_items:
            connection.execute(f"ALTER TABLE pedido_items ADD COLUMN {col} {ddl_def}")

    connection.execute(
        """
        UPDATE pedido_items
        SET cantidad_solicitada = cantidad
        WHERE cantidad_solicitada = 0 AND cantidad > 0
        """
    )

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS pedido_envios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
            numero_envio INTEGER NOT NULL DEFAULT 1,
            logistica TEXT NOT NULL DEFAULT '',
            numero_guia TEXT NOT NULL DEFAULT '',
            bultos INTEGER NOT NULL DEFAULT 1 CHECK (bultos >= 1),
            estado_envio TEXT NOT NULL DEFAULT 'pendiente' CHECK (
                estado_envio IN ('pendiente', 'armado', 'despachado', 'entregado', 'cancelado')
            ),
            despachado_at TEXT NOT NULL DEFAULT '',
            despachado_por TEXT NOT NULL DEFAULT '',
            entregado_at TEXT NOT NULL DEFAULT '',
            entregado_por TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS pedido_envio_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            envio_id INTEGER NOT NULL REFERENCES pedido_envios(id) ON DELETE CASCADE,
            pedido_item_id INTEGER NOT NULL REFERENCES pedido_items(id) ON DELETE CASCADE,
            codigo TEXT NOT NULL,
            cantidad INTEGER NOT NULL CHECK (cantidad >= 1)
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS pedido_backorders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
            pedido_item_id INTEGER NOT NULL REFERENCES pedido_items(id) ON DELETE CASCADE,
            nota_pedido TEXT NOT NULL DEFAULT '',
            cliente TEXT NOT NULL DEFAULT '',
            product_code TEXT NOT NULL,
            descripcion TEXT NOT NULL DEFAULT '',
            cantidad_pendiente INTEGER NOT NULL CHECK (cantidad_pendiente >= 0),
            cantidad_asignada INTEGER NOT NULL DEFAULT 0 CHECK (cantidad_asignada >= 0),
            prioridad TEXT NOT NULL DEFAULT 'normal' CHECK (prioridad IN ('normal', 'alta', 'urgente')),
            estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (
                estado IN ('pendiente', 'parcialmente_asignado', 'asignado', 'cumplido', 'cancelado')
            ),
            eta_estimada TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    for ddl in (
        "CREATE INDEX IF NOT EXISTS idx_pedido_envios_pedido ON pedido_envios(pedido_id, numero_envio ASC)",
        "CREATE INDEX IF NOT EXISTS idx_pedido_envio_items_envio ON pedido_envio_items(envio_id)",
        "CREATE INDEX IF NOT EXISTS idx_pedido_backorders_fifo ON pedido_backorders(product_code, estado, created_at ASC, id ASC)",
        "CREATE INDEX IF NOT EXISTS idx_pedido_backorders_pedido ON pedido_backorders(pedido_id, estado)",
    ):
        connection.execute(ddl)


def _crear_esquema_rma_v8(connection: sqlite3.Connection) -> None:
    """Agrega tabla e índice de inspecciones RMA por línea (vendible vs. cuarentena/merma)."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS pedido_devoluciones_rma (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
            pedido_item_id INTEGER NOT NULL REFERENCES pedido_items(id) ON DELETE CASCADE,
            nota_pedido TEXT NOT NULL DEFAULT '',
            product_code TEXT NOT NULL,
            descripcion TEXT NOT NULL DEFAULT '',
            cantidad_vendible INTEGER NOT NULL DEFAULT 0 CHECK (cantidad_vendible >= 0),
            cantidad_cuarentena INTEGER NOT NULL DEFAULT 0 CHECK (cantidad_cuarentena >= 0),
            cantidad_merma INTEGER NOT NULL DEFAULT 0 CHECK (cantidad_merma >= 0),
            motivo TEXT NOT NULL DEFAULT '',
            ubicacion_cuarentena TEXT NOT NULL DEFAULT 'CUARENTENA',
            usuario TEXT NOT NULL DEFAULT 'administrador',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_pedido_devoluciones_rma_pedido ON pedido_devoluciones_rma(pedido_id, id ASC)"
    )


def _crear_esquema_despacho_envio_bultos_v9(connection: sqlite3.Connection) -> None:
    """Agrega seguimiento de bultos escaneados por envío parcial (`pedido_envios`)."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS despacho_envio_bultos_escaneados (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            envio_id INTEGER NOT NULL REFERENCES pedido_envios(id) ON DELETE CASCADE,
            bulto_num INTEGER NOT NULL CHECK (bulto_num >= 1),
            total_bultos INTEGER NOT NULL CHECK (total_bultos >= 1),
            escaneado_por TEXT NOT NULL DEFAULT 'Despachador',
            escaneado_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (envio_id, bulto_num)
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_despacho_envio_bultos_envio ON despacho_envio_bultos_escaneados(envio_id, bulto_num ASC)"
    )


def _crear_esquema_envios_sin_entrega_v10(connection: sqlite3.Connection) -> None:
    """Agrega la demora logística informada a `pedido_envios` y el índice de detección post-despacho."""
    cols_envios = {r["name"] for r in connection.execute("PRAGMA table_info(pedido_envios)").fetchall()}
    for columna, definicion in (
        ("demora_motivo", "TEXT NOT NULL DEFAULT ''"),
        ("demora_estimada_at", "TEXT NOT NULL DEFAULT ''"),
        ("demora_registrada_at", "TEXT NOT NULL DEFAULT ''"),
        ("demora_por", "TEXT NOT NULL DEFAULT ''"),
    ):
        if columna not in cols_envios:
            connection.execute(f"ALTER TABLE pedido_envios ADD COLUMN {columna} {definicion}")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_pedido_envios_sin_entrega "
        "ON pedido_envios(estado_envio, despachado_at)"
    )


def _crear_esquema_eta_backorders_v11(connection: sqlite3.Connection) -> None:
    """Agrega origen, última actualización y cobertura de ETA en `pedido_backorders`."""
    cols = {r["name"] for r in connection.execute("PRAGMA table_info(pedido_backorders)").fetchall()}
    for columna, definicion in (
        ("eta_origen", "TEXT NOT NULL DEFAULT ''"),
        ("eta_actualizada_at", "TEXT NOT NULL DEFAULT ''"),
        ("eta_cobertura", "TEXT NOT NULL DEFAULT ''"),
    ):
        if columna not in cols:
            connection.execute(f"ALTER TABLE pedido_backorders ADD COLUMN {columna} {definicion}")


def _crear_esquema_geolocalizacion_clientes_v12(connection: sqlite3.Connection) -> None:
    """Agrega columnas persistentes de geolocalización y caché de coordenadas a `clientes`."""
    cols = {r["name"] for r in connection.execute("PRAGMA table_info(clientes)").fetchall()}
    for columna, definicion in (
        ("lat", "REAL DEFAULT NULL"),
        ("lng", "REAL DEFAULT NULL"),
        ("direccion_normalizada", "TEXT NOT NULL DEFAULT ''"),
        ("geocode_estado", "TEXT NOT NULL DEFAULT 'pendiente'"),
        ("geocode_fuente", "TEXT NOT NULL DEFAULT ''"),
        ("geocoded_at", "TEXT NOT NULL DEFAULT ''"),
    ):
        if columna not in cols:
            connection.execute(f"ALTER TABLE clientes ADD COLUMN {columna} {definicion}")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_clientes_geocode_estado ON clientes(geocode_estado)"
    )


def _crear_esquema_reparto_cadete_v13(connection: sqlite3.Connection) -> None:
    """Crea tablas idempotentes para asignación de reparto a cadete y última ubicación GPS."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS pedido_asignaciones_reparto (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pedido_id INTEGER NOT NULL UNIQUE REFERENCES pedidos(id) ON DELETE CASCADE,
            cadete_username TEXT NOT NULL COLLATE NOCASE,
            asignado_por TEXT NOT NULL DEFAULT '',
            nota TEXT NOT NULL DEFAULT '',
            estado_asignacion TEXT NOT NULL DEFAULT 'pendiente_aceptacion' CHECK (
                estado_asignacion IN ('pendiente_aceptacion', 'aceptado', 'entregado')
            ),
            asignado_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime')),
            aceptado_at TEXT NOT NULL DEFAULT '',
            entregado_at TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime'))
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_reparto_cadete_estado "
        "ON pedido_asignaciones_reparto(cadete_username, estado_asignacion, id DESC)"
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS cadete_ubicaciones (
            username TEXT PRIMARY KEY COLLATE NOCASE,
            lat REAL NOT NULL CHECK (lat BETWEEN -90.0 AND 90.0),
            lng REAL NOT NULL CHECK (lng BETWEEN -180.0 AND 180.0),
            accuracy_m REAL DEFAULT NULL,
            reported_at TEXT NOT NULL DEFAULT '',
            pedidos_en_reparto INTEGER NOT NULL DEFAULT 0,
            activo INTEGER NOT NULL DEFAULT 0 CHECK (activo IN (0, 1)),
            updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime'))
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_cadete_ubicaciones_activo "
        "ON cadete_ubicaciones(activo, updated_at DESC)"
    )


def _crear_esquema_geofence_reparto_v14(connection: sqlite3.Connection) -> None:
    """Agrega columnas de validación GPS (geofencing) y excepción auditada a `pedido_asignaciones_reparto`."""
    cols = {
        r["name"]
        for r in connection.execute("PRAGMA table_info(pedido_asignaciones_reparto)").fetchall()
    }
    for columna, definicion in (
        ("entrega_lat", "REAL DEFAULT NULL"),
        ("entrega_lng", "REAL DEFAULT NULL"),
        ("entrega_accuracy_m", "REAL DEFAULT NULL"),
        ("entrega_distancia_m", "REAL DEFAULT NULL"),
        ("entrega_geofence_estado", "TEXT NOT NULL DEFAULT ''"),
        ("entrega_excepcion_motivo", "TEXT NOT NULL DEFAULT ''"),
    ):
        if columna not in cols:
            connection.execute(
                f"ALTER TABLE pedido_asignaciones_reparto ADD COLUMN {columna} {definicion}"
            )


_ORDERS_MIGRATION_STEPS: tuple[MigrationStep, ...] = (
    MigrationStep(1, "Tablas e índices base de pedidos, clientes, cierres y planes", _crear_tablas_base_pedidos),
    MigrationStep(2, "Columnas incrementales y CHECK docx de pedidos", _migrar_esquemas_y_columnas_pedidos),
    MigrationStep(3, "Índices extendidos, bloqueos, idempotencia y bultos QR", _crear_tablas_concurrencia_y_bultos),
    MigrationStep(4, "Índices compuestos y parciales para despacho, auditoría y cierres", _crear_indices_optimizados_v4),
    MigrationStep(5, "Tabla e índices de analítica conversacional del chatbot", _crear_tabla_analitica_chatbot_v5),
    MigrationStep(6, "Máquina de estados OMS, eventos atómicos por pedido y cola de compensaciones", _crear_esquema_oms_v6),
    MigrationStep(7, "Trazabilidad por línea, envíos parciales (split shipments) y cola de backorders FIFO", _crear_esquema_split_backorders_v7),
    MigrationStep(8, "Inspección de devoluciones RMA por línea (vendible vs. cuarentena/merma)", _crear_esquema_rma_v8),
    MigrationStep(9, "Escaneo QR de bultos por envío parcial (pedido_envios)", _crear_esquema_despacho_envio_bultos_v9),
    MigrationStep(10, "Demora logística informada e índice de envíos despachados sin entrega", _crear_esquema_envios_sin_entrega_v10),
    MigrationStep(11, "Origen, actualización y cobertura de ETA en backorders de reposición", _crear_esquema_eta_backorders_v11),
    MigrationStep(12, "Geolocalización persistente y caché de coordenadas en clientes", _crear_esquema_geolocalizacion_clientes_v12),
    MigrationStep(13, "Asignaciones de reparto a cadete y última ubicación GPS en vivo", _crear_esquema_reparto_cadete_v13),
    MigrationStep(14, "Columnas de geofencing GPS y excepción auditada en entregas de reparto", _crear_esquema_geofence_reparto_v14),
)


def inicializar_esquema_pedidos(
    connection: sqlite3.Connection,
    database_path: Path | str | None = None,
) -> None:
    """Crea tablas, ejecuta migraciones versionadas (`PRAGMA user_version`) y asegura índices."""
    aplicar_migraciones_sqlite(connection, database_path, _ORDERS_MIGRATION_STEPS, domain="orders")


def _migrar_constraint_docx(connection: sqlite3.Connection) -> None:
    """Migra tablas `pedidos` heredadas sin tipo `'docx'` en su CHECK constraint."""
    row_pedidos = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='pedidos'"
    ).fetchone()
    if not (row_pedidos and row_pedidos[0] and "'docx'" not in row_pedidos[0]):
        return

    connection.execute("PRAGMA foreign_keys = OFF")
    connection.execute(
        """
        CREATE TABLE pedidos_temp (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nota_pedido TEXT NOT NULL COLLATE NOCASE UNIQUE,
            numero_pedido TEXT NOT NULL DEFAULT '',
            cliente TEXT NOT NULL,
            bultos INTEGER NOT NULL DEFAULT 1 CHECK (bultos >= 1),
            logistica TEXT NOT NULL CHECK (
                logistica IN (
                    'Domicilio',
                    'Centro de distribución',
                    'Transporte',
                    'Comisionista',
                    'Mabel',
                    'Canje'
                )
            ),
            armador TEXT NOT NULL,
            tipo_archivo TEXT NOT NULL CHECK (tipo_archivo IN ('pdf', 'excel', 'docx')),
            nombre_archivo TEXT NOT NULL,
            agregado INTEGER NOT NULL DEFAULT 0 CHECK (agregado IN (0, 1)),
            articulos_descontados INTEGER NOT NULL DEFAULT 0,
            resumen_items TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            estado TEXT NOT NULL DEFAULT 'descontado' CHECK (estado IN ('descontado', 'anulado')),
            fecha_retiro TEXT NOT NULL DEFAULT '',
            archivo_descuento TEXT NOT NULL DEFAULT '',
            cierre_id INTEGER DEFAULT NULL,
            items_sin_coincidencia TEXT NOT NULL DEFAULT '',
            numero_guia TEXT NOT NULL DEFAULT '',
            estado_despacho TEXT NOT NULL DEFAULT 'armado',
            despachado_at TEXT NOT NULL DEFAULT '',
            despachado_por TEXT NOT NULL DEFAULT '',
            entregado_at TEXT NOT NULL DEFAULT '',
            entregado_por TEXT NOT NULL DEFAULT ''
        )
        """
    )
    cols_viejas = {r["name"] for r in connection.execute("PRAGMA table_info(pedidos)").fetchall()}
    cols_comunes = [c for c in _COLUMNAS_PEDIDO_COMPLETO.replace(",", " ").split() if c in cols_viejas]
    cols_str = ", ".join(cols_comunes)
    connection.execute(f"INSERT INTO pedidos_temp ({cols_str}) SELECT {cols_str} FROM pedidos")
    connection.execute("DROP TABLE pedidos")
    connection.execute("ALTER TABLE pedidos_temp RENAME TO pedidos")
    connection.execute("PRAGMA foreign_keys = ON")


def _migrar_columnas_pedidos(connection: sqlite3.Connection) -> None:
    """Agrega columnas de trazabilidad de despacho, hash y faltantes si faltan."""
    columnas_actuales = {
        r["name"] for r in connection.execute("PRAGMA table_info(pedidos)").fetchall()
    }
    if "fecha_retiro" not in columnas_actuales:
        connection.execute("ALTER TABLE pedidos ADD COLUMN fecha_retiro TEXT NOT NULL DEFAULT ''")
    if "archivo_descuento" not in columnas_actuales:
        connection.execute("ALTER TABLE pedidos ADD COLUMN archivo_descuento TEXT NOT NULL DEFAULT ''")
    if "cierre_id" not in columnas_actuales:
        connection.execute("ALTER TABLE pedidos ADD COLUMN cierre_id INTEGER DEFAULT NULL")
    if "archivo_hash" not in columnas_actuales:
        connection.execute("ALTER TABLE pedidos ADD COLUMN archivo_hash TEXT NOT NULL DEFAULT ''")
    if "items_sin_coincidencia" not in columnas_actuales:
        connection.execute("ALTER TABLE pedidos ADD COLUMN items_sin_coincidencia TEXT NOT NULL DEFAULT '[]'")
    if "cierre_mercado_id" not in columnas_actuales:
        connection.execute("ALTER TABLE pedidos ADD COLUMN cierre_mercado_id INTEGER DEFAULT NULL")
    for columna, definicion in _COLUMNAS_MIGRACION_DESPACHO:
        if columna not in columnas_actuales:
            connection.execute(f"ALTER TABLE pedidos ADD COLUMN {columna} {definicion}")
    connection.execute(
        """
        UPDATE pedidos
        SET canal = CASE
            WHEN LOWER(COALESCE(cliente, '') || ' ' || COALESCE(nombre_archivo, '') || ' ' || COALESCE(nota_pedido, '')) LIKE '%full%' THEN 'full'
            WHEN LOWER(COALESCE(tipo_archivo, '')) = 'docx'
                 OR LOWER(COALESCE(cliente, '')) LIKE '%mercado libre%'
                 OR UPPER(COALESCE(nota_pedido, '')) LIKE 'ML%'
                 OR UPPER(COALESCE(nombre_archivo, '')) LIKE 'ML_%' THEN 'mercado_libre'
            WHEN LOWER(COALESCE(logistica, '')) = 'canje'
                 OR LOWER(COALESCE(tipo_archivo, '')) = 'excel' THEN 'canje'
            ELSE 'mayorista'
        END
        WHERE COALESCE(canal, '') = ''
        """
    )


def _migrar_columnas_full(connection: sqlite3.Connection) -> None:
    """Asegura columnas para cierres multidía y tabla de cierres parciales de Mercado Full."""
    cols_plan = {
        r["name"] for r in connection.execute("PRAGMA table_info(planes_mercado_full)").fetchall()
    }
    if "articulos_descontados" not in cols_plan:
        connection.execute(
            "ALTER TABLE planes_mercado_full ADD COLUMN articulos_descontados INTEGER NOT NULL DEFAULT 0"
        )
    cols_items = {
        r["name"] for r in connection.execute("PRAGMA table_info(plan_mercado_full_items)").fetchall()
    }
    if "cantidad_descontada" not in cols_items:
        connection.execute(
            "ALTER TABLE plan_mercado_full_items ADD COLUMN cantidad_descontada INTEGER NOT NULL DEFAULT 0"
        )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS cierres_parciales_full (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id INTEGER NOT NULL REFERENCES planes_mercado_full(id) ON DELETE CASCADE,
            tipo TEXT NOT NULL DEFAULT 'parcial',
            picker TEXT NOT NULL DEFAULT '',
            articulos_descontados INTEGER NOT NULL DEFAULT 0,
            detalle_items TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


"""Modelos Pydantic para validación y serialización de la API REST."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ==========================================
# Autenticación y Usuarios
# ==========================================

class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=120, description="Nombre de usuario o correo electrónico")
    password: str = Field(..., min_length=1, max_length=256, description="Contraseña del usuario")


class ApiKeyCreateRequest(BaseModel):
    client_name: str = Field(..., min_length=1, max_length=100, description="Nombre del cliente o ERP externo")
    role: str = Field("operador", min_length=1, max_length=32, description="Rol asignado a la clave API")


class UsuarioResponse(BaseModel):
    id: int
    username: str
    role: str
    nombre: str
    email: Optional[str] = None


class LoginResponse(BaseModel):
    ok: bool
    token: Optional[str] = None
    user: Optional[UsuarioResponse] = None
    message: str


# ==========================================
# Catálogo de Productos y Stock
# ==========================================

class ProductoItemResponse(BaseModel):
    code: str
    name: str
    stock: int
    stock_fisico: Optional[int] = 0
    stock_reservado: int = 0
    stock_disponible: Optional[int] = None
    stock_minimo: Optional[int] = 0
    stock_maximo: Optional[int] = 0
    cod_barras: Optional[str] = ""
    ubicacion: Optional[str] = ""
    active: bool = True


class BuscarProductosResponse(BaseModel):
    total: int
    productos: List[ProductoItemResponse]


class ActualizarUbicacionRequest(BaseModel):
    ubicacion: str = Field(..., max_length=80, description="Ubicación física en el depósito (ej: A-02-3)")


class AsociarBarcodeRequest(BaseModel):
    cod_barras: str = Field(..., min_length=1, max_length=128, description="Código de barras EAN-13, Code-128 o QR")


# ==========================================
# Relevamiento de Inventario en Vivo
# ==========================================

class ConteoInventarioRequest(BaseModel):
    conteo: Dict[str, int] = Field(..., max_length=5000, description="Diccionario {codigo_o_sku: cantidad_contada}")
    nombre_archivo: Optional[str] = Field(None, max_length=160, description="Nombre opcional del archivo comparativo")


class InventarioItemComparativa(BaseModel):
    codigo: str
    nombre: str
    stock_sistema: int
    stock_fisico: int
    diferencia: int
    estado: str  # 'COINCIDE', 'FALTANTE', 'SOBRANTE', 'NO_CATALOGADO'


class InventarioResultadoResponse(BaseModel):
    ok: bool
    mensaje: str
    total_items: int
    coinciden: int
    faltantes: int
    sobrantes: int
    archivo_generado: Optional[str] = None
    comparativa: List[InventarioItemComparativa] = []


# ==========================================
# Despacho y Logística de Pedidos
# ==========================================

class ItemPedidoResponse(BaseModel):
    codigo: str
    descripcion: str
    cantidad: int


class PedidoDetalleResponse(BaseModel):
    id: int
    nota_pedido: str
    numero_pedido: Optional[str] = ""
    cliente: str
    bultos: int
    logistica: Optional[str] = ""
    armador: Optional[str] = ""
    estado_despacho: str
    created_at: str
    despachado_at: Optional[str] = ""
    despachado_por: Optional[str] = ""
    entregado_at: Optional[str] = ""
    entregado_por: Optional[str] = ""
    numero_guia: Optional[str] = ""
    canal: Optional[str] = ""
    cierre_id: Optional[int] = None
    cierre_mercado_id: Optional[int] = None
    estado_ciclo: Optional[str] = ""
    items: List[ItemPedidoResponse] = []


class EscanearDespachoRequest(BaseModel):
    codigo: str = Field(..., min_length=1, max_length=256, description="Texto del código QR escaneado o número de remito")
    nuevo_estado: Optional[str] = Field(
        None,
        max_length=32,
        description="Estado destino forzado: 'armado', 'despachado', 'entregado'. Si no se indica, avanza al siguiente.",
    )


class EscanearDespachoResponse(BaseModel):
    ok: bool
    mensaje: str
    pedido: Optional[PedidoDetalleResponse] = None


class EscanearLoteRequest(BaseModel):
    items: List[EscanearDespachoRequest] = Field(..., max_length=500, description="Lista de escaneos acumulados offline")


class EscanearLoteResponse(BaseModel):
    ok: bool
    total_procesados: int
    exitosos: int
    fallidos: int
    resultados: List[EscanearDespachoResponse]


class ListarPedidosResponse(BaseModel):
    total: int
    pedidos: List[PedidoDetalleResponse]


class EventoPedidoResponse(BaseModel):
    id: int
    pedido_id: int
    nota_pedido: str
    tipo_evento: str
    estado_anterior: str
    estado_nuevo: str
    usuario: str
    rol: str = ""
    motivo: str = ""
    created_at: str


class EventosPedidoResponse(BaseModel):
    pedido_id: int
    total: int
    eventos: List[EventoPedidoResponse]


class PedidoEstancadoResponse(BaseModel):
    id: int
    nota_pedido: str
    numero_pedido: str = ""
    cliente: str
    bultos: int
    logistica: str = ""
    armador: str = ""
    estado_ciclo: str
    created_at: str
    horas_espera: float


class PedidosEstancadosResponse(BaseModel):
    horas_sla: int
    total: int
    pedidos: List[PedidoEstancadoResponse]


class DevolucionPedidoRequest(BaseModel):
    motivo: str = Field(..., min_length=3, max_length=300, description="Motivo obligatorio de devolución RMA")


class CompensacionPendienteResponse(BaseModel):
    id: int
    tx_id: str = ""
    tipo_operacion: str
    nota_pedido: str
    items: dict[str, int] = {}
    error_detalle: str = ""
    usuario: str
    estado: str
    resuelto_por: str = ""
    nota_resolucion: str = ""
    created_at: str
    resolved_at: str = ""


class CompensacionesPendientesResponse(BaseModel):
    total: int
    compensaciones: List[CompensacionPendienteResponse]


class EnvioParcialItemRequest(BaseModel):
    pedido_item_id: int = Field(..., ge=1)
    cantidad: int = Field(..., ge=1)


class CrearEnvioParcialRequest(BaseModel):
    items: List[EnvioParcialItemRequest] = Field(..., min_length=1)
    bultos: int = Field(1, ge=1)
    logistica: str = ""
    numero_guia: str = ""


class EnvioParcialItemResponse(BaseModel):
    id: int
    pedido_item_id: int
    codigo: str
    cantidad: int


class EnvioParcialResponse(BaseModel):
    id: int
    pedido_id: int
    numero_envio: int
    logistica: str = ""
    numero_guia: str = ""
    bultos: int
    estado_envio: str
    despachado_at: str = ""
    despachado_por: str = ""
    entregado_at: str = ""
    entregado_por: str = ""
    created_at: str = ""
    items: List[EnvioParcialItemResponse] = []
    pedido_estado_ciclo: Optional[str] = None


class EnviosPedidoResponse(BaseModel):
    pedido_id: int
    total: int
    envios: List[EnvioParcialResponse]


class AvanzarEstadoEnvioRequest(BaseModel):
    nuevo_estado: str = Field(..., min_length=3, max_length=30)


class EnvioSinEntregaResponse(BaseModel):
    envio_id: int
    pedido_id: int
    nota_pedido: str
    cliente: str
    numero_envio: int
    bultos: int
    logistica: str = ""
    numero_guia: str = ""
    despachado_at: str = ""
    horas_espera: float
    nivel: str
    demora_motivo: str = ""
    demora_estimada_at: str = ""
    pedido_con_envios_activos: bool = False


class EnviosSinEntregaResponse(BaseModel):
    total: int
    por_nivel: Dict[str, int] = Field(default_factory=dict)
    envios: List[EnvioSinEntregaResponse]


class RegistrarDemoraRequest(BaseModel):
    motivo: str = Field(..., min_length=3, max_length=300)
    fecha_estimada: date


class DemoraLogisticaResponse(BaseModel):
    envio_id: int
    pedido_id: int
    numero_envio: int
    estado_envio: str
    demora_motivo: str = ""
    demora_estimada_at: str = ""
    demora_por: str = ""


class CancelarLineaPedidoRequest(BaseModel):
    cantidad: int = Field(..., ge=1)
    motivo: str = Field(..., min_length=3, max_length=300)


class CancelarLineaPedidoResponse(BaseModel):
    pedido_id: int
    pedido_item_id: int
    codigo: str
    cantidad_cancelada: int
    backorder_reducido: int = 0
    stock_restituido: int = 0
    pedido_estado_ciclo: str


class BackorderResponse(BaseModel):
    id: int
    pedido_id: int
    pedido_item_id: int
    nota_pedido: str
    cliente: str
    product_code: str
    descripcion: str = ""
    cantidad_pendiente: int
    cantidad_asignada: int
    prioridad: str
    estado: str
    eta_estimada: str = ""
    created_at: str = ""
    updated_at: str = ""


class BackordersResponse(BaseModel):
    total: int
    backorders: List[BackorderResponse]


class AsignarFifoBackordersRequest(BaseModel):
    product_code: str = Field(..., min_length=1, max_length=80)
    cantidad: int = Field(..., ge=1)


# ==========================================
# Sistema y Telemetría
# ==========================================

class EstadoSistemaResponse(BaseModel):
    ok: bool
    version: str
    servidor_hora: str
    ip_local: str
    sesiones_activas: int
    modo_conexion: str
    sqlite_latencia_ms: Dict[str, Optional[float]] = Field(default_factory=dict)
    colas_y_logs: Dict[str, Any] = Field(default_factory=dict)
    planificador_alertas: Dict[str, Any] = Field(default_factory=dict)
    salud_sistema: str = ""


# ==========================================
# Fase 4: Reservas, Multi-ubicación y Lotes FEFO
# ==========================================


class ReservaItemRequest(BaseModel):
    codigo: str = Field(..., min_length=1, max_length=80)
    cantidad: int = Field(..., ge=1)


class CrearReservaRequest(BaseModel):
    referencia_id: str = Field(..., min_length=1, max_length=120)
    referencia_tipo: str = Field("ola_picking", max_length=40)
    items: List[ReservaItemRequest] = Field(..., min_length=1)
    nota: str = Field("", max_length=250)
    asignar_fefo: bool = True
    permitir_parcial: bool = False
    expires_at: str = Field("", max_length=40)


class ConsolidarReservaRequest(BaseModel):
    referencia_id: str = Field(..., min_length=1, max_length=120)
    referencia_tipo: str = Field("ola_picking", max_length=40)
    codigo: Optional[str] = Field(None, max_length=80)
    descontar_stock: bool = True
    detalle: str = Field("", max_length=120)


class LiberarReservaRequest(BaseModel):
    referencia_id: str = Field(..., min_length=1, max_length=120)
    referencia_tipo: str = Field("ola_picking", max_length=40)
    codigo: Optional[str] = Field(None, max_length=80)
    motivo: str = Field("", max_length=250)


class AsignarUbicacionRequest(BaseModel):
    ubicacion: str = Field(..., min_length=1, max_length=80)
    tipo_zona: str = Field("picking", max_length=30)
    stock: Optional[int] = Field(None, ge=0)
    capacidad_max: int = Field(0, ge=0)
    es_principal: bool = False


class TransferirUbicacionRequest(BaseModel):
    origen: str = Field(..., min_length=1, max_length=80)
    destino: str = Field(..., min_length=1, max_length=80)
    cantidad: int = Field(..., ge=1)
    destino_zona: str = Field("picking", max_length=30)
    crear_destino: bool = True


class RegistrarLoteRequest(BaseModel):
    lote: str = Field(..., min_length=1, max_length=80)
    cantidad: int = Field(..., ge=0)
    fecha_vencimiento: str = Field("", max_length=20)
    ubicacion: str = Field("", max_length=80)
    estado: str = Field("disponible", max_length=20)
    notas: str = Field("", max_length=250)
    sumar_si_existe: bool = False


class ConsumirLotesFefoRequest(BaseModel):
    cantidad: int = Field(..., ge=1)
    ubicacion: Optional[str] = Field(None, max_length=80)
    permitir_parcial: bool = False
    incluir_vencidos: bool = False
    descontar_stock_producto: bool = False
    detalle: str = Field("", max_length=120)


class RmaLineaInspeccionRequest(BaseModel):
    pedido_item_id: int = Field(..., ge=1)
    cantidad_vendible: int = Field(0, ge=0)
    cantidad_cuarentena: int = Field(0, ge=0)
    cantidad_merma: int = Field(0, ge=0)


class RegistrarInspeccionRmaRequest(BaseModel):
    motivo: str = Field(..., min_length=3, max_length=300)
    ubicacion_cuarentena: str = Field("CUARENTENA", max_length=80)
    items: List[RmaLineaInspeccionRequest] = Field(..., min_length=1)


class RmaInspeccionRegistroResponse(BaseModel):
    id: int
    pedido_id: int
    pedido_item_id: int
    nota_pedido: str
    product_code: str
    descripcion: str
    cantidad_vendible: int
    cantidad_cuarentena: int
    cantidad_merma: int
    motivo: str
    ubicacion_cuarentena: str
    usuario: str
    created_at: str


class RegistrarInspeccionRmaResponse(BaseModel):
    pedido_id: int
    nota_pedido: str
    estado_ciclo: str
    total_vendible: int
    total_cuarentena: int
    total_merma: int
    cuarentena_ubicacion_actualizada: int
    registros: List[RmaInspeccionRegistroResponse] = Field(default_factory=list)


class ListarInspeccionesRmaResponse(BaseModel):
    pedido_id: int
    total: int
    registros: List[RmaInspeccionRegistroResponse] = Field(default_factory=list)


# =============================================================================
# TERMINAL LECTOR MÓVIL (FEATURE 024 · /api/v1/escaner)
# =============================================================================


class EscanerMotivosResponse(BaseModel):
    motivos_entrada: List[str]
    motivos_salida: List[str]
    lotes_rapidos: List[int]


class EscanerLoteItemRequest(BaseModel):
    codigo: str = Field(..., min_length=1, max_length=80)
    cantidad: int = Field(..., ge=1, le=100_000)


class EscanerLoteRequest(BaseModel):
    client_tx_id: str = Field(..., min_length=8, max_length=80)
    items: List[EscanerLoteItemRequest] = Field(..., min_length=1, max_length=500)
    observacion: str = Field("", max_length=240)


class EscanerItemResultadoResponse(BaseModel):
    codigo: str
    nombre: str
    cantidad: int
    stock_anterior: int
    stock_nuevo: int
    quiebre: bool = False


class EscanerLoteResponse(BaseModel):
    ok: bool = True
    ya_procesado: bool = False
    client_tx_id: str
    mensaje: str
    total_unidades: int = 0
    backorders_asignados: int = 0
    resultados: List[EscanerItemResultadoResponse] = Field(default_factory=list)
    alertas_quiebre: List[EscanerItemResultadoResponse] = Field(default_factory=list)


class EscanerMovimientoRapidoRequest(BaseModel):
    client_tx_id: str = Field(..., min_length=8, max_length=80)
    codigo: str = Field(..., min_length=1, max_length=80)
    cantidad: int = Field(..., ge=1, le=100_000)
    motivo: str = Field(..., min_length=3, max_length=120)
    observacion: str = Field("", max_length=240)


class EscanerMovimientoRapidoResponse(BaseModel):
    ok: bool = True
    ya_procesado: bool = False
    client_tx_id: str
    mensaje: str
    codigo: str = ""
    nombre: str = ""
    cantidad: int = 0
    stock_anterior: int = 0
    stock_nuevo: int = 0
    quiebre: bool = False
    backorders_asignados: int = 0


class EscanerPlanResumenResponse(BaseModel):
    id: int
    tipo: str
    nombre: str
    archivo: str = ""
    estado: str
    unidades_esperadas: int = 0
    unidades_hechas: int = 0
    unidades_aplicadas: int = 0
    porcentaje: float = 0.0
    picker_asignado: str = ""
    created_at: str = ""


class EscanerPlanItemResponse(BaseModel):
    id: int
    codigo: str
    descripcion: str
    esperada: int
    actual: int
    completado: bool = False


class EscanerPlanesListaResponse(BaseModel):
    tipo: str
    total: int
    planes: List[EscanerPlanResumenResponse] = Field(default_factory=list)


class EscanerPlanDetalleResponse(BaseModel):
    plan: EscanerPlanResumenResponse
    items: List[EscanerPlanItemResponse] = Field(default_factory=list)


class EscanerPlanEscaneoRequest(BaseModel):
    codigo: str = Field(..., min_length=1, max_length=80)
    cantidad: int = Field(1, ge=1, le=100_000)


class EscanerPlanAjusteRequest(BaseModel):
    nueva_cantidad: int = Field(..., ge=0, le=100_000)


class EscanerPlanEscaneoResponse(BaseModel):
    ok: bool
    motivo: str = ""
    mensaje: str = ""
    plan: Optional[EscanerPlanResumenResponse] = None
    items: List[EscanerPlanItemResponse] = Field(default_factory=list)


class EscanerPlanCierreRequest(BaseModel):
    tipo_cierre: str = Field("final", pattern="^(parcial|final)$")


class EscanerPlanCierreResponse(BaseModel):
    ok: bool
    mensaje: str
    unidades_aplicadas: int = 0
    backorders_asignados: int = 0
    estado_plan: str = ""


# =============================================================================
# MAPA INTERACTIVO DE CLIENTES (FEATURE 025 · /api/v1/clientes/mapa)
# =============================================================================


class DepositoMapaResponse(BaseModel):
    nombre: str = "Depósito Pasteur"
    direccion: str = "Pasteur 731, Buenos Aires, Argentina"
    lat: float = -34.60069
    lng: float = -58.40195


class ClienteMapaItemResponse(BaseModel):
    id: int
    nombre: str
    codigo: str = ""
    direccion: str = ""
    direccion_normalizada: str = ""
    lat: Optional[float] = None
    lng: Optional[float] = None
    geocode_estado: str = "pendiente"
    geocode_fuente: str = ""
    geocoded_at: str = ""
    pedidos_turno: int = 0
    pedidos_listos_despacho: int = 0
    distancia_deposito_km: Optional[float] = None


class ClientesMapaResumenResponse(BaseModel):
    total: int = 0
    ubicados: int = 0
    sin_direccion: int = 0
    pendientes: int = 0
    sin_resultados: int = 0
    error: int = 0
    manual: int = 0


class ClientesMapaResponse(BaseModel):
    filtro: str = "todos"
    busqueda: str = ""
    habilitado: bool = True
    region_defecto: str = "Buenos Aires, Argentina"
    puede_editar: bool = False
    puede_ver_cadetes: bool = False
    es_cadete: bool = False
    radio_entrega_metros: int = 200
    deposito: DepositoMapaResponse = Field(default_factory=DepositoMapaResponse)
    resumen: ClientesMapaResumenResponse
    clientes: List[ClienteMapaItemResponse] = Field(default_factory=list)


class RutaClienteMapaResponse(BaseModel):
    cliente_id: int
    cliente_nombre: str
    deposito: DepositoMapaResponse
    modo: str  # "calles" | "linea_recta"
    distancia_km: float
    distancia_linea_recta_km: float
    duracion_min: Optional[float] = None
    geometria: List[List[float]] = Field(default_factory=list)
    desde_cache: bool = False
    fuente: str = "osrm"
    mensaje: str = ""


class GeocodificarClienteRequest(BaseModel):
    forzar: bool = False


class GeocodificarClienteResponse(BaseModel):
    cliente_id: int
    nombre: str
    direccion: str = ""
    direccion_normalizada: str = ""
    lat: Optional[float] = None
    lng: Optional[float] = None
    geocode_estado: str
    geocode_fuente: str = ""
    geocoded_at: str = ""
    desde_cache: bool = False
    mensaje: str = ""


class GeocodificarLoteRequest(BaseModel):
    limite: int = Field(25, ge=1, le=25)
    incluir_errores: bool = False
    forzar: bool = False


class GeocodificarLoteResponse(BaseModel):
    procesados: int = 0
    ubicados: int = 0
    sin_resultados: int = 0
    errores: int = 0
    omitidos_cache: int = 0
    resultados: List[GeocodificarClienteResponse] = Field(default_factory=list)


class CoordenadasManualRequest(BaseModel):
    lat: float
    lng: float
    direccion_normalizada: str = Field("", max_length=300)


class ActualizarDireccionClienteRequest(BaseModel):
    direccion: str = Field(..., max_length=240)
    geocodificar: bool = True


class MapsConfigResponse(BaseModel):
    habilitado: bool = True
    region_defecto: str = "Buenos Aires, Argentina"
    country_code: str = "ar"
    deposito_nombre: str = "Depósito Pasteur"
    deposito_direccion: str = "Pasteur 731, Buenos Aires, Argentina"
    deposito_lat: float = -34.60069
    deposito_lng: float = -58.40195
    radio_entrega_metros: int = 200
    proveedor: str = "openstreetmap-nominatim"


class MapsConfigUpdateRequest(BaseModel):
    habilitado: bool = True
    region_defecto: str = Field(..., max_length=120)
    country_code: str = Field("ar", max_length=2)
    deposito_nombre: Optional[str] = Field(default=None, max_length=120)
    deposito_direccion: Optional[str] = Field(default=None, max_length=240)
    deposito_lat: Optional[float] = None
    deposito_lng: Optional[float] = None
    radio_entrega_metros: Optional[int] = Field(default=None, ge=50, le=1000)
    geocodificar_deposito: bool = False

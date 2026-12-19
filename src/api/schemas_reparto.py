"""Esquemas Pydantic v2 para el módulo API REST v1 de Reparto con Cadete (Feature 028)."""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

EstadoAsignacionReparto = Literal["pendiente_aceptacion", "aceptado", "entregado"]
FrescuraUbicacion = Literal["en_vivo", "desactualizada"]


class DepositoRepartoResponse(BaseModel):
    nombre: str
    direccion: str = ""
    lat: float
    lng: float


class CadeteResumenResponse(BaseModel):
    username: str
    active: bool = True
    pendientes_aceptacion: int = 0
    en_reparto: int = 0
    entregados_hoy: int = 0
    gps_activo: bool = False
    ultima_ubicacion_at: str = ""


class ListarCadetesResponse(BaseModel):
    cadetes: List[CadeteResumenResponse] = Field(default_factory=list)


class AsignarPedidosRepartoRequest(BaseModel):
    cadete_username: str = Field(..., min_length=1, max_length=120)
    pedido_ids: List[int] = Field(..., min_length=1, max_length=200)
    nota: str = Field(default="", max_length=300)


class RechazoAsignacionItem(BaseModel):
    pedido_id: int
    motivo: str


class AsignarPedidosRepartoResponse(BaseModel):
    asignados: List[int] = Field(default_factory=list)
    reasignados: List[int] = Field(default_factory=list)
    rechazados: List[RechazoAsignacionItem] = Field(default_factory=list)
    cadete_username: str


class DesasignarPedidoResponse(BaseModel):
    ok: bool = True
    pedido_id: int
    mensaje: str


class AsignacionRepartoItemResponse(BaseModel):
    pedido_id: int
    nota_pedido: str
    cliente: str
    direccion: str = ""
    logistica: str = ""
    bultos: int = 1
    cadete_username: str = ""
    asignado_por: str = ""
    nota: str = ""
    estado_asignacion: EstadoAsignacionReparto
    estado_despacho: str = "armado"
    lat: Optional[float] = None
    lng: Optional[float] = None
    tiene_coordenadas: bool = False
    distancia_km: Optional[float] = None
    asignado_at: str = ""
    aceptado_at: str = ""
    entregado_at: str = ""
    entrega_distancia_m: Optional[float] = None
    entrega_geofence_estado: str = ""
    entrega_excepcion_motivo: str = ""


class ListarAsignacionesRepartoResponse(BaseModel):
    asignaciones: List[AsignacionRepartoItemResponse] = Field(default_factory=list)


class MisAsignacionesResponse(BaseModel):
    deposito: DepositoRepartoResponse
    radio_entrega_metros: int = 200
    gps_activo: bool = False
    pendientes: List[AsignacionRepartoItemResponse] = Field(default_factory=list)
    en_reparto: List[AsignacionRepartoItemResponse] = Field(default_factory=list)


class AceptarLoteRepartoRequest(BaseModel):
    client_tx_id: str = Field(..., min_length=4, max_length=120)
    codigos_o_remitos: List[str] = Field(default_factory=list, max_length=200)
    pedido_ids: List[int] = Field(default_factory=list, max_length=200)
    accepted_at: Optional[str] = Field(default=None, max_length=40)


class RechazoAceptacionItem(BaseModel):
    entrada: str
    motivo: str


class AceptarLoteRepartoResponse(BaseModel):
    ok: bool = True
    duplicado_idempotente: bool = False
    aceptados: List[int] = Field(default_factory=list)
    ya_aceptados: List[int] = Field(default_factory=list)
    rechazados: List[RechazoAceptacionItem] = Field(default_factory=list)
    total_en_reparto: int = 0


class EntregarPedidoRepartoRequest(BaseModel):
    client_tx_id: str = Field(..., min_length=4, max_length=120)
    delivered_at: Optional[str] = Field(default=None, max_length=40)
    lat: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    lng: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    accuracy_m: Optional[float] = Field(default=None, ge=0.0, le=50000.0)
    forzar_excepcion: bool = False
    motivo_excepcion: str = Field(default="", max_length=240)


class NotificacionesEntregaAdminStatus(BaseModel):
    campanita: bool = False
    chat_equipo: bool = False


class EntregarPedidoRepartoResponse(BaseModel):
    ok: bool = True
    duplicado_idempotente: bool = False
    pedido_id: int
    nota_pedido: str
    entregado_at: str
    sincronizacion_tardia: bool = False
    gps_detenido_auto: bool = False
    geofence_estado: str = ""
    es_excepcion: bool = False
    distancia_m: Optional[float] = None
    motivo_excepcion: str = ""
    notificaciones_admin: NotificacionesEntregaAdminStatus = Field(
        default_factory=NotificacionesEntregaAdminStatus
    )


class ReportarUbicacionRequest(BaseModel):
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)
    accuracy_m: Optional[float] = Field(default=None, ge=0.0, le=50000.0)
    reported_at: Optional[str] = Field(default=None, max_length=40)


class ReportarUbicacionResponse(BaseModel):
    ok: bool = True
    activo: bool
    motivo: str = ""
    pedidos_en_reparto: int = 0
    reported_at: str = ""


class DetenerUbicacionResponse(BaseModel):
    ok: bool = True
    activo: bool = False


class UbicacionCadeteResponse(BaseModel):
    username: str
    lat: float
    lng: float
    accuracy_m: Optional[float] = None
    reported_at: str = ""
    pedidos_en_reparto: int = 0
    frescura: FrescuraUbicacion = "en_vivo"


class ListarUbicacionesCadetesResponse(BaseModel):
    umbral_desactualizado_seg: int = 180
    cadetes: List[UbicacionCadeteResponse] = Field(default_factory=list)

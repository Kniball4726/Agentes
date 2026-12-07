/// Modelos tipados OMS (Features 006, 007 y 008): Envíos Parciales, Línea de Tiempo,
/// Pedidos Estancados (SLA), Backorders FIFO e Inspecciones RMA.

class PartialShipmentItem {
  final int id;
  final int pedidoItemId;
  final String codigo;
  final int cantidad;

  const PartialShipmentItem({
    required this.id,
    required this.pedidoItemId,
    required this.codigo,
    required this.cantidad,
  });

  factory PartialShipmentItem.fromJson(Map<String, dynamic> json) {
    return PartialShipmentItem(
      id: (json['id'] as num?)?.toInt() ?? 0,
      pedidoItemId: (json['pedido_item_id'] as num?)?.toInt() ?? 0,
      codigo: json['codigo']?.toString() ?? '',
      cantidad: (json['cantidad'] as num?)?.toInt() ?? 0,
    );
  }
}

class PartialShipment {
  final int id;
  final int pedidoId;
  final int numeroEnvio;
  final String logistica;
  final String numeroGuia;
  final int bultos;
  final String estadoEnvio;
  final String despachadoAt;
  final String despachadoPor;
  final String entregadoAt;
  final String entregadoPor;
  final String createdAt;
  final List<PartialShipmentItem> items;
  final String? pedidoEstadoCiclo;

  const PartialShipment({
    required this.id,
    required this.pedidoId,
    required this.numeroEnvio,
    this.logistica = '',
    this.numeroGuia = '',
    this.bultos = 1,
    required this.estadoEnvio,
    this.despachadoAt = '',
    this.despachadoPor = '',
    this.entregadoAt = '',
    this.entregadoPor = '',
    this.createdAt = '',
    this.items = const [],
    this.pedidoEstadoCiclo,
  });

  String? get siguienteEstadoSugerido {
    switch (estadoEnvio.trim().toLowerCase()) {
      case 'pendiente':
        return 'armado';
      case 'armado':
        return 'despachado';
      case 'despachado':
        return 'entregado';
      default:
        return null;
    }
  }

  factory PartialShipment.fromJson(Map<String, dynamic> json) {
    final rawItems = json['items'] as List<dynamic>? ?? [];
    return PartialShipment(
      id: (json['id'] as num?)?.toInt() ?? 0,
      pedidoId: (json['pedido_id'] as num?)?.toInt() ?? 0,
      numeroEnvio: (json['numero_envio'] as num?)?.toInt() ?? 1,
      logistica: json['logistica']?.toString() ?? '',
      numeroGuia: json['numero_guia']?.toString() ?? '',
      bultos: (json['bultos'] as num?)?.toInt() ?? 1,
      estadoEnvio: json['estado_envio']?.toString() ?? 'pendiente',
      despachadoAt: json['despachado_at']?.toString() ?? '',
      despachadoPor: json['despachado_por']?.toString() ?? '',
      entregadoAt: json['entregado_at']?.toString() ?? '',
      entregadoPor: json['entregado_por']?.toString() ?? '',
      createdAt: json['created_at']?.toString() ?? '',
      pedidoEstadoCiclo: json['pedido_estado_ciclo']?.toString(),
      items: rawItems
          .whereType<Map<String, dynamic>>()
          .map(PartialShipmentItem.fromJson)
          .toList(),
    );
  }
}

class OrderTimelineEvent {
  final int id;
  final int pedidoId;
  final String notaPedido;
  final String tipoEvento;
  final String estadoAnterior;
  final String estadoNuevo;
  final String usuario;
  final String rol;
  final String motivo;
  final String createdAt;

  const OrderTimelineEvent({
    required this.id,
    required this.pedidoId,
    required this.notaPedido,
    required this.tipoEvento,
    this.estadoAnterior = '',
    this.estadoNuevo = '',
    this.usuario = '',
    this.rol = '',
    this.motivo = '',
    this.createdAt = '',
  });

  factory OrderTimelineEvent.fromJson(Map<String, dynamic> json) {
    return OrderTimelineEvent(
      id: (json['id'] as num?)?.toInt() ?? 0,
      pedidoId: (json['pedido_id'] as num?)?.toInt() ?? 0,
      notaPedido: json['nota_pedido']?.toString() ?? '',
      tipoEvento: json['tipo_evento']?.toString() ?? '',
      estadoAnterior: json['estado_anterior']?.toString() ?? '',
      estadoNuevo: json['estado_nuevo']?.toString() ?? '',
      usuario: json['usuario']?.toString() ?? '',
      rol: json['rol']?.toString() ?? '',
      motivo: json['motivo']?.toString() ?? '',
      createdAt: json['created_at']?.toString() ?? '',
    );
  }
}

class StaleOrderAlert {
  final int id;
  final String notaPedido;
  final String numeroPedido;
  final String cliente;
  final int bultos;
  final String logistica;
  final String armador;
  final String estadoCiclo;
  final String createdAt;
  final double horasEspera;

  const StaleOrderAlert({
    required this.id,
    required this.notaPedido,
    this.numeroPedido = '',
    required this.cliente,
    this.bultos = 1,
    this.logistica = '',
    this.armador = '',
    required this.estadoCiclo,
    this.createdAt = '',
    required this.horasEspera,
  });

  factory StaleOrderAlert.fromJson(Map<String, dynamic> json) {
    return StaleOrderAlert(
      id: (json['id'] as num?)?.toInt() ?? 0,
      notaPedido: json['nota_pedido']?.toString() ?? '',
      numeroPedido: json['numero_pedido']?.toString() ?? '',
      cliente: json['cliente']?.toString() ?? '',
      bultos: (json['bultos'] as num?)?.toInt() ?? 1,
      logistica: json['logistica']?.toString() ?? '',
      armador: json['armador']?.toString() ?? '',
      estadoCiclo: json['estado_ciclo']?.toString() ?? 'armado',
      createdAt: json['created_at']?.toString() ?? '',
      horasEspera: (json['horas_espera'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

class BackorderItem {
  final int id;
  final int pedidoId;
  final int pedidoItemId;
  final String notaPedido;
  final String cliente;
  final String productCode;
  final String descripcion;
  final int cantidadPendiente;
  final int cantidadAsignada;
  final String prioridad;
  final String estado;
  final String etaEstimada;
  final String createdAt;

  const BackorderItem({
    required this.id,
    required this.pedidoId,
    required this.pedidoItemId,
    required this.notaPedido,
    required this.cliente,
    required this.productCode,
    this.descripcion = '',
    required this.cantidadPendiente,
    this.cantidadAsignada = 0,
    this.prioridad = 'normal',
    this.estado = 'pendiente',
    this.etaEstimada = '',
    this.createdAt = '',
  });

  bool get isUrgente => prioridad.toLowerCase() == 'urgente';
  bool get isAlta => prioridad.toLowerCase() == 'alta';

  factory BackorderItem.fromJson(Map<String, dynamic> json) {
    return BackorderItem(
      id: (json['id'] as num?)?.toInt() ?? 0,
      pedidoId: (json['pedido_id'] as num?)?.toInt() ?? 0,
      pedidoItemId: (json['pedido_item_id'] as num?)?.toInt() ?? 0,
      notaPedido: json['nota_pedido']?.toString() ?? '',
      cliente: json['cliente']?.toString() ?? '',
      productCode: json['product_code']?.toString() ?? '',
      descripcion: json['descripcion']?.toString() ?? '',
      cantidadPendiente: (json['cantidad_pendiente'] as num?)?.toInt() ?? 0,
      cantidadAsignada: (json['cantidad_asignada'] as num?)?.toInt() ?? 0,
      prioridad: json['prioridad']?.toString() ?? 'normal',
      estado: json['estado']?.toString() ?? 'pendiente',
      etaEstimada: json['eta_estimada']?.toString() ?? '',
      createdAt: json['created_at']?.toString() ?? '',
    );
  }
}

class RmaInspectionRecord {
  final int id;
  final int pedidoId;
  final int pedidoItemId;
  final String notaPedido;
  final String productCode;
  final String descripcion;
  final int cantidadVendible;
  final int cantidadCuarentena;
  final int cantidadMerma;
  final String motivo;
  final String ubicacionCuarentena;
  final String usuario;
  final String createdAt;

  const RmaInspectionRecord({
    required this.id,
    required this.pedidoId,
    required this.pedidoItemId,
    required this.notaPedido,
    required this.productCode,
    this.descripcion = '',
    this.cantidadVendible = 0,
    this.cantidadCuarentena = 0,
    this.cantidadMerma = 0,
    this.motivo = '',
    this.ubicacionCuarentena = 'CUARENTENA',
    this.usuario = '',
    this.createdAt = '',
  });

  factory RmaInspectionRecord.fromJson(Map<String, dynamic> json) {
    return RmaInspectionRecord(
      id: (json['id'] as num?)?.toInt() ?? 0,
      pedidoId: (json['pedido_id'] as num?)?.toInt() ?? 0,
      pedidoItemId: (json['pedido_item_id'] as num?)?.toInt() ?? 0,
      notaPedido: json['nota_pedido']?.toString() ?? '',
      productCode: json['product_code']?.toString() ?? '',
      descripcion: json['descripcion']?.toString() ?? '',
      cantidadVendible: (json['cantidad_vendible'] as num?)?.toInt() ?? 0,
      cantidadCuarentena: (json['cantidad_cuarentena'] as num?)?.toInt() ?? 0,
      cantidadMerma: (json['cantidad_merma'] as num?)?.toInt() ?? 0,
      motivo: json['motivo']?.toString() ?? '',
      ubicacionCuarentena: json['ubicacion_cuarentena']?.toString() ?? 'CUARENTENA',
      usuario: json['usuario']?.toString() ?? '',
      createdAt: json['created_at']?.toString() ?? '',
    );
  }
}

/// Representa un artículo contenido en un pedido.
class OrderItem {
  final String codigo;
  final String descripcion;
  final int cantidad;

  const OrderItem({
    required this.codigo,
    required this.descripcion,
    required this.cantidad,
  });

  factory OrderItem.fromJson(Map<String, dynamic> json) {
    return OrderItem(
      codigo: json['codigo']?.toString() ?? '',
      descripcion: json['descripcion']?.toString() ?? '',
      cantidad: (json['cantidad'] as num?)?.toInt() ?? 0,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'codigo': codigo,
      'descripcion': descripcion,
      'cantidad': cantidad,
    };
  }
}

/// Representa un pedido en el flujo logístico de despacho.
class OrderDispatch {
  final int id;
  final String notaPedido;
  final String numeroPedido;
  final String cliente;
  final int bultos;
  final String logistica;
  final String armador;
  final String estadoDespacho;
  final String estadoCiclo;
  final String createdAt;
  final String despachadoAt;
  final String despachadoPor;
  final String entregadoAt;
  final String entregadoPor;
  final String numeroGuia;
  final String canal;
  final int? cierreId;
  final int? cierreMercadoId;
  final List<OrderItem> items;

  const OrderDispatch({
    required this.id,
    required this.notaPedido,
    this.numeroPedido = '',
    required this.cliente,
    required this.bultos,
    this.logistica = '',
    this.armador = '',
    required this.estadoDespacho,
    this.estadoCiclo = '',
    required this.createdAt,
    this.despachadoAt = '',
    this.despachadoPor = '',
    this.entregadoAt = '',
    this.entregadoPor = '',
    this.numeroGuia = '',
    this.canal = '',
    this.cierreId,
    this.cierreMercadoId,
    this.items = const [],
  });

  bool get isArmado => estadoDespacho.toLowerCase() == 'armado';
  bool get isDespachado => estadoDespacho.toLowerCase() == 'despachado';
  bool get isEntregado => estadoDespacho.toLowerCase() == 'entregado';
  String get estadoCicloEfectivo =>
      estadoCiclo.trim().isNotEmpty ? estadoCiclo.trim().toLowerCase() : estadoDespacho.trim().toLowerCase();
  bool get isEnBackorder => estadoCicloEfectivo == 'en_backorder';
  bool get isParcialmenteDespachado => estadoCicloEfectivo == 'parcialmente_despachado';
  bool get isDevuelto => estadoCicloEfectivo == 'devuelto';
  bool get hasGuia => numeroGuia.trim().isNotEmpty;
  bool get hasCanal => canal.trim().isNotEmpty;
  bool get isCerrado => cierreId != null || cierreMercadoId != null;

  factory OrderDispatch.fromJson(Map<String, dynamic> json) {
    final rawItems = json['items'] as List<dynamic>? ?? [];
    return OrderDispatch(
      id: json['id'] as int? ?? 0,
      notaPedido: json['nota_pedido']?.toString() ?? '',
      numeroPedido: json['numero_pedido']?.toString() ?? '',
      cliente: json['cliente']?.toString() ?? '',
      bultos: (json['bultos'] as num?)?.toInt() ?? 0,
      logistica: json['logistica']?.toString() ?? '',
      armador: json['armador']?.toString() ?? '',
      estadoDespacho: json['estado_despacho']?.toString() ?? 'armado',
      estadoCiclo: json['estado_ciclo']?.toString() ??
          json['estado_despacho']?.toString() ??
          'armado',
      createdAt: json['created_at']?.toString() ?? '',
      despachadoAt: json['despachado_at']?.toString() ?? '',
      despachadoPor: json['despachado_por']?.toString() ?? '',
      entregadoAt: json['entregado_at']?.toString() ?? '',
      entregadoPor: json['entregado_por']?.toString() ?? '',
      numeroGuia: json['numero_guia']?.toString() ?? '',
      canal: json['canal']?.toString() ?? '',
      cierreId: (json['cierre_id'] as num?)?.toInt(),
      cierreMercadoId: (json['cierre_mercado_id'] as num?)?.toInt(),
      items: rawItems
          .whereType<Map<String, dynamic>>()
          .map((i) => OrderItem.fromJson(i))
          .toList(),
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'nota_pedido': notaPedido,
      'numero_pedido': numeroPedido,
      'cliente': cliente,
      'bultos': bultos,
      'logistica': logistica,
      'armador': armador,
      'estado_despacho': estadoDespacho,
      'estado_ciclo': estadoCicloEfectivo,
      'created_at': createdAt,
      'despachado_at': despachadoAt,
      'despachado_por': despachadoPor,
      'entregado_at': entregadoAt,
      'entregado_por': entregadoPor,
      'numero_guia': numeroGuia,
      'canal': canal,
      if (cierreId != null) 'cierre_id': cierreId,
      if (cierreMercadoId != null) 'cierre_mercado_id': cierreMercadoId,
      'items': items.map((i) => i.toJson()).toList(),
    };
  }

  OrderDispatch copyWith({
    int? id,
    String? notaPedido,
    String? numeroPedido,
    String? cliente,
    int? bultos,
    String? logistica,
    String? armador,
    String? estadoDespacho,
    String? createdAt,
    String? despachadoAt,
    String? despachadoPor,
    String? entregadoAt,
    String? entregadoPor,
    String? numeroGuia,
    String? canal,
    int? cierreId,
    int? cierreMercadoId,
    List<OrderItem>? items,
  }) {
    return OrderDispatch(
      id: id ?? this.id,
      notaPedido: notaPedido ?? this.notaPedido,
      numeroPedido: numeroPedido ?? this.numeroPedido,
      cliente: cliente ?? this.cliente,
      bultos: bultos ?? this.bultos,
      logistica: logistica ?? this.logistica,
      armador: armador ?? this.armador,
      estadoDespacho: estadoDespacho ?? this.estadoDespacho,
      createdAt: createdAt ?? this.createdAt,
      despachadoAt: despachadoAt ?? this.despachadoAt,
      despachadoPor: despachadoPor ?? this.despachadoPor,
      entregadoAt: entregadoAt ?? this.entregadoAt,
      entregadoPor: entregadoPor ?? this.entregadoPor,
      numeroGuia: numeroGuia ?? this.numeroGuia,
      canal: canal ?? this.canal,
      cierreId: cierreId ?? this.cierreId,
      cierreMercadoId: cierreMercadoId ?? this.cierreMercadoId,
      items: items ?? this.items,
    );
  }
}

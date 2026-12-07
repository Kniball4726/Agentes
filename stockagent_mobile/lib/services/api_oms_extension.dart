part of 'api_service.dart';

/// Extensión OMS (Features 006, 007 y 008): envíos parciales, línea de tiempo,
/// pedidos estancados SLA, cola FIFO de backorders e inspecciones RMA.
extension ApiOmsExtension on ApiService {
  Future<List<PartialShipment>> getOrderShipments(int pedidoId) async {
    final res = await _send('GET', '/api/v1/despacho/pedidos/$pedidoId/envios');
    if (res is Map<String, dynamic> && res['envios'] is List) {
      return (res['envios'] as List<dynamic>)
          .whereType<Map<String, dynamic>>()
          .map(PartialShipment.fromJson)
          .toList();
    }
    return [];
  }

  Future<PartialShipment> advanceShipmentStatus(
    int envioId, {
    required String nuevoEstado,
  }) async {
    final res = await _send(
      'POST',
      '/api/v1/despacho/envios/$envioId/estado',
      body: {'nuevo_estado': nuevoEstado.trim().toLowerCase()},
    );
    if (res is Map<String, dynamic>) {
      return PartialShipment.fromJson(res);
    }
    throw ApiException(500, 'Respuesta inesperada al actualizar envío parcial.');
  }

  Future<List<OrderTimelineEvent>> getOrderTimeline(int pedidoId) async {
    final res = await _send('GET', '/api/v1/despacho/pedidos/$pedidoId/eventos');
    if (res is Map<String, dynamic> && res['eventos'] is List) {
      return (res['eventos'] as List<dynamic>)
          .whereType<Map<String, dynamic>>()
          .map(OrderTimelineEvent.fromJson)
          .toList();
    }
    return [];
  }

  Future<List<StaleOrderAlert>> getStaleOrders({int horas = 48, int limit = 50}) async {
    final res = await _send(
      'GET',
      '/api/v1/despacho/estancados',
      queryParams: {
        'horas': horas.toString(),
        'limit': limit.toString(),
      },
    );
    if (res is Map<String, dynamic> && res['pedidos'] is List) {
      return (res['pedidos'] as List<dynamic>)
          .whereType<Map<String, dynamic>>()
          .map(StaleOrderAlert.fromJson)
          .toList();
    }
    return [];
  }

  Future<List<BackorderItem>> getBackorders({
    bool soloActivos = true,
    String? productCode,
    int limit = 100,
  }) async {
    final params = <String, String>{
      'solo_activos': soloActivos.toString(),
      'limit': limit.toString(),
      if (productCode != null && productCode.trim().isNotEmpty)
        'product_code': productCode.trim(),
    };
    final res = await _send(
      'GET',
      '/api/v1/despacho/backorders',
      queryParams: params,
    );
    if (res is Map<String, dynamic> && res['backorders'] is List) {
      return (res['backorders'] as List<dynamic>)
          .whereType<Map<String, dynamic>>()
          .map(BackorderItem.fromJson)
          .toList();
    }
    return [];
  }

  Future<List<RmaInspectionRecord>> getOrderRmaInspections(int pedidoId) async {
    final res = await _send('GET', '/api/v1/despacho/pedidos/$pedidoId/rma-inspeccion');
    if (res is Map<String, dynamic> && res['registros'] is List) {
      return (res['registros'] as List<dynamic>)
          .whereType<Map<String, dynamic>>()
          .map(RmaInspectionRecord.fromJson)
          .toList();
    }
    return [];
  }
}

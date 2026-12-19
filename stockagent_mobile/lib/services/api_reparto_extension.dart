part of 'api_service.dart';

// Implementación REST v1 desacoplada para el módulo de reparto de cadete (`cadete`, Features 028–030).
// Delegada desde métodos virtuales de `ApiService` para permitir mocking polimórfico en pruebas.

Future<MisAsignacionesData> _obtenerMisAsignacionesReparto(ApiService api) async {
  final data = await api._send('GET', '/api/v1/reparto/mis-asignaciones');
  return MisAsignacionesData.fromJson(data as Map<String, dynamic>);
}

Future<AceptarLoteRepartoResult> _aceptarLoteReparto(
  ApiService api, {
  required String clientTxId,
  List<String> codigosORemitos = const [],
  List<int> pedidoIds = const [],
  String? acceptedAt,
}) async {
  final body = <String, dynamic>{
    'client_tx_id': clientTxId,
    'codigos_o_remitos': codigosORemitos,
    'pedido_ids': pedidoIds,
    if (acceptedAt != null && acceptedAt.isNotEmpty) 'accepted_at': acceptedAt,
  };
  final data = await api._send('POST', '/api/v1/reparto/aceptar-lote', body: body);
  return AceptarLoteRepartoResult.fromJson(data as Map<String, dynamic>);
}

Future<EntregarPedidoRepartoResult> _entregarPedidoReparto(
  ApiService api, {
  required int pedidoId,
  required String clientTxId,
  String? deliveredAt,
  double? lat,
  double? lng,
  double? accuracyM,
  bool forzarExcepcion = false,
  String motivoExcepcion = '',
}) async {
  final body = <String, dynamic>{
    'client_tx_id': clientTxId,
    if (deliveredAt != null && deliveredAt.isNotEmpty) 'delivered_at': deliveredAt,
    if (lat != null) 'lat': lat,
    if (lng != null) 'lng': lng,
    if (accuracyM != null) 'accuracy_m': accuracyM,
    'forzar_excepcion': forzarExcepcion,
    if (motivoExcepcion.isNotEmpty) 'motivo_excepcion': motivoExcepcion,
  };
  final data = await api._send(
    'POST',
    '/api/v1/reparto/pedidos/$pedidoId/entregar',
    body: body,
  );
  return EntregarPedidoRepartoResult.fromJson(data as Map<String, dynamic>);
}

Future<bool> _reportarUbicacionReparto(
  ApiService api, {
  required double lat,
  required double lng,
  double? accuracyM,
  String? reportedAt,
}) async {
  final body = <String, dynamic>{
    'lat': lat,
    'lng': lng,
    if (accuracyM != null) 'accuracy_m': accuracyM,
    if (reportedAt != null && reportedAt.isNotEmpty) 'reported_at': reportedAt,
  };
  final data = await api._send('POST', '/api/v1/reparto/ubicacion', body: body);
  final map = data as Map<String, dynamic>? ?? const {};
  return map['activo'] as bool? ?? false;
}

Future<void> _detenerUbicacionReparto(ApiService api) async {
  await api._send('POST', '/api/v1/reparto/ubicacion/detener');
}

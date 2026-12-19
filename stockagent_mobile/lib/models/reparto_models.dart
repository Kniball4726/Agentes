/// Modelos de datos para el flujo de reparto de cadete (`cadete`, Feature 029).

class DepositoReparto {
  final String nombre;
  final String direccion;
  final double lat;
  final double lng;

  const DepositoReparto({
    required this.nombre,
    required this.direccion,
    required this.lat,
    required this.lng,
  });

  factory DepositoReparto.fromJson(Map<String, dynamic> json) {
    return DepositoReparto(
      nombre: json['nombre'] as String? ?? 'Depósito Pasteur',
      direccion: json['direccion'] as String? ?? '',
      lat: (json['lat'] as num?)?.toDouble() ?? -34.60069,
      lng: (json['lng'] as num?)?.toDouble() ?? -58.40195,
    );
  }
}

class AsignacionReparto {
  final int pedidoId;
  final String notaPedido;
  final String cliente;
  final String direccion;
  final String logistica;
  final int bultos;
  final String estadoAsignacion;
  final String estadoDespacho;
  final double? lat;
  final double? lng;
  final bool tieneCoordenadas;
  final double? distanciaKm;
  final String asignadoAt;
  final String aceptadoAt;
  final String entregadoAt;

  const AsignacionReparto({
    required this.pedidoId,
    required this.notaPedido,
    required this.cliente,
    required this.direccion,
    this.logistica = '',
    required this.bultos,
    required this.estadoAsignacion,
    required this.estadoDespacho,
    this.lat,
    this.lng,
    required this.tieneCoordenadas,
    this.distanciaKm,
    this.asignadoAt = '',
    this.aceptadoAt = '',
    this.entregadoAt = '',
  });

  bool get esPendienteAceptacion => estadoAsignacion == 'pendiente_aceptacion';
  bool get estaEnReparto => estadoAsignacion == 'aceptado';
  bool get estaEntregado => estadoAsignacion == 'entregado';

  AsignacionReparto copyWith({
    String? estadoAsignacion,
    String? estadoDespacho,
    String? aceptadoAt,
    String? entregadoAt,
  }) {
    return AsignacionReparto(
      pedidoId: pedidoId,
      notaPedido: notaPedido,
      cliente: cliente,
      direccion: direccion,
      logistica: logistica,
      bultos: bultos,
      estadoAsignacion: estadoAsignacion ?? this.estadoAsignacion,
      estadoDespacho: estadoDespacho ?? this.estadoDespacho,
      lat: lat,
      lng: lng,
      tieneCoordenadas: tieneCoordenadas,
      distanciaKm: distanciaKm,
      asignadoAt: asignadoAt,
      aceptadoAt: aceptadoAt ?? this.aceptadoAt,
      entregadoAt: entregadoAt ?? this.entregadoAt,
    );
  }

  factory AsignacionReparto.fromJson(Map<String, dynamic> json) {
    final latVal = (json['lat'] as num?)?.toDouble();
    final lngVal = (json['lng'] as num?)?.toDouble();
    final tiene = (json['tiene_coordenadas'] as bool?) ?? (latVal != null && lngVal != null);
    return AsignacionReparto(
      pedidoId: (json['pedido_id'] as num?)?.toInt() ?? 0,
      notaPedido: json['nota_pedido'] as String? ?? '',
      cliente: json['cliente'] as String? ?? '',
      direccion: json['direccion'] as String? ?? '',
      logistica: json['logistica'] as String? ?? '',
      bultos: (json['bultos'] as num?)?.toInt() ?? 1,
      estadoAsignacion: json['estado_asignacion'] as String? ?? 'pendiente_aceptacion',
      estadoDespacho: json['estado_despacho'] as String? ?? 'armado',
      lat: latVal,
      lng: lngVal,
      tieneCoordenadas: tiene,
      distanciaKm: (json['distancia_km'] as num?)?.toDouble(),
      asignadoAt: json['asignado_at'] as String? ?? '',
      aceptadoAt: json['aceptado_at'] as String? ?? '',
      entregadoAt: json['entregado_at'] as String? ?? '',
    );
  }
}

class MisAsignacionesData {
  final DepositoReparto deposito;
  final int radioEntregaMetros;
  final bool gpsActivo;
  final List<AsignacionReparto> pendientes;
  final List<AsignacionReparto> enReparto;

  const MisAsignacionesData({
    required this.deposito,
    this.radioEntregaMetros = 200,
    required this.gpsActivo,
    required this.pendientes,
    required this.enReparto,
  });

  factory MisAsignacionesData.fromJson(Map<String, dynamic> json) {
    final depRaw = json['deposito'] as Map<String, dynamic>? ?? const {};
    final pendRaw = json['pendientes'] as List<dynamic>? ?? const [];
    final repRaw = json['en_reparto'] as List<dynamic>? ?? const [];
    return MisAsignacionesData(
      deposito: DepositoReparto.fromJson(depRaw),
      radioEntregaMetros: (json['radio_entrega_metros'] as num?)?.toInt() ?? 200,
      gpsActivo: json['gps_activo'] as bool? ?? false,
      pendientes: pendRaw
          .whereType<Map<String, dynamic>>()
          .map(AsignacionReparto.fromJson)
          .toList(),
      enReparto: repRaw
          .whereType<Map<String, dynamic>>()
          .map(AsignacionReparto.fromJson)
          .toList(),
    );
  }
}

class RechazoAceptacionReparto {
  final String entrada;
  final String motivo;

  const RechazoAceptacionReparto({
    required this.entrada,
    required this.motivo,
  });

  factory RechazoAceptacionReparto.fromJson(Map<String, dynamic> json) {
    return RechazoAceptacionReparto(
      entrada: json['entrada'] as String? ?? '',
      motivo: json['motivo'] as String? ?? '',
    );
  }
}

class AceptarLoteRepartoResult {
  final bool ok;
  final bool duplicadoIdempotente;
  final List<int> aceptados;
  final List<int> yaAceptados;
  final List<RechazoAceptacionReparto> rechazados;
  final int totalEnReparto;

  const AceptarLoteRepartoResult({
    required this.ok,
    required this.duplicadoIdempotente,
    required this.aceptados,
    required this.yaAceptados,
    required this.rechazados,
    required this.totalEnReparto,
  });

  factory AceptarLoteRepartoResult.fromJson(Map<String, dynamic> json) {
    final ac = (json['aceptados'] as List<dynamic>? ?? const [])
        .map((e) => (e as num).toInt())
        .toList();
    final ya = (json['ya_aceptados'] as List<dynamic>? ?? const [])
        .map((e) => (e as num).toInt())
        .toList();
    final rej = (json['rechazados'] as List<dynamic>? ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(RechazoAceptacionReparto.fromJson)
        .toList();
    return AceptarLoteRepartoResult(
      ok: json['ok'] as bool? ?? false,
      duplicadoIdempotente: json['duplicado_idempotente'] as bool? ?? false,
      aceptados: ac,
      yaAceptados: ya,
      rechazados: rej,
      totalEnReparto: (json['total_en_reparto'] as num?)?.toInt() ?? 0,
    );
  }
}

class EntregarPedidoRepartoResult {
  final bool ok;
  final bool duplicadoIdempotente;
  final int pedidoId;
  final String notaPedido;
  final String entregadoAt;
  final bool sincronizacionTardia;
  final bool gpsDetenidoAuto;
  final String geofenceEstado;
  final bool esExcepcion;
  final double? distanciaM;
  final String motivoExcepcion;

  const EntregarPedidoRepartoResult({
    required this.ok,
    required this.duplicadoIdempotente,
    required this.pedidoId,
    required this.notaPedido,
    required this.entregadoAt,
    required this.sincronizacionTardia,
    required this.gpsDetenidoAuto,
    this.geofenceEstado = '',
    this.esExcepcion = false,
    this.distanciaM,
    this.motivoExcepcion = '',
  });

  factory EntregarPedidoRepartoResult.fromJson(Map<String, dynamic> json) {
    return EntregarPedidoRepartoResult(
      ok: json['ok'] as bool? ?? false,
      duplicadoIdempotente: json['duplicado_idempotente'] as bool? ?? false,
      pedidoId: (json['pedido_id'] as num?)?.toInt() ?? 0,
      notaPedido: json['nota_pedido'] as String? ?? '',
      entregadoAt: json['entregado_at'] as String? ?? '',
      sincronizacionTardia: json['sincronizacion_tardia'] as bool? ?? false,
      gpsDetenidoAuto: json['gps_detenido_auto'] as bool? ?? false,
      geofenceEstado: json['geofence_estado'] as String? ?? '',
      esExcepcion: json['es_excepcion'] as bool? ?? false,
      distanciaM: (json['distancia_m'] as num?)?.toDouble(),
      motivoExcepcion: json['motivo_excepcion'] as String? ?? '',
    );
  }
}

class RepartoOfflineJob {
  final String tipo; // 'aceptar_lote' | 'entregar'
  final String clientTxId;
  final String timestamp;
  final int? pedidoId;
  final List<int> pedidoIds;
  final List<String> codigosORemitos;
  final double? lat;
  final double? lng;
  final double? accuracyM;
  final bool forzarExcepcion;
  final String motivoExcepcion;

  const RepartoOfflineJob({
    required this.tipo,
    required this.clientTxId,
    required this.timestamp,
    this.pedidoId,
    this.pedidoIds = const [],
    this.codigosORemitos = const [],
    this.lat,
    this.lng,
    this.accuracyM,
    this.forzarExcepcion = false,
    this.motivoExcepcion = '',
  });

  Map<String, dynamic> toJson() => {
        'tipo': tipo,
        'client_tx_id': clientTxId,
        'timestamp': timestamp,
        'pedido_id': pedidoId,
        'pedido_ids': pedidoIds,
        'codigos_o_remitos': codigosORemitos,
        'lat': lat,
        'lng': lng,
        'accuracy_m': accuracyM,
        'forzar_excepcion': forzarExcepcion,
        'motivo_excepcion': motivoExcepcion,
      };

  factory RepartoOfflineJob.fromJson(Map<String, dynamic> json) {
    return RepartoOfflineJob(
      tipo: json['tipo'] as String? ?? 'entregar',
      clientTxId: json['client_tx_id'] as String? ?? '',
      timestamp: json['timestamp'] as String? ?? '',
      pedidoId: (json['pedido_id'] as num?)?.toInt(),
      pedidoIds: (json['pedido_ids'] as List<dynamic>? ?? const [])
          .map((e) => (e as num).toInt())
          .toList(),
      codigosORemitos: (json['codigos_o_remitos'] as List<dynamic>? ?? const [])
          .map((e) => e.toString())
          .toList(),
      lat: (json['lat'] as num?)?.toDouble(),
      lng: (json['lng'] as num?)?.toDouble(),
      accuracyM: (json['accuracy_m'] as num?)?.toDouble(),
      forzarExcepcion: json['forzar_excepcion'] as bool? ?? false,
      motivoExcepcion: json['motivo_excepcion'] as String? ?? '',
    );
  }
}

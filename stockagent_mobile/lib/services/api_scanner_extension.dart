part of 'api_service.dart';

/// Extensión REST v1 para el Terminal Lector Móvil (`/api/v1/escaner/*`, Feature 024).
extension ApiScannerExtension on ApiService {
  Future<ScannerMotivosConfig> getScannerMotivos() async {
    final res = await _send('GET', '/api/v1/escaner/motivos');
    if (res is Map<String, dynamic>) {
      return ScannerMotivosConfig.fromJson(res);
    }
    return ScannerMotivosConfig.fallback;
  }

  Future<ScannerOperationResult> submitCargaProductos({
    required String clientTxId,
    required List<Map<String, dynamic>> items,
    String observacion = '',
  }) async {
    return _submitScannerBatch(
      '/api/v1/escaner/carga-productos',
      clientTxId: clientTxId,
      items: items,
      observacion: observacion,
    );
  }

  Future<ScannerOperationResult> submitMercadoLibre({
    required String clientTxId,
    required List<Map<String, dynamic>> items,
    String observacion = '',
  }) async {
    return _submitScannerBatch(
      '/api/v1/escaner/mercado-libre',
      clientTxId: clientTxId,
      items: items,
      observacion: observacion,
    );
  }

  Future<ScannerOperationResult> submitMercadoFull({
    required String clientTxId,
    required List<Map<String, dynamic>> items,
    String observacion = '',
  }) async {
    return _submitScannerBatch(
      '/api/v1/escaner/mercado-full',
      clientTxId: clientTxId,
      items: items,
      observacion: observacion,
    );
  }

  Future<ScannerOperationResult> _submitScannerBatch(
    String path, {
    required String clientTxId,
    required List<Map<String, dynamic>> items,
    String observacion = '',
  }) async {
    final res = await _send(
      'POST',
      path,
      body: {
        'client_tx_id': clientTxId.trim(),
        'items': items,
        'observacion': observacion.trim(),
      },
      timeout: const Duration(seconds: 15),
    );
    if (res is Map<String, dynamic>) {
      return ScannerOperationResult.fromJson(res);
    }
    throw ApiException(500, 'Respuesta inesperada al confirmar lote de escaneo.');
  }

  Future<ScannerOperationResult> submitEntradaRapida({
    required String clientTxId,
    required String codigo,
    required int cantidad,
    required String motivo,
    String observacion = '',
  }) async {
    return _submitQuickMovement(
      '/api/v1/escaner/entrada',
      clientTxId: clientTxId,
      codigo: codigo,
      cantidad: cantidad,
      motivo: motivo,
      observacion: observacion,
    );
  }

  Future<ScannerOperationResult> submitSalidaRapida({
    required String clientTxId,
    required String codigo,
    required int cantidad,
    required String motivo,
    String observacion = '',
  }) async {
    return _submitQuickMovement(
      '/api/v1/escaner/salida',
      clientTxId: clientTxId,
      codigo: codigo,
      cantidad: cantidad,
      motivo: motivo,
      observacion: observacion,
    );
  }

  Future<ScannerOperationResult> _submitQuickMovement(
    String path, {
    required String clientTxId,
    required String codigo,
    required int cantidad,
    required String motivo,
    String observacion = '',
  }) async {
    final res = await _send(
      'POST',
      path,
      body: {
        'client_tx_id': clientTxId.trim(),
        'codigo': codigo.trim(),
        'cantidad': cantidad,
        'motivo': motivo.trim(),
        'observacion': observacion.trim(),
      },
      timeout: const Duration(seconds: 12),
    );
    if (res is Map<String, dynamic>) {
      return ScannerOperationResult.fromJson(res);
    }
    throw ApiException(500, 'Respuesta inesperada al registrar movimiento rápido.');
  }

  /// Despacha un trabajo encolado offline hacia su endpoint correspondiente.
  Future<ScannerOperationResult> dispatchOfflineScannerJob(
    ScannerOfflineJob job,
  ) async {
    switch (job.mode) {
      case ScannerMode.cargaProductos:
        return submitCargaProductos(
          clientTxId: job.clientTxId,
          items: job.items,
          observacion: job.observacion,
        );
      case ScannerMode.mercadoLibre:
        return submitMercadoLibre(
          clientTxId: job.clientTxId,
          items: job.items,
          observacion: job.observacion,
        );
      case ScannerMode.mercadoFull:
        return submitMercadoFull(
          clientTxId: job.clientTxId,
          items: job.items,
          observacion: job.observacion,
        );
      case ScannerMode.entradaRapida:
        final first = job.items.first;
        return submitEntradaRapida(
          clientTxId: job.clientTxId,
          codigo: first['codigo'].toString(),
          cantidad: (first['cantidad'] as num).toInt(),
          motivo: job.motivo,
          observacion: job.observacion,
        );
      case ScannerMode.salidaRapida:
        final first = job.items.first;
        return submitSalidaRapida(
          clientTxId: job.clientTxId,
          codigo: first['codigo'].toString(),
          cantidad: (first['cantidad'] as num).toInt(),
          motivo: job.motivo,
          observacion: job.observacion,
        );
      case ScannerMode.controlFull:
      case ScannerMode.controlFabrica:
      case ScannerMode.despachoQr:
      case ScannerMode.verStock:
        throw ApiException(400, 'Modo ${job.mode.id} no utiliza cola de stock.');
    }
  }

  // --- Control Guiado Mercado Full e Ingreso de Fábrica (RF-13) ---

  Future<List<GuidedPlanSummary>> listGuidedPlans(String tipo) async {
    final res = await _send('GET', '/api/v1/escaner/planes/$tipo');
    if (res is Map<String, dynamic> && res['planes'] is List) {
      return (res['planes'] as List<dynamic>)
          .whereType<Map<String, dynamic>>()
          .map(GuidedPlanSummary.fromJson)
          .toList();
    }
    return [];
  }

  Future<GuidedPlanScanResult> getGuidedPlanDetail(
    String tipo,
    int planId,
  ) async {
    final res = await _send('GET', '/api/v1/escaner/planes/$tipo/$planId');
    if (res is Map<String, dynamic>) {
      return GuidedPlanScanResult.fromJson({...res, 'ok': true});
    }
    throw ApiException(500, 'No se pudo obtener el detalle del plan #$planId.');
  }

  Future<GuidedPlanScanResult> scanGuidedPlanItem({
    required String tipo,
    required int planId,
    required String codigo,
    int cantidad = 1,
  }) async {
    final res = await _send(
      'POST',
      '/api/v1/escaner/planes/$tipo/$planId/escanear',
      body: {'codigo': codigo.trim(), 'cantidad': cantidad},
    );
    if (res is Map<String, dynamic>) {
      return GuidedPlanScanResult.fromJson(res);
    }
    throw ApiException(500, 'Error registrando escaneo en el plan #$planId.');
  }

  Future<GuidedPlanScanResult> adjustGuidedPlanItem({
    required String tipo,
    required int planId,
    required String codigo,
    required int nuevaCantidad,
  }) async {
    final encoded = Uri.encodeComponent(codigo.trim());
    final res = await _send(
      'PUT',
      '/api/v1/escaner/planes/$tipo/$planId/items/$encoded',
      body: {'nueva_cantidad': nuevaCantidad},
    );
    if (res is Map<String, dynamic>) {
      return GuidedPlanScanResult.fromJson(res);
    }
    throw ApiException(500, 'Error ajustando cantidad en el plan #$planId.');
  }

  Future<GuidedPlanCloseResult> closeGuidedPlan({
    required String tipo,
    required int planId,
    required String tipoCierre,
  }) async {
    final res = await _send(
      'POST',
      '/api/v1/escaner/planes/$tipo/$planId/cerrar',
      body: {'tipo_cierre': tipoCierre},
      timeout: const Duration(seconds: 20),
    );
    if (res is Map<String, dynamic>) {
      return GuidedPlanCloseResult.fromJson(res);
    }
    throw ApiException(500, 'Error al cerrar el plan #$planId.');
  }
}

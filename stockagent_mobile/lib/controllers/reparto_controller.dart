import 'dart:convert';
import 'dart:math';

import 'package:flutter/foundation.dart';

import '../models/reparto_models.dart';
import '../services/api_service.dart';
import '../services/storage_service.dart';

/// Extrae el número de remito normalizado desde un QR (`REMITO:...|CLIENTE:...`) o texto plano.
String extraerRemitoDesdeQr(String raw) {
  final limpio = raw.trim();
  final match = RegExp(r'REMITO:\s*([^|]+)', caseSensitive: false).firstMatch(limpio);
  return (match != null ? match.group(1)!.trim() : limpio).toUpperCase();
}

String _formatLocalTimestamp(DateTime dt) {
  String p2(int n) => n.toString().padLeft(2, '0');
  return '${dt.year}-${p2(dt.month)}-${p2(dt.day)} ${p2(dt.hour)}:${p2(dt.minute)}:${p2(dt.second)}';
}

/// Calcula la distancia Haversine en metros entre dos coordenadas geográficas.
double calcularDistanciaMetros(double lat1, double lng1, double lat2, double lng2) {
  const double radioTierraM = 6371000.0;
  final dLat = (lat2 - lat1) * pi / 180.0;
  final dLng = (lng2 - lng1) * pi / 180.0;
  final a = sin(dLat / 2) * sin(dLat / 2) +
      cos(lat1 * pi / 180.0) * cos(lat2 * pi / 180.0) * sin(dLng / 2) * sin(dLng / 2);
  return radioTierraM * 2 * atan2(sqrt(a), sqrt(1 - a));
}

/// Estado local de geofencing para habilitar 'Registrar Entrega' o exigir excepción auditada.
class GeofenceEvaluacion {
  final bool puedeEntregarNormal;
  final double? distanciaMetros;
  final String estado; // 'dentro_radio' | 'fuera_de_radio' | 'sin_coordenadas_cliente' | 'sin_gps'
  final String etiqueta;

  const GeofenceEvaluacion({
    required this.puedeEntregarNormal,
    required this.distanciaMetros,
    required this.estado,
    required this.etiqueta,
  });
}

/// Controlador desacoplado de reparto del cadete (`cadete`, Feature 029) con geofencing y cola offline FIFO.
class RepartoController extends ChangeNotifier {
  final ApiService apiService;
  final StorageService storageService;
  final String username;

  DepositoReparto deposito = const DepositoReparto(
    nombre: 'Depósito Pasteur',
    direccion: 'Pasteur 731, Buenos Aires, Argentina',
    lat: -34.60069,
    lng: -58.40195,
  );
  int radioEntregaMetros = 200;
  double? currentLat;
  double? currentLng;
  double? currentAccuracyM;
  List<AsignacionReparto> pendientes = [];
  List<AsignacionReparto> enReparto = [];
  final Set<int> seleccionadosIds = <int>{};
  bool loading = false;
  bool syncing = false;
  String? lastError;

  RepartoController({
    required this.apiService,
    required this.storageService,
    required this.username,
  });

  void actualizarPosicionLocal(double lat, double lng, double? accuracyM) {
    currentLat = lat;
    currentLng = lng;
    currentAccuracyM = accuracyM;
    notifyListeners();
  }

  GeofenceEvaluacion evaluarGeofence(AsignacionReparto parada) {
    if (!parada.tieneCoordenadas || parada.lat == null || parada.lng == null) {
      return const GeofenceEvaluacion(
        puedeEntregarNormal: false,
        distanciaMetros: null,
        estado: 'sin_coordenadas_cliente',
        etiqueta: 'Sin coordenadas del cliente · Usar excepción',
      );
    }
    if (currentLat == null || currentLng == null) {
      return const GeofenceEvaluacion(
        puedeEntregarNormal: false,
        distanciaMetros: null,
        estado: 'sin_gps',
        etiqueta: 'Esperando señal GPS...',
      );
    }
    final distM = calcularDistanciaMetros(currentLat!, currentLng!, parada.lat!, parada.lng!);
    if (distM <= radioEntregaMetros) {
      return GeofenceEvaluacion(
        puedeEntregarNormal: true,
        distanciaMetros: distM,
        estado: 'dentro_radio',
        etiqueta: 'En destino (a ${distM.round()} m)',
      );
    }
    return GeofenceEvaluacion(
      puedeEntregarNormal: false,
      distanciaMetros: distM,
      estado: 'fuera_de_radio',
      etiqueta: 'A ${distM.round()} m (radio: $radioEntregaMetros m)',
    );
  }

  List<AsignacionReparto> get paradasConCoordenadas =>
      enReparto.where((p) => p.tieneCoordenadas && p.lat != null && p.lng != null).toList();

  List<AsignacionReparto> get paradasSinCoordenadas =>
      enReparto.where((p) => !p.tieneCoordenadas || p.lat == null || p.lng == null).toList();

  String _generarTxId(String prefijo) {
    final rnd = Random().nextInt(999999).toString().padLeft(6, '0');
    return 'mob-$prefijo-${DateTime.now().millisecondsSinceEpoch}-$rnd';
  }

  List<RepartoOfflineJob> leerColaOffline() {
    final raw = storageService.getOfflineRepartoQueue(username: username);
    if (raw == null || raw.trim().isEmpty) return const [];
    try {
      final decoded = jsonDecode(raw) as List<dynamic>;
      return decoded
          .whereType<Map<String, dynamic>>()
          .map(RepartoOfflineJob.fromJson)
          .toList();
    } catch (_) {
      return const [];
    }
  }

  Future<void> _guardarColaOffline(List<RepartoOfflineJob> jobs) async {
    await storageService.saveOfflineRepartoQueue(
      jsonEncode(jobs.map((j) => j.toJson()).toList()),
      username: username,
    );
  }

  Future<void> _encolarOffline(RepartoOfflineJob job) async {
    final jobs = List<RepartoOfflineJob>.from(leerColaOffline())..add(job);
    await _guardarColaOffline(jobs);
    notifyListeners();
  }

  Future<void> cargarAsignaciones() async {
    loading = true;
    lastError = null;
    notifyListeners();
    try {
      final data = await apiService.obtenerMisAsignacionesReparto();
      deposito = data.deposito;
      radioEntregaMetros = data.radioEntregaMetros;
      pendientes = List<AsignacionReparto>.from(data.pendientes);
      enReparto = List<AsignacionReparto>.from(data.enReparto);
      final validPendIds = pendientes.map((p) => p.pedidoId).toSet();
      seleccionadosIds.removeWhere((id) => !validPendIds.contains(id));
    } catch (e) {
      lastError = e.toString();
    } finally {
      loading = false;
      notifyListeners();
    }
  }

  /// Selecciona un pedido pendiente desde un QR o texto escaneado con validación local inmediata.
  ({bool ok, String mensaje}) agregarPorEscaneoQr(String rawQr) {
    final remito = extraerRemitoDesdeQr(rawQr);
    if (remito.isEmpty) {
      return (ok: false, mensaje: 'Código QR vacío o inválido.');
    }
    AsignacionReparto? encontrado;
    for (final p in pendientes) {
      if (p.notaPedido.trim().toUpperCase() == remito) {
        encontrado = p;
        break;
      }
    }
    if (encontrado == null) {
      for (final p in enReparto) {
        if (p.notaPedido.trim().toUpperCase() == remito) {
          return (ok: false, mensaje: 'El pedido #$remito ya está en tu reparto activo.');
        }
      }
      return (ok: false, mensaje: 'El remito #$remito no está asignado a tu cuenta.');
    }
    if (seleccionadosIds.contains(encontrado.pedidoId)) {
      return (ok: false, mensaje: 'El pedido #$remito ya fue incluido en la selección.');
    }
    seleccionadosIds.add(encontrado.pedidoId);
    notifyListeners();
    return (ok: true, mensaje: 'Agregado #$remito (${encontrado.cliente}).');
  }

  void toggleSeleccion(int pedidoId) {
    if (seleccionadosIds.contains(pedidoId)) {
      seleccionadosIds.remove(pedidoId);
    } else {
      seleccionadosIds.add(pedidoId);
    }
    notifyListeners();
  }

  Future<({bool ok, bool offline, String mensaje})> confirmarAceptacionLote() async {
    if (seleccionadosIds.isEmpty) {
      return (ok: false, offline: false, mensaje: 'Escaneá o seleccioná al menos un pedido.');
    }
    final ids = seleccionadosIds.toList()..sort();
    final txId = _generarTxId('acep');
    final nowTs = _formatLocalTimestamp(DateTime.now());
    try {
      final res = await apiService.aceptarLoteReparto(
        clientTxId: txId,
        pedidoIds: ids,
        acceptedAt: nowTs,
      );
      seleccionadosIds.clear();
      await cargarAsignaciones();
      final msgRej = res.rechazados.isNotEmpty
          ? ' (${res.rechazados.length} rechazado(s)).'
          : '.';
      return (
        ok: true,
        offline: false,
        mensaje: 'Aceptado(s) ${res.aceptados.length} pedido(s)$msgRej',
      );
    } on ApiException catch (e) {
      if (e.statusCode == 0 || e.statusCode == 408 || e.statusCode >= 502) {
        await _encolarOffline(
          RepartoOfflineJob(
            tipo: 'aceptar_lote',
            clientTxId: txId,
            timestamp: nowTs,
            pedidoIds: ids,
          ),
        );
        _moverLocalAEnReparto(ids, nowTs);
        return (
          ok: true,
          offline: true,
          mensaje: 'Sin conexión: aceptación guardada offline y se enviará al reconectar.',
        );
      }
      return (ok: false, offline: false, mensaje: e.message);
    } catch (_) {
      await _encolarOffline(
        RepartoOfflineJob(
          tipo: 'aceptar_lote',
          clientTxId: txId,
          timestamp: nowTs,
          pedidoIds: ids,
        ),
      );
      _moverLocalAEnReparto(ids, nowTs);
      return (
        ok: true,
        offline: true,
        mensaje: 'Sin conexión: aceptación guardada offline y se enviará al reconectar.',
      );
    }
  }

  void _moverLocalAEnReparto(List<int> ids, String nowTs) {
    final setIds = ids.toSet();
    final movidos = pendientes
        .where((p) => setIds.contains(p.pedidoId))
        .map((p) => p.copyWith(estadoAsignacion: 'aceptado', aceptadoAt: nowTs))
        .toList();
    pendientes.removeWhere((p) => setIds.contains(p.pedidoId));
    enReparto.addAll(movidos);
    seleccionadosIds.clear();
    notifyListeners();
  }

  Future<({bool ok, bool offline, bool gpsDetenidoAuto, String mensaje})> confirmarEntrega(
    AsignacionReparto parada, {
    bool forzarExcepcion = false,
    String motivoExcepcion = '',
  }) async {
    final motivoLimpio = motivoExcepcion.trim();
    final eval = evaluarGeofence(parada);
    if (!eval.puedeEntregarNormal && !forzarExcepcion) {
      return (
        ok: false,
        offline: false,
        gpsDetenidoAuto: false,
        mensaje: 'Aún no estás en el radio de entrega (${eval.etiqueta}). Usá "Registrar con excepción".',
      );
    }
    if (forzarExcepcion && motivoLimpio.length < 5) {
      return (
        ok: false,
        offline: false,
        gpsDetenidoAuto: false,
        mensaje: 'Indicá un motivo de al menos 5 caracteres para la excepción.',
      );
    }

    final txId = _generarTxId('entr');
    final nowTs = _formatLocalTimestamp(DateTime.now());
    final latCaptura = currentLat;
    final lngCaptura = currentLng;
    final accCaptura = currentAccuracyM;

    try {
      final res = await apiService.entregarPedidoReparto(
        pedidoId: parada.pedidoId,
        clientTxId: txId,
        deliveredAt: nowTs,
        lat: latCaptura,
        lng: lngCaptura,
        accuracyM: accCaptura,
        forzarExcepcion: forzarExcepcion,
        motivoExcepcion: motivoLimpio,
      );
      enReparto.removeWhere((p) => p.pedidoId == parada.pedidoId);
      notifyListeners();
      final tagExc = res.esExcepcion ? ' [excepción auditada]' : '';
      return (
        ok: true,
        offline: false,
        gpsDetenidoAuto: res.gpsDetenidoAuto || enReparto.isEmpty,
        mensaje: 'Entrega confirmada para #${parada.notaPedido} (${res.entregadoAt})$tagExc.',
      );
    } on ApiException catch (e) {
      if (e.statusCode == 0 || e.statusCode == 408 || e.statusCode >= 502) {
        await _encolarOffline(
          RepartoOfflineJob(
            tipo: 'entregar',
            clientTxId: txId,
            timestamp: nowTs,
            pedidoId: parada.pedidoId,
            lat: latCaptura,
            lng: lngCaptura,
            accuracyM: accCaptura,
            forzarExcepcion: forzarExcepcion,
            motivoExcepcion: motivoLimpio,
          ),
        );
        enReparto.removeWhere((p) => p.pedidoId == parada.pedidoId);
        notifyListeners();
        return (
          ok: true,
          offline: true,
          gpsDetenidoAuto: enReparto.isEmpty,
          mensaje: 'Sin señal: entrega guardada offline ($nowTs) y se sincronizará al reconectar.',
        );
      }
      return (ok: false, offline: false, gpsDetenidoAuto: false, mensaje: e.message);
    } catch (_) {
      await _encolarOffline(
        RepartoOfflineJob(
          tipo: 'entregar',
          clientTxId: txId,
          timestamp: nowTs,
          pedidoId: parada.pedidoId,
          lat: latCaptura,
          lng: lngCaptura,
          accuracyM: accCaptura,
          forzarExcepcion: forzarExcepcion,
          motivoExcepcion: motivoLimpio,
        ),
      );
      enReparto.removeWhere((p) => p.pedidoId == parada.pedidoId);
      notifyListeners();
      return (
        ok: true,
        offline: true,
        gpsDetenidoAuto: enReparto.isEmpty,
        mensaje: 'Sin señal: entrega guardada offline ($nowTs) y se sincronizará al reconectar.',
      );
    }
  }

  Future<int> sincronizarColaOffline() async {
    if (syncing) return 0;
    final jobs = List<RepartoOfflineJob>.from(leerColaOffline());
    if (jobs.isEmpty) return 0;
    syncing = true;
    notifyListeners();
    var okCount = 0;
    try {
      while (jobs.isNotEmpty) {
        final job = jobs.first;
        try {
          if (job.tipo == 'aceptar_lote') {
            await apiService.aceptarLoteReparto(
              clientTxId: job.clientTxId,
              pedidoIds: job.pedidoIds,
              codigosORemitos: job.codigosORemitos,
              acceptedAt: job.timestamp,
            );
          } else if (job.tipo == 'entregar' && job.pedidoId != null) {
            await apiService.entregarPedidoReparto(
              pedidoId: job.pedidoId!,
              clientTxId: job.clientTxId,
              deliveredAt: job.timestamp,
              lat: job.lat,
              lng: job.lng,
              accuracyM: job.accuracyM,
              forzarExcepcion: job.forzarExcepcion,
              motivoExcepcion: job.motivoExcepcion,
            );
          }
          jobs.removeAt(0);
          okCount++;
          await _guardarColaOffline(jobs);
        } on ApiException catch (e) {
          if (e.statusCode == 401 || e.statusCode == 0 || e.statusCode == 408 || e.statusCode >= 502) {
            break;
          }
          jobs.removeAt(0);
          await _guardarColaOffline(jobs);
        } catch (_) {
          break;
        }
      }
      return okCount;
    } finally {
      syncing = false;
      notifyListeners();
    }
  }
}

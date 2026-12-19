import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:geolocator/geolocator.dart';

import 'api_service.dart';

typedef PositionSenderFn = Future<bool> Function({
  required double lat,
  required double lng,
  double? accuracyM,
  String? reportedAt,
});

/// Servicio de seguimiento GPS periódico con consentimiento explícito y corte automático.
class RepartoLocationService extends ChangeNotifier {
  static RepartoLocationService? _activeInstance;

  final PositionSenderFn _sendPosition;
  final Future<void> Function() _notifyStop;
  final Duration minInterval;

  StreamSubscription<Position>? _subscription;
  DateTime? _lastSentAt;
  bool _isSharing = false;
  String _statusMessage = 'Ubicación en pausa';
  double? _lastLat;
  double? _lastLng;
  double? _lastAccuracyM;
  void Function(double lat, double lng, double? accuracyM)? onPositionUpdate;

  RepartoLocationService({
    required PositionSenderFn sendPosition,
    required Future<void> Function() notifyStop,
    this.minInterval = const Duration(seconds: 20),
    this.onPositionUpdate,
  })  : _sendPosition = sendPosition,
        _notifyStop = notifyStop;

  factory RepartoLocationService.fromApi(
    ApiService apiService, {
    void Function(double lat, double lng, double? accuracyM)? onPositionUpdate,
  }) {
    return RepartoLocationService(
      sendPosition: apiService.reportarUbicacionReparto,
      notifyStop: apiService.detenerUbicacionReparto,
      onPositionUpdate: onPositionUpdate,
    );
  }

  bool get isSharing => _isSharing;
  String get statusMessage => _statusMessage;
  double? get lastLat => _lastLat;
  double? get lastLng => _lastLng;
  double? get lastAccuracyM => _lastAccuracyM;

  static Future<void> stopActiveTracking() async {
    final current = _activeInstance;
    if (current != null) {
      await current.stop(notifyServer: true);
    }
  }

  static String _formatTimestamp(DateTime dt) {
    String p2(int n) => n.toString().padLeft(2, '0');
    return '${dt.year}-${p2(dt.month)}-${p2(dt.day)} ${p2(dt.hour)}:${p2(dt.minute)}:${p2(dt.second)}';
  }

  /// Solicita permiso explícito y comienza a reportar ubicación sin bloquear la operación si se deniega.
  Future<bool> start() async {
    if (_isSharing) return true;
    try {
      final serviceEnabled = await Geolocator.isLocationServiceEnabled();
      if (!serviceEnabled) {
        _statusMessage = 'GPS del dispositivo desactivado (puedes seguir entregando)';
        notifyListeners();
        return false;
      }
      var permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
      }
      if (permission == LocationPermission.denied ||
          permission == LocationPermission.deniedForever) {
        _statusMessage = 'Permiso de ubicación denegado (no bloquea tus entregas)';
        notifyListeners();
        return false;
      }

      _isSharing = true;
      _activeInstance = this;
      _statusMessage = 'Compartiendo ubicación en reparto';
      notifyListeners();

      final settings = const LocationSettings(
        accuracy: LocationAccuracy.high,
        distanceFilter: 10,
      );
      _subscription?.cancel();
      _subscription = Geolocator.getPositionStream(locationSettings: settings).listen(
        (pos) {
          _lastLat = pos.latitude;
          _lastLng = pos.longitude;
          _lastAccuracyM = pos.accuracy;
          onPositionUpdate?.call(pos.latitude, pos.longitude, pos.accuracy);
          notifyListeners();
          unawaited(_enviarSiCorresponde(pos));
        },
        onError: (_) {
          _statusMessage = 'Señal GPS perdida temporalmente';
          notifyListeners();
        },
      );
      return true;
    } catch (_) {
      _statusMessage = 'No se pudo iniciar el GPS (puedes seguir entregando)';
      _isSharing = false;
      notifyListeners();
      return false;
    }
  }

  Future<void> _enviarSiCorresponde(Position pos) async {
    if (!_isSharing) return;
    final ahora = DateTime.now();
    if (_lastSentAt != null && ahora.difference(_lastSentAt!) < minInterval) {
      return;
    }
    _lastSentAt = ahora;
    try {
      final sigueActivo = await _sendPosition(
        lat: pos.latitude,
        lng: pos.longitude,
        accuracyM: pos.accuracy,
        reportedAt: _formatTimestamp(ahora),
      );
      if (!sigueActivo) {
        await stop(notifyServer: false);
      }
    } catch (_) {
      _statusMessage = 'Sin señal para enviar GPS (último punto retenido)';
      notifyListeners();
    }
  }

  Future<void> stop({bool notifyServer = true}) async {
    await _subscription?.cancel();
    _subscription = null;
    final wasSharing = _isSharing;
    _isSharing = false;
    _lastSentAt = null;
    if (identical(_activeInstance, this)) {
      _activeInstance = null;
    }
    _statusMessage = 'Ubicación detenida';
    notifyListeners();
    if (notifyServer && wasSharing) {
      try {
        await _notifyStop();
      } catch (_) {
        // Mejor esfuerzo: no bloquear logout ni cierre de reparto.
      }
    }
  }

  @override
  void dispose() {
    unawaited(_subscription?.cancel());
    if (identical(_activeInstance, this)) {
      _activeInstance = null;
    }
    super.dispose();
  }
}

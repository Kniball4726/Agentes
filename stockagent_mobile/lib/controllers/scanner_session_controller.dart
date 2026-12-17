import 'dart:convert';
import 'dart:math';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../models/auth_user.dart';
import '../models/scanner_models.dart';
import '../services/api_service.dart';

/// Controlador de sesión para los 5 modos de escaneo de stock del Terminal Lector (Feature 024).
///
/// Gestiona ráfagas HID en cola FIFO, acumulación por SKU, motivos tipificados,
/// advertencias no bloqueantes de quiebre, idempotencia `client_tx_id` y cola offline por usuario.
class ScannerSessionController extends ChangeNotifier {
  final ApiService apiService;
  final AuthUser currentUser;
  final ScannerMode mode;

  ScannerMotivosConfig motivosConfig = ScannerMotivosConfig.fallback;
  int loteSeleccionado = 1;
  String? motivoSeleccionado;
  bool modoContinuo = false;
  int cantidadRapida = 1;

  bool isProcessingScan = false;
  bool isSubmitting = false;
  bool sincronizandoOffline = false;
  String? ultimoMensaje;
  bool ultimoEsError = false;
  bool _disposed = false;

  final List<ScannerBatchItem> items = [];
  final List<ScannerOfflineJob> colaOffline = [];
  final List<String> _colaLecturasHid = [];
  static final Random _rng = Random.secure();

  ScannerSessionController({
    required this.apiService,
    required this.currentUser,
    required this.mode,
    bool autoLoadMotivos = true,
  }) {
    _cargarColaOffline();
    if (autoLoadMotivos) {
      cargarMotivos();
    }
  }

  void _safeNotify() {
    if (!_disposed) {
      notifyListeners();
    }
  }

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }

  List<String> get motivosDisponibles {
    if (mode == ScannerMode.entradaRapida) {
      return motivosConfig.motivosEntrada;
    }
    if (mode == ScannerMode.salidaRapida) {
      return motivosConfig.motivosSalida;
    }
    return const [];
  }

  int get totalUnidades =>
      items.fold<int>(0, (acc, it) => acc + it.cantidad);

  bool get tieneAlertasQuiebre =>
      mode.isDecrement &&
      items.any((it) => it.leavesQuiebre(isDecrement: true));

  List<ScannerBatchItem> get itemsEnQuiebre => items
      .where((it) => it.leavesQuiebre(isDecrement: mode.isDecrement))
      .toList();

  static String generarClientTxId(ScannerMode mode) {
    final ts = DateTime.now().millisecondsSinceEpoch.toRadixString(36);
    final randA = _rng.nextInt(0xFFFFFF).toRadixString(36).padLeft(5, '0');
    final randB = _rng.nextInt(0xFFFFFF).toRadixString(36).padLeft(5, '0');
    return '${mode.id}_${ts}_$randA$randB';
  }

  Future<void> cargarMotivos() async {
    try {
      final cfg = await apiService.getScannerMotivos();
      if (_disposed) return;
      motivosConfig = cfg;
      _safeNotify();
    } catch (_) {
      // Mantiene fallback local ante ausencia temporal de red
    }
  }

  void _cargarColaOffline() {
    final raw = apiService.storageService.getOfflineScannerQueue(
      username: currentUser.username,
    );
    if (raw == null || raw.trim().isEmpty) return;
    try {
      final decoded = jsonDecode(raw) as List<dynamic>;
      colaOffline
        ..clear()
        ..addAll(
          decoded
              .whereType<Map<String, dynamic>>()
              .map(ScannerOfflineJob.fromJson)
              .whereType<ScannerOfflineJob>(),
        );
    } catch (_) {}
  }

  Future<void> _guardarColaOffline() async {
    await apiService.storageService.saveOfflineScannerQueue(
      jsonEncode(colaOffline.map((j) => j.toJson()).toList()),
      username: currentUser.username,
    );
  }

  void setLoteSeleccionado(int lote) {
    loteSeleccionado = lote < 1 ? 1 : lote;
    _safeNotify();
  }

  void setMotivoSeleccionado(String? motivo) {
    motivoSeleccionado = motivo;
    _safeNotify();
  }

  void setModoContinuo(bool activo) {
    modoContinuo = activo;
    _safeNotify();
  }

  void setCantidadRapida(int cantidad) {
    cantidadRapida = cantidad < 1 ? 1 : cantidad;
    _safeNotify();
  }

  /// Encola cada escaneo (cámara o lector láser HID) en orden FIFO sin descartar ráfagas.
  Future<void> procesarCodigoEscaneado(
    String rawCode, {
    String observacion = '',
  }) async {
    final clean = rawCode.trim();
    if (clean.isEmpty) return;
    _colaLecturasHid.add(clean);
    if (isProcessingScan) {
      _safeNotify();
      return;
    }
    await _drenarLecturas(observacion: observacion);
  }

  Future<void> _drenarLecturas({String observacion = ''}) async {
    if (isProcessingScan || _disposed) return;
    isProcessingScan = true;
    _safeNotify();
    try {
      while (_colaLecturasHid.isNotEmpty && !_disposed) {
        final code = _colaLecturasHid.removeAt(0);
        await _procesarUnaLectura(code, observacion: observacion);
      }
    } finally {
      isProcessingScan = false;
      _safeNotify();
    }
  }

  Future<void> _procesarUnaLectura(
    String code, {
    String observacion = '',
  }) async {
    try {
      final prod = await apiService.getProduct(code);
      if (_disposed) return;

      if (prod == null) {
        HapticFeedback.heavyImpact();
        ultimoEsError = true;
        ultimoMensaje = 'Código "$code" no encontrado en el catálogo activo.';
        _safeNotify();
        return;
      }

      final incremento = mode == ScannerMode.cargaProductos
          ? loteSeleccionado
          : (mode.isQuickMovement ? cantidadRapida : 1);

      if (mode.isQuickMovement) {
        items
          ..clear()
          ..add(
            ScannerBatchItem(
              code: prod.code,
              name: prod.name,
              stockActual: prod.stock,
              cantidad: incremento,
              codBarras: prod.codBarras,
            ),
          );
        if (modoContinuo) {
          if (motivoSeleccionado == null || motivoSeleccionado!.trim().isEmpty) {
            HapticFeedback.heavyImpact();
            ultimoEsError = true;
            ultimoMensaje =
                'Seleccioná un motivo obligatorio antes de usar pistoleo continuo.';
            _safeNotify();
            return;
          }
          await confirmarOperacion(observacion: observacion);
          return;
        }
      } else {
        final idx = items.indexWhere((it) => it.code == prod.code);
        if (idx >= 0) {
          final prev = items[idx];
          items[idx] = prev.copyWith(
            stockActual: prod.stock,
            cantidad: prev.cantidad + incremento,
          );
        } else {
          items.insert(
            0,
            ScannerBatchItem(
              code: prod.code,
              name: prod.name,
              stockActual: prod.stock,
              cantidad: incremento,
              codBarras: prod.codBarras,
            ),
          );
        }
      }

      HapticFeedback.lightImpact();
      SystemSound.play(SystemSoundType.click);
      ultimoEsError = false;
      ultimoMensaje =
          '[${prod.code}] ${prod.name} (+${incremento} u. · Stock: ${prod.stock})';
      _safeNotify();
    } on ApiException catch (e) {
      HapticFeedback.heavyImpact();
      ultimoEsError = true;
      ultimoMensaje = e.message;
      _safeNotify();
    } catch (e) {
      HapticFeedback.heavyImpact();
      ultimoEsError = true;
      ultimoMensaje = 'No se pudo consultar "$code": $e';
      _safeNotify();
    }
  }

  void ajustarCantidadItem(String code, int delta) {
    final idx = items.indexWhere((it) => it.code == code);
    if (idx < 0) return;
    final nueva = items[idx].cantidad + delta;
    if (nueva <= 0) {
      items.removeAt(idx);
    } else {
      items[idx] = items[idx].copyWith(cantidad: nueva);
    }
    _safeNotify();
  }

  void quitarItem(String code) {
    items.removeWhere((it) => it.code == code);
    _safeNotify();
  }

  void limpiarLista() {
    items.clear();
    ultimoMensaje = null;
    ultimoEsError = false;
    _safeNotify();
  }

  Future<bool> asociarCodigoBarras(String codigoSku, String nuevoBarcode) async {
    if (!currentUser.canAssociateBarcode) {
      ultimoEsError = true;
      ultimoMensaje = 'Tu rol no tiene permiso para asociar códigos de barras.';
      _safeNotify();
      return false;
    }
    final cleanBar = nuevoBarcode.trim();
    if (cleanBar.isEmpty) return false;
    try {
      final ok = await apiService.associateBarcode(codigoSku, cleanBar);
      if (ok) {
        final idx = items.indexWhere((it) => it.code == codigoSku);
        if (idx >= 0) {
          items[idx] = items[idx].copyWith(codBarras: cleanBar);
        }
        ultimoEsError = false;
        ultimoMensaje = 'Código de barras "$cleanBar" vinculado a [$codigoSku].';
        HapticFeedback.lightImpact();
        _safeNotify();
      }
      return ok;
    } on ApiException catch (e) {
      ultimoEsError = true;
      ultimoMensaje = e.message;
      HapticFeedback.heavyImpact();
      _safeNotify();
      return false;
    }
  }

  /// Confirma la operación actual contra `/api/v1/escaner/*`, encolando offline ante fallos de red.
  Future<ScannerOperationResult?> confirmarOperacion({
    String observacion = '',
  }) async {
    if (isSubmitting || _disposed) return null;
    if (!currentUser.canUseStockScanner) {
      ultimoEsError = true;
      ultimoMensaje = 'Tu rol no tiene permisos para ejecutar esta operación.';
      _safeNotify();
      return null;
    }
    if (items.isEmpty) {
      ultimoEsError = true;
      ultimoMensaje = 'Escaneá al menos un producto antes de confirmar.';
      _safeNotify();
      return null;
    }
    if (mode.isQuickMovement &&
        (motivoSeleccionado == null || motivoSeleccionado!.trim().isEmpty)) {
      ultimoEsError = true;
      ultimoMensaje = 'Debes seleccionar un motivo obligatorio.';
      _safeNotify();
      return null;
    }

    isSubmitting = true;
    _safeNotify();

    final txId = generarClientTxId(mode);
    final payloadItems = items
        .map((it) => {'codigo': it.code, 'cantidad': it.cantidad})
        .toList();
    final job = ScannerOfflineJob(
      clientTxId: txId,
      mode: mode,
      items: payloadItems,
      motivo: motivoSeleccionado ?? '',
      observacion: observacion.trim(),
      createdAt: DateTime.now().toIso8601String(),
    );

    try {
      final res = await apiService.dispatchOfflineScannerJob(job);
      if (_disposed) return res;

      items.clear();
      ultimoEsError = false;
      ultimoMensaje = res.mensaje.isNotEmpty
          ? res.mensaje
          : 'Operación confirmada (${res.totalUnidades} u.).';
      HapticFeedback.lightImpact();
      SystemSound.play(SystemSoundType.click);
      return res;
    } on ApiException catch (e) {
      if (_disposed) return null;
      final esFallaRed =
          e.statusCode == 0 || e.statusCode == 408 || e.statusCode >= 502;
      if (esFallaRed) {
        colaOffline.add(job);
        await _guardarColaOffline();
        items.clear();
        ultimoEsError = false;
        ultimoMensaje =
            'Sin conexión: operación guardada en cola offline FIFO (${colaOffline.length} pendiente/s).';
        HapticFeedback.mediumImpact();
      } else {
        ultimoEsError = true;
        ultimoMensaje = e.message;
        HapticFeedback.heavyImpact();
      }
      return null;
    } catch (e) {
      if (_disposed) return null;
      colaOffline.add(job);
      await _guardarColaOffline();
      items.clear();
      ultimoEsError = false;
      ultimoMensaje =
          'Error de red: guardado en cola offline FIFO (${colaOffline.length} pendiente/s).';
      HapticFeedback.mediumImpact();
      return null;
    } finally {
      isSubmitting = false;
      _safeNotify();
    }
  }

  /// Sincroniza la cola offline del usuario en orden FIFO respetando idempotencia `client_tx_id`.
  Future<int> sincronizarColaOffline() async {
    if (colaOffline.isEmpty || sincronizandoOffline || _disposed) return 0;
    sincronizandoOffline = true;
    _safeNotify();

    int sincronizados = 0;
    try {
      while (colaOffline.isNotEmpty && !_disposed) {
        final job = colaOffline.first;
        try {
          await apiService.dispatchOfflineScannerJob(job);
          colaOffline.removeAt(0);
          sincronizados++;
          await _guardarColaOffline();
        } on ApiException catch (e) {
          if (e.statusCode == 401 || e.statusCode == 0 || e.statusCode >= 502) {
            break;
          }
          // Error de negocio irreversible (403/404/422): descartar para no trabar FIFO
          colaOffline.removeAt(0);
          await _guardarColaOffline();
          ultimoEsError = true;
          ultimoMensaje = 'Pendiente descartado (${job.mode.title}): ${e.message}';
        } catch (_) {
          break;
        }
      }
      if (sincronizados > 0) {
        ultimoEsError = false;
        ultimoMensaje =
            'Sincronizadas $sincronizados operación(es) pendientes offline.';
        HapticFeedback.lightImpact();
      }
    } finally {
      sincronizandoOffline = false;
      _safeNotify();
    }
    return sincronizados;
  }
}

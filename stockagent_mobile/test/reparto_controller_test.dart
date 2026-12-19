import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:stockagent_mobile/controllers/reparto_controller.dart';
import 'package:stockagent_mobile/models/auth_user.dart';
import 'package:stockagent_mobile/models/reparto_models.dart';
import 'package:stockagent_mobile/services/api_service.dart';
import 'package:stockagent_mobile/services/storage_service.dart';

class _FakeApiService extends ApiService {
  bool failNetwork = false;
  final List<Map<String, dynamic>> deliveredPayloads = [];
  MisAsignacionesData data;

  _FakeApiService({
    required super.storageService,
    required this.data,
  });

  @override
  Future<MisAsignacionesData> obtenerMisAsignacionesReparto() async => data;

  @override
  Future<AceptarLoteRepartoResult> aceptarLoteReparto({
    required String clientTxId,
    List<String> codigosORemitos = const [],
    List<int> pedidoIds = const [],
    String? acceptedAt,
  }) async {
    if (failNetwork) throw ApiException(0, 'Sin conexión');
    return AceptarLoteRepartoResult(
      ok: true,
      duplicadoIdempotente: false,
      aceptados: pedidoIds,
      yaAceptados: const [],
      rechazados: const [],
      totalEnReparto: pedidoIds.length,
    );
  }

  @override
  Future<EntregarPedidoRepartoResult> entregarPedidoReparto({
    required int pedidoId,
    required String clientTxId,
    String? deliveredAt,
    double? lat,
    double? lng,
    double? accuracyM,
    bool forzarExcepcion = false,
    String motivoExcepcion = '',
  }) async {
    if (failNetwork) throw ApiException(0, 'Sin conexión');
    deliveredPayloads.add({
      'pedido_id': pedidoId,
      'client_tx_id': clientTxId,
      'lat': lat,
      'lng': lng,
      'forzar_excepcion': forzarExcepcion,
      'motivo_excepcion': motivoExcepcion,
    });
    return EntregarPedidoRepartoResult(
      ok: true,
      duplicadoIdempotente: false,
      pedidoId: pedidoId,
      notaPedido: 'R-$pedidoId',
      entregadoAt: deliveredAt ?? '2026-12-18 20:30:00',
      sincronizacionTardia: false,
      gpsDetenidoAuto: true,
      geofenceEstado: forzarExcepcion ? 'fuera_de_radio' : 'dentro_radio',
      esExcepcion: forzarExcepcion,
      motivoExcepcion: motivoExcepcion,
    );
  }
}

void main() {
  test('AuthUser separa permisos SoD de cadete, despachador y logistica', () {
    const cadete = AuthUser(id: 1, username: 'cadete_01', role: 'cadete', nombre: 'Cadete');
    const desp = AuthUser(id: 2, username: 'desp_01', role: 'despachador', nombre: 'Desp');
    const log = AuthUser(id: 3, username: 'log_01', role: 'logistica', nombre: 'Log');

    expect(cadete.canUseCourierDelivery, isTrue);
    expect(cadete.canUseDispatchQr, isFalse);
    expect(cadete.canUseStockScanner, isFalse);
    expect(cadete.canLookupStock, isFalse);
    expect(cadete.isBlockedFromMobileTerminal, isFalse);

    expect(desp.canUseCourierDelivery, isFalse);
    expect(desp.canUseDispatchQr, isTrue);

    expect(log.isLogistica, isTrue);
    expect(log.isBlockedFromMobileTerminal, isTrue);
    expect(log.canUseCourierDelivery, isFalse);
    expect(log.canUseDispatchQr, isFalse);
    expect(log.canUseStockScanner, isFalse);
  });

  test('extraerRemitoDesdeQr parsea etiquetas QR y texto plano', () {
    expect(extraerRemitoDesdeQr('REMITO:r-101|CLIENTE:Test|BULTOS:1/2'), 'R-101');
    expect(extraerRemitoDesdeQr('  r-202  '), 'R-202');
  });

  test('RepartoController valida geofencing en vivo, excepciones auditadas y cola offline FIFO', () async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    final storage = StorageService(prefs);

    final p1 = const AsignacionReparto(
      pedidoId: 101,
      notaPedido: 'R-101',
      cliente: 'Cliente Con Coords',
      direccion: 'Av. Corrientes 1234',
      logistica: 'Domicilio',
      bultos: 2,
      estadoAsignacion: 'pendiente_aceptacion',
      estadoDespacho: 'armado',
      lat: -34.6037,
      lng: -58.3816,
      tieneCoordenadas: true,
    );
    final p2 = const AsignacionReparto(
      pedidoId: 102,
      notaPedido: 'R-102',
      cliente: 'Cliente Sin Coords',
      direccion: 'Calle Sin Geo 55',
      logistica: 'Transporte',
      bultos: 1,
      estadoAsignacion: 'pendiente_aceptacion',
      estadoDespacho: 'armado',
      tieneCoordenadas: false,
    );

    final api = _FakeApiService(
      storageService: storage,
      data: MisAsignacionesData(
        deposito: const DepositoReparto(
          nombre: 'Depósito Pasteur',
          direccion: 'Pasteur 731',
          lat: -34.60069,
          lng: -58.40195,
        ),
        radioEntregaMetros: 200,
        gpsActivo: false,
        pendientes: [p1, p2],
        enReparto: const [],
      ),
    );

    final ctrl = RepartoController(
      apiService: api,
      storageService: storage,
      username: 'cadete_01',
    );
    await ctrl.cargarAsignaciones();

    // Escaneo válido, duplicado y no asignado
    expect(ctrl.agregarPorEscaneoQr('REMITO:R-101|BULTOS:1/2').ok, isTrue);
    expect(ctrl.agregarPorEscaneoQr('R-101').ok, isFalse);
    expect(ctrl.agregarPorEscaneoQr('R-999').ok, isFalse);
    expect(ctrl.agregarPorEscaneoQr('R-102').ok, isTrue);

    // Simular corte de red en aceptación -> cola offline FIFO aislada por usuario
    api.failNetwork = true;
    final resAcep = await ctrl.confirmarAceptacionLote();
    expect(resAcep.ok, isTrue);
    expect(resAcep.offline, isTrue);

    final stop1 = ctrl.paradasConCoordenadas.first;
    final stop2 = ctrl.paradasSinCoordenadas.first;

    // Lejos del destino (~700 m) -> botón normal bloqueado
    ctrl.actualizarPosicionLocal(-34.6100, -58.3816, 12.0);
    expect(ctrl.evaluarGeofence(stop1).puedeEntregarNormal, isFalse);
    final rechLejos = await ctrl.confirmarEntrega(stop1);
    expect(rechLejos.ok, isFalse);

    // En destino (~40 m) -> botón normal habilitado incluso offline
    ctrl.actualizarPosicionLocal(-34.6040, -58.3816, 8.0);
    expect(ctrl.evaluarGeofence(stop1).puedeEntregarNormal, isTrue);
    final resEnt1 = await ctrl.confirmarEntrega(stop1);
    expect(resEnt1.ok, isTrue);
    expect(resEnt1.offline, isTrue);

    // Sin coordenadas -> exige excepción con motivo >= 5 chars
    final rechMotivoCorto = await ctrl.confirmarEntrega(
      stop2,
      forzarExcepcion: true,
      motivoExcepcion: 'ok',
    );
    expect(rechMotivoCorto.ok, isFalse);

    final resEnt2 = await ctrl.confirmarEntrega(
      stop2,
      forzarExcepcion: true,
      motivoExcepcion: 'Cliente sin coordenadas cargadas en mapa',
    );
    expect(resEnt2.ok, isTrue);
    expect(resEnt2.offline, isTrue);
    expect(ctrl.leerColaOffline().length, 3);

    // Recupera conexión -> sincroniza FIFO preservando coordenadas y excepción
    api.failNetwork = false;
    final sincronizadas = await ctrl.sincronizarColaOffline();
    expect(sincronizadas, 3);
    expect(ctrl.leerColaOffline(), isEmpty);
    expect(api.deliveredPayloads.length, 2);
    expect(api.deliveredPayloads[0]['forzar_excepcion'], isFalse);
    expect(api.deliveredPayloads[0]['lat'], closeTo(-34.6040, 0.0001));
    expect(api.deliveredPayloads[1]['forzar_excepcion'], isTrue);
    expect(api.deliveredPayloads[1]['motivo_excepcion'], contains('sin coordenadas'));
  });
}

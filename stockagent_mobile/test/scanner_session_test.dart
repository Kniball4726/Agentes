import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:stockagent_mobile/controllers/scanner_session_controller.dart';
import 'package:stockagent_mobile/models/auth_user.dart';
import 'package:stockagent_mobile/models/scanner_models.dart';
import 'package:stockagent_mobile/models/server_config.dart';
import 'package:stockagent_mobile/screens/scanner_home_screen.dart';
import 'package:stockagent_mobile/services/api_service.dart';
import 'package:stockagent_mobile/services/storage_service.dart';

class _DirectHttpOverrides extends HttpOverrides {}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('Matriz SoD de AuthUser para Terminal Lector (Feature 024)', () {
    test('asigna capacidades exactas por rol', () {
      const master = AuthUser(id: 1, username: 'm', role: 'master', nombre: 'Master');
      const admin = AuthUser(id: 2, username: 'a', role: 'administrador', nombre: 'Admin');
      const oper = AuthUser(id: 3, username: 'o', role: 'operador', nombre: 'Operador');
      const picker = AuthUser(id: 4, username: 'p', role: 'picker', nombre: 'Picker');
      const desp = AuthUser(id: 5, username: 'd', role: 'despachador', nombre: 'Desp');
      const cons = AuthUser(id: 6, username: 'c', role: 'consulta', nombre: 'Consulta');

      expect(master.isBlockedFromMobileTerminal, isTrue);
      expect(master.canUseStockScanner, isFalse);
      expect(master.canUseDispatchQr, isFalse);
      expect(master.canLookupStock, isFalse);

      expect(admin.canUseStockScanner, isTrue);
      expect(admin.canUseDispatchQr, isTrue);
      expect(admin.canAssociateBarcode, isTrue);
      expect(admin.canLookupStock, isTrue);

      expect(oper.canUseStockScanner, isTrue);
      expect(oper.canUseDispatchQr, isTrue);
      expect(oper.canAssociateBarcode, isTrue);
      expect(oper.canLookupStock, isTrue);

      expect(picker.canUseStockScanner, isTrue);
      expect(picker.canUseDispatchQr, isFalse);
      expect(picker.canAssociateBarcode, isFalse);
      expect(picker.canLookupStock, isTrue);

      expect(desp.canUseStockScanner, isFalse);
      expect(desp.canUseDispatchQr, isTrue);
      expect(desp.canLookupStock, isTrue);

      expect(cons.canUseStockScanner, isFalse);
      expect(cons.canUseDispatchQr, isFalse);
      expect(cons.canLookupStock, isTrue);
    });
  });

  group('ScannerHomeScreen filtrado por rol (Escenario 1)', () {
    Future<StorageService> initStorage() async {
      SharedPreferences.setMockInitialValues(<String, Object>{});
      final prefs = await SharedPreferences.getInstance();
      final storage = StorageService(prefs);
      await storage.saveConfig(
        const ServerConfig(host: '127.0.0.1', port: '8550', protocol: 'http'),
      );
      return storage;
    }

    testWidgets('operador ve 5 modos de stock + Despacho QR + Ver Stock',
        (tester) async {
      tester.view.physicalSize = const Size(800, 1800);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.reset);

      final storage = await initStorage();
      const user = AuthUser(id: 3, username: 'oper1', role: 'operador', nombre: 'Oper');

      await tester.pumpWidget(
        MaterialApp(
          home: ScannerHomeScreen(
            storageService: storage,
            currentUser: user,
            enableNetworkInit: false,
          ),
        ),
      );

      expect(find.text('Control Mercado Full'), findsOneWidget);
      expect(find.text('Control Ingreso Fábrica'), findsOneWidget);
      expect(find.text('Carga de Productos'), findsOneWidget);
      expect(find.text('Mercado Libre'), findsOneWidget);
      expect(find.text('Mercado Full'), findsOneWidget);
      expect(find.text('Entrada Rápida'), findsOneWidget);
      expect(find.text('Salida Rápida'), findsOneWidget);
      expect(find.text('Despacho QR'), findsOneWidget);
      expect(find.text('Ver Stock'), findsOneWidget);
      expect(find.text('Inventario en Vivo'), findsNothing);
    });

    testWidgets('picker ve Control Full, Control Fábrica, 5 lectores y Ver Stock (sin Despacho QR)',
        (tester) async {
      tester.view.physicalSize = const Size(800, 1800);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.reset);

      final storage = await initStorage();
      const picker =
          AuthUser(id: 4, username: 'pick1', role: 'picker', nombre: 'Picker');

      await tester.pumpWidget(
        MaterialApp(
          home: ScannerHomeScreen(
            storageService: storage,
            currentUser: picker,
            enableNetworkInit: false,
          ),
        ),
      );

      expect(find.text('Control Mercado Full'), findsOneWidget);
      expect(find.text('Control Ingreso Fábrica'), findsOneWidget);
      expect(find.text('Mercado Libre'), findsOneWidget);
      expect(find.text('Mercado Full'), findsOneWidget);
      expect(find.text('Ver Stock'), findsOneWidget);
      expect(find.text('Despacho QR'), findsNothing);
    });

    testWidgets('despachador solo ve Despacho QR y Ver Stock', (tester) async {
      final storage = await initStorage();
      const user =
          AuthUser(id: 5, username: 'desp1', role: 'despachador', nombre: 'Desp');

      await tester.pumpWidget(
        MaterialApp(
          home: ScannerHomeScreen(
            storageService: storage,
            currentUser: user,
            enableNetworkInit: false,
          ),
        ),
      );

      expect(find.text('Despacho QR'), findsOneWidget);
      expect(find.text('Ver Stock'), findsOneWidget);
      expect(find.text('Carga de Productos'), findsNothing);
      expect(find.text('Mercado Libre'), findsNothing);
    });

    testWidgets('consulta solo ve Ver Stock y master ve aviso SoD',
        (tester) async {
      final storage = await initStorage();
      const cons =
          AuthUser(id: 6, username: 'cons1', role: 'consulta', nombre: 'Cons');
      await tester.pumpWidget(
        MaterialApp(
          home: ScannerHomeScreen(
            key: const ValueKey('consulta'),
            storageService: storage,
            currentUser: cons,
            enableNetworkInit: false,
          ),
        ),
      );
      expect(find.text('Ver Stock'), findsOneWidget);
      expect(find.text('Entrada Rápida'), findsNothing);

      const master =
          AuthUser(id: 1, username: 'mast1', role: 'master', nombre: 'Master');
      await tester.pumpWidget(
        MaterialApp(
          home: ScannerHomeScreen(
            key: const ValueKey('master'),
            storageService: storage,
            currentUser: master,
            enableNetworkInit: false,
          ),
        ),
      );
      expect(
        find.textContaining('segregación de funciones (SoD)'),
        findsOneWidget,
      );
      expect(find.text('Ver Stock'), findsNothing);
    });
  });

  group('ScannerSessionController · Flujos, Quiebre y Cola Offline FIFO', () {
    late HttpServer server;
    late StorageService storage;
    late ApiService apiService;
    bool simulateOffline = false;
    final List<String> receivedPaths = [];

    setUp(() async {
      simulateOffline = false;
      receivedPaths.clear();
      server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
      server.listen((req) async {
        receivedPaths.add(req.uri.path);
        final bodyStr = await utf8.decoder.bind(req).join();
        if (simulateOffline) {
          req.response.statusCode = 503;
          req.response.write(jsonEncode({'detail': 'Servicio no disponible'}));
          await req.response.close();
          return;
        }
        if (req.uri.path == '/api/v1/productos/A01') {
          req.response.statusCode = 200;
          req.response.write(
            jsonEncode({
              'code': 'A01',
              'name': 'Producto A',
              'stock': 2,
              'stock_reservado': 0,
              'stock_disponible': 2,
              'cod_barras': '7790001',
              'ubicacion': 'A-01',
            }),
          );
          await req.response.close();
          return;
        }
        if (req.uri.path.startsWith('/api/v1/productos/')) {
          req.response.statusCode = 404;
          req.response.write(jsonEncode({'detail': 'No encontrado'}));
          await req.response.close();
          return;
        }
        if (req.uri.path.startsWith('/api/v1/escaner/')) {
          final parsed = jsonDecode(bodyStr) as Map<String, dynamic>;
          req.response.statusCode = 200;
          req.response.write(
            jsonEncode({
              'ok': true,
              'ya_procesado': false,
              'client_tx_id': parsed['client_tx_id'],
              'mensaje': 'OK desde mock',
              'total_unidades': 3,
              'resultados': [],
              'alertas_quiebre': [],
            }),
          );
          await req.response.close();
          return;
        }
        req.response.statusCode = 404;
        await req.response.close();
      });

      SharedPreferences.setMockInitialValues(<String, Object>{});
      final prefs = await SharedPreferences.getInstance();
      storage = StorageService(prefs);
      await storage.saveConfig(
        ServerConfig(
          host: '127.0.0.1',
          port: server.port.toString(),
          protocol: 'http',
        ),
      );
      await storage.saveAuthToken('token_test_123456');
      final realHttpClient = HttpOverrides.runWithHttpOverrides(
        () => HttpClient(),
        _DirectHttpOverrides(),
      );
      apiService = ApiService(storageService: storage, client: realHttpClient);
    });

    tearDown(() async {
      apiService.dispose();
      await server.close(force: true);
    });

    test('ML detecta quiebre <= 0, conserva lista ante código inválido y confirma',
        () async {
      const picker =
          AuthUser(id: 4, username: 'pick1', role: 'picker', nombre: 'Picker');
      final ctrl = ScannerSessionController(
        apiService: apiService,
        currentUser: picker,
        mode: ScannerMode.mercadoLibre,
        autoLoadMotivos: false,
      );

      await ctrl.procesarCodigoEscaneado('A01');
      await ctrl.procesarCodigoEscaneado('A01');
      await ctrl.procesarCodigoEscaneado('A01');
      // Código inexistente no borra la lista acumulada
      await ctrl.procesarCodigoEscaneado('DESCONOCIDO');

      expect(ctrl.ultimoEsError, isTrue);
      expect(ctrl.items.length, 1);
      expect(ctrl.items.first.cantidad, 3);
      expect(ctrl.tieneAlertasQuiebre, isTrue);

      final res = await ctrl.confirmarOperacion();
      expect(res?.ok, isTrue);
      expect(ctrl.items, isEmpty);
      expect(receivedPaths, contains('/api/v1/escaner/mercado-libre'));
      ctrl.dispose();
    });

    test('Entrada Rápida exige motivo y encola offline FIFO con auto-sync',
        () async {
      const oper =
          AuthUser(id: 3, username: 'oper_off', role: 'operador', nombre: 'Op');
      final ctrl = ScannerSessionController(
        apiService: apiService,
        currentUser: oper,
        mode: ScannerMode.entradaRapida,
        autoLoadMotivos: false,
      );

      await ctrl.procesarCodigoEscaneado('A01');
      // Sin motivo -> bloquea
      final bloqueado = await ctrl.confirmarOperacion();
      expect(bloqueado, isNull);
      expect(ctrl.ultimoEsError, isTrue);

      // Con motivo pero sin red -> guarda en cola offline aislada del usuario
      ctrl.setMotivoSeleccionado('Devolución de Cliente');
      simulateOffline = true;
      await ctrl.confirmarOperacion(observacion: 'Caja abierta');
      expect(ctrl.colaOffline.length, 1);
      expect(
        storage.getOfflineScannerQueue(username: 'oper_off'),
        isNotNull,
      );
      expect(
        storage.getOfflineScannerQueue(username: 'otro_usuario'),
        isNull,
      );

      // Al volver la red -> sincroniza FIFO y limpia cola
      simulateOffline = false;
      final syncCount = await ctrl.sincronizarColaOffline();
      expect(syncCount, 1);
      expect(ctrl.colaOffline, isEmpty);
      expect(receivedPaths, contains('/api/v1/escaner/entrada'));
      ctrl.dispose();
    });
  });
}

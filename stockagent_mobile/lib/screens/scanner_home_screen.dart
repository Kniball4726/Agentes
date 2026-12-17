import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../models/auth_user.dart';
import '../models/scanner_models.dart';
import '../services/api_service.dart';
import '../services/storage_service.dart';
import '../services/update_service.dart';
import '../theme/app_theme.dart';
import '../widgets/scanner_offline_sheet.dart';
import '../widgets/update_dialog.dart';
import 'config_screen.dart';
import 'dispatch_qr_screen.dart';
import 'guided_plan_screen.dart';
import 'login_screen.dart';
import 'scanner_session_screen.dart';
import 'stock_lookup_screen.dart';

/// Pantalla Hub principal del Terminal Lector StockAgent Móvil (Feature 024).
class ScannerHomeScreen extends StatefulWidget {
  final StorageService storageService;
  final AuthUser currentUser;
  final ApiService? apiService;
  final bool enableNetworkInit;

  const ScannerHomeScreen({
    super.key,
    required this.storageService,
    required this.currentUser,
    this.apiService,
    this.enableNetworkInit = true,
  });

  @override
  State<ScannerHomeScreen> createState() => _ScannerHomeScreenState();
}

class _ScannerHomeScreenState extends State<ScannerHomeScreen> {
  late final ApiService _apiService;
  late final bool _ownsApiService;
  late final UpdateService _updateService;
  final ValueNotifier<int> _reconnectSyncNotifier = ValueNotifier<int>(0);

  late AuthUser _currentUser;
  bool _serverOnline = true;
  bool _checkingServer = false;
  bool _syncingQueue = false;
  bool _redirigiendoPor401 = false;
  late bool _isLightTheme;
  late bool _laserMode;
  Timer? _heartbeatTimer;

  @override
  void initState() {
    super.initState();
    _currentUser = widget.currentUser;
    _isLightTheme = widget.storageService.isLightTheme;
    _laserMode = widget.storageService.isLaserScannerMode;
    _updateService = UpdateService(storageService: widget.storageService);
    _ownsApiService = widget.apiService == null;
    _apiService = widget.apiService ??
        ApiService(
          storageService: widget.storageService,
          onUnauthorized: _manejarSesionExpirada,
        );
    ApiService.globalOnUnauthorized = _manejarSesionExpirada;

    if (widget.enableNetworkInit) {
      _heartbeatTimer = Timer.periodic(
        const Duration(seconds: 15),
        (_) => _verificarServidor(),
      );
      _verificarServidor();
      _validarSesionInicial();
      _verificarActualizacionesOta();
    }
  }

  @override
  void didUpdateWidget(covariant ScannerHomeScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.currentUser != widget.currentUser) {
      _currentUser = widget.currentUser;
    }
  }

  @override
  void dispose() {
    _heartbeatTimer?.cancel();
    if (ApiService.globalOnUnauthorized == _manejarSesionExpirada) {
      ApiService.globalOnUnauthorized = null;
    }
    _reconnectSyncNotifier.dispose();
    if (_ownsApiService) {
      _apiService.dispose();
    }
    super.dispose();
  }

  List<ScannerOfflineJob> _leerColaOfflineActual() {
    final raw = widget.storageService.getOfflineScannerQueue(
      username: _currentUser.username,
    );
    if (raw == null || raw.trim().isEmpty) return const [];
    try {
      final decoded = jsonDecode(raw) as List<dynamic>;
      return decoded
          .whereType<Map<String, dynamic>>()
          .map(ScannerOfflineJob.fromJson)
          .whereType<ScannerOfflineJob>()
          .toList();
    } catch (_) {
      return const [];
    }
  }

  Future<void> _sincronizarColaGlobal() async {
    if (_syncingQueue) return;
    final jobs = List<ScannerOfflineJob>.from(_leerColaOfflineActual());
    if (jobs.isEmpty) return;

    setState(() => _syncingQueue = true);
    int okCount = 0;
    try {
      while (jobs.isNotEmpty) {
        final job = jobs.first;
        try {
          await _apiService.dispatchOfflineScannerJob(job);
          jobs.removeAt(0);
          okCount++;
          await widget.storageService.saveOfflineScannerQueue(
            jsonEncode(jobs.map((j) => j.toJson()).toList()),
            username: _currentUser.username,
          );
        } on ApiException catch (e) {
          if (e.statusCode == 401 || e.statusCode == 0 || e.statusCode >= 502) {
            break;
          }
          jobs.removeAt(0);
          await widget.storageService.saveOfflineScannerQueue(
            jsonEncode(jobs.map((j) => j.toJson()).toList()),
            username: _currentUser.username,
          );
        } catch (_) {
          break;
        }
      }
      if (mounted && okCount > 0) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Sincronizadas $okCount operación(es) pendientes.'),
            backgroundColor: Colors.green,
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _syncingQueue = false);
    }
  }

  void _manejarSesionExpirada() {
    if (!mounted || _redirigiendoPor401) return;
    _redirigiendoPor401 = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Tu sesión expiró o fue revocada. Ingresá nuevamente.'),
          backgroundColor: Colors.redAccent,
        ),
      );
      Navigator.of(context).pushAndRemoveUntil(
        MaterialPageRoute(
          builder: (_) => LoginScreen(storageService: widget.storageService),
        ),
        (route) => false,
      );
    });
  }

  Future<void> _validarSesionInicial() async {
    final refreshed = await _apiService.getMe();
    if (refreshed != null && mounted) {
      setState(() => _currentUser = refreshed);
    }
  }

  Future<void> _verificarActualizacionesOta({bool manual = false}) async {
    final cfg = widget.storageService.loadConfig();
    if (!cfg.isValid) return;

    final updateInfo = await _updateService.checkUpdate(cfg.baseUrl);
    if (!mounted) return;
    if (updateInfo == null) {
      if (manual) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('StockAgent Móvil está actualizado a la última versión.'),
          ),
        );
      }
      return;
    }

    final currentInfo = await _updateService.getCurrentAppInfo();
    if (!mounted) return;
    final currentCode = (currentInfo['versionCode'] as num?)?.toInt() ?? 1;
    final currentName = currentInfo['versionName']?.toString() ?? '1.0.0';
    final apkPath = updateInfo.apkUrl.startsWith('http')
        ? updateInfo.apkUrl
        : '${cfg.baseUrl}${updateInfo.apkUrl.startsWith('/') ? '' : '/'}${updateInfo.apkUrl}';

    showDialog(
      context: context,
      barrierDismissible: false,
      builder: (_) => UpdateDialog(
        updateInfo: updateInfo,
        currentVersionName: currentName,
        currentVersionCode: currentCode,
        downloadFullUrl: apkPath,
        expectedServerOrigin: cfg.baseUrl,
        updateService: _updateService,
      ),
    );
  }

  Future<void> _verificarServidor() async {
    if (_checkingServer) return;
    _checkingServer = true;
    try {
      final previa = _serverOnline;
      final online = await _apiService.ping();
      if (mounted && !previa && online) {
        _reconnectSyncNotifier.value++;
        _sincronizarColaGlobal();
      }
      if (mounted) setState(() => _serverOnline = online);
    } finally {
      _checkingServer = false;
    }
  }

  Future<void> _toggleThemeMode() async {
    final nuevo = !_isLightTheme;
    setState(() => _isLightTheme = nuevo);
    await widget.storageService.saveLightTheme(nuevo);
    AppTheme.themeModeNotifier.value = nuevo ? ThemeMode.light : ThemeMode.dark;
    SystemChrome.setSystemUIOverlayStyle(
      SystemUiOverlayStyle(
        statusBarColor: Colors.transparent,
        statusBarIconBrightness: nuevo ? Brightness.dark : Brightness.light,
        systemNavigationBarColor: nuevo ? AppTheme.lightBg : AppTheme.darkBg,
        systemNavigationBarIconBrightness:
            nuevo ? Brightness.dark : Brightness.light,
      ),
    );
  }

  Future<void> _toggleLaserMode() async {
    final nuevo = !_laserMode;
    setState(() => _laserMode = nuevo);
    await widget.storageService.saveLaserScannerMode(nuevo);
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          nuevo
              ? 'Modo Lector Láser activado (teclado en pantalla oculto)'
              : 'Modo Teclado Virtual restaurado',
        ),
        duration: const Duration(seconds: 2),
      ),
    );
  }

  Future<void> _cerrarSesion() async {
    final confirmar = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('¿Cerrar Sesión?'),
        content: const Text('Volverás a la pantalla de ingreso.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('CANCELAR'),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: AppTheme.primaryRed),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('SALIR'),
          ),
        ],
      ),
    );
    if (confirmar != true) return;
    await _apiService.logout();
    if (!mounted) return;
    Navigator.of(context).pushAndRemoveUntil(
      MaterialPageRoute(
        builder: (_) => LoginScreen(storageService: widget.storageService),
      ),
      (route) => false,
    );
  }

  Future<void> _abrirConfiguracion() async {
    await Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => ConfigScreen(
          storageService: widget.storageService,
          isModal: true,
        ),
      ),
    );
    if (widget.enableNetworkInit) {
      _verificarServidor();
    }
  }

  List<ScannerMode> _modosHabilitados() {
    if (_currentUser.isBlockedFromMobileTerminal) return const [];
    final modos = <ScannerMode>[];
    if (_currentUser.canUseStockScanner) {
      modos.addAll(const [
        ScannerMode.controlFull,
        ScannerMode.controlFabrica,
        ScannerMode.cargaProductos,
        ScannerMode.mercadoLibre,
        ScannerMode.mercadoFull,
        ScannerMode.entradaRapida,
        ScannerMode.salidaRapida,
      ]);
    }
    if (_currentUser.canUseDispatchQr) {
      modos.add(ScannerMode.despachoQr);
    }
    if (_currentUser.canLookupStock) {
      modos.add(ScannerMode.verStock);
    }
    return modos;
  }

  Future<void> _abrirModo(ScannerMode mode) async {
    final Widget destino;
    if (mode.isGuidedPlan) {
      destino = GuidedPlanScreen(
        apiService: _apiService,
        mode: mode,
        laserMode: _laserMode,
      );
    } else if (mode == ScannerMode.despachoQr) {
      destino = DispatchQrScreen(
        apiService: _apiService,
        currentUser: _currentUser,
        laserMode: _laserMode,
        reconnectSyncTrigger: _reconnectSyncNotifier,
      );
    } else if (mode == ScannerMode.verStock) {
      destino = StockLookupScreen(
        apiService: _apiService,
        laserMode: _laserMode,
      );
    } else {
      destino = ScannerSessionScreen(
        apiService: _apiService,
        currentUser: _currentUser,
        mode: mode,
        laserMode: _laserMode,
        reconnectSyncTrigger: _reconnectSyncNotifier,
      );
    }

    await Navigator.of(context).push(MaterialPageRoute(builder: (_) => destino));
    if (mounted) setState(() {});
  }

  @override
  Widget build(BuildContext context) {
    final cfg = widget.storageService.loadConfig();
    final modos = _modosHabilitados();
    final pendientes = _leerColaOfflineActual();

    return Scaffold(
      appBar: AppBar(
        title: const Text('Terminal Lector'),
        leadingWidth: 96,
        leading: Padding(
          padding: const EdgeInsets.only(left: 10),
          child: Center(
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
              decoration: BoxDecoration(
                color: (_serverOnline ? Colors.green : Colors.red)
                    .withValues(alpha: 0.16),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(
                  color: (_serverOnline ? Colors.greenAccent : Colors.redAccent)
                      .withValues(alpha: 0.5),
                ),
              ),
              child: Text(
                _serverOnline ? 'ONLINE' : 'OFFLINE',
                style: TextStyle(
                  fontSize: 10,
                  fontWeight: FontWeight.bold,
                  color: _serverOnline ? Colors.greenAccent : Colors.redAccent,
                ),
              ),
            ),
          ),
        ),
        actions: [
          if (pendientes.isNotEmpty)
            IconButton(
              constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
              tooltip: 'Cola offline pendiente',
              icon: Badge(
                label: Text('${pendientes.length}'),
                child: const Icon(Icons.cloud_upload_outlined),
              ),
              onPressed: () => ScannerOfflineSheet.show(
                context,
                jobs: pendientes,
                syncing: _syncingQueue,
                onSyncNow: _sincronizarColaGlobal,
              ),
            ),
          PopupMenuButton<String>(
            icon: const Icon(Icons.more_vert),
            onSelected: (val) {
              if (val == 'theme') _toggleThemeMode();
              if (val == 'laser') _toggleLaserMode();
              if (val == 'update') _verificarActualizacionesOta(manual: true);
              if (val == 'config') _abrirConfiguracion();
              if (val == 'logout') _cerrarSesion();
            },
            itemBuilder: (_) => [
              PopupMenuItem(
                enabled: false,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      _currentUser.nombre,
                      style: const TextStyle(fontWeight: FontWeight.bold),
                    ),
                    Text(
                      'Rol: ${_currentUser.role.toUpperCase()}',
                      style: const TextStyle(fontSize: 11),
                    ),
                    Text(
                      'PC: ${cfg.host}:${cfg.port}',
                      style: const TextStyle(fontSize: 10),
                    ),
                  ],
                ),
              ),
              const PopupMenuDivider(),
              PopupMenuItem(
                value: 'theme',
                child: Text(
                  _isLightTheme
                      ? 'Modo Oscuro Depósito'
                      : 'Modo Claro Alto Contraste',
                ),
              ),
              PopupMenuItem(
                value: 'laser',
                child: Text(
                  _laserMode ? 'Activar Teclado Virtual' : 'Modo Lector Láser',
                ),
              ),
              const PopupMenuItem(
                value: 'update',
                child: Text('Buscar Actualización APK'),
              ),
              const PopupMenuItem(
                value: 'config',
                child: Text('Ajustes de Servidor'),
              ),
              const PopupMenuItem(
                value: 'logout',
                child: Text(
                  'Cerrar Sesión',
                  style: TextStyle(color: Colors.redAccent),
                ),
              ),
            ],
          ),
        ],
      ),
      body: SafeArea(
        child: _currentUser.isBlockedFromMobileTerminal
            ? _buildAvisoMaster()
            : ListView.separated(
                padding: const EdgeInsets.all(14),
                itemCount: modos.length,
                separatorBuilder: (context, index) => const SizedBox(height: 10),
                itemBuilder: (ctx, i) => _buildTarjetaModo(modos[i]),
              ),
      ),
    );
  }

  Widget _buildAvisoMaster() {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(
                  Icons.admin_panel_settings_outlined,
                  size: 48,
                  color: Colors.amber,
                ),
                const SizedBox(height: 12),
                const Text(
                  'Acceso restringido por segregación de funciones (SoD)',
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 8),
                const Text(
                  'El rol MASTER administra seguridad, auditoría e infraestructura desde la versión Web/Escritorio y no opera el terminal lector de depósito.',
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 16),
                SizedBox(
                  height: 48,
                  width: double.infinity,
                  child: ElevatedButton.icon(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppTheme.primaryRed,
                      foregroundColor: Colors.white,
                    ),
                    icon: const Icon(Icons.logout),
                    label: const Text('Cerrar Sesión'),
                    onPressed: _cerrarSesion,
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildTarjetaModo(ScannerMode mode) {
    final color = mode.accentColor;
    return Material(
      color: Colors.transparent,
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: () => _abrirModo(mode),
        child: Ink(
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: color.withValues(alpha: 0.45), width: 1.4),
            color: color.withValues(alpha: 0.08),
          ),
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
          child: Row(
            children: [
              Container(
                width: 52,
                height: 52,
                decoration: BoxDecoration(
                  color: color,
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Icon(mode.icon, color: Colors.white, size: 28),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            mode.title,
                            style: const TextStyle(
                              fontSize: 16,
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                        ),
                        Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 8,
                            vertical: 3,
                          ),
                          decoration: BoxDecoration(
                            color: color.withValues(alpha: 0.18),
                            borderRadius: BorderRadius.circular(8),
                          ),
                          child: Text(
                            mode.directionBadge,
                            style: TextStyle(
                              fontSize: 10,
                              fontWeight: FontWeight.bold,
                              color: color,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    Text(
                      mode.subtitle,
                      style: const TextStyle(fontSize: 12),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 6),
              Icon(Icons.chevron_right_rounded, color: color),
            ],
          ),
        ),
      ),
    );
  }
}

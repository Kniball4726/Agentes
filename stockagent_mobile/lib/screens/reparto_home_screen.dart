import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../controllers/reparto_controller.dart';
import '../models/auth_user.dart';
import '../services/api_service.dart';
import '../services/reparto_location_service.dart';
import '../services/storage_service.dart';
import 'reparto_map_screen.dart';

/// Pantalla principal de reparto para el rol `despachador`: lista asignada + escaneo QR multiselección.
class RepartoHomeScreen extends StatefulWidget {
  final ApiService apiService;
  final StorageService storageService;
  final AuthUser currentUser;
  final bool laserMode;

  const RepartoHomeScreen({
    super.key,
    required this.apiService,
    required this.storageService,
    required this.currentUser,
    this.laserMode = false,
  });

  @override
  State<RepartoHomeScreen> createState() => _RepartoHomeScreenState();
}

class _RepartoHomeScreenState extends State<RepartoHomeScreen> {
  late final RepartoController _controller;
  late final RepartoLocationService _locationService;
  final TextEditingController _qrInput = TextEditingController();
  final FocusNode _qrFocus = FocusNode();
  bool _camaraActiva = false;
  DateTime? _ultimoScanCamara;

  @override
  void initState() {
    super.initState();
    _controller = RepartoController(
      apiService: widget.apiService,
      storageService: widget.storageService,
      username: widget.currentUser.username,
    );
    _locationService = RepartoLocationService.fromApi(
      widget.apiService,
      onPositionUpdate: _controller.actualizarPosicionLocal,
    );
    _controller.addListener(_onStateChanged);
    unawaited(_inicializar());
  }

  Future<void> _inicializar() async {
    await _controller.sincronizarColaOffline();
    await _controller.cargarAsignaciones();
    if (_controller.enReparto.isNotEmpty) {
      await _locationService.start();
    }
  }

  void _onStateChanged() {
    if (mounted) setState(() {});
  }

  @override
  void dispose() {
    _controller.removeListener(_onStateChanged);
    _controller.dispose();
    _locationService.dispose();
    _qrInput.dispose();
    _qrFocus.dispose();
    super.dispose();
  }

  void _procesarQr(String raw) {
    final limpio = raw.trim();
    if (limpio.isEmpty) return;
    final res = _controller.agregarPorEscaneoQr(limpio);
    _qrInput.clear();
    if (!mounted) return;
    if (res.ok) {
      HapticFeedback.lightImpact();
    } else {
      HapticFeedback.heavyImpact();
    }
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(res.mensaje),
        backgroundColor: res.ok ? Colors.green.shade700 : Colors.red.shade700,
        duration: const Duration(seconds: 2),
      ),
    );
    if (mounted) {
      _qrFocus.requestFocus();
    }
  }

  Future<void> _confirmarLoteYAbrirMapa() async {
    final res = await _controller.confirmarAceptacionLote();
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(res.mensaje),
        backgroundColor: res.ok ? Colors.green.shade700 : Colors.red.shade700,
      ),
    );
    if (res.ok && _controller.enReparto.isNotEmpty) {
      await _locationService.start();
      if (!mounted) return;
      await _abrirMapa();
    }
  }

  Future<void> _abrirMapa() async {
    await Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => RepartoMapScreen(
          controller: _controller,
          locationService: _locationService,
        ),
      ),
    );
    if (mounted) {
      await _controller.cargarAsignaciones();
    }
  }

  @override
  Widget build(BuildContext context) {
    final pendientes = _controller.pendientes;
    final seleccionados = _controller.seleccionadosIds;
    final colaPend = _controller.leerColaOffline().length;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Reparto y Entregas'),
        actions: [
          if (colaPend > 0)
            IconButton(
              constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
              tooltip: 'Sincronizar cola offline ($colaPend)',
              icon: Badge(
                label: Text('$colaPend'),
                child: const Icon(Icons.cloud_upload_outlined),
              ),
              onPressed: () async {
                final messenger = ScaffoldMessenger.of(context);
                final n = await _controller.sincronizarColaOffline();
                await _controller.cargarAsignaciones();
                if (mounted) {
                  messenger.showSnackBar(
                    SnackBar(content: Text('Sincronizadas $n operación(es).')),
                  );
                }
              },
            ),
          IconButton(
            constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
            tooltip: 'Actualizar asignaciones',
            icon: const Icon(Icons.refresh),
            onPressed: _controller.cargarAsignaciones,
          ),
        ],
      ),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (_controller.enReparto.isNotEmpty)
                FilledButton.icon(
                  style: FilledButton.styleFrom(
                    minimumSize: const Size.fromHeight(48),
                    backgroundColor: Colors.blue.shade700,
                  ),
                  onPressed: _abrirMapa,
                  icon: const Icon(Icons.map_outlined),
                  label: Text('Ver mapa (${_controller.enReparto.length} en reparto)'),
                ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _qrInput,
                      focusNode: _qrFocus,
                      readOnly: widget.laserMode && _camaraActiva,
                      decoration: const InputDecoration(
                        labelText: 'Escanear QR o ingresar remito',
                        border: OutlineInputBorder(),
                        isDense: true,
                      ),
                      onSubmitted: _procesarQr,
                    ),
                  ),
                  const SizedBox(width: 8),
                  IconButton.filledTonal(
                    constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
                    tooltip: _camaraActiva ? 'Cerrar cámara' : 'Escanear con cámara',
                    onPressed: () => setState(() => _camaraActiva = !_camaraActiva),
                    icon: Icon(_camaraActiva ? Icons.videocam_off : Icons.qr_code_scanner),
                  ),
                ],
              ),
              if (_camaraActiva) ...[
                const SizedBox(height: 8),
                SizedBox(
                  height: 180,
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(12),
                    child: MobileScanner(
                      onDetect: (capture) {
                        final now = DateTime.now();
                        if (_ultimoScanCamara != null &&
                            now.difference(_ultimoScanCamara!) < const Duration(seconds: 2)) {
                          return;
                        }
                        final raw = capture.barcodes.isNotEmpty
                            ? capture.barcodes.first.rawValue
                            : null;
                        if (raw != null && raw.trim().isNotEmpty) {
                          _ultimoScanCamara = now;
                          _procesarQr(raw);
                        }
                      },
                    ),
                  ),
                ),
              ],
              const SizedBox(height: 10),
              Text(
                'Pedidos asignados pendientes (${pendientes.length})',
                style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
              ),
              const SizedBox(height: 6),
              Expanded(
                child: _controller.loading
                    ? const Center(child: CircularProgressIndicator())
                    : pendientes.isEmpty
                        ? Center(
                            child: Text(
                              _controller.lastError ??
                                  'No tienes pedidos pendientes de aceptar.',
                              textAlign: TextAlign.center,
                            ),
                          )
                        : ListView.builder(
                            itemCount: pendientes.length,
                            itemBuilder: (_, i) {
                              final p = pendientes[i];
                              final checked = seleccionados.contains(p.pedidoId);
                              return Card(
                                shape: RoundedRectangleBorder(
                                  borderRadius: BorderRadius.circular(10),
                                ),
                                child: CheckboxListTile(
                                  value: checked,
                                  onChanged: (_) => _controller.toggleSeleccion(p.pedidoId),
                                  title: Text('#${p.notaPedido} · ${p.cliente}'),
                                  subtitle: Text(
                                    '${p.bultos} bulto(s) · ${p.direccion.isNotEmpty ? p.direccion : "Sin dirección"}'
                                    '${p.tieneCoordenadas ? "" : " · Sin ubicación"}',
                                  ),
                                ),
                              );
                            },
                          ),
              ),
              const SizedBox(height: 8),
              FilledButton.icon(
                style: FilledButton.styleFrom(
                  minimumSize: const Size.fromHeight(50),
                  backgroundColor: Colors.green.shade700,
                ),
                onPressed: seleccionados.isEmpty ? null : _confirmarLoteYAbrirMapa,
                icon: const Icon(Icons.check_circle_outline),
                label: Text('Aceptar ${seleccionados.length} e iniciar reparto'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

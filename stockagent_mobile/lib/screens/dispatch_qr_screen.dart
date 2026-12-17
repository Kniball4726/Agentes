import 'package:flutter/material.dart';

import '../controllers/dispatch_controller.dart';
import '../models/auth_user.dart';
import '../models/scanner_models.dart';
import '../services/api_service.dart';
import '../widgets/barcode_scan_field.dart';

/// Lector dedicado de Despacho QR en muelle (reutiliza DispatchController sin vistas OMS/RMA).
class DispatchQrScreen extends StatefulWidget {
  final ApiService apiService;
  final AuthUser currentUser;
  final bool laserMode;
  final ValueNotifier<int>? reconnectSyncTrigger;

  const DispatchQrScreen({
    super.key,
    required this.apiService,
    required this.currentUser,
    required this.laserMode,
    this.reconnectSyncTrigger,
  });

  @override
  State<DispatchQrScreen> createState() => _DispatchQrScreenState();
}

class _DispatchQrScreenState extends State<DispatchQrScreen> {
  late final DispatchController _ctrl;
  final TextEditingController _scanCtrl = TextEditingController();
  final FocusNode _scanFocus = FocusNode();

  @override
  void initState() {
    super.initState();
    _ctrl = DispatchController(
      apiService: widget.apiService,
      currentUser: widget.currentUser,
    );
    _ctrl.addListener(_onChanged);
    widget.reconnectSyncTrigger?.addListener(_onReconnect);
  }

  @override
  void dispose() {
    widget.reconnectSyncTrigger?.removeListener(_onReconnect);
    _ctrl.removeListener(_onChanged);
    _ctrl.dispose();
    _scanCtrl.dispose();
    _scanFocus.dispose();
    super.dispose();
  }

  void _onChanged() {
    if (mounted) setState(() {});
  }

  void _onReconnect() {
    if (_ctrl.colaOffline.isNotEmpty) {
      _ctrl.sincronizarColaOffline();
    }
  }

  Future<void> _onSubmitted(String raw) async {
    final code = raw.trim();
    if (code.isEmpty) return;
    _scanCtrl.clear();
    await _ctrl.procesarEscaneo(code);
    if (mounted) {
      _scanFocus.requestFocus();
    }
  }

  @override
  Widget build(BuildContext context) {
    final color = ScannerMode.despachoQr.accentColor;

    return Scaffold(
      appBar: AppBar(
        backgroundColor: color,
        foregroundColor: Colors.white,
        title: const Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Despacho QR', style: TextStyle(fontSize: 17)),
            Text(
              'LECTOR DE RÓTULOS EN MUELLE',
              style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600),
            ),
          ],
        ),
        actions: [
          if (_ctrl.colaOffline.isNotEmpty)
            IconButton(
              constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
              tooltip: 'Sincronizar cola offline de despacho',
              icon: Badge(
                label: Text('${_ctrl.colaOffline.length}'),
                child: const Icon(Icons.sync),
              ),
              onPressed: _ctrl.sincronizandoOffline
                  ? null
                  : _ctrl.sincronizarColaOffline,
            ),
        ],
      ),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              BarcodeScanField(
                controller: _scanCtrl,
                focusNode: _scanFocus,
                laserMode: widget.laserMode,
                hintText: 'Escanear código QR del rótulo o bulto...',
                onSubmitted: _onSubmitted,
              ),
              if (_ctrl.colaOffline.isNotEmpty)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 12,
                      vertical: 8,
                    ),
                    decoration: BoxDecoration(
                      color: Colors.amber.withValues(alpha: 0.16),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Row(
                      children: [
                        const Icon(Icons.cloud_off, size: 18),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            '${_ctrl.colaOffline.length} lectura(s) QR en cola offline FIFO.',
                            style: const TextStyle(fontSize: 12),
                          ),
                        ),
                        TextButton(
                          onPressed: _ctrl.sincronizandoOffline
                              ? null
                              : _ctrl.sincronizarColaOffline,
                          child: const Text('SINCRONIZAR'),
                        ),
                      ],
                    ),
                  ),
                ),
              const SizedBox(height: 12),
              Expanded(
                child: _ctrl.historial.isEmpty
                    ? Center(
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(
                              Icons.qr_code_scanner_rounded,
                              size: 48,
                              color: color.withValues(alpha: 0.6),
                            ),
                            const SizedBox(height: 10),
                            const Text(
                              'Escaneá el código QR del bulto o envío para confirmar el despacho.',
                              textAlign: TextAlign.center,
                            ),
                          ],
                        ),
                      )
                    : ListView.separated(
                        itemCount: _ctrl.historial.length,
                        separatorBuilder: (context, index) => const SizedBox(height: 6),
                        itemBuilder: (ctx, i) {
                          final rec = _ctrl.historial[i];
                          return Card(
                            margin: EdgeInsets.zero,
                            child: ListTile(
                              dense: true,
                              leading: Icon(
                                rec.exito
                                    ? Icons.check_circle
                                    : Icons.error_outline,
                                color:
                                    rec.exito ? Colors.green : Colors.redAccent,
                              ),
                              title: Text(
                                rec.mensaje,
                                style: const TextStyle(
                                  fontSize: 13,
                                  fontWeight: FontWeight.w500,
                                ),
                              ),
                              subtitle: Text(rec.hora),
                            ),
                          );
                        },
                      ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

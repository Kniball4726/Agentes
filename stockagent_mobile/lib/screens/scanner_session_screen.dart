import 'package:flutter/material.dart';

import '../controllers/scanner_session_controller.dart';
import '../models/auth_user.dart';
import '../models/scanner_models.dart';
import '../services/api_service.dart';
import '../widgets/barcode_scan_field.dart';
import '../widgets/scanner_offline_sheet.dart';
import '../widgets/scanner_session_widgets.dart';

/// Pantalla unificada para los 5 modos lectores de stock (Carga, ML, Full, Entrada y Salida).
class ScannerSessionScreen extends StatefulWidget {
  final ApiService apiService;
  final AuthUser currentUser;
  final ScannerMode mode;
  final bool laserMode;
  final ValueNotifier<int>? reconnectSyncTrigger;

  const ScannerSessionScreen({
    super.key,
    required this.apiService,
    required this.currentUser,
    required this.mode,
    required this.laserMode,
    this.reconnectSyncTrigger,
  });

  @override
  State<ScannerSessionScreen> createState() => _ScannerSessionScreenState();
}

class _ScannerSessionScreenState extends State<ScannerSessionScreen> {
  late final ScannerSessionController _ctrl;
  final TextEditingController _scanInputCtrl = TextEditingController();
  final TextEditingController _obsCtrl = TextEditingController();
  final FocusNode _scanFocusNode = FocusNode();

  @override
  void initState() {
    super.initState();
    _ctrl = ScannerSessionController(
      apiService: widget.apiService,
      currentUser: widget.currentUser,
      mode: widget.mode,
    );
    _ctrl.addListener(_onControllerChanged);
    widget.reconnectSyncTrigger?.addListener(_onReconnectSync);
  }

  @override
  void dispose() {
    widget.reconnectSyncTrigger?.removeListener(_onReconnectSync);
    _ctrl.removeListener(_onControllerChanged);
    _ctrl.dispose();
    _scanInputCtrl.dispose();
    _obsCtrl.dispose();
    _scanFocusNode.dispose();
    super.dispose();
  }

  void _onControllerChanged() {
    if (mounted) setState(() {});
  }

  void _onReconnectSync() {
    if (_ctrl.colaOffline.isNotEmpty) {
      _ctrl.sincronizarColaOffline();
    }
  }

  Future<void> _onScanSubmitted(String raw) async {
    final clean = raw.trim();
    if (clean.isEmpty) return;
    _scanInputCtrl.clear();
    await _ctrl.procesarCodigoEscaneado(clean, observacion: _obsCtrl.text);
    if (mounted) {
      _scanFocusNode.requestFocus();
    }
  }

  Future<void> _dialogoAsociarBarcode(ScannerBatchItem item) async {
    final barCtrl = TextEditingController(text: item.codBarras);
    final confirmado = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('Asociar código de barras · ${item.code}'),
        content: TextField(
          controller: barCtrl,
          autofocus: true,
          decoration: const InputDecoration(
            labelText: 'Código de barras (EAN-13 / QR)',
            hintText: 'Escaneá o escribí el código...',
          ),
          onSubmitted: (v) => Navigator.of(ctx).pop(v),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text('CANCELAR'),
          ),
          ElevatedButton(
            onPressed: () => Navigator.of(ctx).pop(barCtrl.text),
            child: const Text('GUARDAR'),
          ),
        ],
      ),
    );
    barCtrl.dispose();
    if (confirmado != null && confirmado.trim().isNotEmpty) {
      await _ctrl.asociarCodigoBarras(item.code, confirmado.trim());
    }
  }

  Future<void> _confirmar() async {
    if (_ctrl.tieneAlertasQuiebre && widget.mode.isStockBatch) {
      final continuar = await showDialog<bool>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: const Text('Advertencia de stock insuficiente'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                '${_ctrl.itemsEnQuiebre.length} producto(s) quedarán en stock 0 o negativo:',
              ),
              const SizedBox(height: 8),
              ..._ctrl.itemsEnQuiebre.take(6).map(
                    (it) => Text(
                      '• [${it.code}] ${it.name}: ${it.stockActual} → ${it.projectedStock(isDecrement: true)}',
                      style: const TextStyle(fontSize: 12, color: Colors.redAccent),
                    ),
                  ),
              const SizedBox(height: 10),
              const Text('¿Confirmar el descuento de todos modos?'),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(ctx).pop(false),
              child: const Text('REVISAR'),
            ),
            ElevatedButton(
              style: ElevatedButton.styleFrom(
                backgroundColor: widget.mode.accentColor,
              ),
              onPressed: () => Navigator.of(ctx).pop(true),
              child: const Text('CONFIRMAR IGUAL'),
            ),
          ],
        ),
      );
      if (continuar != true) return;
    }

    await _ctrl.confirmarOperacion(observacion: _obsCtrl.text);
    if (mounted) {
      _obsCtrl.clear();
      _scanFocusNode.requestFocus();
    }
  }

  @override
  Widget build(BuildContext context) {
    final mode = widget.mode;
    final color = mode.accentColor;

    return Scaffold(
      appBar: AppBar(
        backgroundColor: color,
        foregroundColor: Colors.white,
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(mode.title, style: const TextStyle(fontSize: 17)),
            Text(
              mode.directionBadge,
              style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600),
            ),
          ],
        ),
        actions: [
          if (_ctrl.colaOffline.isNotEmpty)
            IconButton(
              constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
              tooltip: 'Cola offline pendiente',
              icon: Badge(
                label: Text('${_ctrl.colaOffline.length}'),
                child: const Icon(Icons.cloud_upload_outlined),
              ),
              onPressed: () => ScannerOfflineSheet.show(
                context,
                jobs: List<ScannerOfflineJob>.from(_ctrl.colaOffline),
                syncing: _ctrl.sincronizandoOffline,
                onSyncNow: _ctrl.sincronizarColaOffline,
              ),
            ),
          if (_ctrl.items.isNotEmpty)
            IconButton(
              constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
              tooltip: 'Limpiar lista',
              icon: const Icon(Icons.delete_sweep_outlined),
              onPressed: _ctrl.limpiarLista,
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
                controller: _scanInputCtrl,
                focusNode: _scanFocusNode,
                laserMode: widget.laserMode,
                hintText: 'Escanear código de barras o SKU...',
                onSubmitted: _onScanSubmitted,
              ),
              const SizedBox(height: 10),
              if (mode == ScannerMode.cargaProductos) _buildLotesChips(color),
              if (mode.isQuickMovement)
                ScannerQuickControls(
                  accentColor: color,
                  motivos: _ctrl.motivosDisponibles,
                  motivoSeleccionado: _ctrl.motivoSeleccionado,
                  modoContinuo: _ctrl.modoContinuo,
                  cantidadRapida: _ctrl.cantidadRapida,
                  onMotivoChanged: _ctrl.setMotivoSeleccionado,
                  onModoContinuoChanged: _ctrl.setModoContinuo,
                  onCantidadChanged: _ctrl.setCantidadRapida,
                ),
              if (_ctrl.ultimoMensaje != null)
                ScannerFeedbackBanner(
                  message: _ctrl.ultimoMensaje ?? '',
                  isError: _ctrl.ultimoEsError,
                ),
              const SizedBox(height: 8),
              Expanded(child: _buildListaItems(color)),
              if (_ctrl.items.isNotEmpty) ...[
                const SizedBox(height: 8),
                TextField(
                  controller: _obsCtrl,
                  maxLength: 240,
                  decoration: const InputDecoration(
                    labelText: 'Observación (opcional)',
                    isDense: true,
                    counterText: '',
                  ),
                ),
                const SizedBox(height: 10),
                SizedBox(
                  height: 52,
                  child: ElevatedButton.icon(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: color,
                      foregroundColor: Colors.white,
                    ),
                    onPressed: _ctrl.isSubmitting ? null : _confirmar,
                    icon: _ctrl.isSubmitting
                        ? const SizedBox(
                            width: 18,
                            height: 18,
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                              color: Colors.white,
                            ),
                          )
                        : const Icon(Icons.check_circle_outline),
                    label: Text(
                      'Confirmar ${mode.title} (${_ctrl.totalUnidades} u.)',
                      style: const TextStyle(
                        fontSize: 15,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildLotesChips(Color color) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Wrap(
        spacing: 6,
        runSpacing: 6,
        children: _ctrl.motivosConfig.lotesRapidos.map((lote) {
          final selected = _ctrl.loteSeleccionado == lote;
          return ChoiceChip(
            label: Text('+$lote'),
            selected: selected,
            selectedColor: color.withValues(alpha: 0.25),
            onSelected: (_) => _ctrl.setLoteSeleccionado(lote),
          );
        }).toList(),
      ),
    );
  }

  Widget _buildListaItems(Color color) {
    if (_ctrl.items.isEmpty) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(widget.mode.icon, size: 48, color: color.withValues(alpha: 0.6)),
            const SizedBox(height: 10),
            Text(
              widget.mode.subtitle,
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.bodyMedium,
            ),
          ],
        ),
      );
    }

    final mostrarBarcode = widget.mode == ScannerMode.cargaProductos &&
        widget.currentUser.canAssociateBarcode;

    return ListView.separated(
      itemCount: _ctrl.items.length,
      separatorBuilder: (context, index) => const SizedBox(height: 8),
      itemBuilder: (ctx, i) {
        final item = _ctrl.items[i];
        return ScannerBatchItemCard(
          item: item,
          accentColor: color,
          isDecrement: widget.mode.isDecrement,
          showAssociateBarcode: mostrarBarcode,
          onAssociateBarcode: () => _dialogoAsociarBarcode(item),
          onDecrement: () => _ctrl.ajustarCantidadItem(item.code, -1),
          onIncrement: () => _ctrl.ajustarCantidadItem(item.code, 1),
        );
      },
    );
  }
}

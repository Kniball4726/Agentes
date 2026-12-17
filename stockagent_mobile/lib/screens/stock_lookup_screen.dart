import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../models/product_item.dart';
import '../models/scanner_models.dart';
import '../services/api_service.dart';
import '../widgets/barcode_scan_field.dart';

/// Pantalla liviana de solo lectura "Ver Stock": escanea código/SKU y muestra stock y ubicación.
class StockLookupScreen extends StatefulWidget {
  final ApiService apiService;
  final bool laserMode;

  const StockLookupScreen({
    super.key,
    required this.apiService,
    required this.laserMode,
  });

  @override
  State<StockLookupScreen> createState() => _StockLookupScreenState();
}

class _StockLookupScreenState extends State<StockLookupScreen> {
  final TextEditingController _scanCtrl = TextEditingController();
  final FocusNode _scanFocus = FocusNode();

  bool _buscando = false;
  ProductItem? _producto;
  String? _error;

  @override
  void dispose() {
    _scanCtrl.dispose();
    _scanFocus.dispose();
    super.dispose();
  }

  Future<void> _consultar(String raw) async {
    final code = raw.trim();
    if (code.isEmpty) return;
    _scanCtrl.clear();
    setState(() {
      _buscando = true;
      _error = null;
    });

    try {
      final prod = await widget.apiService.getProduct(code);
      if (!mounted) return;
      if (prod == null) {
        HapticFeedback.heavyImpact();
        setState(() {
          _producto = null;
          _error = 'No se encontró ningún producto para "$code".';
        });
      } else {
        HapticFeedback.lightImpact();
        SystemSound.play(SystemSoundType.click);
        setState(() {
          _producto = prod;
          _error = null;
        });
      }
    } on ApiException catch (e) {
      if (!mounted) return;
      HapticFeedback.heavyImpact();
      setState(() {
        _producto = null;
        _error = e.message;
      });
    } catch (e) {
      if (!mounted) return;
      HapticFeedback.heavyImpact();
      setState(() {
        _producto = null;
        _error = 'Error al consultar stock: $e';
      });
    } finally {
      if (mounted) {
        setState(() => _buscando = false);
        _scanFocus.requestFocus();
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final color = ScannerMode.verStock.accentColor;

    return Scaffold(
      appBar: AppBar(
        backgroundColor: color,
        foregroundColor: Colors.white,
        title: const Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Ver Stock', style: TextStyle(fontSize: 17)),
            Text(
              'CONSULTA RÁPIDA · SOLO LECTURA',
              style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600),
            ),
          ],
        ),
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
                hintText: 'Escanear código de barras o SKU...',
                onSubmitted: _consultar,
              ),
              const SizedBox(height: 14),
              if (_buscando)
                const Center(child: CircularProgressIndicator())
              else if (_error != null)
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.red.withValues(alpha: 0.14),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Text(
                    _error!,
                    style: const TextStyle(
                      color: Colors.redAccent,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                )
              else if (_producto != null)
                _buildTarjetaProducto(_producto!)
              else
                Expanded(
                  child: Center(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(
                          Icons.inventory_2_outlined,
                          size: 48,
                          color: color.withValues(alpha: 0.6),
                        ),
                        const SizedBox(height: 10),
                        const Text(
                          'Escaneá cualquier producto para consultar su stock disponible y ubicación.',
                          textAlign: TextAlign.center,
                        ),
                      ],
                    ),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildTarjetaProducto(ProductItem p) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              p.code,
              style: const TextStyle(fontSize: 13, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 4),
            Text(
              p.name,
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),
            const Divider(height: 20),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                _metric('Stock Físico', '${p.stock} u.'),
                _metric('Reservado', '${p.stockReservado} u.'),
                _metric(
                  'Disponible',
                  '${p.disponibleNeto} u.',
                  destacado: true,
                  critico: p.isCritical,
                ),
              ],
            ),
            const SizedBox(height: 14),
            Row(
              children: [
                const Icon(Icons.location_on_outlined, size: 18),
                const SizedBox(width: 6),
                Text(
                  p.hasLocation ? 'Ubicación: ${p.ubicacion}' : 'Ubicación: Sin asignar',
                  style: const TextStyle(fontWeight: FontWeight.w500),
                ),
              ],
            ),
            if (p.hasBarcode) ...[
              const SizedBox(height: 6),
              Row(
                children: [
                  const Icon(Icons.qr_code_2, size: 18),
                  const SizedBox(width: 6),
                  Text('Código de barras: ${p.codBarras}'),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _metric(
    String label,
    String value, {
    bool destacado = false,
    bool critico = false,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: const TextStyle(fontSize: 11)),
        const SizedBox(height: 2),
        Text(
          value,
          style: TextStyle(
            fontSize: destacado ? 20 : 16,
            fontWeight: FontWeight.bold,
            color: critico ? Colors.redAccent : null,
          ),
        ),
      ],
    );
  }
}

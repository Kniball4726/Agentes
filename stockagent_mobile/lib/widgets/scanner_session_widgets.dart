import 'package:flutter/material.dart';

import '../models/scanner_models.dart';

/// Banner de estado positivo/error en sesiones de escaneo móvil.
class ScannerFeedbackBanner extends StatelessWidget {
  final String message;
  final bool isError;

  const ScannerFeedbackBanner({
    super.key,
    required this.message,
    required this.isError,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(top: 6),
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: (isError ? Colors.red : Colors.green).withValues(alpha: 0.14),
        borderRadius: BorderRadius.circular(8),
        border: Border.all(
          color: (isError ? Colors.redAccent : Colors.green)
              .withValues(alpha: 0.5),
        ),
      ),
      child: Text(
        message,
        style: TextStyle(
          fontSize: 12,
          fontWeight: FontWeight.w600,
          color: isError ? Colors.redAccent : Colors.green,
        ),
      ),
    );
  }
}

/// Selector de motivos obligatorios, pistoleo continuo y cantidad para Entrada/Salida rápida.
class ScannerQuickControls extends StatelessWidget {
  final Color accentColor;
  final List<String> motivos;
  final String? motivoSeleccionado;
  final bool modoContinuo;
  final int cantidadRapida;
  final ValueChanged<String?> onMotivoChanged;
  final ValueChanged<bool> onModoContinuoChanged;
  final ValueChanged<int> onCantidadChanged;

  const ScannerQuickControls({
    super.key,
    required this.accentColor,
    required this.motivos,
    required this.motivoSeleccionado,
    required this.modoContinuo,
    required this.cantidadRapida,
    required this.onMotivoChanged,
    required this.onModoContinuoChanged,
    required this.onCantidadChanged,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        DropdownButtonFormField<String>(
          key: ValueKey(motivoSeleccionado),
          initialValue:
              motivos.contains(motivoSeleccionado) ? motivoSeleccionado : null,
          isExpanded: true,
          decoration: const InputDecoration(
            labelText: 'Motivo obligatorio *',
            isDense: true,
          ),
          items: motivos
              .map((m) => DropdownMenuItem<String>(value: m, child: Text(m)))
              .toList(),
          onChanged: onMotivoChanged,
        ),
        const SizedBox(height: 6),
        Row(
          children: [
            Expanded(
              child: SwitchListTile(
                contentPadding: EdgeInsets.zero,
                dense: true,
                title: const Text('Pistoleo continuo'),
                value: modoContinuo,
                activeThumbColor: accentColor,
                onChanged: onModoContinuoChanged,
              ),
            ),
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                IconButton(
                  constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
                  icon: const Icon(Icons.remove_circle_outline),
                  onPressed: () => onCantidadChanged(cantidadRapida - 1),
                ),
                Text(
                  'x$cantidadRapida',
                  style: const TextStyle(fontWeight: FontWeight.bold),
                ),
                IconButton(
                  constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
                  icon: const Icon(Icons.add_circle_outline),
                  onPressed: () => onCantidadChanged(cantidadRapida + 1),
                ),
              ],
            ),
          ],
        ),
      ],
    );
  }
}

/// Tarjeta de un ítem acumulado en sesión de escaneo con proyección de stock y botones +/-.
class ScannerBatchItemCard extends StatelessWidget {
  final ScannerBatchItem item;
  final Color accentColor;
  final bool isDecrement;
  final bool showAssociateBarcode;
  final VoidCallback onAssociateBarcode;
  final VoidCallback onDecrement;
  final VoidCallback onIncrement;

  const ScannerBatchItemCard({
    super.key,
    required this.item,
    required this.accentColor,
    required this.isDecrement,
    required this.showAssociateBarcode,
    required this.onAssociateBarcode,
    required this.onDecrement,
    required this.onIncrement,
  });

  @override
  Widget build(BuildContext context) {
    final proyectado = item.projectedStock(isDecrement: isDecrement);
    final alerta = item.leavesQuiebre(isDecrement: isDecrement);

    return Card(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        child: Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    '[${item.code}] ${item.name}',
                    style: const TextStyle(fontWeight: FontWeight.w600),
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                  ),
                  const SizedBox(height: 2),
                  Text(
                    'Stock: ${item.stockActual} → $proyectado u.'
                    '${alerta ? ' · ⚠️ QUIEBRE' : ''}',
                    style: TextStyle(
                      fontSize: 12,
                      color: alerta ? Colors.redAccent : null,
                      fontWeight: alerta ? FontWeight.bold : null,
                    ),
                  ),
                  if (showAssociateBarcode)
                    TextButton.icon(
                      style: TextButton.styleFrom(
                        padding: EdgeInsets.zero,
                        minimumSize: const Size(48, 36),
                      ),
                      icon: const Icon(Icons.qr_code_2, size: 16),
                      label: Text(
                        item.codBarras.isEmpty
                            ? 'Asociar código de barras'
                            : 'Barcode: ${item.codBarras}',
                        style: const TextStyle(fontSize: 11),
                      ),
                      onPressed: onAssociateBarcode,
                    ),
                ],
              ),
            ),
            IconButton(
              constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
              icon: const Icon(Icons.remove_circle_outline),
              onPressed: onDecrement,
            ),
            Text(
              '${item.cantidad}',
              style: const TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.bold,
              ),
            ),
            IconButton(
              constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
              icon: Icon(Icons.add_circle_outline, color: accentColor),
              onPressed: onIncrement,
            ),
          ],
        ),
      ),
    );
  }
}

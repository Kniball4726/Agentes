import 'package:flutter/material.dart';

import '../models/reparto_models.dart';

/// Tarjeta ergonómica (`>= 48dp`) para una parada de reparto con geofencing GPS (Feature 029).
class RepartoStopCard extends StatelessWidget {
  final AsignacionReparto parada;
  final bool canDeliverNormally;
  final String geofenceLabel;
  final VoidCallback? onOpenNavigation;
  final VoidCallback? onConfirmDelivery;
  final VoidCallback? onConfirmException;
  final VoidCallback? onFocusMap;

  const RepartoStopCard({
    super.key,
    required this.parada,
    this.canDeliverNormally = false,
    this.geofenceLabel = '',
    this.onOpenNavigation,
    this.onConfirmDelivery,
    this.onConfirmException,
    this.onFocusMap,
  });

  @override
  Widget build(BuildContext context) {
    final distTxt = parada.distanciaKm != null
        ? ' · ${parada.distanciaKm!.toStringAsFixed(1)} km'
        : '';
    return Card(
      margin: const EdgeInsets.symmetric(vertical: 4),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  parada.tieneCoordenadas ? Icons.location_on : Icons.location_off_outlined,
                  color: parada.tieneCoordenadas ? Colors.blue : Colors.amber.shade700,
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    '#${parada.notaPedido} · ${parada.cliente}',
                    style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                Text(
                  '${parada.bultos} bulto(s)$distTxt',
                  style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              parada.direccion.isNotEmpty ? parada.direccion : 'Sin dirección cargada',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            if (geofenceLabel.isNotEmpty) ...[
              const SizedBox(height: 6),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                decoration: BoxDecoration(
                  color: (canDeliverNormally ? Colors.green : Colors.amber).withValues(alpha: 0.16),
                  borderRadius: BorderRadius.circular(6),
                ),
                child: Text(
                  geofenceLabel,
                  style: TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w600,
                    color: canDeliverNormally ? Colors.green.shade700 : Colors.amber.shade800,
                  ),
                ),
              ),
            ],
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                if (onFocusMap != null && parada.tieneCoordenadas)
                  OutlinedButton.icon(
                    style: OutlinedButton.styleFrom(minimumSize: const Size(0, 48)),
                    onPressed: onFocusMap,
                    icon: const Icon(Icons.my_location, size: 18),
                    label: const Text('Ver pin'),
                  ),
                if (onOpenNavigation != null)
                  OutlinedButton.icon(
                    style: OutlinedButton.styleFrom(minimumSize: const Size(0, 48)),
                    onPressed: onOpenNavigation,
                    icon: const Icon(Icons.navigation_outlined, size: 18),
                    label: const Text('Navegar'),
                  ),
                if (onConfirmDelivery != null)
                  FilledButton.icon(
                    style: FilledButton.styleFrom(
                      minimumSize: const Size(0, 48),
                      backgroundColor: Colors.green.shade700,
                    ),
                    onPressed: canDeliverNormally ? onConfirmDelivery : null,
                    icon: const Icon(Icons.check_circle_outline, size: 18),
                    label: const Text('Registrar Entrega'),
                  ),
                if (!canDeliverNormally && onConfirmException != null)
                  OutlinedButton.icon(
                    style: OutlinedButton.styleFrom(
                      minimumSize: const Size(0, 48),
                      foregroundColor: Colors.amber.shade800,
                    ),
                    onPressed: onConfirmException,
                    icon: const Icon(Icons.warning_amber_rounded, size: 18),
                    label: const Text('Registrar con excepción'),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

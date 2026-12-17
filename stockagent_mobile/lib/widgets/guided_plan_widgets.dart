import 'package:flutter/material.dart';

import '../models/scanner_models.dart';

/// Encabezado con porcentaje y barra de progreso en tiempo real del plan guiado.
class GuidedPlanProgressHeader extends StatelessWidget {
  final GuidedPlanSummary plan;
  final Color accentColor;

  const GuidedPlanProgressHeader({
    super.key,
    required this.plan,
    required this.accentColor,
  });

  @override
  Widget build(BuildContext context) {
    final progreso = plan.porcentaje.clamp(0.0, 100.0) / 100.0;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Expanded(
              child: Text(
                plan.nombre,
                style: const TextStyle(
                  fontWeight: FontWeight.bold,
                  fontSize: 14,
                ),
                overflow: TextOverflow.ellipsis,
              ),
            ),
            Text(
              '${plan.porcentaje.toStringAsFixed(1)}% (${plan.unidadesHechas}/${plan.unidadesEsperadas} u.)',
              style: TextStyle(
                fontWeight: FontWeight.bold,
                color: accentColor,
              ),
            ),
          ],
        ),
        const SizedBox(height: 6),
        LinearProgressIndicator(
          value: progreso,
          minHeight: 8,
          color: accentColor,
        ),
      ],
    );
  }
}

/// Tarjeta de un renglón del checklist de Control Guiado (Full o Fábrica).
class GuidedPlanItemCard extends StatelessWidget {
  final GuidedPlanItem item;
  final Color accentColor;
  final VoidCallback? onDecrement;
  final VoidCallback? onIncrement;

  const GuidedPlanItemCard({
    super.key,
    required this.item,
    required this.accentColor,
    required this.onDecrement,
    required this.onIncrement,
  });

  @override
  Widget build(BuildContext context) {
    return Card(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
        child: Row(
          children: [
            Icon(
              item.completado
                  ? Icons.check_circle
                  : Icons.radio_button_unchecked,
              color: item.completado ? Colors.green : Colors.grey,
            ),
            const SizedBox(width: 8),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    '[${item.codigo}] ${item.descripcion}',
                    style: const TextStyle(
                      fontWeight: FontWeight.w600,
                      fontSize: 13,
                    ),
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                  ),
                  Text(
                    '${item.actual} / ${item.esperada} u.',
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.bold,
                      color: item.completado ? Colors.green : accentColor,
                    ),
                  ),
                ],
              ),
            ),
            IconButton(
              constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
              icon: const Icon(Icons.remove_circle_outline),
              onPressed: onDecrement,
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

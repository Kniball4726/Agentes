import 'package:flutter/material.dart';

import '../models/auth_user.dart';
import '../models/oms_models.dart';
import '../models/order_dispatch.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';

/// Sección OMS dentro del detalle de pedido: Envíos Parciales, Línea de Tiempo e Inspección RMA.
class OmsOrderDetailSection extends StatefulWidget {
  final ApiService apiService;
  final AuthUser currentUser;
  final OrderDispatch pedido;
  final VoidCallback? onOrderUpdated;

  const OmsOrderDetailSection({
    super.key,
    required this.apiService,
    required this.currentUser,
    required this.pedido,
    this.onOrderUpdated,
  });

  @override
  State<OmsOrderDetailSection> createState() => _OmsOrderDetailSectionState();
}

class _OmsOrderDetailSectionState extends State<OmsOrderDetailSection> {
  bool _loading = true;
  bool _updatingShipment = false;
  String? _error;
  List<PartialShipment> _envios = const [];
  List<OrderTimelineEvent> _eventos = const [];
  List<RmaInspectionRecord> _rmaRegistros = const [];

  @override
  void initState() {
    super.initState();
    _cargarDatosOms();
  }

  Future<void> _cargarDatosOms() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final enviosFut = widget.apiService.getOrderShipments(widget.pedido.id);
      final eventosFut = widget.apiService.getOrderTimeline(widget.pedido.id);
      final envios = await enviosFut;
      final eventos = await eventosFut;
      List<RmaInspectionRecord> rma = const [];
      if (widget.pedido.isDevuelto && widget.currentUser.canViewRmaInspections) {
        try {
          rma = await widget.apiService.getOrderRmaInspections(widget.pedido.id);
        } catch (_) {
          rma = const [];
        }
      }
      if (!mounted) return;
      setState(() {
        _envios = envios;
        _eventos = eventos;
        _rmaRegistros = rma;
        _loading = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.toString();
        _loading = false;
      });
    }
  }

  Future<void> _avanzarEnvio(PartialShipment envio, String nuevoEstado) async {
    if (_updatingShipment) return;
    setState(() => _updatingShipment = true);
    try {
      await widget.apiService.advanceShipmentStatus(
        envio.id,
        nuevoEstado: nuevoEstado,
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            'Envío #${envio.numeroEnvio} actualizado a ${nuevoEstado.toUpperCase()}.',
          ),
          backgroundColor: Colors.green.shade700,
        ),
      );
      widget.onOrderUpdated?.call();
      await _cargarDatosOms();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Error al actualizar envío: $e'),
          backgroundColor: AppTheme.primaryRed,
        ),
      );
    } finally {
      if (mounted) setState(() => _updatingShipment = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final textSecondary = isDark ? AppTheme.textSecondary : AppTheme.lightTextSecondary;

    if (_loading) {
      return const Padding(
        padding: EdgeInsets.symmetric(vertical: 12),
        child: Center(child: CircularProgressIndicator(strokeWidth: 2)),
      );
    }
    if (_error != null) {
      return Padding(
        padding: const EdgeInsets.symmetric(vertical: 8),
        child: Text(
          'Detalle OMS no disponible: $_error',
          style: TextStyle(fontSize: 12, color: textSecondary),
        ),
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (_envios.isNotEmpty) ...[
          const Divider(height: 20),
          Text(
            'Envíos Parciales (Split Shipments):',
            style: TextStyle(fontSize: 13, fontWeight: FontWeight.bold, color: textSecondary),
          ),
          const SizedBox(height: 8),
          ..._envios.map((env) => _buildShipmentCard(env, textSecondary)),
        ],
        if (_rmaRegistros.isNotEmpty) ...[
          const Divider(height: 20),
          Text(
            'Inspección RMA Registrada:',
            style: TextStyle(fontSize: 13, fontWeight: FontWeight.bold, color: textSecondary),
          ),
          const SizedBox(height: 6),
          ..._rmaRegistros.map(
            (r) => Padding(
              padding: const EdgeInsets.only(bottom: 4),
              child: Text(
                '• [${r.productCode}] Vendible: +${r.cantidadVendible} · Cuarentena (${r.ubicacionCuarentena}): ${r.cantidadCuarentena} · Merma: ${r.cantidadMerma}',
                style: const TextStyle(fontSize: 12),
              ),
            ),
          ),
        ],
        if (_eventos.isNotEmpty) ...[
          const Divider(height: 20),
          Text(
            'Línea de Tiempo OMS (${_eventos.length}):',
            style: TextStyle(fontSize: 13, fontWeight: FontWeight.bold, color: textSecondary),
          ),
          const SizedBox(height: 6),
          ..._eventos.reversed.take(6).map(
            (ev) => Padding(
              padding: const EdgeInsets.only(bottom: 4),
              child: Text(
                '• ${ev.createdAt.length >= 16 ? ev.createdAt.substring(0, 16) : ev.createdAt} · ${ev.tipoEvento} (${ev.estadoNuevo.toUpperCase()}) — ${ev.usuario}${ev.motivo.isNotEmpty ? ': ${ev.motivo}' : ''}',
                style: TextStyle(fontSize: 11, color: textSecondary),
              ),
            ),
          ),
        ],
      ],
    );
  }

  Widget _buildShipmentCard(PartialShipment env, Color textSecondary) {
    final siguiente = env.siguienteEstadoSugerido;
    final puedeAvanzar =
        widget.currentUser.canAdvancePartialShipment && siguiente != null;
    final resumen = env.items.map((it) => '${it.codigo} x${it.cantidad}').join(', ');

    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: Padding(
        padding: const EdgeInsets.all(10),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Text(
                  'Envío #${env.numeroEnvio} · ${env.estadoEnvio.toUpperCase()}',
                  style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13),
                ),
                const Spacer(),
                Text(
                  '${env.bultos} bulto(s)',
                  style: TextStyle(fontSize: 12, color: textSecondary),
                ),
              ],
            ),
            if (resumen.isNotEmpty)
              Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Text(resumen, style: TextStyle(fontSize: 12, color: textSecondary)),
              ),
            if (env.numeroGuia.isNotEmpty)
              Text('Guía: ${env.numeroGuia}', style: TextStyle(fontSize: 11, color: textSecondary)),
            if (puedeAvanzar)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: SizedBox(
                  height: 48,
                  width: double.infinity,
                  child: ElevatedButton.icon(
                    onPressed: _updatingShipment ? null : () => _avanzarEnvio(env, siguiente),
                    icon: const Icon(Icons.local_shipping_outlined, size: 18),
                    label: Text('Pasar Envío #${env.numeroEnvio} a ${siguiente.toUpperCase()}'),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

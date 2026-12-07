import 'package:flutter/material.dart';

import '../models/auth_user.dart';
import '../models/oms_models.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';

/// Panel modal OMS móvil con pestañas filtradas por SoD:
/// - Pedidos Estancados SLA (> 48h)
/// - Cola FIFO de Backorders pendientes
class OmsAlertsSheet extends StatefulWidget {
  final ApiService apiService;
  final AuthUser currentUser;

  const OmsAlertsSheet({
    super.key,
    required this.apiService,
    required this.currentUser,
  });

  static Future<void> show(
    BuildContext context, {
    required ApiService apiService,
    required AuthUser currentUser,
  }) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: isDark ? AppTheme.cardBg : AppTheme.lightCardBg,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (_) => SizedBox(
        height: MediaQuery.of(context).size.height * 0.78,
        child: OmsAlertsSheet(apiService: apiService, currentUser: currentUser),
      ),
    );
  }

  @override
  State<OmsAlertsSheet> createState() => _OmsAlertsSheetState();
}

class _OmsAlertsSheetState extends State<OmsAlertsSheet> {
  bool _loading = true;
  String? _error;
  List<StaleOrderAlert> _estancados = const [];
  List<BackorderItem> _backorders = const [];

  @override
  void initState() {
    super.initState();
    _recargar();
  }

  Future<void> _recargar() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      List<StaleOrderAlert> est = const [];
      List<BackorderItem> bos = const [];
      if (widget.currentUser.canViewStaleOrders) {
        est = await widget.apiService.getStaleOrders(horas: 48);
      }
      if (widget.currentUser.canViewBackorders) {
        bos = await widget.apiService.getBackorders(soloActivos: true);
      }
      if (!mounted) return;
      setState(() {
        _estancados = est;
        _backorders = bos;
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

  @override
  Widget build(BuildContext context) {
    final showStale = widget.currentUser.canViewStaleOrders;
    final showBackorders = widget.currentUser.canViewBackorders;
    final tabs = <Tab>[
      if (showStale) Tab(text: 'Estancados (${_estancados.length})'),
      if (showBackorders) Tab(text: 'Backorders (${_backorders.length})'),
    ];
    if (tabs.isEmpty) {
      return const Center(
        child: Padding(
          padding: EdgeInsets.all(24),
          child: Text('Tu rol no tiene acceso a alertas operativas OMS.'),
        ),
      );
    }

    return DefaultTabController(
      length: tabs.length,
      child: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 8, 4),
            child: Row(
              children: [
                const Icon(Icons.hourglass_top_rounded, color: AppTheme.primaryRed),
                const SizedBox(width: 8),
                const Expanded(
                  child: Text(
                    'Monitor OMS: SLA y Backorders FIFO',
                    style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                  ),
                ),
                IconButton(
                  tooltip: 'Actualizar',
                  icon: const Icon(Icons.refresh),
                  onPressed: _recargar,
                ),
              ],
            ),
          ),
          TabBar(tabs: tabs),
          Expanded(
            child: _loading
                ? const Center(child: CircularProgressIndicator())
                : _error != null
                    ? Center(
                        child: Padding(
                          padding: const EdgeInsets.all(16),
                          child: Text('Error al consultar OMS: $_error'),
                        ),
                      )
                    : TabBarView(
                        children: [
                          if (showStale) _buildStaleList(),
                          if (showBackorders) _buildBackordersList(),
                        ],
                      ),
          ),
        ],
      ),
    );
  }

  Widget _buildStaleList() {
    if (_estancados.isEmpty) {
      return const Center(child: Text('✅ Sin pedidos estancados (> 48h).'));
    }
    return ListView.separated(
      padding: const EdgeInsets.all(12),
      itemCount: _estancados.length,
      separatorBuilder: (_, __) => const Divider(height: 1),
      itemBuilder: (_, idx) {
        final item = _estancados[idx];
        return ListTile(
          leading: const Icon(Icons.warning_amber_rounded, color: Colors.amber),
          title: Text('#${item.notaPedido} · ${item.cliente}'),
          subtitle: Text(
            'Estado: ${item.estadoCiclo.toUpperCase()} · ${item.bultos} bulto(s) · ${item.armador}',
          ),
          trailing: Text(
            '${item.horasEspera.toStringAsFixed(0)}h',
            style: const TextStyle(
              color: Colors.amber,
              fontWeight: FontWeight.bold,
              fontSize: 14,
            ),
          ),
        );
      },
    );
  }

  Widget _buildBackordersList() {
    if (_backorders.isEmpty) {
      return const Center(child: Text('✅ Sin backorders pendientes en cola FIFO.'));
    }
    return ListView.separated(
      padding: const EdgeInsets.all(12),
      itemCount: _backorders.length,
      separatorBuilder: (_, __) => const Divider(height: 1),
      itemBuilder: (_, idx) {
        final bo = _backorders[idx];
        final badgeColor = bo.isUrgente
            ? AppTheme.primaryRed
            : (bo.isAlta ? Colors.amber.shade700 : Colors.blueGrey);
        return ListTile(
          leading: CircleAvatar(
            backgroundColor: badgeColor,
            radius: 16,
            child: Text(
              bo.prioridad.substring(0, 1).toUpperCase(),
              style: const TextStyle(color: Colors.white, fontWeight: FontWeight.bold),
            ),
          ),
          title: Text('[${bo.productCode}] ${bo.descripcion.isEmpty ? bo.notaPedido : bo.descripcion}'),
          subtitle: Text(
            '#${bo.notaPedido} · ${bo.cliente} · ${bo.estado.toUpperCase()}',
          ),
          trailing: Text(
            'Pend: ${bo.cantidadPendiente}',
            style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13),
          ),
        );
      },
    );
  }
}

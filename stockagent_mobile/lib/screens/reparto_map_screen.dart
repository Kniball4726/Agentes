import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:url_launcher/url_launcher.dart';

import '../controllers/reparto_controller.dart';
import '../models/reparto_models.dart';
import '../services/reparto_location_service.dart';
import '../widgets/reparto_stop_card.dart';

/// Mapa de paradas aceptadas (OSM) con botón de navegación externa, paradas sin coords y cierre simple.
class RepartoMapScreen extends StatefulWidget {
  final RepartoController controller;
  final RepartoLocationService locationService;

  const RepartoMapScreen({
    super.key,
    required this.controller,
    required this.locationService,
  });

  @override
  State<RepartoMapScreen> createState() => _RepartoMapScreenState();
}

class _RepartoMapScreenState extends State<RepartoMapScreen> {
  final MapController _mapController = MapController();

  @override
  void initState() {
    super.initState();
    widget.controller.addListener(_refresh);
    widget.locationService.addListener(_refresh);
  }

  void _refresh() {
    if (mounted) setState(() {});
  }

  @override
  void dispose() {
    widget.controller.removeListener(_refresh);
    widget.locationService.removeListener(_refresh);
    super.dispose();
  }

  Future<void> _abrirNavegacionExterna(AsignacionReparto parada) async {
    final Uri uri;
    if (parada.tieneCoordenadas && parada.lat != null && parada.lng != null) {
      uri = Uri.parse(
        'https://www.google.com/maps/dir/?api=1&destination=${parada.lat},${parada.lng}',
      );
    } else {
      final query = Uri.encodeComponent(parada.direccion.isNotEmpty ? parada.direccion : parada.cliente);
      uri = Uri.parse('https://www.google.com/maps/search/?api=1&query=$query');
    }
    try {
      final ok = await launchUrl(uri, mode: LaunchMode.externalApplication);
      if (!ok && mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('No se pudo abrir la app de mapas externa.')),
        );
      }
    } catch (_) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('No se encontró una app de navegación disponible.')),
        );
      }
    }
  }

  Future<void> _confirmarEntrega(AsignacionReparto parada) async {
    final eval = widget.controller.evaluarGeofence(parada);
    if (!eval.puedeEntregarNormal) {
      await _confirmarEntregaConExcepcion(parada);
      return;
    }
    final confirmar = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('Registrar entrega #${parada.notaPedido}'),
        content: Text(
          '¿Confirmás la entrega a ${parada.cliente}?\n${eval.etiqueta}',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('CANCELAR'),
          ),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: Colors.green.shade700),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('CONFIRMAR'),
          ),
        ],
      ),
    );
    if (confirmar != true) return;

    final res = await widget.controller.confirmarEntrega(parada);
    if (res.gpsDetenidoAuto) {
      await widget.locationService.stop(notifyServer: true);
    }
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(res.mensaje),
        backgroundColor: res.ok ? Colors.green.shade700 : Colors.red.shade700,
      ),
    );
  }

  Future<void> _confirmarEntregaConExcepcion(AsignacionReparto parada) async {
    final eval = widget.controller.evaluarGeofence(parada);
    final motivoCtrl = TextEditingController();
    String? errorMsg;

    final motivo = await showDialog<String>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDlgState) => AlertDialog(
          title: Text('Entrega con excepción · #${parada.notaPedido}'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('${parada.cliente} — ${eval.etiqueta}'),
              const SizedBox(height: 8),
              TextField(
                controller: motivoCtrl,
                maxLines: 3,
                maxLength: 240,
                decoration: InputDecoration(
                  labelText: 'Motivo obligatorio (mín. 5 caracteres)',
                  border: const OutlineInputBorder(),
                  errorText: errorMsg,
                ),
              ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(ctx).pop(null),
              child: const Text('CANCELAR'),
            ),
            FilledButton(
              style: FilledButton.styleFrom(backgroundColor: Colors.amber.shade800),
              onPressed: () {
                final limpio = motivoCtrl.text.trim();
                if (limpio.length < 5) {
                  setDlgState(() {
                    errorMsg = 'Ingresá al menos 5 caracteres.';
                  });
                  return;
                }
                Navigator.of(ctx).pop(limpio);
              },
              child: const Text('CONFIRMAR EXCEPCIÓN'),
            ),
          ],
        ),
      ),
    );
    motivoCtrl.dispose();
    if (motivo == null) return;

    final res = await widget.controller.confirmarEntrega(
      parada,
      forzarExcepcion: true,
      motivoExcepcion: motivo,
    );
    if (res.gpsDetenidoAuto) {
      await widget.locationService.stop(notifyServer: true);
    }
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(res.mensaje),
        backgroundColor: res.ok ? Colors.amber.shade800 : Colors.red.shade700,
      ),
    );
  }

  Future<void> _toggleGps() async {
    if (widget.locationService.isSharing) {
      await widget.locationService.stop(notifyServer: true);
    } else if (widget.controller.enReparto.isNotEmpty) {
      await widget.locationService.start();
    }
  }

  @override
  Widget build(BuildContext context) {
    final dep = widget.controller.deposito;
    final conCoords = widget.controller.paradasConCoordenadas;
    final sinCoords = widget.controller.paradasSinCoordenadas;
    final sharing = widget.locationService.isSharing;

    final markers = <Marker>[
      Marker(
        point: LatLng(dep.lat, dep.lng),
        width: 40,
        height: 40,
        child: Tooltip(
          message: dep.nombre,
          child: const Icon(Icons.warehouse, color: Colors.redAccent, size: 32),
        ),
      ),
      if (widget.controller.currentLat != null && widget.controller.currentLng != null)
        Marker(
          point: LatLng(widget.controller.currentLat!, widget.controller.currentLng!),
          width: 34,
          height: 34,
          child: const Tooltip(
            message: 'Tu ubicación GPS',
            child: Icon(Icons.my_location, color: Colors.blueAccent, size: 28),
          ),
        ),
      ...conCoords.map(
        (p) => Marker(
          point: LatLng(p.lat!, p.lng!),
          width: 44,
          height: 44,
          child: GestureDetector(
            onTap: () => _confirmarEntrega(p),
            child: const Icon(Icons.location_on, color: Colors.blue, size: 36),
          ),
        ),
      ),
    ];

    return Scaffold(
      appBar: AppBar(
        title: Text('Mapa de Reparto (${widget.controller.enReparto.length})'),
        actions: [
          IconButton(
            constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
            tooltip: sharing ? 'Pausar ubicación GPS' : 'Compartir ubicación GPS',
            icon: Icon(
              sharing ? Icons.gps_fixed : Icons.gps_off,
              color: sharing ? Colors.greenAccent : Colors.amber,
            ),
            onPressed: _toggleGps,
          ),
        ],
      ),
      body: Column(
        children: [
          Container(
            width: double.infinity,
            color: sharing ? Colors.green.withValues(alpha: 0.14) : Colors.amber.withValues(alpha: 0.14),
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
            child: Text(
              widget.locationService.statusMessage,
              style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
            ),
          ),
          SizedBox(
            height: 260,
            child: FlutterMap(
              mapController: _mapController,
              options: MapOptions(
                initialCenter: LatLng(dep.lat, dep.lng),
                initialZoom: 12.5,
              ),
              children: [
                TileLayer(
                  urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
                  userAgentPackageName: 'com.stockagent.mobile',
                ),
                MarkerLayer(markers: markers),
              ],
            ),
          ),
          Expanded(
            child: widget.controller.enReparto.isEmpty
                ? const Center(
                    child: Text('¡Completaste todas las entregas de tu reparto!'),
                  )
                : ListView(
                    padding: const EdgeInsets.all(10),
                    children: [
                      if (conCoords.isNotEmpty) ...[
                        Text(
                          'Paradas en mapa (${conCoords.length})',
                          style: const TextStyle(fontWeight: FontWeight.bold),
                        ),
                        ...conCoords.map(
                          (p) {
                            final ev = widget.controller.evaluarGeofence(p);
                            return RepartoStopCard(
                              parada: p,
                              canDeliverNormally: ev.puedeEntregarNormal,
                              geofenceLabel: ev.etiqueta,
                              onFocusMap: () => _mapController.move(LatLng(p.lat!, p.lng!), 15),
                              onOpenNavigation: () => _abrirNavegacionExterna(p),
                              onConfirmDelivery: () => _confirmarEntrega(p),
                              onConfirmException: () => _confirmarEntregaConExcepcion(p),
                            );
                          },
                        ),
                      ],
                      if (sinCoords.isNotEmpty) ...[
                        const SizedBox(height: 10),
                        Text(
                          'Paradas sin ubicación en mapa (${sinCoords.length})',
                          style: TextStyle(
                            fontWeight: FontWeight.bold,
                            color: Colors.amber.shade700,
                          ),
                        ),
                        ...sinCoords.map(
                          (p) {
                            final ev = widget.controller.evaluarGeofence(p);
                            return RepartoStopCard(
                              parada: p,
                              canDeliverNormally: false,
                              geofenceLabel: ev.etiqueta,
                              onOpenNavigation: () => _abrirNavegacionExterna(p),
                              onConfirmDelivery: () => _confirmarEntrega(p),
                              onConfirmException: () => _confirmarEntregaConExcepcion(p),
                            );
                          },
                        ),
                      ],
                    ],
                  ),
          ),
        ],
      ),
    );
  }
}

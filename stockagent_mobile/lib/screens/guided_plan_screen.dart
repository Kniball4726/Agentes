import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../models/scanner_models.dart';
import '../services/api_service.dart';
import '../widgets/barcode_scan_field.dart';

/// Pantalla de Control Guiado contra planilla activa (Mercado Full o Ingreso de Fábrica · RF-13).
class GuidedPlanScreen extends StatefulWidget {
  final ApiService apiService;
  final ScannerMode mode;
  final bool laserMode;

  const GuidedPlanScreen({
    super.key,
    required this.apiService,
    required this.mode,
    required this.laserMode,
  });

  @override
  State<GuidedPlanScreen> createState() => _GuidedPlanScreenState();
}

class _GuidedPlanScreenState extends State<GuidedPlanScreen> {
  final TextEditingController _scanCtrl = TextEditingController();
  final FocusNode _scanFocus = FocusNode();

  List<GuidedPlanSummary> _planes = [];
  GuidedPlanSummary? _planActivo;
  List<GuidedPlanItem> _items = [];
  int _cantidadEscaneo = 1;
  bool _cargando = true;
  bool _procesando = false;
  String? _mensaje;
  bool _esError = false;

  String get _tipo => widget.mode.guidedPlanApiType;

  @override
  void initState() {
    super.initState();
    _cargarPlanes();
  }

  @override
  void dispose() {
    _scanCtrl.dispose();
    _scanFocus.dispose();
    super.dispose();
  }

  Future<void> _cargarPlanes({int? seleccionarId}) async {
    setState(() {
      _cargando = true;
      _esError = false;
    });
    try {
      final lista = await widget.apiService.listGuidedPlans(_tipo);
      if (!mounted) return;
      _planes = lista;
      if (lista.isEmpty) {
        setState(() {
          _planActivo = null;
          _items = [];
          _cargando = false;
        });
        return;
      }
      final targetId = seleccionarId ??
          (_planActivo != null && lista.any((p) => p.id == _planActivo!.id)
              ? _planActivo!.id
              : lista.first.id);
      await _cargarDetalle(targetId);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _cargando = false;
        _esError = true;
        _mensaje = e.message;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _cargando = false;
        _esError = true;
        _mensaje = 'Error al cargar planes: $e';
      });
    }
  }

  Future<void> _cargarDetalle(int planId) async {
    try {
      final det = await widget.apiService.getGuidedPlanDetail(_tipo, planId);
      if (!mounted) return;
      setState(() {
        _planActivo = det.plan;
        _items = det.items;
        _cargando = false;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _cargando = false;
        _esError = true;
        _mensaje = e.message;
      });
    }
  }

  Future<void> _onScan(String raw) async {
    final code = raw.trim();
    if (code.isEmpty || _planActivo == null || _procesando) return;
    _scanCtrl.clear();
    setState(() => _procesando = true);
    try {
      final res = await widget.apiService.scanGuidedPlanItem(
        tipo: _tipo,
        planId: _planActivo!.id,
        codigo: code,
        cantidad: _cantidadEscaneo,
      );
      if (!mounted) return;
      if (res.ok) {
        HapticFeedback.lightImpact();
        SystemSound.play(SystemSoundType.click);
      } else {
        HapticFeedback.heavyImpact();
      }
      setState(() {
        _esError = !res.ok;
        _mensaje = res.mensaje;
        if (res.plan != null) _planActivo = res.plan;
        if (res.items.isNotEmpty) _items = res.items;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      HapticFeedback.heavyImpact();
      setState(() {
        _esError = true;
        _mensaje = e.message;
      });
    } finally {
      if (mounted) {
        setState(() => _procesando = false);
        _scanFocus.requestFocus();
      }
    }
  }

  Future<void> _ajustarItem(GuidedPlanItem item, int delta) async {
    if (_planActivo == null || _procesando) return;
    final nueva = (item.actual + delta).clamp(0, item.esperada).toInt();
    if (nueva == item.actual) return;
    setState(() => _procesando = true);
    try {
      final res = await widget.apiService.adjustGuidedPlanItem(
        tipo: _tipo,
        planId: _planActivo!.id,
        codigo: item.codigo,
        nuevaCantidad: nueva,
      );
      if (!mounted) return;
      setState(() {
        _esError = !res.ok;
        _mensaje = res.mensaje;
        if (res.plan != null) _planActivo = res.plan;
        if (res.items.isNotEmpty) _items = res.items;
      });
    } finally {
      if (mounted) setState(() => _procesando = false);
    }
  }

  Future<void> _cerrarPlan(String tipoCierre) async {
    if (_planActivo == null || _procesando) return;
    final etiqueta = tipoCierre == 'parcial' ? 'Cierre Parcial' : 'Cierre Final';
    final confirmar = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('Confirmar $etiqueta'),
        content: Text(
          tipoCierre == 'parcial'
              ? 'Se aplicará en stock el delta verificado hasta ahora y el plan quedará abierto para continuar.'
              : 'Se aplicará el remanente verificado en stock y el plan quedará completado.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('CANCELAR'),
          ),
          ElevatedButton(
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('CONFIRMAR'),
          ),
        ],
      ),
    );
    if (confirmar != true) return;

    setState(() => _procesando = true);
    try {
      final res = await widget.apiService.closeGuidedPlan(
        tipo: _tipo,
        planId: _planActivo!.id,
        tipoCierre: tipoCierre,
      );
      if (!mounted) return;
      setState(() {
        _esError = !res.ok;
        _mensaje = res.mensaje;
      });
      if (res.ok) {
        HapticFeedback.lightImpact();
        await _cargarPlanes(
          seleccionarId: tipoCierre == 'parcial' ? _planActivo?.id : null,
        );
      }
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _esError = true;
        _mensaje = e.message;
      });
    } finally {
      if (mounted) setState(() => _procesando = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final color = widget.mode.accentColor;
    final plan = _planActivo;
    final progreso = plan == null
        ? 0.0
        : (plan.porcentaje.clamp(0.0, 100.0) / 100.0);

    return Scaffold(
      appBar: AppBar(
        backgroundColor: color,
        foregroundColor: Colors.white,
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(widget.mode.title, style: const TextStyle(fontSize: 17)),
            Text(
              widget.mode.directionBadge,
              style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600),
            ),
          ],
        ),
        actions: [
          IconButton(
            constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
            tooltip: 'Actualizar planes',
            icon: const Icon(Icons.refresh),
            onPressed: _cargando ? null : () => _cargarPlanes(),
          ),
        ],
      ),
      body: SafeArea(
        child: _cargando
            ? const Center(child: CircularProgressIndicator())
            : plan == null
                ? Center(
                    child: Padding(
                      padding: const EdgeInsets.all(24),
                      child: Text(
                        'No hay planes activos o pendientes de ${widget.mode.title}. Creá un plan desde Web/Escritorio para controlarlo aquí.',
                        textAlign: TextAlign.center,
                      ),
                    ),
                  )
                : Padding(
                    padding: const EdgeInsets.all(14),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        if (_planes.length > 1)
                          Padding(
                            padding: const EdgeInsets.only(bottom: 8),
                            child: DropdownButtonFormField<int>(
                              key: ValueKey(plan.id),
                              initialValue: plan.id,
                              isExpanded: true,
                              decoration: const InputDecoration(
                                labelText: 'Plan activo',
                                isDense: true,
                              ),
                              items: _planes
                                  .map(
                                    (p) => DropdownMenuItem<int>(
                                      value: p.id,
                                      child: Text(
                                        '#${p.id} · ${p.nombre} (${p.porcentaje.toStringAsFixed(0)}%)',
                                        overflow: TextOverflow.ellipsis,
                                      ),
                                    ),
                                  )
                                  .toList(),
                              onChanged: (id) {
                                if (id != null) _cargarDetalle(id);
                              },
                            ),
                          ),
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
                                color: color,
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 6),
                        LinearProgressIndicator(
                          value: progreso,
                          minHeight: 8,
                          color: color,
                        ),
                        const SizedBox(height: 10),
                        Row(
                          children: [
                            Expanded(
                              child: BarcodeScanField(
                                controller: _scanCtrl,
                                focusNode: _scanFocus,
                                laserMode: widget.laserMode,
                                hintText: 'Escanear código de barras o SKU...',
                                onSubmitted: _onScan,
                              ),
                            ),
                            const SizedBox(width: 6),
                            IconButton(
                              constraints: const BoxConstraints(
                                minWidth: 48,
                                minHeight: 48,
                              ),
                              icon: const Icon(Icons.remove_circle_outline),
                              onPressed: () => setState(() {
                                _cantidadEscaneo =
                                    (_cantidadEscaneo - 1).clamp(1, 999).toInt();
                              }),
                            ),
                            Text(
                              'x$_cantidadEscaneo',
                              style:
                                  const TextStyle(fontWeight: FontWeight.bold),
                            ),
                            IconButton(
                              constraints: const BoxConstraints(
                                minWidth: 48,
                                minHeight: 48,
                              ),
                              icon: Icon(Icons.add_circle_outline, color: color),
                              onPressed: () => setState(() {
                                _cantidadEscaneo =
                                    (_cantidadEscaneo + 1).clamp(1, 999).toInt();
                              }),
                            ),
                          ],
                        ),
                        if (_mensaje != null)
                          Container(
                            margin: const EdgeInsets.only(top: 8),
                            padding: const EdgeInsets.symmetric(
                              horizontal: 10,
                              vertical: 6,
                            ),
                            decoration: BoxDecoration(
                              color: (_esError ? Colors.red : Colors.green)
                                  .withValues(alpha: 0.14),
                              borderRadius: BorderRadius.circular(8),
                            ),
                            child: Text(
                              _mensaje!,
                              style: TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                                color:
                                    _esError ? Colors.redAccent : Colors.green,
                              ),
                            ),
                          ),
                        const SizedBox(height: 8),
                        Expanded(
                          child: ListView.separated(
                            itemCount: _items.length,
                            separatorBuilder: (context, index) =>
                                const SizedBox(height: 6),
                            itemBuilder: (ctx, i) {
                              final it = _items[i];
                              return Card(
                                margin: EdgeInsets.zero,
                                child: Padding(
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 10,
                                    vertical: 6,
                                  ),
                                  child: Row(
                                    children: [
                                      Icon(
                                        it.completado
                                            ? Icons.check_circle
                                            : Icons.radio_button_unchecked,
                                        color: it.completado
                                            ? Colors.green
                                            : Colors.grey,
                                      ),
                                      const SizedBox(width: 8),
                                      Expanded(
                                        child: Column(
                                          crossAxisAlignment:
                                              CrossAxisAlignment.start,
                                          children: [
                                            Text(
                                              '[${it.codigo}] ${it.descripcion}',
                                              style: const TextStyle(
                                                fontWeight: FontWeight.w600,
                                                fontSize: 13,
                                              ),
                                              maxLines: 2,
                                              overflow: TextOverflow.ellipsis,
                                            ),
                                            Text(
                                              '${it.actual} / ${it.esperada} u.',
                                              style: TextStyle(
                                                fontSize: 12,
                                                fontWeight: FontWeight.bold,
                                                color: it.completado
                                                    ? Colors.green
                                                    : color,
                                              ),
                                            ),
                                          ],
                                        ),
                                      ),
                                      IconButton(
                                        constraints: const BoxConstraints(
                                          minWidth: 48,
                                          minHeight: 48,
                                        ),
                                        icon: const Icon(
                                          Icons.remove_circle_outline,
                                        ),
                                        onPressed: it.actual > 0
                                            ? () => _ajustarItem(it, -1)
                                            : null,
                                      ),
                                      IconButton(
                                        constraints: const BoxConstraints(
                                          minWidth: 48,
                                          minHeight: 48,
                                        ),
                                        icon: Icon(
                                          Icons.add_circle_outline,
                                          color: color,
                                        ),
                                        onPressed: it.actual < it.esperada
                                            ? () => _ajustarItem(it, 1)
                                            : null,
                                      ),
                                    ],
                                  ),
                                ),
                              );
                            },
                          ),
                        ),
                        const SizedBox(height: 8),
                        Row(
                          children: [
                            Expanded(
                              child: SizedBox(
                                height: 48,
                                child: OutlinedButton(
                                  onPressed: _procesando
                                      ? null
                                      : () => _cerrarPlan('parcial'),
                                  child: const Text('Cierre Parcial'),
                                ),
                              ),
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: SizedBox(
                                height: 48,
                                child: ElevatedButton(
                                  style: ElevatedButton.styleFrom(
                                    backgroundColor: color,
                                    foregroundColor: Colors.white,
                                  ),
                                  onPressed: _procesando
                                      ? null
                                      : () => _cerrarPlan('final'),
                                  child: const Text('Finalizar Plan'),
                                ),
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
      ),
    );
  }
}

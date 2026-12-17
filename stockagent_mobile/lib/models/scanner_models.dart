import 'package:flutter/material.dart';

/// Modos operativos del Terminal Lector StockAgent Móvil (Feature 024).
enum ScannerMode {
  cargaProductos,
  mercadoLibre,
  mercadoFull,
  entradaRapida,
  salidaRapida,
  controlFull,
  controlFabrica,
  despachoQr,
  verStock;

  String get id {
    switch (this) {
      case ScannerMode.cargaProductos:
        return 'carga_productos';
      case ScannerMode.mercadoLibre:
        return 'mercado_libre';
      case ScannerMode.mercadoFull:
        return 'mercado_full';
      case ScannerMode.entradaRapida:
        return 'entrada_rapida';
      case ScannerMode.salidaRapida:
        return 'salida_rapida';
      case ScannerMode.controlFull:
        return 'control_full';
      case ScannerMode.controlFabrica:
        return 'control_fabrica';
      case ScannerMode.despachoQr:
        return 'despacho_qr';
      case ScannerMode.verStock:
        return 'ver_stock';
    }
  }

  static ScannerMode? fromId(String raw) {
    final clean = raw.trim().toLowerCase();
    for (final mode in ScannerMode.values) {
      if (mode.id == clean) return mode;
    }
    return null;
  }

  String get title {
    switch (this) {
      case ScannerMode.cargaProductos:
        return 'Carga de Productos';
      case ScannerMode.mercadoLibre:
        return 'Mercado Libre';
      case ScannerMode.mercadoFull:
        return 'Mercado Full';
      case ScannerMode.entradaRapida:
        return 'Entrada Rápida';
      case ScannerMode.salidaRapida:
        return 'Salida Rápida';
      case ScannerMode.controlFull:
        return 'Control Mercado Full';
      case ScannerMode.controlFabrica:
        return 'Control Ingreso Fábrica';
      case ScannerMode.despachoQr:
        return 'Despacho QR';
      case ScannerMode.verStock:
        return 'Ver Stock';
    }
  }

  String get subtitle {
    switch (this) {
      case ScannerMode.cargaProductos:
        return 'Ingreso de mercadería / fábrica (+ Stock y barcode)';
      case ScannerMode.mercadoLibre:
        return 'Pistoleo de paquetes vendidos (- Stock)';
      case ScannerMode.mercadoFull:
        return 'Escaneo de bultos / envíos Full (- Stock)';
      case ScannerMode.entradaRapida:
        return 'Ingreso rápido con motivo obligatorio (+ Stock)';
      case ScannerMode.salidaRapida:
        return 'Egreso rápido con motivo obligatorio (- Stock)';
      case ScannerMode.controlFull:
        return 'Picking guiado contra planilla Full activa';
      case ScannerMode.controlFabrica:
        return 'Control guiado contra remito de fábrica activo';
      case ScannerMode.despachoQr:
        return 'Lectura de rótulos QR en muelle (bulto a bulto)';
      case ScannerMode.verStock:
        return 'Consulta instantánea de stock y ubicación';
    }
  }

  String get directionBadge {
    switch (this) {
      case ScannerMode.cargaProductos:
      case ScannerMode.entradaRapida:
        return '+ STOCK';
      case ScannerMode.mercadoLibre:
      case ScannerMode.mercadoFull:
      case ScannerMode.salidaRapida:
        return '- STOCK';
      case ScannerMode.controlFull:
        return 'CONTROL FULL';
      case ScannerMode.controlFabrica:
        return 'CONTROL FÁBRICA';
      case ScannerMode.despachoQr:
        return 'DESPACHO QR';
      case ScannerMode.verStock:
        return 'SOLO LECTURA';
    }
  }

  Color get accentColor {
    switch (this) {
      case ScannerMode.cargaProductos:
        return const Color(0xFF1565C0);
      case ScannerMode.mercadoLibre:
        return const Color(0xFFD97706);
      case ScannerMode.mercadoFull:
        return const Color(0xFF4F46E5);
      case ScannerMode.entradaRapida:
        return const Color(0xFF15803D);
      case ScannerMode.salidaRapida:
        return const Color(0xFFC62828);
      case ScannerMode.controlFull:
        return const Color(0xFF3730A3);
      case ScannerMode.controlFabrica:
        return const Color(0xFF0E7490);
      case ScannerMode.despachoQr:
        return const Color(0xFF00796B);
      case ScannerMode.verStock:
        return const Color(0xFF455A64);
    }
  }

  IconData get icon {
    switch (this) {
      case ScannerMode.cargaProductos:
        return Icons.add_box_rounded;
      case ScannerMode.mercadoLibre:
        return Icons.shopping_bag_rounded;
      case ScannerMode.mercadoFull:
        return Icons.local_mall_rounded;
      case ScannerMode.entradaRapida:
        return Icons.input_rounded;
      case ScannerMode.salidaRapida:
        return Icons.outbox_rounded;
      case ScannerMode.controlFull:
        return Icons.fact_check_rounded;
      case ScannerMode.controlFabrica:
        return Icons.precision_manufacturing_rounded;
      case ScannerMode.despachoQr:
        return Icons.qr_code_scanner_rounded;
      case ScannerMode.verStock:
        return Icons.inventory_2_outlined;
    }
  }

  bool get isGuidedPlan =>
      this == ScannerMode.controlFull || this == ScannerMode.controlFabrica;

  String get guidedPlanApiType =>
      this == ScannerMode.controlFull ? 'full' : 'fabrica';

  bool get isStockBatch =>
      this == ScannerMode.cargaProductos ||
      this == ScannerMode.mercadoLibre ||
      this == ScannerMode.mercadoFull;

  bool get isQuickMovement =>
      this == ScannerMode.entradaRapida || this == ScannerMode.salidaRapida;

  bool get isDecrement =>
      this == ScannerMode.mercadoLibre ||
      this == ScannerMode.mercadoFull ||
      this == ScannerMode.salidaRapida;
}

/// Catálogo de motivos canónicos y lotes rápidos servidos por `/api/v1/escaner/motivos`.
class ScannerMotivosConfig {
  final List<String> motivosEntrada;
  final List<String> motivosSalida;
  final List<int> lotesRapidos;

  const ScannerMotivosConfig({
    required this.motivosEntrada,
    required this.motivosSalida,
    required this.lotesRapidos,
  });

  static const ScannerMotivosConfig fallback = ScannerMotivosConfig(
    motivosEntrada: [
      'Devolución de Cliente',
      'Movimiento Interno',
      'Sobrante de Inventario / Ajuste',
      'Muestra / Ingreso Especial',
    ],
    motivosSalida: [
      'Rotura / Merma / Dañado',
      'Muestra Comercial / Exhibición',
      'Consumo / Uso Interno',
      'Devolución a Proveedor',
      'Faltante / Ajuste de Inventario',
    ],
    lotesRapidos: [1, 12, 24, 36, 48, 60],
  );

  factory ScannerMotivosConfig.fromJson(Map<String, dynamic> json) {
    final entradas = (json['motivos_entrada'] as List<dynamic>? ?? const [])
        .map((e) => e.toString())
        .where((s) => s.trim().isNotEmpty)
        .toList();
    final salidas = (json['motivos_salida'] as List<dynamic>? ?? const [])
        .map((e) => e.toString())
        .where((s) => s.trim().isNotEmpty)
        .toList();
    final lotes = (json['lotes_rapidos'] as List<dynamic>? ?? const [])
        .whereType<num>()
        .map((n) => n.toInt())
        .where((n) => n > 0)
        .toList();

    return ScannerMotivosConfig(
      motivosEntrada:
          entradas.isNotEmpty ? entradas : fallback.motivosEntrada,
      motivosSalida: salidas.isNotEmpty ? salidas : fallback.motivosSalida,
      lotesRapidos: lotes.isNotEmpty ? lotes : fallback.lotesRapidos,
    );
  }
}

/// Ítem acumulado en una sesión de escaneo antes de confirmar.
class ScannerBatchItem {
  final String code;
  final String name;
  final int stockActual;
  final int cantidad;
  final String codBarras;

  const ScannerBatchItem({
    required this.code,
    required this.name,
    required this.stockActual,
    required this.cantidad,
    this.codBarras = '',
  });

  int projectedStock({required bool isDecrement}) =>
      isDecrement ? stockActual - cantidad : stockActual + cantidad;

  bool leavesQuiebre({required bool isDecrement}) =>
      isDecrement && projectedStock(isDecrement: true) <= 0;

  ScannerBatchItem copyWith({
    int? stockActual,
    int? cantidad,
    String? codBarras,
  }) {
    return ScannerBatchItem(
      code: code,
      name: name,
      stockActual: stockActual ?? this.stockActual,
      cantidad: cantidad ?? this.cantidad,
      codBarras: codBarras ?? this.codBarras,
    );
  }
}

/// Trabajo encolado offline (FIFO por usuario) con `clientTxId` idempotente.
class ScannerOfflineJob {
  final String clientTxId;
  final ScannerMode mode;
  final List<Map<String, dynamic>> items;
  final String motivo;
  final String observacion;
  final String createdAt;

  const ScannerOfflineJob({
    required this.clientTxId,
    required this.mode,
    required this.items,
    this.motivo = '',
    this.observacion = '',
    required this.createdAt,
  });

  int get totalUnits => items.fold<int>(
        0,
        (acc, it) => acc + ((it['cantidad'] as num?)?.toInt() ?? 0),
      );

  Map<String, dynamic> toJson() {
    return {
      'client_tx_id': clientTxId,
      'mode': mode.id,
      'items': items,
      'motivo': motivo,
      'observacion': observacion,
      'created_at': createdAt,
    };
  }

  static ScannerOfflineJob? fromJson(Map<String, dynamic> json) {
    final mode = ScannerMode.fromId(json['mode']?.toString() ?? '');
    final tx = json['client_tx_id']?.toString().trim() ?? '';
    if (mode == null || tx.isEmpty) return null;
    final rawItems = (json['items'] as List<dynamic>? ?? const [])
        .whereType<Map<String, dynamic>>()
        .map((m) => Map<String, dynamic>.from(m))
        .toList();
    if (rawItems.isEmpty) return null;
    return ScannerOfflineJob(
      clientTxId: tx,
      mode: mode,
      items: rawItems,
      motivo: json['motivo']?.toString() ?? '',
      observacion: json['observacion']?.toString() ?? '',
      createdAt: json['created_at']?.toString() ?? '',
    );
  }
}

/// Respuesta unificada de los endpoints `/api/v1/escaner/*`.
class ScannerOperationResult {
  final bool ok;
  final bool yaProcesado;
  final String clientTxId;
  final String mensaje;
  final int totalUnidades;
  final int backordersAsignados;
  final int? stockNuevo;
  final bool quiebre;
  final List<Map<String, dynamic>> alertasQuiebre;

  const ScannerOperationResult({
    required this.ok,
    required this.yaProcesado,
    required this.clientTxId,
    required this.mensaje,
    this.totalUnidades = 0,
    this.backordersAsignados = 0,
    this.stockNuevo,
    this.quiebre = false,
    this.alertasQuiebre = const [],
  });

  factory ScannerOperationResult.fromJson(Map<String, dynamic> json) {
    final alertas = (json['alertas_quiebre'] as List<dynamic>? ?? const [])
        .whereType<Map<String, dynamic>>()
        .toList();
    return ScannerOperationResult(
      ok: json['ok'] as bool? ?? false,
      yaProcesado: json['ya_procesado'] as bool? ?? false,
      clientTxId: json['client_tx_id']?.toString() ?? '',
      mensaje: json['mensaje']?.toString() ?? '',
      totalUnidades: (json['total_unidades'] as num?)?.toInt() ??
          (json['cantidad'] as num?)?.toInt() ??
          0,
      backordersAsignados:
          (json['backorders_asignados'] as num?)?.toInt() ?? 0,
      stockNuevo: (json['stock_nuevo'] as num?)?.toInt(),
      quiebre: (json['quiebre'] as bool? ?? false) || alertas.isNotEmpty,
      alertasQuiebre: alertas,
    );
  }
}

/// Cabecera normalizada de un plan de Control Guiado (Full o Fábrica).
class GuidedPlanSummary {
  final int id;
  final String tipo;
  final String nombre;
  final String archivo;
  final String estado;
  final int unidadesEsperadas;
  final int unidadesHechas;
  final int unidadesAplicadas;
  final double porcentaje;
  final String pickerAsignado;

  const GuidedPlanSummary({
    required this.id,
    required this.tipo,
    required this.nombre,
    this.archivo = '',
    required this.estado,
    required this.unidadesEsperadas,
    required this.unidadesHechas,
    required this.unidadesAplicadas,
    required this.porcentaje,
    this.pickerAsignado = '',
  });

  factory GuidedPlanSummary.fromJson(Map<String, dynamic> json) {
    return GuidedPlanSummary(
      id: (json['id'] as num?)?.toInt() ?? 0,
      tipo: json['tipo']?.toString() ?? '',
      nombre: json['nombre']?.toString() ?? '',
      archivo: json['archivo']?.toString() ?? '',
      estado: json['estado']?.toString() ?? 'pendiente',
      unidadesEsperadas: (json['unidades_esperadas'] as num?)?.toInt() ?? 0,
      unidadesHechas: (json['unidades_hechas'] as num?)?.toInt() ?? 0,
      unidadesAplicadas: (json['unidades_aplicadas'] as num?)?.toInt() ?? 0,
      porcentaje: (json['porcentaje'] as num?)?.toDouble() ?? 0.0,
      pickerAsignado: json['picker_asignado']?.toString() ?? '',
    );
  }
}

/// Línea del checklist de Control Guiado (Full o Fábrica).
class GuidedPlanItem {
  final int id;
  final String codigo;
  final String descripcion;
  final int esperada;
  final int actual;
  final bool completado;

  const GuidedPlanItem({
    required this.id,
    required this.codigo,
    required this.descripcion,
    required this.esperada,
    required this.actual,
    required this.completado,
  });

  factory GuidedPlanItem.fromJson(Map<String, dynamic> json) {
    return GuidedPlanItem(
      id: (json['id'] as num?)?.toInt() ?? 0,
      codigo: json['codigo']?.toString() ?? '',
      descripcion: json['descripcion']?.toString() ?? '',
      esperada: (json['esperada'] as num?)?.toInt() ?? 0,
      actual: (json['actual'] as num?)?.toInt() ?? 0,
      completado: json['completado'] as bool? ?? false,
    );
  }
}

class GuidedPlanScanResult {
  final bool ok;
  final String motivo;
  final String mensaje;
  final GuidedPlanSummary? plan;
  final List<GuidedPlanItem> items;

  const GuidedPlanScanResult({
    required this.ok,
    this.motivo = '',
    this.mensaje = '',
    this.plan,
    this.items = const [],
  });

  factory GuidedPlanScanResult.fromJson(Map<String, dynamic> json) {
    return GuidedPlanScanResult(
      ok: json['ok'] as bool? ?? false,
      motivo: json['motivo']?.toString() ?? '',
      mensaje: json['mensaje']?.toString() ?? '',
      plan: json['plan'] is Map<String, dynamic>
          ? GuidedPlanSummary.fromJson(json['plan'] as Map<String, dynamic>)
          : null,
      items: (json['items'] as List<dynamic>? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(GuidedPlanItem.fromJson)
          .toList(),
    );
  }
}

class GuidedPlanCloseResult {
  final bool ok;
  final String mensaje;
  final int unidadesAplicadas;
  final int backordersAsignados;
  final String estadoPlan;

  const GuidedPlanCloseResult({
    required this.ok,
    required this.mensaje,
    this.unidadesAplicadas = 0,
    this.backordersAsignados = 0,
    this.estadoPlan = '',
  });

  factory GuidedPlanCloseResult.fromJson(Map<String, dynamic> json) {
    return GuidedPlanCloseResult(
      ok: json['ok'] as bool? ?? false,
      mensaje: json['mensaje']?.toString() ?? '',
      unidadesAplicadas: (json['unidades_aplicadas'] as num?)?.toInt() ?? 0,
      backordersAsignados:
          (json['backorders_asignados'] as num?)?.toInt() ?? 0,
      estadoPlan: json['estado_plan']?.toString() ?? '',
    );
  }
}

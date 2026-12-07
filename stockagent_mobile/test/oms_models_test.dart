import 'package:flutter_test/flutter_test.dart';
import 'package:stockagent_mobile/models/auth_user.dart';
import 'package:stockagent_mobile/models/oms_models.dart';
import 'package:stockagent_mobile/models/order_dispatch.dart';

void main() {
  group('Modelos OMS (Features 006-008)', () {
    test('OrderDispatch parsea estado_ciclo y mantiene fallback heredado', () {
      final pedido = OrderDispatch.fromJson({
        'id': 10,
        'nota_pedido': 'NP-3001',
        'cliente': 'Cliente SA',
        'bultos': 2,
        'estado_despacho': 'armado',
        'estado_ciclo': 'parcialmente_despachado',
        'created_at': '2026-12-06 10:00:00',
      });
      expect(pedido.estadoCicloEfectivo, 'parcialmente_despachado');
      expect(pedido.isParcialmenteDespachado, isTrue);

      final legacy = OrderDispatch.fromJson({
        'id': 11,
        'nota_pedido': 'NP-LEGACY',
        'cliente': 'Cliente B',
        'bultos': 1,
        'estado_despacho': 'despachado',
        'created_at': '2026-12-06 10:00:00',
      });
      expect(legacy.estadoCicloEfectivo, 'despachado');
    });

    test('PartialShipment, OrderTimelineEvent, StaleOrderAlert, BackorderItem y RmaInspectionRecord', () {
      final envio = PartialShipment.fromJson({
        'id': 5,
        'pedido_id': 10,
        'numero_envio': 1,
        'bultos': 2,
        'estado_envio': 'armado',
        'numero_guia': 'GUIA-1',
        'items': [
          {'id': 1, 'pedido_item_id': 20, 'codigo': '1001', 'cantidad': 6},
        ],
      });
      expect(envio.siguienteEstadoSugerido, 'despachado');
      expect(envio.items.single.codigo, '1001');

      final ev = OrderTimelineEvent.fromJson({
        'id': 1,
        'pedido_id': 10,
        'nota_pedido': 'NP-3001',
        'tipo_evento': 'CAMBIO_ESTADO_OMS',
        'estado_anterior': 'armado',
        'estado_nuevo': 'parcialmente_despachado',
        'usuario': 'desp1',
        'rol': 'despachador',
        'motivo': 'Envío #1 despachado',
        'created_at': '2026-12-06 12:00:00',
      });
      expect(ev.estadoNuevo, 'parcialmente_despachado');

      final est = StaleOrderAlert.fromJson({
        'id': 10,
        'nota_pedido': 'NP-OLD',
        'cliente': 'Cliente',
        'bultos': 1,
        'estado_ciclo': 'armado',
        'horas_espera': 56.5,
      });
      expect(est.horasEspera, 56.5);

      final bo = BackorderItem.fromJson({
        'id': 7,
        'pedido_id': 10,
        'pedido_item_id': 20,
        'nota_pedido': 'NP-3001',
        'cliente': 'Cliente',
        'product_code': '1001',
        'cantidad_pendiente': 4,
        'cantidad_asignada': 0,
        'prioridad': 'urgente',
        'estado': 'pendiente',
      });
      expect(bo.isUrgente, isTrue);
      expect(bo.cantidadPendiente, 4);

      final rma = RmaInspectionRecord.fromJson({
        'id': 3,
        'pedido_id': 10,
        'pedido_item_id': 20,
        'nota_pedido': 'NP-3001',
        'product_code': '1001',
        'cantidad_vendible': 5,
        'cantidad_cuarentena': 3,
        'cantidad_merma': 2,
        'ubicacion_cuarentena': 'CUARENTENA',
      });
      expect(rma.cantidadVendible, 5);
      expect(rma.cantidadCuarentena, 3);
      expect(rma.cantidadMerma, 2);
    });

    test('Matriz SoD estricta en AuthUser coincide con backend v1', () {
      const master = AuthUser(id: 1, username: 'm', role: 'master', nombre: 'M');
      const admin = AuthUser(id: 2, username: 'a', role: 'administrador', nombre: 'A');
      const picker = AuthUser(id: 3, username: 'p', role: 'picker', nombre: 'P');
      const desp = AuthUser(id: 4, username: 'd', role: 'despachador', nombre: 'D');

      expect(master.canOpenOmsAlerts, isFalse);
      expect(master.canAdvancePartialShipment, isFalse);
      expect(master.canViewRmaInspections, isTrue);

      expect(admin.canViewStaleOrders, isTrue);
      expect(admin.canViewBackorders, isTrue);
      expect(admin.canAdvancePartialShipment, isTrue);

      expect(picker.canViewBackorders, isTrue);
      expect(picker.canViewStaleOrders, isFalse);

      expect(desp.canViewStaleOrders, isTrue);
      expect(desp.canViewBackorders, isFalse);
      expect(desp.canAdvancePartialShipment, isTrue);
    });
  });
}

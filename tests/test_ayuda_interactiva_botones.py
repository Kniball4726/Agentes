"""Pruebas herméticas para la feature 004: Ayuda Interactiva por Botón y Modo Inspector '?'."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
import pytest

from src.auth import User
from src.ui.commands.command_registry import obtener_comandos_rol
from src.ui.components.header import construir_encabezado
from src.ui.components.sidebar import construir_sidebar_controls
from src.ui.components.sidebar_quick_actions import construir_acceso_rapido_sidebar
from src.ui.components.sidebar_sections import obtener_secciones_rol
from src.ui.dialogs.dlg_ayuda_interactiva import (
    mostrar_centro_ayuda_interactiva,
    mostrar_ficha_ayuda_boton,
)
from src.ui.help import (
    TODOS_LOS_ROLES,
    alternar_modo_ayuda_interactiva,
    envolver_accion_con_ayuda,
    esta_modo_ayuda_activo,
    listar_fichas_por_rol,
    obtener_ficha_boton,
    obtener_tooltip_boton,
)


def _crear_interfaz_mock(rol: str, *, es_movil: bool = False) -> SimpleNamespace:
    """Construye un host UI hermético en memoria para probar sidebar, header y diálogos."""
    dialogos_abiertos: list[ft.AlertDialog] = []
    page = SimpleNamespace(
        show_dialog=lambda d: dialogos_abiertos.append(d),
        pop_dialog=lambda: dialogos_abiertos.pop() if dialogos_abiertos else None,
        update=MagicMock(),
    )

    def _boton(texto, icono, accion, _ancho=None):
        return ft.Button(content=texto, icon=icono, on_click=accion)

    order_store = MagicMock()
    order_store.contar_pedidos_pendientes_cierre_por_tipo.return_value = {"total": 3}

    interfaz = SimpleNamespace(
        page=page,
        dialogos_abiertos=dialogos_abiertos,
        usuario_actual=User(id=1, username=f"usr_{rol}", role=rol, active=True, nombre=f"Usr {rol}"),
        modo_oscuro=True,
        es_pantalla_movil=es_movil,
        texto=ft.Colors.WHITE,
        secundario=ft.Colors.GREY_400,
        borde=ft.Colors.GREY_700,
        superficie=ft.Colors.GREY_900,
        fondo_acento=ft.Colors.BLUE_GREY_900,
        posicion_sidebar="izquierda",
        controles_tarea=[],
        pendientes_texto=ft.Text(""),
        contenedor_notificaciones=ft.Container(),
        order_store=order_store,
        menu=None,
        notificar=MagicMock(),
        boton=_boton,
        boton_dialogo=lambda t, cb: ft.TextButton(t, on_click=cb),
        ancho_adaptable=lambda x: x,
        _actualizar_icono_notificaciones=MagicMock(),
        _abrir_drawer_click=MagicMock(),
        cambiar_posicion_sidebar=MagicMock(),
        alternar_tema=MagicMock(),
        actualizar_estado=MagicMock(),
        alternar_chat_flotante=MagicMock(),
        mostrar_command_palette=MagicMock(),
        mostrar_mi_perfil=MagicMock(),
        mostrar_cambiar_mi_clave=MagicMock(),
        cerrar_sesion=MagicMock(),
        mostrar_manual_usuario=MagicMock(),
        mostrar_ver_stock=MagicMock(),
        mostrar_crear_pedido=MagicMock(),
        mostrar_creador_etiquetas=MagicMock(),
        mostrar_ingreso_fabrica=MagicMock(),
        mostrar_dialogo_inventario_vivo=MagicMock(),
        mostrar_cierre_jornada=MagicMock(),
        mostrar_centro_reportes=MagicMock(),
        mostrar_historial_pedidos=MagicMock(),
        mostrar_gestion_clientes=MagicMock(),
        mostrar_descuento_mercado_libre=MagicMock(),
        mostrar_planificar_full=MagicMock(),
        mostrar_picking_guiado_full=MagicMock(),
        mostrar_descuento_mercado_full=MagicMock(),
        mostrar_cierre_mercado=MagicMock(),
        mostrar_dialogo_ola_picking=MagicMock(),
        mostrar_control_ingreso_fabrica=MagicMock(),
        mostrar_dialogo_ingreso_rapido=MagicMock(),
        mostrar_dialogo_salida_rapida=MagicMock(),
        abrir_informe=MagicMock(),
        compartir_correo=MagicMock(),
        compartir_whatsapp=MagicMock(),
        mostrar_modulo_despacho=MagicMock(),
        mostrar_gestion_productos=MagicMock(),
        mostrar_dashboard_metricas=MagicMock(),
        mostrar_historial_cierres_admin=MagicMock(),
        mostrar_planificar_ingreso_fabrica=MagicMock(),
        mostrar_dialogo_backup=MagicMock(),
        mostrar_comparativa_stock_fisico_admin=MagicMock(),
        sincronizar_catalogo_excel=MagicMock(),
        generar_pedido_fabrica=MagicMock(),
        mostrar_sincronizacion_mercadolibre=MagicMock(),
        mostrar_estadisticas=MagicMock(),
        mostrar_dialogo_anomalias=MagicMock(),
        mostrar_dialogo_heatmap=MagicMock(),
        mostrar_gestion_usuarios=MagicMock(),
        mostrar_gestion_api_keys=MagicMock(),
        mostrar_dialogo_api_keys=MagicMock(),
        mostrar_estado_api=MagicMock(),
        mostrar_sesiones_api=MagicMock(),
        mostrar_gestion_ambientes=MagicMock(),
        mostrar_registro_auditoria=MagicMock(),
        mostrar_configuracion_smtp=MagicMock(),
        mostrar_configuracion_telegram=MagicMock(),
        confirmar_restaurar=MagicMock(),
        mostrar_dialogo_archivo_historico=MagicMock(),
    )
    return interfaz


@pytest.mark.parametrize("rol", sorted(TODOS_LOS_ROLES))
def test_escenario_1_cobertura_total_botones_y_alias_por_rol(rol: str):
    """RF-01, RF-02: Cada botón real del menú lateral y paleta F2 tiene ficha válida para su rol."""
    interfaz = _crear_interfaz_mock(rol)
    for seccion in obtener_secciones_rol(interfaz):
        for texto, _icono, _accion in seccion.items:
            ficha = obtener_ficha_boton(texto, rol)
            assert ficha is not None, f"Falta ficha de ayuda para botón '{texto}' en rol '{rol}'"
            assert ficha.proposito and len(ficha.pasos) >= 1

    for titulo, _desc, _ico, _col, _cb in obtener_comandos_rol(rol, interfaz):
        ficha = obtener_ficha_boton(titulo, rol)
        assert ficha is not None, f"Falta ficha para comando '{titulo}' en rol '{rol}'"


def test_escenario_1_segregacion_sod_estricta_y_alias():
    """RF-01, RF-02: SoD fail-closed y resolución de alias cortos de accesos rápidos."""
    # Alias rápidos resuelven correctamente para roles autorizados
    assert obtener_ficha_boton("Usuarios", "master") is not None
    assert obtener_ficha_boton("Auditoría", "master") is not None
    assert obtener_ficha_boton("Cargar Pedido", "operador") is not None
    assert obtener_ficha_boton("Entrada", "picker") is not None
    assert obtener_ficha_boton("Descontar ML", "picker") is not None
    assert obtener_ficha_boton("Full", "picker") is not None
    assert obtener_ficha_boton("Cierre de Jornada (5)", "operador") is not None

    # SoD estricto: denegado fuera del rol autorizado
    assert obtener_ficha_boton("Registro de Auditoría", "administrador") is None
    assert obtener_ficha_boton("Restaurar Documentos", "operador") is None
    assert obtener_ficha_boton("Gestionar Productos", "consulta") is None
    assert obtener_ficha_boton("Cargar / Armar Pedido", "master") is None
    assert obtener_ficha_boton("Ver Stock", "master") is None
    assert obtener_ficha_boton("Ver Stock", "rol_falso") is None
    assert listar_fichas_por_rol("rol_falso") == []


def test_escenario_2_modo_inspector_intercepta_clics_sin_ejecutar():
    """RF-03, RF-04: Con Modo '?' activo, tocar botones de menú o acceso rápido abre ficha sin ejecutar."""
    interfaz = _crear_interfaz_mock("operador")
    encabezado = construir_encabezado(interfaz)
    assert encabezado is not None
    assert esta_modo_ayuda_activo(interfaz) is False
    assert len(getattr(interfaz, "_botones_modo_ayuda", [])) == 1

    # Activar Modo Inspector '?'
    activo = alternar_modo_ayuda_interactiva(interfaz)
    assert activo is True
    assert esta_modo_ayuda_activo(interfaz) is True
    interfaz.notificar.assert_called()

    # Clic envuelto en botón de menú NO ejecuta el callback real, abre diálogo de ficha
    accion_envuelta = envolver_accion_con_ayuda(interfaz, "Cargar / Armar Pedido", interfaz.mostrar_crear_pedido)
    accion_envuelta(None)
    interfaz.mostrar_crear_pedido.assert_not_called()
    assert len(interfaz.dialogos_abiertos) == 1

    # Clic en acceso rápido "Cargar Pedido" también intercepta
    bloque_rapido = construir_acceso_rapido_sidebar(interfaz, "operador")
    assert bloque_rapido is not None
    btn_pedido = bloque_rapido.controls[0].controls[0]
    btn_pedido.on_click(None)
    interfaz.mostrar_crear_pedido.assert_not_called()
    assert len(interfaz.dialogos_abiertos) == 2


def test_escenario_3_ejecutar_ahora_desactiva_inspector_y_lanza_comando():
    """RF-05: 'Ejecutar ahora' cierra la ficha, desactiva Modo '?' y dispara la acción real una vez."""
    interfaz = _crear_interfaz_mock("operador")
    alternar_modo_ayuda_interactiva(interfaz)
    assert esta_modo_ayuda_activo(interfaz) is True

    abierto = mostrar_ficha_ayuda_boton(interfaz, "Ver Stock", accion_ejecutar=interfaz.mostrar_ver_stock)
    assert abierto is True
    assert len(interfaz.dialogos_abiertos) == 1

    dialogo = interfaz.dialogos_abiertos[-1]
    btn_ejecutar = next(a for a in dialogo.actions if getattr(a, "content", None) == "Ejecutar ahora")
    btn_ejecutar.on_click(None)

    assert len(interfaz.dialogos_abiertos) == 0
    assert esta_modo_ayuda_activo(interfaz) is False
    interfaz.mostrar_ver_stock.assert_called_once()

    # Intento de ficha fuera de rol notifica y no abre modal
    interfaz.notificar.reset_mock()
    assert mostrar_ficha_ayuda_boton(interfaz, "Registro de Auditoría") is False
    assert len(interfaz.dialogos_abiertos) == 0
    interfaz.notificar.assert_called_once()


def test_escenario_4_centro_ayuda_filtra_en_vivo_respetando_sod():
    """RF-06: El Centro de Ayuda Interactiva filtra en vivo y nunca expone fichas de Master a Admin."""
    interfaz = _crear_interfaz_mock("administrador")
    mostrar_centro_ayuda_interactiva(interfaz)
    assert len(interfaz.dialogos_abiertos) == 1

    dialogo = interfaz.dialogos_abiertos[-1]
    col_contenido = dialogo.content.content
    input_filtro = col_contenido.controls[0]
    lista_cards = col_contenido.controls[2]

    # Filtrar por "stock"
    input_filtro.value = "stock"
    input_filtro.on_change(None)
    assert len(lista_cards.controls) >= 2

    # Buscar término exclusivo de master ("restaurar documentos" / "registro de auditoria") -> 0 resultados
    assert listar_fichas_por_rol("administrador", "registro de auditoria") == []
    assert listar_fichas_por_rol("administrador", "restaurar documentos") == []
    assert len(listar_fichas_por_rol("master", "auditoria")) >= 1


def test_escenario_5_modo_normal_tooltips_y_cierre_jornada_intacto():
    """RF-04, RF-07: Modo normal ejecuta normalmente, agrega tooltips y preserva contador en Cierre de Jornada."""
    interfaz = _crear_interfaz_mock("operador")
    controles_sidebar = construir_sidebar_controls(interfaz)
    assert controles_sidebar

    # Tooltip enriquecido disponible desde el catálogo
    assert "F2" in obtener_tooltip_boton("Búsqueda Rápida (F2)", "operador")
    assert obtener_tooltip_boton("Ver Stock", "operador") != ""

    # Cierre de Jornada conserva su tooltip dinámico de pedidos pendientes
    assert "3 pedido(s) pendiente(s)" in interfaz.btn_cierre_jornada.tooltip

    # En modo normal, la acción envuelta ejecuta directamente el callback
    accion_normal = envolver_accion_con_ayuda(interfaz, "Ver Stock", interfaz.mostrar_ver_stock)
    accion_normal(None)
    interfaz.mostrar_ver_stock.assert_called_once()
    assert len(interfaz.dialogos_abiertos) == 0

    # Encabezado móvil también incluye el botón '?'
    interfaz_movil = _crear_interfaz_mock("picker", es_movil=True)
    construir_encabezado(interfaz_movil)
    assert len(getattr(interfaz_movil, "_botones_modo_ayuda", [])) == 1

"""Pruebas de regresión para resiliencia de FilePicker, reconexión F5, UI thread-safe y lock global."""

from __future__ import annotations

import asyncio
from contextlib import contextmanager
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Iterator
from unittest.mock import AsyncMock, MagicMock

import flet as ft
import msgpack
from flet.controls.base_control import BaseControl
from flet.controls.context import _context_page
from flet.messaging.connection import Connection
from flet.messaging.protocol import configure_encode_object_for_msgpack
from flet.messaging.session import Session

from src.flet_gui import InterfazFlet
from src.labels import ProductoRemitoEtiquetable
from src.ui.controllers.batch_controller import BatchTaskController
from src.ui.controllers.file_transfer_service import FileTransferService
from src.ui.dialogs.etiquetas_remito import CargadorRemitoEtiquetas
from src.ui.dialogs.pedidos_crear_componentes import SelectorComprobantePedido
from src.ui.protocols import AppDependencies
from src.ui.thread_safe_ui import ejecutar_en_loop_ui


class _RealMsgpackConn(Connection):
    """Conexión Flet mínima que serializa parches reales para poblar `Session.index`."""

    def __init__(self) -> None:
        super().__init__()
        self.pubsubhub = object()
        self.mensajes: list[object] = []

    def send_message(self, message) -> None:
        msgpack.packb(
            [message.action, message.body],
            default=configure_encode_object_for_msgpack(BaseControl),
        )
        self.mensajes.append(message)


@contextmanager
def _sesion_flet_real() -> Iterator[tuple[Session, ft.Page]]:
    conn = _RealMsgpackConn()
    session = Session(conn)
    page = session.page
    token = _context_page.set(page)
    try:
        patch0 = session.get_page_patch()
        msgpack.packb(patch0, default=configure_encode_object_for_msgpack(BaseControl))
        yield session, page
    finally:
        _context_page.reset(token)


def test_asegurar_file_picker_mantiene_service_registry_y_recrea_si_se_desincroniza() -> None:
    with _sesion_flet_real() as (session, page):
        host = SimpleNamespace(page=page, file_picker=None)
        svc = FileTransferService(host)

        svc.asegurar_file_picker()
        fp1 = host.file_picker
        assert isinstance(fp1, ft.FilePicker)
        assert fp1._i in session.index
        assert fp1.parent is page._services
        assert fp1 in page._services._services

        # Si por alguna carrera se pierde del índice de sesión, asegurar_file_picker debe recrearlo.
        session.index.pop(fp1._i, None)
        svc.asegurar_file_picker()
        fp2 = host.file_picker
        assert fp2 is not fp1
        assert fp2._i in session.index
        assert fp2.parent is page._services
        assert len(page._services._services) == 1
        assert all(s is not fp1 for s in page._services._services)
        assert page._services._services[0] is fp2


def test_subir_archivos_recupera_automaticamente_ante_control_no_registrado(tmp_path: Path) -> None:
    page = MagicMock()
    page.overlay = []
    page.services = []
    notificaciones: list[str] = []
    host = SimpleNamespace(page=page, file_picker=ft.FilePicker())
    svc = FileTransferService(host, notify_fn=notificaciones.append)

    fp_inicial = host.file_picker
    fp_inicial.pick_files = AsyncMock(
        side_effect=RuntimeError(
            "Error handling invoke method results. Control with ID 9 is not registered."
        )
    )

    creados: list[ft.FilePicker] = []

    def _crear_nuevo(_page):
        nuevo = ft.FilePicker()
        nuevo.pick_files = AsyncMock(
            return_value=[SimpleNamespace(name="remito_ok.pdf", bytes=b"%PDF-1.7 ok", path=None)]
        )
        creados.append(nuevo)
        return nuevo

    svc._crear_file_picker_en_contexto = _crear_nuevo  # type: ignore[method-assign]

    guardados = asyncio.run(
        svc.subir_archivos_desde_pc(
            carpeta_destino=tmp_path / "pedidos_archivos",
            extensiones=["pdf"],
            notificar_cambio_estado=False,
        )
    )

    assert len(creados) == 1
    assert host.file_picker is creados[0]
    assert len(guardados) == 1
    assert guardados[0].read_bytes() == b"%PDF-1.7 ok"
    assert notificaciones == []


def test_subir_archivos_recupera_selector_colgado_al_reintentar(tmp_path: Path) -> None:
    page = MagicMock()
    page.overlay = []
    page.services = []
    host = SimpleNamespace(page=page, file_picker=ft.FilePicker())
    svc = FileTransferService(host, notify_fn=lambda _m: None)

    bloqueo_llamada_1 = asyncio.Event()

    async def _pick_colgado(**_kwargs):
        await bloqueo_llamada_1.wait()
        return []

    host.file_picker.pick_files = _pick_colgado

    def _crear_nuevo(_page):
        nuevo = ft.FilePicker()
        nuevo.pick_files = AsyncMock(
            return_value=[SimpleNamespace(name="remito_2.pdf", bytes=b"%PDF-1.4 segundo", path=None)]
        )
        return nuevo

    svc._crear_file_picker_en_contexto = _crear_nuevo  # type: ignore[method-assign]

    async def _escenario() -> list[Path]:
        tarea_1 = asyncio.create_task(
            svc.subir_archivos_desde_pc(
                carpeta_destino=tmp_path / "pedidos_archivos",
                extensiones=["pdf"],
                notificar_cambio_estado=False,
            )
        )
        await asyncio.sleep(0.02)
        assert svc._pick_en_curso is True

        # El usuario vuelve a hacer clic en "Adjuntar Comprobante": debe recrear el picker y funcionar.
        res_2 = await svc.subir_archivos_desde_pc(
            carpeta_destino=tmp_path / "pedidos_archivos",
            extensiones=["pdf"],
            notificar_cambio_estado=False,
        )
        assert svc._pick_en_curso is False

        # Liberar la llamada 1 obsoleta no debe romper ni reemplazar el picker nuevo.
        picker_actual = host.file_picker
        bloqueo_llamada_1.set()
        res_1 = await tarea_1
        assert res_1 == []
        assert host.file_picker is picker_actual
        return res_2

    guardados = asyncio.run(_escenario())
    assert len(guardados) == 1
    assert guardados[0].name == "remito_2.pdf"


def test_al_reconectar_f5_resetea_picker_y_registra_on_connect(tmp_path: Path) -> None:
    page = MagicMock()
    page.width = 1280
    page.height = 800
    page.overlay = []
    page.services = []
    page.controls = []
    page.window = SimpleNamespace()
    page.on_connect = None

    fake_user_store = MagicMock()
    fake_user_store.has_users = True
    fake_order_store = MagicMock()
    fake_order_store.contar_pedidos_pendientes_cierre_por_tipo.return_value = {"total": 0}
    fake_order_store.contar_mensajes_no_leidos.return_value = 0
    fake_menu = MagicMock()
    fake_menu.ruta_excel_base = tmp_path / "Productos.xlsx"

    deps = AppDependencies(
        user_store=fake_user_store,
        order_store=fake_order_store,
        product_store=MagicMock(),
        menu=fake_menu,
        app_root_fn=lambda: tmp_path,
    )
    interfaz = InterfazFlet(page, deps=deps)

    assert page.on_connect == interfaz._al_reconectar
    fp_previo = interfaz.file_picker
    interfaz.file_transfer_svc._pick_en_curso = True

    interfaz._al_reconectar()
    assert interfaz.file_transfer_svc._pick_en_curso is False
    assert interfaz.file_picker is not fp_previo


def test_batch_controller_libera_lock_global_si_falla_page_update_previo() -> None:
    lock_state = {"activo": False}
    host = SimpleNamespace(
        ocupado=False,
        progreso_barra=SimpleNamespace(visible=False, value=None),
        estado_tarea=SimpleNamespace(value=""),
        actividad=SimpleNamespace(controls=[]),
        controles_tarea=[],
        modo_oscuro=True,
        texto="#ffffff",
        page=MagicMock(),
    )
    host.page.update.side_effect = ConnectionResetError("Socket reiniciado antes de to_thread")

    ctrl = BatchTaskController(
        host,
        get_global_lock_fn=lambda: lock_state["activo"],
        set_global_lock_fn=lambda v: lock_state.__setitem__("activo", bool(v)),
        notify_fn=lambda _m: None,
        refresh_dashboard_fn=lambda: None,
        sync_sessions_fn=lambda: None,
    )

    exito = asyncio.run(ctrl.ejecutar_tarea("Remito #1", lambda: None))
    assert exito is False
    assert host.ocupado is False
    assert lock_state["activo"] is False


def test_ejecutar_en_loop_ui_despacha_desde_worker_thread_al_hilo_del_loop() -> None:
    async def _verificar() -> tuple[int, int]:
        loop = asyncio.get_running_loop()
        hilo_loop = threading.get_ident()
        page_fake = SimpleNamespace(session=SimpleNamespace(connection=SimpleNamespace(loop=loop)))

        listo = asyncio.Event()
        hilo_ejecucion: list[int] = []

        def _callback() -> None:
            hilo_ejecucion.append(threading.get_ident())
            listo.set()

        def _worker() -> None:
            assert threading.get_ident() != hilo_loop
            ejecutar_en_loop_ui(page_fake, _callback)

        t = threading.Thread(target=_worker)
        t.start()
        t.join(timeout=2.0)
        await asyncio.wait_for(listo.wait(), timeout=2.0)
        return hilo_loop, hilo_ejecucion[0]

    hilo_loop, hilo_cb = asyncio.run(_verificar())
    assert hilo_cb == hilo_loop


def test_selector_comprobante_usa_data_dir_activo_y_evita_refresh_dashboard_en_modal(
    tmp_path: Path, monkeypatch
) -> None:
    data_qa_dir = tmp_path / "data_qa"
    data_qa_dir.mkdir(parents=True)
    monkeypatch.setattr("src.ui.dialogs.pedidos_crear_componentes.get_data_dir", lambda: data_qa_dir)

    pdf_falso = data_qa_dir / "pedidos_archivos" / "remito_qa.pdf"
    pdf_falso.parent.mkdir(parents=True, exist_ok=True)
    pdf_falso.write_bytes(b"%PDF-1.4 contenido qa")

    llamadas: list[dict[str, object]] = []

    async def _fake_subir(**kwargs):
        llamadas.append(kwargs)
        return [pdf_falso]

    interfaz = MagicMock()
    interfaz.modo_oscuro = True
    interfaz.texto = "#ffffff"
    interfaz.secundario = "#aaaaaa"
    interfaz.borde = "#333333"
    interfaz.es_pantalla_movil = False
    interfaz.subir_archivos_desde_pc = _fake_subir
    interfaz.order_store.buscar_pedido_por_hash.return_value = None

    selector = SelectorComprobantePedido(
        interfaz,
        on_datos_extraidos=lambda *_a: None,
        on_error=lambda _msg: None,
    )
    asyncio.run(selector.seleccionar_comprobante(None))

    assert len(llamadas) == 1
    assert llamadas[0]["carpeta_destino"] == data_qa_dir / "pedidos_archivos"
    assert llamadas[0]["notificar_cambio_estado"] is False
    assert selector.ruta_comprobante == [pdf_falso]


def test_cargador_etiquetas_precarga_productos_sin_efectos_de_pedido(
    tmp_path: Path, monkeypatch
) -> None:
    data_qa_dir = tmp_path / "data_qa"
    archivo = tmp_path / "remito.pdf"
    archivo.write_bytes(b"%PDF-1.4")
    monkeypatch.setattr("src.ui.dialogs.etiquetas_remito.get_data_dir", lambda: data_qa_dir)
    documento = SimpleNamespace(
        numero_remito="R-100",
        cliente="Cliente QA",
        direccion="Calle 1",
        fecha_despacho="13/12/2026",
        items=[SimpleNamespace(codigo="SKU-1", descripcion="Producto Uno", cantidad=8)],
    )
    monkeypatch.setattr(
        "src.ui.dialogs.etiquetas_remito.parsear_comprobante_pedido",
        lambda *_args: documento,
    )
    interfaz = MagicMock()
    interfaz.secundario = "#aaaaaa"
    interfaz.borde = "#333333"
    interfaz.menu.ruta_excel_base = tmp_path / "Productos.xlsx"
    interfaz.subir_archivos_desde_pc = AsyncMock(return_value=[archivo])
    interfaz.page.update = MagicMock()
    resultados: list[tuple[object, tuple[ProductoRemitoEtiquetable, ...]]] = []

    cargador = CargadorRemitoEtiquetas(
        interfaz,
        lambda doc, productos: resultados.append((doc, productos)),
    )

    asyncio.run(cargador.seleccionar_comprobante())

    assert cargador.documento is documento
    assert cargador.productos == (
        ProductoRemitoEtiquetable(0, "SKU-1", "Producto Uno", 8),
    )
    assert resultados == [(documento, cargador.productos)]
    assert "1 producto(s) leído(s)" in cargador.estado.value
    assert interfaz.subir_archivos_desde_pc.await_args.kwargs["carpeta_destino"] == (
        data_qa_dir / "pedidos_archivos"
    )
    interfaz.order_store.buscar_pedido_por_hash.assert_not_called()


def test_cargador_etiquetas_informa_fallos_de_parseo(tmp_path: Path, monkeypatch) -> None:
    archivo = tmp_path / "remito.pdf"
    archivo.write_bytes(b"%PDF-1.4")
    monkeypatch.setattr("src.ui.dialogs.etiquetas_remito.get_data_dir", lambda: tmp_path)

    def _fallar_parseo(*_args):
        raise ValueError("PDF ilegible")

    monkeypatch.setattr(
        "src.ui.dialogs.etiquetas_remito.parsear_comprobante_pedido",
        _fallar_parseo,
    )
    interfaz = MagicMock()
    interfaz.secundario = "#aaaaaa"
    interfaz.borde = "#333333"
    interfaz.menu.ruta_excel_base = tmp_path / "Productos.xlsx"
    interfaz.subir_archivos_desde_pc = AsyncMock(return_value=[archivo])
    interfaz.page.update = MagicMock()
    actualizaciones: list[object] = []

    cargador = CargadorRemitoEtiquetas(interfaz, lambda doc, items: actualizaciones.append(doc))

    asyncio.run(cargador.seleccionar_comprobante())

    assert "PDF ilegible" in cargador.estado.value
    assert cargador.documento is None
    assert cargador.productos == ()
    assert actualizaciones == []


def test_cargador_etiquetas_no_cambia_estado_si_se_cancela_adjuntar(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr("src.ui.dialogs.etiquetas_remito.get_data_dir", lambda: tmp_path)
    interfaz = MagicMock()
    interfaz.secundario = "#aaaaaa"
    interfaz.borde = "#333333"
    interfaz.subir_archivos_desde_pc = AsyncMock(return_value=[])
    interfaz.page.update = MagicMock()
    parser = MagicMock()
    monkeypatch.setattr("src.ui.dialogs.etiquetas_remito.parsear_comprobante_pedido", parser)
    on_cargado = MagicMock()
    cargador = CargadorRemitoEtiquetas(interfaz, on_cargado)

    asyncio.run(cargador.seleccionar_comprobante())

    assert cargador.documento is None
    assert cargador.productos == ()
    assert cargador.estado.value == "Adjunta un remito o comprobante para cargar sus productos."
    parser.assert_not_called()
    on_cargado.assert_not_called()


def test_respuesta_tardia_file_picker_retirado_no_rompe_sesion_flet() -> None:
    import pytest

    with _sesion_flet_real() as (session, page):
        host = SimpleNamespace(page=page, file_picker=None)
        svc = FileTransferService(host)

        svc.asegurar_file_picker()
        fp1 = host.file_picker
        id_retirado = fp1._i

        svc.asegurar_file_picker(forzar_recrear=True)
        fp2 = host.file_picker
        assert fp2 is not fp1
        assert id_retirado not in session.index

        evt = asyncio.Event()
        session._Session__method_calls["call_vieja"] = evt
        # No debe lanzar RuntimeError ni cerrar el receive_loop del WebSocket.
        res = session.handle_invoke_method_results(id_retirado, "call_vieja", [], None)
        assert res is None
        assert evt.is_set()
        assert session._Session__method_call_results.pop(evt) == (None, None)

        # Un control desconocido que nunca fue retirado debe seguir reportando error.
        with pytest.raises(RuntimeError, match="not registered"):
            session.handle_invoke_method_results(999999, "call_x", [], None)


def test_subir_archivos_notifica_si_archivo_web_llega_sin_bytes_ni_ruta(tmp_path: Path) -> None:
    page = MagicMock()
    page.overlay = []
    page.services = []
    notificaciones: list[str] = []
    host = SimpleNamespace(page=page, file_picker=ft.FilePicker())
    host.file_picker.pick_files = AsyncMock(
        return_value=[SimpleNamespace(name="remito_vacio.pdf", bytes=None, path=None)]
    )
    svc = FileTransferService(host, notify_fn=notificaciones.append)

    guardados = asyncio.run(
        svc.subir_archivos_desde_pc(
            carpeta_destino=tmp_path / "pedidos_archivos",
            extensiones=["pdf"],
            notificar_cambio_estado=False,
        )
    )

    assert guardados == []
    assert len(notificaciones) == 1
    assert "remito_vacio.pdf" in notificaciones[0]
    assert "No se pudieron leer" in notificaciones[0]


def test_selector_comprobante_parseo_fallido_informa_y_restaura_boton(
    tmp_path: Path, monkeypatch
) -> None:
    archivo = tmp_path / "remito_danado.pdf"
    archivo.write_bytes(b"%PDF-1.4 contenido danado")
    monkeypatch.setattr("src.ui.dialogs.pedidos_crear_componentes.get_data_dir", lambda: tmp_path)

    def _fallar_parseo(*_args, **_kwargs):
        raise ValueError("PDF dañado")

    monkeypatch.setattr(
        "src.ui.dialogs.pedidos_crear_componentes.parsear_comprobante_pedido",
        _fallar_parseo,
    )

    limpiados: list[bool] = []
    interfaz = MagicMock()
    interfaz.modo_oscuro = True
    interfaz.texto = "#ffffff"
    interfaz.secundario = "#aaaaaa"
    interfaz.borde = "#333333"
    interfaz.es_pantalla_movil = False
    interfaz.menu.ruta_excel_base = tmp_path / "Productos.xlsx"
    interfaz.subir_archivos_desde_pc = AsyncMock(return_value=[archivo])
    interfaz.order_store.buscar_pedido_por_hash.return_value = None

    selector = SelectorComprobantePedido(
        interfaz,
        on_datos_extraidos=lambda *_a: None,
        on_error=lambda _msg: None,
        on_comprobante_limpiado=lambda: limpiados.append(True),
    )

    asyncio.run(selector.seleccionar_comprobante(None))

    assert selector.ruta_comprobante == [archivo]
    assert selector.boton_archivo.disabled is False
    assert selector._procesando_archivo is False
    assert limpiados == [True]
    assert "sin lectura automática" in selector.texto_archivo.value


def test_selector_comprobante_cancelado_restaura_texto_previo(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr("src.ui.dialogs.pedidos_crear_componentes.get_data_dir", lambda: tmp_path)
    interfaz = MagicMock()
    interfaz.modo_oscuro = True
    interfaz.texto = "#ffffff"
    interfaz.secundario = "#aaaaaa"
    interfaz.borde = "#333333"
    interfaz.es_pantalla_movil = False
    interfaz.subir_archivos_desde_pc = AsyncMock(return_value=[])

    selector = SelectorComprobantePedido(
        interfaz,
        on_datos_extraidos=lambda *_a: None,
        on_error=lambda _msg: None,
    )
    texto_inicial = selector.texto_archivo.value
    color_inicial = selector.texto_archivo.color

    asyncio.run(selector.seleccionar_comprobante(None))

    assert selector.texto_archivo.value == texto_inicial
    assert selector.texto_archivo.color == color_inicial


def test_confirmar_pedido_no_cierra_dialogo_si_sistema_ocupado(
    tmp_path: Path, monkeypatch
) -> None:
    from src.auth import User
    from src.ui.dialogs.pedidos_crear import mostrar_dialogo_crear_pedido

    archivo = tmp_path / "remito_ok.pdf"
    archivo.write_bytes(b"%PDF-1.4 contenido")
    monkeypatch.setattr("src.ui.dialogs.pedidos_crear_componentes.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr(
        "src.ui.dialogs.pedidos_crear.simular_comprobante_preventivo",
        lambda *_args: (MagicMock(), MagicMock(), []),
    )

    class _FakePage:
        def __init__(self) -> None:
            self.dialogos: list[object] = []

        def update(self) -> None:
            return None

        def show_dialog(self, dlg: object) -> None:
            self.dialogos.append(dlg)

        def pop_dialog(self) -> None:
            if self.dialogos:
                self.dialogos.pop()

    page = _FakePage()
    interfaz = MagicMock()
    interfaz.page = page
    interfaz.usuario_actual = User(1, "operador1", "operador", True)
    interfaz.ocupado = True
    interfaz._get_global_lock_fn = lambda: False
    interfaz.modo_oscuro = True
    interfaz.borde = "#333333"
    interfaz.texto = "#ffffff"
    interfaz.secundario = "#aaaaaa"
    interfaz.es_pantalla_movil = False
    interfaz.order_store.listar_clientes.return_value = []
    interfaz.order_store.existe_nota_pedido.return_value = False
    interfaz.order_store.buscar_pedido_por_hash.return_value = None
    interfaz.subir_archivos_desde_pc = AsyncMock(return_value=[archivo])
    interfaz.ejecutar_tarea = AsyncMock()
    interfaz.boton_dialogo = lambda txt, fn: ft.TextButton(txt, on_click=fn)

    mostrar_dialogo_crear_pedido(interfaz)
    dialogo = page.dialogos[0]
    col = dialogo.content.content
    btn_confirmar = dialogo.actions[0]

    remito_input = next(
        c for c in col.controls if isinstance(c, ft.TextField) and "Remito" in (c.label or "")
    )
    cliente_input = next(
        c for c in col.controls if isinstance(c, ft.TextField) and "Cliente" in (c.label or "")
    )
    logistica_dd = next(
        c for c in col.controls if isinstance(c, ft.Dropdown) and "Logística" in (c.label or "")
    )
    mensaje_err = col.controls[-1]
    btn_adjuntar = next(
        elem
        for c in col.controls
        if isinstance(c, ft.Container) and isinstance(c.content, ft.Column)
        for row in c.content.controls
        if isinstance(row, ft.Row)
        for elem in row.controls
        if isinstance(elem, ft.Button) and "Adjuntar Comprobante" in str(elem.content)
    )

    asyncio.run(btn_adjuntar.on_click(None))
    remito_input.value = "REM-500"
    cliente_input.value = "Cliente Test"
    logistica_dd.value = logistica_dd.options[0].key

    asyncio.run(btn_confirmar.on_click(None))
    assert len(page.dialogos) == 1
    assert "otra operación" in mensaje_err.value
    interfaz.ejecutar_tarea.assert_not_awaited()

    interfaz.ocupado = False
    asyncio.run(btn_confirmar.on_click(None))
    assert len(page.dialogos) == 0
    interfaz.ejecutar_tarea.assert_awaited_once()


def test_uvicorn_ws_config_soporta_archivos_25mb_y_ping_tolerante(monkeypatch) -> None:
    from src.server_app import flet_patch

    capturado: dict[str, object] = {}

    def _fake_config(_app, **kwargs):
        capturado.update(kwargs)
        return SimpleNamespace(**kwargs)

    class _FakeServer:
        def __init__(self, _cfg) -> None:
            self.should_exit = False
            self.started = True

    async def _fake_servir(*_args, **_kwargs) -> None:
        return None

    monkeypatch.setattr(flet_patch, "asegurar_flujos_estandar", lambda: None)
    monkeypatch.setattr(flet_patch, "configurar_logging", lambda: None)
    monkeypatch.setattr(flet_patch, "iniciar_planificador", lambda: None)
    monkeypatch.setattr(flet_patch, "resolver_instancia_unica", lambda *_a: False)
    monkeypatch.setattr(flet_patch, "crear_aplicacion_asgi", lambda *_a, **_kw: object())
    monkeypatch.setattr(flet_patch, "_imprimir_banner_red", lambda *_a: None)
    monkeypatch.setattr(flet_patch, "_servir_uvicorn_con_apertura", _fake_servir)
    monkeypatch.setattr(flet_patch.uvicorn, "Config", _fake_config)
    monkeypatch.setattr(flet_patch.uvicorn, "Server", _FakeServer)

    flet_patch.iniciar_servidor_web(
        lambda _p: None,
        modo_web=True,
        https=False,
        abrir_navegador=False,
        con_tray=False,
    )

    assert int(capturado["ws_max_size"]) >= 32 * 1024 * 1024
    assert float(capturado["ws_ping_timeout"]) >= 60.0

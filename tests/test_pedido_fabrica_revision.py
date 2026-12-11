"""Pruebas de la revisión previa y generación confirmada del pedido a fábrica."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import openpyxl
import pytest

from src.core.exceptions import (
    PedidoFabricaDesactualizadoError,
    PedidoFabricaError,
)
from src.stock.pedido_fabrica_generacion import (
    ACCION_AUDITORIA,
    generar_pedido_fabrica_confirmado,
    recolectar_items_pedido_fabrica,
)
from src.stock.pedido_fabrica_revision import (
    construir_revision,
    validar_cantidades,
    calcular_huella,
)
from src.stock.replenishment import (
    generar_pedido_sugerido_fabrica_excel,
    ruta_pedido_fabrica_por_defecto,
)


def _items() -> list[dict]:
    return [
        {
            "code": "A1",
            "name": "Caja chica",
            "stock": 2,
            "stock_minimo": 10,
            "stock_maximo": 40,
            "cantidad_sugerida_pedir": 38,
            "estado_inventario": "QUIEBRE INMINENTE",
            "unidades_backorder": 0,
        },
        {
            "code": "B2",
            "name": "Bolsa grande",
            "stock": 0,
            "stock_minimo": 5,
            "stock_maximo": 20,
            "cantidad_sugerida_pedir": 20,
            "estado_inventario": "AGOTADO",
            "unidades_backorder": 3,
        },
        {
            "code": "C3",
            "name": "Sin reposición",
            "stock": 50,
            "stock_minimo": 10,
            "stock_maximo": 60,
            "cantidad_sugerida_pedir": 0,
            "estado_inventario": "OK",
            "unidades_backorder": 0,
        },
    ]


class FakeStockManager:
    def __init__(self, items: list[dict], ruta_excel_base: Path) -> None:
        self.items = [dict(i) for i in items]
        self.ruta_excel_base = Path(ruta_excel_base)
        self.llamadas: list[dict] = []

    def obtener_items_pedido_fabrica(self, solo_criticos: bool = True) -> list[dict]:
        return [dict(i) for i in self.items]

    def obtener_analisis_reposicion(self, solo_criticos: bool = True) -> list[dict]:
        return [dict(i) for i in self.items]

    def generar_pedido_sugerido_fabrica(
        self,
        ruta_salida: Path | str | None = None,
        solo_criticos: bool = True,
        cantidades_confirmadas: dict[str, int] | None = None,
    ) -> Path:
        self.llamadas.append(
            {
                "ruta_salida": ruta_salida,
                "cantidades": dict(cantidades_confirmadas or {}),
            }
        )
        if ruta_salida is None:
            destino = ruta_pedido_fabrica_por_defecto(self.ruta_excel_base)
        else:
            destino = Path(ruta_salida)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text("planilla", encoding="utf-8")
        return destino


class FakeOrderStore:
    def __init__(self, fallar: bool = False) -> None:
        self.fallar = fallar
        self.registros: list[tuple[str, str, str]] = []

    def registrar_auditoria(self, usuario: str, accion: str, detalle: str) -> None:
        if self.fallar:
            raise RuntimeError("auditoría no disponible")
        self.registros.append((usuario, accion, detalle))


class FakePage:
    def __init__(self, width: int = 1200) -> None:
        self.width = width
        self.dialogos: list = []
        self.updates = 0

    def show_dialog(self, dialogo) -> None:
        self.dialogos.append(dialogo)

    def pop_dialog(self) -> None:
        if self.dialogos:
            self.dialogos.pop()

    def update(self) -> None:
        self.updates += 1


class FakeInterfaz:
    def __init__(self, rol: str = "administrador", width: int = 1200) -> None:
        self.page = FakePage(width)
        self.usuario_actual = SimpleNamespace(username="admin", role=rol)
        self.n = self.usuario_actual
        self.modo_oscuro = True
        self.texto = "#FFFFFF"
        self.secundario = "#94A3B8"
        self.superficie = "#111827"
        self.borde = "#334155"
        self.ruta_excel_base = Path("C:/tmp/Productos.xlsx")
        self.menu = SimpleNamespace(ruta_excel_base=self.ruta_excel_base)
        self.notificaciones: list[str] = []
        self.informes: list[Path] = []
        self.roles_exigidos: list[tuple] = []
        self.permiso = rol == "administrador"

    def exigir_roles(self, *roles) -> bool:
        self.roles_exigidos.append(roles)
        return self.permiso

    def notificar(self, mensaje, color=None) -> None:
        self.notificaciones.append(str(mensaje))

    def actualizar_estado(self) -> None:
        pass

    def seleccionar_informe(self, ruta) -> None:
        self.informes.append(Path(ruta))

    def boton_dialogo(self, texto, accion=None, **_kwargs):
        import flet as ft

        return ft.Button(content=texto, on_click=accion)


# ---------------------------------------------------------------------------
# T-11 · Dominio puro
# ---------------------------------------------------------------------------


def test_revision_sin_cambios_iguala_sugerida() -> None:
    revision = construir_revision(_items())

    assert [linea.codigo for linea in revision.lineas] == ["A1", "B2"]
    assert revision.total_sugerido == 58
    assert revision.total_confirmado == 58
    assert revision.productos == 2
    assert revision.hay_ajustes is False
    assert revision.lineas_ajustadas == ()
    assert validar_cantidades(revision) == []


def test_revision_con_ajustes_calcula_diferencia_y_excluidas() -> None:
    revision = construir_revision(_items(), {"A1": 25, "B2": 0})

    assert revision.total_confirmado == 25
    assert revision.diferencia == -33
    assert revision.productos == 1
    assert revision.hay_ajustes is True
    assert [linea.codigo for linea in revision.lineas_ajustadas] == ["A1", "B2"]
    b2 = next(linea for linea in revision.lineas if linea.codigo == "B2")
    assert b2.excluida is True
    assert b2.diferencia == -20
    assert validar_cantidades(revision) == []


def test_revision_rechaza_codigos_desconocidos() -> None:
    with pytest.raises(PedidoFabricaError):
        construir_revision(_items(), {"ZZ": 5})


def test_validar_cantidades_rechaza_negativos_y_no_enteros() -> None:
    negativa = construir_revision(_items(), {"A1": -1})
    assert any("negativa" in error for error in validar_cantidades(negativa))

    with pytest.raises(PedidoFabricaError):
        construir_revision(_items(), {"A1": 2.5})


def test_validar_cantidades_aplica_limites() -> None:
    revision = construir_revision(_items(), {"A1": 5})

    assert any(
        "supera el máximo" in error
        for error in validar_cantidades(revision, max_linea=4)
    )
    assert any(
        "supera el máximo" in error
        for error in validar_cantidades(revision, max_total=3)
    )
    assert validar_cantidades(revision, max_linea=20, max_total=25) == []


def test_validar_cantidades_rechaza_pedido_vacio() -> None:
    revision = construir_revision(_items(), {"A1": 0, "B2": 0})
    assert validar_cantidades(revision) == [
        "El pedido no tiene productos: asigná cantidad a al menos uno."
    ]


def test_validar_cantidades_rechaza_sin_reposicion() -> None:
    assert validar_cantidades(construir_revision([])) == [
        "No hay productos que requieran reposición."
    ]


def test_huella_es_estable_y_sensible() -> None:
    items = _items()
    assert calcular_huella(items) == calcular_huella(list(reversed(items)))

    items[0]["stock"] = 99
    assert calcular_huella(items) != calcular_huella(_items())


# ---------------------------------------------------------------------------
# T-12 · Servicio de confirmación
# ---------------------------------------------------------------------------


def _servicio(tmp_path: Path, *, items=None, fallar_auditoria: bool = False):
    sm = FakeStockManager(items or _items(), tmp_path / "Productos.xlsx")
    store = FakeOrderStore(fallar=fallar_auditoria)
    return sm, store


def test_recolectar_items_devuelve_huella(tmp_path: Path) -> None:
    sm = FakeStockManager(_items(), tmp_path / "Productos.xlsx")
    items, huella = recolectar_items_pedido_fabrica(sm)

    assert len(items) == 3
    assert huella == calcular_huella(_items())


def test_generacion_sin_ajustes_no_exige_observacion(tmp_path: Path) -> None:
    sm, store = _servicio(tmp_path)
    destino = tmp_path / "Pedido_Fabrica.xlsx"
    _, huella = recolectar_items_pedido_fabrica(sm)

    ruta = generar_pedido_fabrica_confirmado(
        stock_manager=sm,
        order_store=store,
        usuario="admin",
        cantidades={},
        observacion="",
        huella_esperada=huella,
        ruta_salida=destino,
    )

    assert ruta == destino
    assert destino.exists()
    assert len(store.registros) == 1
    usuario, accion, detalle = store.registros[0]
    assert usuario == "admin"
    assert accion == ACCION_AUDITORIA
    assert "sugerido=58" in detalle and "confirmado=58" in detalle
    assert not list(tmp_path.glob("*_tmp_*"))


def test_generacion_con_ajustes_audita_sugerido_y_confirmado(tmp_path: Path) -> None:
    sm, store = _servicio(tmp_path)
    destino = tmp_path / "Pedido_Fabrica.xlsx"
    _, huella = recolectar_items_pedido_fabrica(sm)

    generar_pedido_fabrica_confirmado(
        stock_manager=sm,
        order_store=store,
        usuario="admin",
        cantidades={"A1": 30, "B2": 0},
        observacion="  sobrante   en tránsito ",
        huella_esperada=huella,
        ruta_salida=destino,
    )

    detalle = store.registros[0][2]
    assert "sugerido=58" in detalle
    assert "confirmado=30" in detalle
    assert "ajustes=2" in detalle
    assert "observacion=sobrante en tránsito" in detalle
    assert "A1:38->30" in detalle and "B2:20->0" in detalle
    assert sm.llamadas[0]["cantidades"] == {"A1": 30, "B2": 0}


def test_generacion_rechaza_ajuste_sin_observacion(tmp_path: Path) -> None:
    sm, store = _servicio(tmp_path)
    destino = tmp_path / "Pedido_Fabrica.xlsx"
    _, huella = recolectar_items_pedido_fabrica(sm)

    with pytest.raises(PedidoFabricaError):
        generar_pedido_fabrica_confirmado(
            stock_manager=sm,
            order_store=store,
            usuario="admin",
            cantidades={"A1": 10},
            observacion="   ",
            huella_esperada=huella,
            ruta_salida=destino,
        )

    assert not destino.exists()
    assert store.registros == []
    assert not list(tmp_path.glob("*_tmp_*"))


def test_generacion_rechaza_huella_desactualizada(tmp_path: Path) -> None:
    sm, store = _servicio(tmp_path)

    with pytest.raises(PedidoFabricaDesactualizadoError):
        generar_pedido_fabrica_confirmado(
            stock_manager=sm,
            order_store=store,
            usuario="admin",
            cantidades={},
            observacion="",
            huella_esperada="huella-vieja",
            ruta_salida=tmp_path / "Pedido.xlsx",
        )

    assert sm.llamadas == []
    assert store.registros == []


def test_generacion_rechaza_usuario_vacio(tmp_path: Path) -> None:
    sm, store = _servicio(tmp_path)

    with pytest.raises(PedidoFabricaError):
        generar_pedido_fabrica_confirmado(
            stock_manager=sm,
            order_store=store,
            usuario="  ",
            cantidades={},
            observacion="",
            huella_esperada="",
            ruta_salida=tmp_path / "Pedido.xlsx",
        )


def test_fallo_de_auditoria_no_deja_planilla(tmp_path: Path) -> None:
    sm, store = _servicio(tmp_path, fallar_auditoria=True)
    destino = tmp_path / "Pedido_Fabrica.xlsx"
    _, huella = recolectar_items_pedido_fabrica(sm)

    with pytest.raises(RuntimeError):
        generar_pedido_fabrica_confirmado(
            stock_manager=sm,
            order_store=store,
            usuario="admin",
            cantidades={},
            observacion="",
            huella_esperada=huella,
            ruta_salida=destino,
        )

    assert not destino.exists()
    assert not list(tmp_path.glob("*_tmp_*"))


def test_ruta_por_defecto_no_sobrescribe(tmp_path: Path, monkeypatch) -> None:
    base = tmp_path / "Productos.xlsx"

    class _FechaFija:
        @staticmethod
        def now():
            return SimpleNamespace(strftime=lambda _fmt: "20260101_101010")

    monkeypatch.setattr("src.stock.replenishment.datetime", _FechaFija)

    primera = ruta_pedido_fabrica_por_defecto(base)
    primera.write_text("x", encoding="utf-8")
    segunda = ruta_pedido_fabrica_por_defecto(base)

    assert primera != segunda
    assert primera.exists()


# ---------------------------------------------------------------------------
# T-13 · UI y SoD
# ---------------------------------------------------------------------------


def test_vista_previa_no_genera_archivos_al_abrir(tmp_path: Path) -> None:
    from src.ui.dialogs.pedido_fabrica_revision import mostrar_revision_pedido_fabrica

    interfaz = FakeInterfaz()
    sm = FakeStockManager(_items(), tmp_path / "Productos.xlsx")
    store = FakeOrderStore()
    _, huella = recolectar_items_pedido_fabrica(sm)

    mostrar_revision_pedido_fabrica(
        interfaz,
        stock_manager=sm,
        order_store=store,
        items=_items(),
        huella=huella,
        al_confirmar=lambda *_: None,
    )

    assert len(interfaz.page.dialogos) == 1
    assert sm.llamadas == []
    assert store.registros == []
    dialogo = interfaz.page.dialogos[0]
    assert len(dialogo.actions) == 2


def test_vista_previa_sin_reposicion_informa_y_no_permite_generar() -> None:
    from src.ui.dialogs.pedido_fabrica_revision import mostrar_revision_pedido_fabrica

    interfaz = FakeInterfaz()
    sm = FakeStockManager([], Path("C:/tmp/Productos.xlsx"))
    store = FakeOrderStore()

    mostrar_revision_pedido_fabrica(
        interfaz,
        stock_manager=sm,
        order_store=store,
        items=[],
        huella=calcular_huella([]),
        al_confirmar=lambda *_: None,
    )

    dialogo = interfaz.page.dialogos[0]
    assert len(dialogo.actions) == 1
    assert sm.llamadas == []


def test_entrada_rechaza_rol_no_autorizado(tmp_path: Path, monkeypatch) -> None:
    from src.ui.dialogs import dlg_pedido_fabrica as modulo

    interfaz = FakeInterfaz(rol="operador")
    interfaz.permiso = False
    sm = FakeStockManager(_items(), tmp_path / "Productos.xlsx")
    monkeypatch.setattr(modulo, "_get_stock_manager", lambda _i=None: (lambda _r: sm))
    monkeypatch.setattr(modulo, "mostrar_revision_pedido_fabrica", lambda *a, **k: None)

    modulo.generar_pedido_fabrica(interfaz)

    assert interfaz.page.dialogos == []
    assert sm.llamadas == []


def test_kill_switch_restaura_generacion_directa(tmp_path: Path, monkeypatch) -> None:
    from src.ui.dialogs import dlg_pedido_fabrica as modulo

    interfaz = FakeInterfaz()
    sm = FakeStockManager(_items(), tmp_path / "Productos.xlsx")
    monkeypatch.setattr(modulo, "_get_stock_manager", lambda _i=None: (lambda _r: sm))
    monkeypatch.setenv(modulo.KILL_SWITCH, "0")

    modulo.generar_pedido_fabrica(interfaz)

    assert len(sm.llamadas) == 1
    assert interfaz.informes
    assert len(interfaz.page.dialogos) == 1


def test_kill_switch_activo_abre_vista_previa(tmp_path: Path, monkeypatch) -> None:
    from src.ui.dialogs import dlg_pedido_fabrica as modulo

    interfaz = FakeInterfaz()
    sm = FakeStockManager(_items(), tmp_path / "Productos.xlsx")
    monkeypatch.setattr(modulo, "_get_stock_manager", lambda _i=None: (lambda _r: sm))
    monkeypatch.setenv(modulo.KILL_SWITCH, "1")

    modulo.generar_pedido_fabrica(interfaz)

    assert sm.llamadas == []
    assert len(interfaz.page.dialogos) == 1


# ---------------------------------------------------------------------------
# T-14 · Regresión de la planilla Excel
# ---------------------------------------------------------------------------


def _leer_planilla(ruta: Path) -> tuple[list[int], int]:
    wb = openpyxl.load_workbook(ruta)
    ws = wb["Pedido a Fabrica"]
    fila = 5
    cantidades: list[int] = []
    while ws.cell(row=fila, column=1).value not in (None, ""):
        cantidades.append(int(ws.cell(row=fila, column=6).value))
        fila += 1
    total = int(ws.cell(row=fila, column=6).value)
    wb.close()
    return cantidades, total


def test_planilla_sin_override_mantiene_comportamiento(tmp_path: Path) -> None:
    ruta = generar_pedido_sugerido_fabrica_excel(
        _items(),
        tmp_path / "Productos.xlsx",
        ruta_salida=tmp_path / "sin_override.xlsx",
    )

    cantidades, total = _leer_planilla(ruta)
    assert cantidades == [38, 20]
    assert total == 58


def test_planilla_con_override_usa_cantidades_confirmadas(tmp_path: Path) -> None:
    ruta = generar_pedido_sugerido_fabrica_excel(
        _items(),
        tmp_path / "Productos.xlsx",
        ruta_salida=tmp_path / "con_override.xlsx",
        cantidad_pedir_override={"A1": 25, "B2": 0},
    )

    cantidades, total = _leer_planilla(ruta)
    assert cantidades == [25]
    assert total == 25

"""Carga y clasificación en solo lectura de registros y documentos para el rol Consulta."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import flet as ft

from ...paths import application_root, get_data_dir, get_descuentos_dir
from ..theme import ROJO

CATEGORIAS_CONSULTA = (
    "pedidos_preparados",
    "fabrica",
    "mercado_libre",
    "mercado_full",
)

EXTENSIONES_DOCUMENTO_CONSULTA = frozenset({".pdf", ".xlsx", ".xls", ".csv", ".docx"})


@dataclass
class RegistroConsulta:
    """Ítem unificado de solo lectura para cualquiera de las 4 tarjetas del rol Consulta."""

    categoria: str
    titulo: str
    subtitulo: str
    fecha: str
    estado: str
    color_estado: Any
    usuario: str = ""
    ruta_documento: Path | None = None
    resumen_extra: list[tuple[str, str]] = field(default_factory=list)
    items_detalle: list[dict[str, Any]] = field(default_factory=list)
    tipo_origen: str = "documento"
    origen_id: int | None = None


def _normalizar_fecha_iso(valor: str | None) -> str:
    txt = str(valor or "").strip()
    return txt[:16].replace("T", " ") if txt else ""


def _fecha_desde_mtime(ruta: Path) -> str:
    try:
        return datetime.fromtimestamp(ruta.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    except OSError:
        return ""


def _resolver_ruta_existente(valor: str | None, carpetas_base: list[Path]) -> Path | None:
    raw = str(valor or "").strip()
    if not raw:
        return None
    candidato = Path(raw)
    if candidato.is_file():
        return candidato
    nombre = candidato.name
    for base in carpetas_base:
        for opcion in (base / raw, base / nombre):
            if opcion.is_file():
                return opcion
    return None


def _color_estado_oms(estado: str) -> Any:
    est = (estado or "").strip().lower()
    if est in ("entregado", "completado", "cerrado", "finalizado"):
        return ft.Colors.GREEN_400
    if est in ("despachado", "parcialmente_despachado", "en_proceso"):
        return ft.Colors.BLUE_400
    if est in ("en_backorder", "pendiente", "armado"):
        return ft.Colors.AMBER_400
    if est in ("anulado", "cancelado", "devuelto"):
        return ft.Colors.RED_400
    return ROJO


def _listar_documentos_fabrica() -> list[Path]:
    rutas: list[Path] = []
    vistos: set[Path] = set()
    for carpeta in (application_root() / "Fabrica", get_descuentos_dir() / "Fabrica"):
        if not carpeta.is_dir():
            continue
        try:
            for arch in carpeta.rglob("*"):
                if not arch.is_file() or arch.suffix.lower() not in EXTENSIONES_DOCUMENTO_CONSULTA:
                    continue
                res = arch.resolve()
                if res not in vistos:
                    vistos.add(res)
                    rutas.append(arch)
        except OSError:
            continue
    rutas.sort(key=_fecha_desde_mtime, reverse=True)
    return rutas[:60]


def _clasificar_archivo_informe(ruta: Path) -> str:
    nombre = ruta.name.lower()
    ruta_str = str(ruta).lower()
    if "fabrica" in nombre or "fabrica" in ruta_str:
        return "fabrica"
    if "full" in nombre or "mercado_full" in ruta_str:
        return "mercado_full"
    if "mercado" in nombre or "meli" in nombre or "_ml" in nombre or "ml_" in nombre:
        return "mercado_libre"
    return "pedidos_preparados"


def _coincide_filtros(
    reg: RegistroConsulta,
    *,
    texto_norm: str,
    fecha_desde: str,
    fecha_hasta: str,
) -> bool:
    if texto_norm:
        cuerpo = " ".join(
            [
                reg.titulo,
                reg.subtitulo,
                reg.estado,
                reg.usuario,
                reg.ruta_documento.name if reg.ruta_documento else "",
            ]
        ).lower()
        if texto_norm not in cuerpo:
            return False

    fecha_dia = (reg.fecha or "")[:10]
    if fecha_desde and fecha_dia and fecha_dia < fecha_desde:
        return False
    return not (fecha_hasta and fecha_dia and fecha_dia > fecha_hasta)


def _agregar_pedidos(
    order_store: Any,
    buckets: dict[str, list[RegistroConsulta]],
    carpetas_docs: list[Path],
    archivos_referenciados: set[str],
) -> None:
    if order_store is None or not hasattr(order_store, "listar_pedidos"):
        return
    try:
        pedidos = order_store.listar_pedidos(limit=150)
    except Exception:
        return
    for ped in pedidos:
        canal_p = str(getattr(ped, "canal", "") or "").lower()
        tipo_p = str(getattr(ped, "tipo_archivo", "") or getattr(ped, "tipo", "") or "").lower()
        if canal_p == "full":
            cat = "mercado_full"
        elif canal_p == "mercado_libre" or tipo_p in ("docx", "ml", "mercado_libre", "mercadolibre"):
            cat = "mercado_libre"
        else:
            cat = "pedidos_preparados"
        estado_p = str(getattr(ped, "estado_ciclo", "") or getattr(ped, "estado_despacho", "") or "armado")
        ruta_p = (
            _resolver_ruta_existente(getattr(ped, "archivo_descuento", ""), carpetas_docs)
            or _resolver_ruta_existente(getattr(ped, "nombre_archivo", ""), carpetas_docs)
            or _resolver_ruta_existente(getattr(ped, "archivo_fuente", ""), carpetas_docs)
        )
        if ruta_p is not None:
            archivos_referenciados.add(ruta_p.name.lower())
        cliente_txt = getattr(ped, "cliente", "") or "Sin cliente"
        nota_txt = getattr(ped, "nota_pedido", "") or f"ID-{getattr(ped, 'id', '')}"
        bultos = int(getattr(ped, "bultos", 1) or 1)
        usuario = str(getattr(ped, "armador", "") or getattr(ped, "usuario", "") or "")
        transporte = str(getattr(ped, "logistica", "") or getattr(ped, "transporte", "") or "No especificado")
        guia = str(getattr(ped, "numero_guia", "") or "-")
        buckets[cat].append(
            RegistroConsulta(
                categoria=cat,
                titulo=f"Remito #{nota_txt} · {cliente_txt}",
                subtitulo=f"{bultos} bulto(s) · {transporte} · @{usuario or 'sistema'}",
                fecha=_normalizar_fecha_iso(getattr(ped, "created_at", "")),
                estado=estado_p.replace("_", " ").upper(),
                color_estado=_color_estado_oms(estado_p),
                usuario=usuario,
                ruta_documento=ruta_p,
                resumen_extra=[
                    ("Remito / Pedido", str(nota_txt)),
                    ("Cliente", cliente_txt),
                    ("Estado", estado_p.replace("_", " ").upper()),
                    ("Bultos", str(bultos)),
                    ("Logística", transporte),
                    ("Guía", guia),
                    ("Armador", f"@{usuario}" if usuario else "-"),
                ],
                tipo_origen="pedido",
                origen_id=getattr(ped, "id", None),
            )
        )


def _agregar_planes_fabrica(
    order_store: Any,
    buckets: dict[str, list[RegistroConsulta]],
    carpetas_docs: list[Path],
    archivos_referenciados: set[str],
) -> None:
    if order_store is None or not hasattr(order_store, "listar_planes_ingreso_fabrica"):
        return
    try:
        planes = order_store.listar_planes_ingreso_fabrica()
    except Exception:
        return
    for plan in planes[:60]:
        arch_nombre = str(plan.get("archivo_remito") or plan.get("archivo_nombre") or plan.get("nombre_remito") or "")
        ruta_f = _resolver_ruta_existente(arch_nombre, carpetas_docs)
        if ruta_f is not None:
            archivos_referenciados.add(ruta_f.name.lower())
        estado_f = str(plan.get("estado") or "pendiente")
        porc = float(plan.get("porcentaje") or 0)
        esperados = int(plan.get("articulos_esperados") or 0)
        ingresados = int(plan.get("articulos_ingresados") or 0)
        creador = str(plan.get("creado_por") or "")
        titulo_f = str(plan.get("nombre_remito") or f"Plan Fábrica #{plan.get('id', '')}")
        buckets["fabrica"].append(
            RegistroConsulta(
                categoria="fabrica",
                titulo=titulo_f,
                subtitulo=f"Avance {porc:.0f}% ({ingresados}/{esperados} un.) · @{creador or 'sistema'}",
                fecha=_normalizar_fecha_iso(plan.get("created_at")),
                estado=estado_f.replace("_", " ").upper(),
                color_estado=_color_estado_oms(estado_f),
                usuario=creador,
                ruta_documento=ruta_f,
                resumen_extra=[
                    ("Remito Fábrica", titulo_f),
                    ("Estado", estado_f.replace("_", " ").upper()),
                    ("Avance", f"{porc:.1f}% ({ingresados}/{esperados} unidades)"),
                    ("Planificado por", f"@{creador}" if creador else "-"),
                    ("Picker asignado", str(plan.get("picker_asignado") or "-")),
                ],
                tipo_origen="plan_fabrica",
                origen_id=plan.get("id"),
            )
        )


def _agregar_planes_full(
    order_store: Any,
    buckets: dict[str, list[RegistroConsulta]],
    carpetas_docs: list[Path],
    archivos_referenciados: set[str],
) -> None:
    if order_store is None or not hasattr(order_store, "listar_planes_mercado_full"):
        return
    try:
        planes = order_store.listar_planes_mercado_full()
    except Exception:
        return
    for plan in planes[:60]:
        ruta_fl = _resolver_ruta_existente(str(plan.get("archivo_excel") or ""), carpetas_docs)
        if ruta_fl is not None:
            archivos_referenciados.add(ruta_fl.name.lower())
        estado_fl = str(plan.get("estado") or "pendiente")
        porc = float(plan.get("porcentaje") or 0)
        totales = int(plan.get("articulos_totales") or 0)
        pickeados = int(plan.get("articulos_pickeados") or 0)
        creador = str(plan.get("creado_por") or "")
        nombre_envio = str(plan.get("nombre_envio") or f"Envío Full #{plan.get('id', '')}")
        buckets["mercado_full"].append(
            RegistroConsulta(
                categoria="mercado_full",
                titulo=nombre_envio,
                subtitulo=f"Avance {porc:.0f}% ({pickeados}/{totales} un.) · @{creador or 'sistema'}",
                fecha=_normalizar_fecha_iso(plan.get("created_at")),
                estado=estado_fl.replace("_", " ").upper(),
                color_estado=_color_estado_oms(estado_fl),
                usuario=creador,
                ruta_documento=ruta_fl,
                resumen_extra=[
                    ("Envío Full", nombre_envio),
                    ("Estado", estado_fl.replace("_", " ").upper()),
                    ("Avance", f"{porc:.1f}% ({pickeados}/{totales} unidades)"),
                    ("Creado por", f"@{creador}" if creador else "-"),
                    ("Picker", str(plan.get("picker_asignado") or "-")),
                ],
                tipo_origen="plan_full",
                origen_id=plan.get("id"),
            )
        )


def _agregar_cierres_mercado(
    order_store: Any,
    buckets: dict[str, list[RegistroConsulta]],
    carpetas_docs: list[Path],
    archivos_referenciados: set[str],
) -> None:
    if order_store is None or not hasattr(order_store, "listar_cierres_mercado"):
        return
    try:
        cierres = order_store.listar_cierres_mercado(limit=60)
    except Exception:
        return
    for cm in cierres:
        tipo_m = str(getattr(cm, "tipo_mercado", "") or "").lower()
        cat_m = "mercado_full" if "full" in tipo_m else "mercado_libre"
        ruta_cm = (
            _resolver_ruta_existente(getattr(cm, "archivo_pdf", ""), carpetas_docs)
            or _resolver_ruta_existente(getattr(cm, "archivo_excel", ""), carpetas_docs)
        )
        if ruta_cm is not None:
            archivos_referenciados.add(ruta_cm.name.lower())
        usr_m = str(getattr(cm, "usuario", "") or "")
        cant_p = int(getattr(cm, "cantidad_pedidos", 0) or 0)
        arts = int(getattr(cm, "articulos_totales", 0) or 0)
        buckets[cat_m].append(
            RegistroConsulta(
                categoria=cat_m,
                titulo=f"Cierre {getattr(cm, 'tipo_mercado', 'Mercado')} #{getattr(cm, 'id', '')}",
                subtitulo=f"{cant_p} pedido(s) · {arts} artículo(s) · @{usr_m or 'sistema'}",
                fecha=_normalizar_fecha_iso(getattr(cm, "created_at", "")),
                estado="CERRADO",
                color_estado=ft.Colors.GREEN_400,
                usuario=usr_m,
                ruta_documento=ruta_cm,
                resumen_extra=[
                    ("Cierre #", str(getattr(cm, "id", ""))),
                    ("Canal", str(getattr(cm, "tipo_mercado", ""))),
                    ("Pedidos", str(cant_p)),
                    ("Artículos totales", str(arts)),
                    ("Resumen", str(getattr(cm, "resumen_pedidos", "") or "-")),
                    ("Usuario", f"@{usr_m}" if usr_m else "-"),
                ],
                tipo_origen="cierre_mercado",
                origen_id=getattr(cm, "id", None),
            )
        )


def _agregar_documentos_sueltos(
    interfaz: Any,
    buckets: dict[str, list[RegistroConsulta]],
    archivos_referenciados: set[str],
) -> None:
    informes_lista = list(getattr(interfaz, "informes", []) or [])
    vistos_paths: set[str] = set()
    for arch in [*_listar_documentos_fabrica(), *informes_lista]:
        if not isinstance(arch, Path):
            continue
        nombre_low = arch.name.lower()
        if nombre_low in archivos_referenciados or nombre_low in vistos_paths:
            continue
        if nombre_low.startswith("productos") and arch.suffix.lower() in (".xlsx", ".xls", ".xlsm"):
            continue
        if "rotulos" in str(arch).lower() or "stockfisico" in str(arch).lower():
            continue
        vistos_paths.add(nombre_low)
        cat_doc = _clasificar_archivo_informe(arch)
        fecha_doc = _fecha_desde_mtime(arch)
        buckets[cat_doc].append(
            RegistroConsulta(
                categoria=cat_doc,
                titulo=arch.name,
                subtitulo=f"Documento {arch.suffix.upper().lstrip('.')} · {arch.parent.name}",
                fecha=fecha_doc,
                estado="DOCUMENTO",
                color_estado=ft.Colors.CYAN_400,
                ruta_documento=arch,
                resumen_extra=[
                    ("Archivo", arch.name),
                    ("Carpeta", arch.parent.name),
                    ("Última modificación", fecha_doc or "-"),
                ],
                tipo_origen="documento",
            )
        )


def cargar_registros_consulta(
    interfaz: Any,
    *,
    texto: str = "",
    fecha_desde: str = "",
    fecha_hasta: str = "",
) -> dict[str, list[RegistroConsulta]]:
    """Recopila y clasifica registros solo lectura en 4 categorías para el rol Consulta."""
    buckets: dict[str, list[RegistroConsulta]] = {cat: [] for cat in CATEGORIAS_CONSULTA}
    order_store = getattr(interfaz, "order_store", None)
    data_dir = get_data_dir()
    desc_dir = get_descuentos_dir()
    carpetas_docs = [
        data_dir / "pedidos_archivos",
        data_dir / "informes",
        desc_dir / "descuentos",
        desc_dir / "Fabrica",
        application_root() / "Fabrica",
        desc_dir,
    ]
    archivos_referenciados: set[str] = set()

    _agregar_pedidos(order_store, buckets, carpetas_docs, archivos_referenciados)
    _agregar_planes_fabrica(order_store, buckets, carpetas_docs, archivos_referenciados)
    _agregar_planes_full(order_store, buckets, carpetas_docs, archivos_referenciados)
    _agregar_cierres_mercado(order_store, buckets, carpetas_docs, archivos_referenciados)
    _agregar_documentos_sueltos(interfaz, buckets, archivos_referenciados)

    texto_norm = texto.strip().lower()
    desde_norm = fecha_desde.strip()[:10]
    hasta_norm = fecha_hasta.strip()[:10]

    resultado: dict[str, list[RegistroConsulta]] = {}
    for cat in CATEGORIAS_CONSULTA:
        filtrados = [
            r
            for r in buckets[cat]
            if _coincide_filtros(r, texto_norm=texto_norm, fecha_desde=desde_norm, fecha_hasta=hasta_norm)
        ]
        filtrados.sort(key=lambda r: r.fecha or "", reverse=True)
        resultado[cat] = filtrados[:50]
    return resultado


def obtener_items_detalle_consulta(order_store: Any, reg: RegistroConsulta) -> list[dict[str, Any]]:
    """Obtiene los renglones de artículos en solo lectura para la ficha modal del registro."""
    if reg.items_detalle:
        return reg.items_detalle
    if order_store is None or reg.origen_id is None:
        return []
    try:
        if reg.tipo_origen == "pedido" and hasattr(order_store, "obtener_items_pedido"):
            return [
                {
                    "codigo": getattr(it, "codigo", "") or (it.get("codigo", "") if isinstance(it, dict) else ""),
                    "descripcion": getattr(it, "descripcion", "") or (it.get("descripcion", "") if isinstance(it, dict) else ""),
                    "cantidad": getattr(it, "cantidad", 0) if not isinstance(it, dict) else it.get("cantidad", 0),
                }
                for it in (order_store.obtener_items_pedido(reg.origen_id) or [])
            ]
        if reg.tipo_origen == "plan_fabrica" and hasattr(order_store, "obtener_items_plan_ingreso_fabrica"):
            return [
                {
                    "codigo": str(it.get("codigo", "")),
                    "descripcion": str(it.get("descripcion", "")),
                    "cantidad": f"{it.get('cantidad_ingresada', 0)}/{it.get('cantidad_esperada', 0)}",
                }
                for it in (order_store.obtener_items_plan_ingreso_fabrica(reg.origen_id) or [])
            ]
        if reg.tipo_origen == "plan_full" and hasattr(order_store, "obtener_items_plan_full"):
            return [
                {
                    "codigo": str(it.get("codigo", "")),
                    "descripcion": str(it.get("descripcion", "")),
                    "cantidad": f"{it.get('cantidad_pickeada', 0)}/{it.get('cantidad_solicitada', 0)}",
                }
                for it in (order_store.obtener_items_plan_full(reg.origen_id) or [])
            ]
    except Exception:
        return []
    return []

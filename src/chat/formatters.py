"""Formateadores de respuestas operativas (stock, críticos, planes Full/Fábrica, bandeja y analítica)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, Sequence

from .intent_parser import normalizar_texto

_STOPWORDS_SUSTITUTOS = {
    "de", "del", "la", "las", "el", "los", "en", "con", "y", "o", "a", "al", "para", "por",
    "un", "una", "unos", "unas", "sin", "sobre", "x", "mm", "cm", "mts",
}


def _leer_campo_producto(producto: Any, clave: str, default: Any = "") -> Any:
    """Lee de forma segura un atributo o clave en dict/sqlite3.Row sin usar `in row`."""
    if isinstance(producto, dict):
        return producto.get(clave, default)
    if hasattr(producto, "keys") and callable(producto.keys):
        if clave in producto.keys():
            val = producto[clave]
            return default if val is None else val
        return default
    if hasattr(producto, "__getitem__"):
        try:
            val = producto[clave]
            return default if val is None else val
        except (KeyError, IndexError, TypeError):
            return default
    val = getattr(producto, clave, default)
    return default if val is None else val


def buscar_sustitutos_disponibles(
    codigo_original: str,
    nombre_original: str,
    productos: Iterable[Any],
    limite: int = 3,
) -> list[tuple[str, str, int]]:
    """Busca productos alternativos activos con stock positivo basados en palabras clave o prefijo de código."""
    cod_orig_norm = normalizar_texto(codigo_original)
    nom_orig_norm = normalizar_texto(nombre_original)
    palabras_clave = [p for p in nom_orig_norm.split() if len(p) >= 3 and p not in _STOPWORDS_SUSTITUTOS]
    prefijo_cod = cod_orig_norm[:4] if len(cod_orig_norm) >= 4 else cod_orig_norm

    candidatos = []
    for p in productos:
        cod = str(_leer_campo_producto(p, "code", ""))
        nom = str(_leer_campo_producto(p, "name", ""))
        stk = int(_leer_campo_producto(p, "stock", 0))
        act = bool(_leer_campo_producto(p, "active", True))

        if not act or stk <= 0:
            continue

        cod_norm = normalizar_texto(cod)
        if cod_norm == cod_orig_norm:
            continue

        nom_norm = normalizar_texto(nom)
        puntos = 0

        palabras_coincidentes = sum(1 for pal in palabras_clave if pal in nom_norm)
        if palabras_coincidentes > 0:
            puntos += palabras_coincidentes * 30

        if len(prefijo_cod) >= 3 and cod_norm.startswith(prefijo_cod):
            puntos += 25

        if puntos > 0:
            candidatos.append((puntos, stk, cod, nom))

    candidatos.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [(c[2], c[3], c[1]) for c in candidatos[:limite]]


def buscar_y_formatear_stock(
    termino: str,
    productos: Iterable[Any],
) -> tuple[str, list[tuple[str, str]], str]:
    """Busca en el catálogo y devuelve `(texto, opciones_seleccionables, sku_principal)`."""
    termino_norm = normalizar_texto(termino)
    if not termino_norm:
        return (
            "Indica el código o nombre del producto a consultar. "
            "Ejemplo: `/stock 1002` o escribe directamente el código en tu siguiente mensaje.",
            [],
            "",
        )

    lista_productos = list(productos)
    coincidencias = []
    for p in lista_productos:
        codigo = str(_leer_campo_producto(p, "code", ""))
        nombre = str(_leer_campo_producto(p, "name", ""))
        stock = int(_leer_campo_producto(p, "stock", 0))
        activo = bool(_leer_campo_producto(p, "active", True))
        ubicacion = str(_leer_campo_producto(p, "ubicacion", "")).strip()

        cod_norm = normalizar_texto(codigo)
        nom_norm = normalizar_texto(nombre)

        puntos = 0
        if termino_norm == cod_norm:
            puntos += 100
        elif cod_norm.startswith(termino_norm) or termino_norm in cod_norm:
            puntos += 60

        if termino_norm in nom_norm:
            puntos += 40
        else:
            palabras_termino = termino_norm.split()
            if palabras_termino and all(palabra in nom_norm for palabra in palabras_termino):
                puntos += 25

        if puntos > 0:
            coincidencias.append((puntos, codigo, nombre, stock, activo, ubicacion))

    if not coincidencias:
        return (
            f"No encontré ningún producto que coincida con '{termino}'. "
            "Verifica el código o prueba con otra palabra clave.",
            [],
            "",
        )

    coincidencias.sort(key=lambda x: (x[0], x[3]), reverse=True)

    # Si hay coincidencia exacta por código único en el tope, mostrar ficha directa
    if len(coincidencias) == 1 or (coincidencias[0][0] >= 100 and (len(coincidencias) == 1 or coincidencias[1][0] < 100)):
        _, cod, nom, stk, act, ubic = coincidencias[0]
        estado_txt = "Activo" if act else "Inactivo"
        ubic_txt = ubic if ubic else "Sin asignar"
        extra_sustitutos = ""
        opciones: list[tuple[str, str]] = []
        if stk <= 0:
            stk_txt = f"{stk} unidades (SIN STOCK)"
            sustitutos = buscar_sustitutos_disponibles(cod, nom, lista_productos, limite=3)
            if sustitutos:
                items_sust = "\n".join(
                    f"• {idx}. [{s_cod}] {s_nom[:35]} ({s_stk} un.)"
                    for idx, (s_cod, s_nom, s_stk) in enumerate(sustitutos, start=1)
                )
                extra_sustitutos = (
                    f"\n\n💡 Alternativas sugeridas con stock:\n{items_sust}\n"
                    "Puedes responder con el número (ej. `1`) para ver el detalle y ubicación."
                )
                opciones = [(s_cod, s_nom) for s_cod, s_nom, _ in sustitutos]
        elif stk <= 5:
            stk_txt = f"{stk} unidades (STOCK BAJO)"
        else:
            stk_txt = f"{stk} unidades"

        texto = (
            "📦 Producto Encontrado:\n"
            f"• Código: {cod}\n"
            f"• Descripción: {nom}\n"
            f"• Stock disponible: {stk_txt}\n"
            f"• Ubicación: {ubic_txt}\n"
            f"• Estado: {estado_txt}"
            f"{extra_sustitutos}"
        )
        return texto, opciones, cod

    lineas = [f"🔍 Encontré {len(coincidencias)} productos relacionados con '{termino}':\n"]
    opciones_multi: list[tuple[str, str]] = []
    for idx, (_, cod, nom, stk, _, ubic) in enumerate(coincidencias[:5], start=1):
        alerta = " [SIN STOCK]" if stk <= 0 else (" [BAJO]" if stk <= 5 else "")
        ubic_tag = f" · Ubic: {ubic}" if ubic else ""
        lineas.append(f"• {idx}. [{cod}] {nom[:34]} -> {stk} un.{alerta}{ubic_tag}")
        opciones_multi.append((cod, nom))

    if len(coincidencias) > 5:
        lineas.append(f"\n... y {len(coincidencias) - 5} coincidencias más.")
    lineas.append("\nResponde con el número (ej. `1` o `el segundo`) o usa `/stock <código>`.")

    return "\n".join(lineas), opciones_multi, ""


def formatear_respuesta_stock(termino: str, productos: Iterable[Any]) -> str:
    """Busca en el catálogo y genera un mensaje con el stock disponible y ubicación."""
    texto, _opciones, _sku = buscar_y_formatear_stock(termino, productos)
    return texto


def formatear_respuesta_criticos(productos: Iterable[Any], umbral: int = 5) -> str:
    """Retorna productos activos con stock menor o igual a su stock mínimo."""
    criticos = []
    for p in productos:
        codigo = str(_leer_campo_producto(p, "code", ""))
        nombre = str(_leer_campo_producto(p, "name", ""))
        stock = int(_leer_campo_producto(p, "stock", 0))
        activo = bool(_leer_campo_producto(p, "active", True))
        minimo_raw = _leer_campo_producto(p, "stock_minimo", umbral)
        try:
            minimo = int(minimo_raw)
        except (TypeError, ValueError):
            minimo = umbral

        if activo and stock <= minimo:
            criticos.append((stock, codigo, nombre, minimo))

    if not criticos:
        return "¡Excelente! No hay productos activos en nivel crítico ni quiebre de stock."

    criticos.sort(key=lambda x: (x[0], x[1]))
    lineas = [f"⚠️ {len(criticos)} producto(s) en nivel crítico o quiebre de stock:\n"]
    for stk, cod, nom, min_val in criticos[:8]:
        aviso = "[AGOTADO]" if stk <= 0 else f"[BAJO - Mín: {min_val}]"
        lineas.append(f"• {aviso} [{cod}] {nom[:32]} -> {stk} un.")

    if len(criticos) > 8:
        lineas.append(f"\n... y {len(criticos) - 8} productos más con bajo stock.")

    return "\n".join(lineas)


def formatear_planes_full(planes: Sequence[dict[str, Any]]) -> str:
    """Formatea el estado real de los planes de Mercado Envíos Full."""
    activos = [p for p in planes if str(p.get("estado", "")) in ("pendiente", "en_proceso")]
    if not activos:
        return (
            "🚚 **Mercado Envíos Full:**\n"
            "• No hay planes activos ni pendientes de preparación en este momento.\n"
            "• Puedes cargar una nueva planilla desde 'Preparar Mercado Full' en el menú lateral."
        )

    lineas = [f"🚚 **Planes Mercado Full activos ({len(activos)}):**\n"]
    for plan in activos[:5]:
        estado = str(plan.get("estado", "pendiente")).replace("_", " ").upper()
        nombre = str(plan.get("nombre_envio", "Envío Full"))[:38]
        pick = int(plan.get("articulos_pickeados", 0) or 0)
        tot = int(plan.get("articulos_totales", 0) or 0)
        porc = float(plan.get("porcentaje", 0.0) or 0.0)
        picker = str(plan.get("picker_asignado", "") or "").strip()
        picker_txt = f" · Picker: {picker}" if picker else ""
        lineas.append(f"• [{estado}] {nombre}: {pick}/{tot} un. ({porc:.0f}%){picker_txt}")
    if len(activos) > 5:
        lineas.append(f"\n... y {len(activos) - 5} plan(es) más.")
    lineas.append("\n👉 Abre 'Preparar Mercado Full' para continuar el escaneo o realizar cierres parciales.")
    return "\n".join(lineas)


def formatear_planes_fabrica(planes: Sequence[dict[str, Any]]) -> str:
    """Formatea el estado real de los planes de ingreso de fábrica."""
    activos = [p for p in planes if str(p.get("estado", "")) in ("pendiente", "en_proceso")]
    if not activos:
        return (
            "🏭 **Ingresos de Fábrica:**\n"
            "• No hay tandas ni remitos de fábrica pendientes o en proceso.\n"
            "• Puedes iniciar un control desde 'Ingreso de Fábrica' en el menú lateral."
        )

    lineas = [f"🏭 **Planes de Ingreso de Fábrica activos ({len(activos)}):**\n"]
    for plan in activos[:5]:
        estado = str(plan.get("estado", "pendiente")).replace("_", " ").upper()
        nombre = str(plan.get("nombre_remito", "Remito Fábrica"))[:38]
        ctrl = int(plan.get("articulos_controlados", 0) or 0)
        esp = int(plan.get("articulos_esperados", 0) or 0)
        porc = float(plan.get("porcentaje", 0.0) or 0.0)
        picker = str(plan.get("picker_asignado", "") or "").strip()
        picker_txt = f" · Picker: {picker}" if picker else ""
        lineas.append(f"• [{estado}] {nombre}: {ctrl}/{esp} un. ({porc:.0f}%){picker_txt}")
    if len(activos) > 5:
        lineas.append(f"\n... y {len(activos) - 5} remito(s) más.")
    lineas.append("\n👉 Abre 'Ingreso de Fábrica' para continuar la recepción controlada.")
    return "\n".join(lineas)


def formatear_metricas_chatbot(metricas: dict[str, Any]) -> str:
    """Formatea las métricas conversacionales agregadas del asistente bot."""
    total = int(metricas.get("total_interacciones", 0) or 0)
    dias = int(metricas.get("dias", 30) or 30)
    if total == 0:
        return (
            f"🤖 **Analítica del Asistente Bot (últimos {dias} días):**\n"
            "• Aún no hay interacciones registradas en este ambiente."
        )

    lineas = [
        f"🤖 **Analítica del Asistente Bot (últimos {dias} días):**\n",
        f"• Interacciones totales: {total} (latencia prom.: {metricas.get('latencia_promedio_ms', 0.0)} ms)",
        f"• Tasa de reconocimiento: {metricas.get('tasa_reconocimiento', 0.0)}% ({metricas.get('reconocidos', 0)})",
        f"• Tasa de fallback: {metricas.get('tasa_fallback', 0.0)}% ({metricas.get('fallbacks', 0)})",
        f"• Tasa de escalamiento: {metricas.get('tasa_escalamiento', 0.0)}% ({metricas.get('escalados', 0)})",
        f"• Denegaciones SoD: {metricas.get('denegados_sod', 0)}",
    ]

    total_fb = int(metricas.get("total_feedback", 0) or 0)
    if total_fb > 0:
        lineas.append(
            f"• Utilidad reportada: {metricas.get('tasa_utilidad', 0.0)}% "
            f"({metricas.get('feedback_util', 0)} 👍 / {metricas.get('feedback_no_util', 0)} 👎)"
        )
    else:
        lineas.append("• Utilidad reportada: Sin valoraciones todavía")

    por_rol = metricas.get("fallback_por_rol") or []
    if por_rol:
        lineas.append("\nFallback por rol:")
        for item in por_rol[:4]:
            lineas.append(
                f"• {item['rol']}: {item['tasa_fallback']}% fallback "
                f"({item['fallbacks']}/{item['total']} · {item['escalados']} esc.)"
            )

    sin_cob = metricas.get("top_sin_cobertura") or []
    if sin_cob:
        lineas.append("\nTop consultas sin cobertura:")
        for consulta, veces in sin_cob[:4]:
            lineas.append(f"• ({veces}x) \"{consulta[:60]}\"")

    return "\n".join(lineas)


def formatear_backorders(backorders: Sequence[dict[str, Any]]) -> str:
    """Formatea la cola FIFO de backorders pendientes ordenados por prioridad y antigüedad."""
    if not backorders:
        return (
            "⏳ **Cola de Backorders (FIFO):**\n"
            "• No hay faltantes pendientes de reposición en este momento."
        )
    lineas = [f"⏳ **Backorders Pendientes en Orden FIFO ({len(backorders)}):**\n"]
    for bo in backorders[:8]:
        prio = str(bo.get("prioridad", "normal")).upper()
        eta = f" · ETA: {bo['eta_estimada']}" if bo.get("eta_estimada") else ""
        lineas.append(
            f"• [{prio}] [#{bo['nota_pedido']}] {str(bo['cliente'])[:22]} · "
            f"{bo['product_code']} x{bo['cantidad_pendiente']} un.{eta}"
        )
    if len(backorders) > 8:
        lineas.append(f"\n... y {len(backorders) - 8} backorder(s) más.")
    lineas.append("\n👉 Al ingresar stock de fábrica o ingreso rápido, el sistema los asigna automáticamente en orden FIFO.")
    return "\n".join(lineas)


def formatear_pedidos_estancados(
    estancados: Sequence[dict[str, Any]],
    horas_sla: int = 48,
) -> str:
    """Formatea la lista de pedidos que superan el umbral SLA sin despachar."""
    if not estancados:
        return (
            f"✅ **Monitor SLA ({horas_sla}h):**\n"
            f"• No hay pedidos estancados en estado reservado/armado por encima de {horas_sla} horas."
        )
    lineas = [f"⏰ **Pedidos Estancados (> {horas_sla}h sin despachar · {len(estancados)}):**\n"]
    for est in estancados[:8]:
        lineas.append(
            f"• [#{est['nota_pedido']}] {str(est['cliente'])[:28]} "
            f"({str(est['estado_ciclo']).upper()}) → {est['horas_espera']}h esperando"
        )
    if len(estancados) > 8:
        lineas.append(f"\n... y {len(estancados) - 8} pedido(s) estancado(s) más.")
    lineas.append("\n👉 Revisa el módulo 'Despacho' o el 'Historial de Pedidos' para destrabarlos.")
    return "\n".join(lineas)


def formatear_diagnostico_archivos(
    mayoristas: Sequence[Path],
    canjes: Sequence[Path],
    mercado_libre: Sequence[Path],
    fabrica: Sequence[Path] | None = None,
    mercado_full: Sequence[Path] | None = None,
) -> str:
    """Genera un análisis rápido de la bandeja de entrada de archivos."""
    fab_lista = list(fabrica or [])
    full_lista = list(mercado_full or [])
    total = len(mayoristas) + len(canjes) + len(mercado_libre) + len(fab_lista) + len(full_lista)
    if total == 0:
        return (
            "📋 Diagnóstico de archivos:\n"
            "• No hay archivos pendientes en las carpetas de entrada.\n"
            "• Listo para recibir nuevos PDFs, Excels o DOCXs."
        )

    lineas = [f"📋 Diagnóstico de bandeja ({total} pendientes):\n"]
    categorias = (
        ("Mayoristas (PDF)", "archivo(s)", mayoristas),
        ("Canjes (Excel)", "planilla(s)", canjes),
        ("Mercado Libre (DOCX)", "pedido(s)", mercado_libre),
        ("Pedidos de Fábrica (Ingreso)", "archivo(s)", fab_lista),
        ("Envíos Mercado Full (Excel)", "planilla(s)", full_lista),
    )
    for nombre_cat, unidad, archivos in categorias:
        if archivos:
            lineas.append(f"• {nombre_cat}: {len(archivos)} {unidad}")
            for arch in archivos[:3]:
                lineas.append(f"   - {arch.name}")
            if len(archivos) > 3:
                lineas.append(f"   - ...y {len(archivos) - 3} más")

    lineas.append("\nTip: Ejecuta /simular para chequear consistencia sin descontar stock.")
    return "\n".join(lineas)


def formatear_ultimo_informe(informes: Sequence[Path]) -> str:
    """Muestra los datos del último informe generado."""
    if not informes:
        return "No hay informes generados todavía. Realiza un procesamiento para crear el primero."

    ultimo = informes[0]
    tipo = "PDF" if ultimo.suffix.lower() == ".pdf" else "Excel"
    tamano_kb = round(ultimo.stat().st_size / 1024, 1) if ultimo.exists() else 0
    return (
        "📄 Último Informe Generado:\n"
        f"• Nombre: {ultimo.name}\n"
        f"• Formato: {tipo} ({tamano_kb} KB)\n"
        "• Selecciónalo en la lista para abrirlo o compartirlo."
    )

"""Fuente única de verdad de intenciones, matriz SoD allow-list, ayuda y chips rápidos."""

from __future__ import annotations

from dataclasses import dataclass

TODOS_LOS_ROLES: frozenset[str] = frozenset({
    "master",
    "administrador",
    "logistica",
    "operador",
    "picker",
    "despachador",
    "cadete",
    "consulta",
})


@dataclass(frozen=True, slots=True)
class IntentDefinition:
    """Definición declarativa única para permiso SoD, ayuda, chips y clasificación."""

    name: str
    category: str
    allowed_roles: frozenset[str]
    slash_commands: tuple[str, ...] = ()
    help_usage: str = ""
    help_description: str = ""
    chip_label: str = ""
    chip_command: str = ""
    chip_icon: str = ""
    requires_confirmation: bool = False
    show_in_help: bool = True
    role_help_override: tuple[tuple[str, str], ...] = ()

    def descripcion_para_rol(self, rol: str) -> str:
        for r, desc in self.role_help_override:
            if r == rol:
                return desc
        return self.help_description


INTENT_CATALOG: tuple[IntentDefinition, ...] = (
    IntentDefinition(
        name="buscar_stock",
        category="inventario",
        allowed_roles=frozenset({"administrador", "operador", "picker", "consulta"}),
        slash_commands=("/stock", "/buscar"),
        help_usage="/stock <código o nombre>",
        help_description="Consulta existencias, estado y ubicación de estantería en tiempo real.",
        chip_label="Consultar Stock",
        chip_command="/stock",
        chip_icon="SEARCH",
    ),
    IntentDefinition(
        name="criticos",
        category="inventario",
        allowed_roles=frozenset({"administrador", "consulta"}),
        slash_commands=("/criticos",),
        help_usage="/criticos",
        help_description="Lista productos activos con stock bajo o agotados.",
        chip_label="Stock Crítico",
        chip_command="/criticos",
        chip_icon="WARNING_AMBER_ROUNDED",
    ),
    IntentDefinition(
        name="reposicion",
        category="inventario",
        allowed_roles=frozenset({"administrador"}),
        slash_commands=("/reposicion",),
        help_usage="/reposicion",
        help_description="Sugiere cantidades a pedir a fábrica para evitar quiebres.",
        chip_label="Pedido Reposición",
        chip_command="/reposicion",
        chip_icon="PRECISION_MANUFACTURING",
    ),
    IntentDefinition(
        name="pedidos",
        category="operacion",
        allowed_roles=frozenset({"administrador", "logistica", "operador", "picker", "despachador"}),
        slash_commands=("/pedidos",),
        help_usage="/pedidos",
        help_description="Resumen de pedidos activos y estado de despacho.",
        chip_label="Ver Pedidos",
        chip_command="/pedidos",
        chip_icon="RECEIPT_LONG",
        role_help_override=(
            ("logistica", "Resumen de pedidos activos y estado de reparto externo."),
            ("operador", "Resumen de pedidos cargados y armados durante la jornada."),
            ("picker", "Consulta los pedidos del turno activo."),
            ("despachador", "Resumen del estado de pedidos listos para despacho."),
        ),
    ),
    IntentDefinition(
        name="estancados",
        category="operacion",
        allowed_roles=frozenset({"administrador", "logistica", "operador", "despachador"}),
        slash_commands=("/estancados",),
        help_usage="/estancados",
        help_description="Lista pedidos demorados en reservado/armado por encima del SLA (48h).",
        chip_label="Estancados SLA",
        chip_command="/estancados",
        chip_icon="SCHEDULE",
    ),
    IntentDefinition(
        name="backorders",
        category="operacion",
        allowed_roles=frozenset({"administrador", "operador", "picker", "consulta"}),
        slash_commands=("/backorders", "/faltantes"),
        help_usage="/backorders",
        help_description="Lista faltantes pendientes en cola FIFO de backorders por prioridad y antigüedad.",
        chip_label="Backorders",
        chip_command="/backorders",
        chip_icon="HOURGLASS_TOP",
    ),
    IntentDefinition(
        name="cierre",
        category="operacion",
        allowed_roles=frozenset({"administrador", "operador"}),
        slash_commands=("/cierre",),
        help_usage="/cierre",
        help_description="Estado del cierre de jornada y pedidos acumulados.",
        chip_label="Cierre de Jornada",
        chip_command="/cierre",
        chip_icon="POINT_OF_SALE",
    ),
    IntentDefinition(
        name="mercadolibre",
        category="operacion",
        allowed_roles=frozenset({"administrador", "operador", "picker"}),
        slash_commands=("/mercadolibre", "/ml"),
        help_usage="/mercadolibre",
        help_description="Guía y estado para remitos/etiquetas DOCX de Mercado Libre.",
        chip_label="Mercado Libre",
        chip_command="/mercadolibre",
        chip_icon="STOREFRONT",
    ),
    IntentDefinition(
        name="full",
        category="operacion",
        allowed_roles=frozenset({"administrador", "operador", "picker"}),
        slash_commands=("/full",),
        help_usage="/full",
        help_description="Estado real de planes pendientes/en proceso de Mercado Full.",
        chip_label="Mercado Full",
        chip_command="/full",
        chip_icon="LOCAL_SHIPPING",
    ),
    IntentDefinition(
        name="fabrica",
        category="operacion",
        allowed_roles=frozenset({"administrador", "operador", "picker"}),
        slash_commands=("/fabrica",),
        help_usage="/fabrica",
        help_description="Estado real de tandas y remitos de ingreso de fábrica.",
        chip_label="Ingreso Fábrica",
        chip_command="/fabrica",
        chip_icon="INVENTORY_2",
    ),
    IntentDefinition(
        name="diagnostico",
        category="supervision",
        allowed_roles=frozenset({"administrador"}),
        slash_commands=("/diagnostico",),
        help_usage="/diagnostico",
        help_description="Analiza remitos, canjes, ML, fábrica y Full pendientes en bandeja.",
        chip_label="Diagnóstico Archivos",
        chip_command="/diagnostico",
        chip_icon="FACT_CHECK",
    ),
    IntentDefinition(
        name="estado",
        category="supervision",
        allowed_roles=frozenset({"master", "administrador"}),
        slash_commands=("/estado",),
        help_usage="/estado",
        help_description="Resumen de estado de servicios, pendientes y almacenamiento.",
        chip_label="Estado General",
        chip_command="/estado",
        chip_icon="DASHBOARD",
    ),
    IntentDefinition(
        name="informes",
        category="reportes",
        allowed_roles=frozenset({"administrador", "consulta"}),
        slash_commands=("/informes",),
        help_usage="/informes",
        help_description="Lista los informes y reportes generados.",
        chip_label="Ver Informes",
        chip_command="/informes",
        chip_icon="FOLDER_OPEN",
    ),
    IntentDefinition(
        name="ultimo_informe",
        category="reportes",
        allowed_roles=frozenset({"administrador", "consulta"}),
        slash_commands=("/ultimo",),
        help_usage="/ultimo",
        help_description="Muestra información del informe más reciente.",
        chip_label="Último Informe",
        chip_command="/ultimo",
        chip_icon="DESCRIPTION",
    ),
    IntentDefinition(
        name="simular",
        category="supervision",
        allowed_roles=frozenset({"administrador"}),
        slash_commands=("/simular",),
        help_usage="/simular",
        help_description="Prepara y confirma una simulación de solo lectura sin alterar stock.",
        chip_label="Simular Descuentos",
        chip_command="/simular",
        chip_icon="SCIENCE",
        requires_confirmation=True,
    ),
    IntentDefinition(
        name="metricas",
        category="analitica",
        allowed_roles=frozenset({"administrador"}),
        slash_commands=("/metricas",),
        help_usage="/metricas",
        help_description="Panel resumido de rendimiento, bultos y estadísticas de despacho.",
        chip_label="Métricas Depósito",
        chip_command="/metricas",
        chip_icon="ANALYTICS",
    ),
    IntentDefinition(
        name="metricas_bot",
        category="analitica",
        allowed_roles=frozenset({"master", "administrador"}),
        slash_commands=("/metricas_bot", "/analitica_bot"),
        help_usage="/metricas_bot",
        help_description="Métricas conversacionales del chatbot (reconocimiento, fallback y utilidad).",
        chip_label="Analítica Bot",
        chip_command="/metricas_bot",
        chip_icon="INSIGHTS",
    ),
    IntentDefinition(
        name="auditoria",
        category="seguridad",
        allowed_roles=frozenset({"master"}),
        slash_commands=("/auditoria",),
        help_usage="/auditoria",
        help_description="Consulta los últimos eventos registrados en auditoría forense.",
        chip_label="Auditoría Forense",
        chip_command="/auditoria",
        chip_icon="SECURITY",
    ),
    IntentDefinition(
        name="backup",
        category="infraestructura",
        allowed_roles=frozenset({"master", "administrador"}),
        slash_commands=("/backup",),
        help_usage="/backup",
        help_description="Estado y último respaldo del ambiente activo (Prod o QA).",
        chip_label="Copia Backup",
        chip_command="/backup",
        chip_icon="BACKUP",
    ),
    IntentDefinition(
        name="chat_equipo",
        category="colaboracion",
        allowed_roles=TODOS_LOS_ROLES,
        slash_commands=("/equipo", "/msg", "/mensaje", "/avisar"),
        help_usage="/equipo o /msg [@usuario] <mensaje>",
        help_description="Abre el canal interno o envía un mensaje directo al equipo.",
        chip_label="Chat Equipo",
        chip_command="/equipo",
        chip_icon="CHAT",
    ),
    IntentDefinition(
        name="escalar_humano",
        category="colaboracion",
        allowed_roles=TODOS_LOS_ROLES,
        slash_commands=("/escalar", "/soporte"),
        help_usage="/escalar",
        help_description="Prepara un resumen contextual para derivar tu consulta al Chat de Equipo.",
        show_in_help=False,
    ),
    IntentDefinition(
        name="ayuda_procedimiento",
        category="ayuda",
        allowed_roles=TODOS_LOS_ROLES,
        slash_commands=("/como",),
        help_usage="¿cómo ...?",
        help_description="Busca pasos oficiales en el Centro de Ayuda filtrados para tu rol.",
        show_in_help=False,
    ),
    IntentDefinition(
        name="ayuda",
        category="ayuda",
        allowed_roles=TODOS_LOS_ROLES,
        slash_commands=("/ayuda", "/help"),
        help_usage="/ayuda",
        help_description="Muestra el listado de comandos autorizados para tu rol.",
        chip_label="Ayuda Comandos",
        chip_command="/ayuda",
        chip_icon="HELP_OUTLINE",
    ),
    IntentDefinition(
        name="saludo",
        category="ayuda",
        allowed_roles=TODOS_LOS_ROLES,
        show_in_help=False,
    ),
    IntentDefinition(
        name="limpiar",
        category="sistema",
        allowed_roles=TODOS_LOS_ROLES,
        slash_commands=("/limpiar", "/clear"),
        help_usage="/limpiar",
        help_description="Limpia la conversación y reinicia el contexto del asistente.",
    ),
)

INTENT_BY_NAME: dict[str, IntentDefinition] = {item.name: item for item in INTENT_CATALOG}

SLASH_TO_INTENT: dict[str, str] = {
    cmd.casefold(): item.name
    for item in INTENT_CATALOG
    for cmd in item.slash_commands
}

_TITULOS_AYUDA_ROL: dict[str, str] = {
    "master": "📋 Comandos disponibles para Master (Seguridad & Auditoría):",
    "administrador": "📋 Comandos disponibles para Administrador (Gestión Operativa):",
    "logistica": "📋 Comandos disponibles para Logística (Coordinación de Reparto):",
    "operador": "📋 Comandos disponibles para Operador:",
    "picker": "📋 Comandos disponibles para Picker (Preparación & Movimientos):",
    "despachador": "📋 Comandos disponibles para Despachador (Entregas en Local):",
    "cadete": "📋 Comandos disponibles para Cadete (Reparto en Calle):",
    "consulta": "📋 Comandos disponibles (Modo Consulta):",
}

_ORDEN_CHIPS_ROL: dict[str, tuple[str, ...]] = {
    "master": ("chat_equipo", "auditoria", "backup", "estado", "metricas_bot", "ayuda"),
    "administrador": (
        "chat_equipo",
        "buscar_stock",
        "criticos",
        "estancados",
        "backorders",
        "reposicion",
        "metricas",
        "metricas_bot",
        "backup",
        "diagnostico",
        "estado",
        "ultimo_informe",
        "simular",
        "ayuda",
    ),
    "operador": (
        "chat_equipo",
        "buscar_stock",
        "pedidos",
        "estancados",
        "backorders",
        "cierre",
        "mercadolibre",
        "full",
        "fabrica",
        "ayuda",
    ),
    "picker": (
        "chat_equipo",
        "buscar_stock",
        "mercadolibre",
        "full",
        "fabrica",
        "backorders",
        "pedidos",
        "ayuda",
    ),
    "despachador": ("chat_equipo", "pedidos", "estancados", "ayuda"),
    "logistica": ("chat_equipo", "pedidos", "estancados", "ayuda"),
    "cadete": ("chat_equipo", "ayuda"),
    "consulta": ("chat_equipo", "buscar_stock", "criticos", "backorders", "informes", "ultimo_informe", "ayuda"),
}


def normalizar_rol(rol: str | None) -> str:
    """Normaliza el nombre del rol y valida si pertenece al conjunto oficial."""
    return (rol or "").strip().casefold()


def es_intencion_autorizada(rol: str | None, intencion: str) -> bool:
    """Política SoD estricta allow-list (fail-closed): solo permite roles declarados."""
    rol_norm = normalizar_rol(rol)
    if rol_norm not in TODOS_LOS_ROLES:
        return False
    definicion = INTENT_BY_NAME.get(intencion)
    if definicion is None:
        return False
    return rol_norm in definicion.allowed_roles


def obtener_intenciones_rol(rol: str | None, *, solo_con_ayuda: bool = False) -> list[IntentDefinition]:
    """Devuelve las definiciones de intención autorizadas para un rol."""
    rol_norm = normalizar_rol(rol)
    if rol_norm not in TODOS_LOS_ROLES:
        return []
    resultado = [item for item in INTENT_CATALOG if rol_norm in item.allowed_roles]
    if solo_con_ayuda:
        resultado = [item for item in resultado if item.show_in_help and item.help_usage]
    return resultado


def validar_permiso_intencion(rol: str | None, intencion: str) -> str | None:
    """Devuelve mensaje claro de restricción SoD si el rol no está autorizado; `None` si sí."""
    if intencion == "desconocido":
        return None
    rol_norm = normalizar_rol(rol)
    if es_intencion_autorizada(rol_norm, intencion):
        return None

    if intencion == "auditoria":
        return (
            "⚠️ El registro de auditoría forense y eventos de seguridad está reservado "
            "exclusivamente para el rol Master (Seguridad & IAM)."
        )
    if intencion == "metricas_bot":
        return (
            "⚠️ La analítica conversacional del asistente está reservada "
            "para los roles Administrador y Master."
        )
    if rol_norm == "master":
        return (
            "⚠️ El rol Master está dedicado exclusivamente a Seguridad, IAM y Auditoría.\n"
            "Las operaciones de stock, reposición y pedidos están reservadas para roles operativos.\n"
            "Puedes consultar /auditoria, /backup, /estado, /metricas_bot o comunicarte por /equipo."
        )
    if rol_norm == "despachador":
        return (
            "⚠️ El rol Despachador está dedicado exclusivamente a entregas en local.\n"
            "Puedes consultar /pedidos, hacer preguntas de procedimiento o coordinar por /equipo."
        )
    if rol_norm == "logistica":
        return (
            "⚠️ El rol Logística está dedicado exclusivamente a coordinación de repartos y seguimiento.\n"
            "Puedes consultar /pedidos, /estancados, coordinar por /equipo o revisar guías de tu rol."
        )
    if rol_norm == "cadete":
        return (
            "⚠️ El rol Cadete está dedicado exclusivamente a tus entregas asignadas en calle.\n"
            "Puedes coordinar con el administrador por /equipo o consultar guías de procedimiento de tu rol."
        )
    if rol_norm == "consulta":
        return (
            "⚠️ El rol Consulta es de solo lectura.\n"
            "Puedes usar /stock, /criticos, /informes, /ultimo o consultar guías de tu rol."
        )
    if rol_norm == "picker":
        return (
            "⚠️ Esta función no está disponible para el perfil Picker.\n"
            "Como Picker puedes consultar /stock, /mercadolibre, /full, /fabrica, /pedidos o /equipo."
        )
    if rol_norm == "operador":
        return (
            "⚠️ Esta función está reservada para roles de gestión o seguridad.\n"
            "Como Operador puedes usar /stock, /pedidos, /cierre, /mercadolibre, /full, /fabrica o /equipo."
        )
    return "⚠️ No tienes permisos habilitados para ejecutar esta consulta con tu rol actual."


def generar_comandos_ayuda(rol: str | None) -> str:
    """Construye el texto de `/ayuda` directamente desde la fuente única de verdad."""
    rol_norm = normalizar_rol(rol)
    if rol_norm not in TODOS_LOS_ROLES:
        rol_norm = "consulta"
    titulo = _TITULOS_AYUDA_ROL[rol_norm]
    lineas = [titulo]
    for item in obtener_intenciones_rol(rol_norm, solo_con_ayuda=True):
        lineas.append(f"• {item.help_usage}: {item.descripcion_para_rol(rol_norm)}")
    lineas.append("• También puedes preguntar en lenguaje natural (ej. '¿cómo hago el cierre?' o 'hablar con un supervisor').")
    return "\n".join(lineas)


def generar_chips_rol(rol: str | None) -> list[tuple[str, str, str]]:
    """Devuelve `(etiqueta, comando, icono)` estrictamente alineados a las intenciones del rol."""
    rol_norm = normalizar_rol(rol)
    if rol_norm not in TODOS_LOS_ROLES:
        rol_norm = "consulta"
    orden = _ORDEN_CHIPS_ROL.get(rol_norm, ())
    chips: list[tuple[str, str, str]] = []
    for nombre in orden:
        item = INTENT_BY_NAME.get(nombre)
        if item and rol_norm in item.allowed_roles and item.chip_label and item.chip_command:
            chips.append((item.chip_label, item.chip_command, item.chip_icon or "SMART_TOY"))
    return chips


def generar_pie_ayuda(rol: str | None) -> str:
    """Genera el texto breve de pie de ventana acorde al rol."""
    rol_norm = normalizar_rol(rol)
    if rol_norm not in TODOS_LOS_ROLES:
        rol_norm = "consulta"
    comandos: list[str] = []
    for nombre in _ORDEN_CHIPS_ROL.get(rol_norm, ()):
        if nombre == "chat_equipo":
            continue
        item = INTENT_BY_NAME.get(nombre)
        if item and rol_norm in item.allowed_roles and item.chip_command:
            cmd = "/stock <cód>" if item.chip_command == "/stock" else item.chip_command
            comandos.append(cmd)
        if len(comandos) >= 5:
            break
    if "/ayuda" not in comandos:
        comandos.append("/ayuda")
    if len(comandos) == 1:
        return f"Usa {comandos[0]}"
    return f"Usa {', '.join(comandos[:-1])} o {comandos[-1]}"


__all__ = [
    "INTENT_BY_NAME",
    "INTENT_CATALOG",
    "IntentDefinition",
    "SLASH_TO_INTENT",
    "TODOS_LOS_ROLES",
    "es_intencion_autorizada",
    "generar_chips_rol",
    "generar_comandos_ayuda",
    "generar_pie_ayuda",
    "normalizar_rol",
    "obtener_intenciones_rol",
    "validar_permiso_intencion",
]

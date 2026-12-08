"""Pruebas rápidas de gobernanza SDD, modularidad UI y presupuesto de reglas."""

from __future__ import annotations

import re
from pathlib import Path

from src.paths import application_root

MAX_DIALOG_LINES = 300
MAX_RULE_EXPANDED_BYTES = 24_000
MAX_MEMORY_LINES = 150


def test_dialogos_flet_mantienen_limite_modular():
    """Ningún módulo `src/ui/dialogs/dlg_*.py` puede superar las 300 líneas (anti-monolito)."""
    root = Path(application_root()).resolve()
    dialogs_dir = root / "src" / "ui" / "dialogs"
    excedidos: list[tuple[str, int]] = []
    for archivo in sorted(dialogs_dir.glob("dlg_*.py")):
        lineas = len(archivo.read_text(encoding="utf-8").splitlines())
        if lineas >= MAX_DIALOG_LINES:
            excedidos.append((archivo.name, lineas))
    assert not excedidos, f"Diálogos por encima del límite modular (< {MAX_DIALOG_LINES} líneas): {excedidos}"


def test_presupuesto_reglas_agents_y_memory():
    """AGENTS.md + MEMORY.md respetan el límite de 24 KB de Antigravity y MEMORY.md <= 150 líneas."""
    root = Path(application_root()).resolve()
    agents_md = root / "AGENTS.md"
    memory_md = root / "MEMORY.md"
    assert agents_md.is_file()
    assert memory_md.is_file()

    total_bytes = agents_md.stat().st_size + memory_md.stat().st_size
    assert total_bytes < MAX_RULE_EXPANDED_BYTES, (
        f"AGENTS.md + MEMORY.md superan {MAX_RULE_EXPANDED_BYTES} B ({total_bytes} B)"
    )

    lineas_memory = len(memory_md.read_text(encoding="utf-8").splitlines())
    assert lineas_memory <= MAX_MEMORY_LINES, (
        f"MEMORY.md supera el límite de {MAX_MEMORY_LINES} líneas ({lineas_memory})"
    )


def test_specs_implementadas_sin_pendientes_ni_ambiguos():
    """Toda feature marcada `Implemented` debe tener plan/tasks completados y 0 pendientes."""
    root = Path(application_root()).resolve()
    features_dir = root / "specs" / "features"
    catalogo_txt = (features_dir / "README.md").read_text(encoding="utf-8")

    implementadas = 0
    for feature_dir in sorted(p for p in features_dir.iterdir() if p.is_dir()):
        spec_path = feature_dir / "spec.md"
        if not spec_path.is_file():
            continue
        spec_txt = spec_path.read_text(encoding="utf-8")
        if "**Estado:** `Implemented`" not in spec_txt:
            continue

        implementadas += 1
        assert not re.search(r"-\s*\[\s*\]\s*`?\[NEEDS CLARIFICATION\]", spec_txt), (
            f"{spec_path} conserva preguntas [NEEDS CLARIFICATION] abiertas"
        )
        assert feature_dir.name in catalogo_txt, f"{feature_dir.name} no está registrada en specs/features/README.md"

        plan_path = feature_dir / "plan.md"
        tasks_path = feature_dir / "tasks.md"
        assert plan_path.is_file() and tasks_path.is_file()

        plan_txt = plan_path.read_text(encoding="utf-8")
        tasks_txt = tasks_path.read_text(encoding="utf-8")
        assert "**Estado:** `Completed`" in plan_txt, f"{plan_path} debe estar Completed"
        assert "**Estado:** `Completed`" in tasks_txt, f"{tasks_path} debe estar Completed"

        pendientes = [ln.strip() for ln in tasks_txt.splitlines() if ln.strip().startswith("- [ ]")]
        assert not pendientes, f"{tasks_path} conserva tareas pendientes: {pendientes}"

    assert implementadas >= 1, "Debe existir al menos una feature SDD marcada como Implemented"


def test_enlaces_relativos_sdd_validos():
    """Todos los enlaces relativos en AGENTS.md, MEMORY.md, specs/ y .agents/ resuelven a archivos reales."""
    root = Path(application_root()).resolve()
    templates_dir = (root / "specs" / "templates").resolve()
    archivos = [
        root / "AGENTS.md",
        root / "MEMORY.md",
        *sorted((root / "specs").rglob("*.md")),
        *sorted((root / ".agents" / "rules").rglob("*.md")),
        *sorted((root / ".agents" / "skills").glob("sdd-*/**/*.md")),
    ]

    rotos: list[tuple[str, str]] = []
    for archivo in archivos:
        if archivo.resolve().is_relative_to(templates_dir):
            continue
        contenido = archivo.read_text(encoding="utf-8")
        for destino in re.findall(r"\[[^\]]+\]\(([^)#]+)\)", contenido):
            if destino.startswith(("http://", "https://", "mailto:")):
                continue
            if not (archivo.parent / destino).resolve().exists():
                rotos.append((str(archivo.relative_to(root)), destino))

    assert not rotos, f"Enlaces rotos en documentación SDD: {rotos}"

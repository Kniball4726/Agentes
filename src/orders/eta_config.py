"""Persistencia tolerante y atómica de la configuración de ETA en `data/oms_config.json` (feature 017)."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

from ..paths import get_data_dir
from .replenishment_eta import (
    PLAZO_DEFAULT_DIAS,
    PlazoConfig,
    PlazoInvalidoError,
    validar_plazo,
)

logger = logging.getLogger(__name__)


def ruta_config_oms() -> Path:
    """Devuelve la ruta absoluta de `oms_config.json` en el directorio de datos activo."""
    return get_data_dir() / "oms_config.json"


def cargar_config_eta() -> PlazoConfig:
    """Carga la configuración de ETA desde `oms_config.json` con tolerancia a errores y defaults."""
    ruta = ruta_config_oms()
    if not ruta.exists():
        return PlazoConfig(global_dias=PLAZO_DEFAULT_DIAS, por_producto={}, usar_dias_habiles=False)

    try:
        content = ruta.read_text(encoding="utf-8")
        data = json.loads(content)
        if not isinstance(data, dict):
            return PlazoConfig(global_dias=PLAZO_DEFAULT_DIAS, por_producto={}, usar_dias_habiles=False)
        eta_raw = data.get("eta", {})
        if not isinstance(eta_raw, dict):
            eta_raw = {}

        global_dias = PLAZO_DEFAULT_DIAS
        if "plazo_reposicion_dias" in eta_raw:
            try:
                global_dias = validar_plazo(eta_raw["plazo_reposicion_dias"])
            except Exception:
                global_dias = PLAZO_DEFAULT_DIAS

        usar_habiles = bool(eta_raw.get("usar_dias_habiles", False))
        por_prod_raw = eta_raw.get("plazo_por_producto", {})
        por_producto: dict[str, int] = {}
        if isinstance(por_prod_raw, dict):
            for k, v in por_prod_raw.items():
                sku = str(k or "").strip().upper()
                if not sku:
                    continue
                try:
                    por_producto[sku] = validar_plazo(v)
                except PlazoInvalidoError as exc:
                    logger.warning("Ignorando override de producto inválido '%s': %s", sku, exc)

        return PlazoConfig(
            global_dias=global_dias,
            por_producto=por_producto,
            usar_dias_habiles=usar_habiles,
        )
    except Exception as exc:
        logger.warning("No se pudo leer la configuración de ETA en '%s': %s", ruta, exc)
        return PlazoConfig(global_dias=PLAZO_DEFAULT_DIAS, por_producto={}, usar_dias_habiles=False)


def guardar_config_eta(config: PlazoConfig, *, usuario: str = "Sistema", order_store: Any = None) -> None:
    """Guarda la configuración de ETA en `oms_config.json` de forma atómica y audita el cambio."""
    global_dias = validar_plazo(config.global_dias)
    por_producto = {
        str(k).strip().upper(): validar_plazo(v)
        for k, v in config.por_producto.items()
        if str(k).strip()
    }
    usar_habiles = bool(config.usar_dias_habiles)

    ruta = ruta_config_oms()
    ruta.parent.mkdir(parents=True, exist_ok=True)

    data: dict[str, Any] = {}
    if ruta.exists():
        try:
            raw = ruta.read_text(encoding="utf-8")
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                data = parsed
        except Exception:
            data = {}

    eta_section = data.setdefault("eta", {})
    if not isinstance(eta_section, dict):
        eta_section = {}
        data["eta"] = eta_section

    eta_section["plazo_reposicion_dias"] = global_dias
    eta_section["usar_dias_habiles"] = usar_habiles
    eta_section["plazo_por_producto"] = por_producto

    ruta_temp = ruta.with_name(f"{ruta.stem}_tmp_{os.getpid()}{ruta.suffix}")
    try:
        ruta_temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(ruta_temp, ruta)
    except Exception:
        ruta_temp.unlink(missing_ok=True)
        raise

    if order_store is not None and hasattr(order_store, "registrar_auditoria"):
        try:
            order_store.registrar_auditoria(
                str(usuario or "Administrador").strip() or "Administrador",
                "CONFIG_ETA_ACTUALIZADA",
                f"Global: {global_dias} días | Hábiles: {usar_habiles} | Overrides: {len(por_producto)} SKU(s)",
            )
        except Exception as exc:
            logger.warning("No se pudo auditar la actualización de configuración de ETA: %s", exc)


__all__ = [
    "cargar_config_eta",
    "guardar_config_eta",
    "ruta_config_oms",
]

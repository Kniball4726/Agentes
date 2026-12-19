"""Ruta web protegida `/mapa-clientes` con Leaflet local (OpenStreetMap), tema sincronizado y SoD."""

from __future__ import annotations

import os
from typing import Annotated, Any, Dict, Optional

from fastapi import Depends, HTTPException, Query, status
from starlette.responses import HTMLResponse

from ..api.deps import require_document_access
from ..api.v1.clientes_mapa import ROLES_LECTURA_MAPA
from ..ui.user_preferences import obtener_preferencias_usuario

_HTML_MAPA_CLIENTES_TEMPLATE = """<!DOCTYPE html>
<html lang="es" data-theme="__THEME__">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="referrer" content="strict-origin-when-cross-origin" />
  <title>StockAgent · Mapa de Clientes</title>
  <link rel="stylesheet" href="/vendor/leaflet/leaflet.css" />
  <link rel="stylesheet" href="/css/clientes_mapa.css" />
</head>
<body>
  <header>
    <div class="brand">
      <span class="brand-mark" aria-hidden="true">SA</span>
      <div>
        <span>Mapa de Clientes · StockAgent</span>
        <span class="brand-sub">Control de Inventario Depósito Pasteur · OpenStreetMap</span>
      </div>
    </div>
    <div class="header-right">
      <div class="kpis">
        <span class="kpi">Ubicados<strong id="kpi-ubicados">0</strong></span>
        <span class="kpi">Pendientes<strong id="kpi-pendientes">0</strong></span>
        <span class="kpi">Sin dirección<strong id="kpi-sin-dir">0</strong></span>
        <span class="kpi">Total activos<strong id="kpi-total">0</strong></span>
      </div>
      <button id="btn-toggle-theme" type="button" class="btn-theme" title="Cambiar entre modo claro y oscuro">__THEME_BTN__</button>
    </div>
  </header>
  <div class="toolbar">
    <div class="btn-group" role="group" aria-label="Filtro operativo">
      <button type="button" class="btn-filter active" data-filtro="todos">Todos</button>
      <button type="button" class="btn-filter" data-filtro="turno">Turno actual</button>
      <button type="button" class="btn-filter" data-filtro="despacho">Listos despacho</button>
    </div>
    <input id="search-input" class="search-input" type="search" placeholder="Buscar cliente, código o dirección..." />
    <select id="sort-select" class="sort-select" aria-label="Ordenar clientes">
      <option value="nombre">Orden: Alfabético</option>
      <option value="cercania">Orden: Más cercanos al depósito</option>
    </select>
    <button id="btn-center-depot" type="button" class="btn-depot">Centrar en Depósito</button>
    <button id="btn-clear-route" type="button" class="btn-refresh hidden">Limpiar ruta</button>
    <button id="btn-geocode-pending" type="button" class="btn-primary hidden">Ubicar pendientes</button>
    <button id="btn-refresh" type="button" class="btn-refresh">Actualizar</button>
    <span id="map-status" class="status-bar">Inicializando mapa...</span>
  </div>
  <main>
    <aside id="client-list" aria-label="Listado de clientes"></aside>
    <div id="map" role="region" aria-label="Mapa interactivo de clientes"></div>
  </main>
  <div id="addr-modal" class="sa-modal-backdrop hidden" role="dialog" aria-modal="true" aria-labelledby="addr-title">
    <div class="sa-modal">
      <h3 id="addr-title">Dirección del cliente</h3>
      <p>Ingresá la dirección postal (ej: Av. Corrientes 1234, CABA). StockAgent la ubicará automáticamente en el mapa.</p>
      <input id="addr-input" class="sa-modal-input" type="text" maxlength="240" placeholder="Calle, altura, localidad..." />
      <div id="addr-error" class="sa-modal-error"></div>
      <div class="sa-modal-actions">
        <button id="addr-cancel" type="button" class="btn-refresh">Cancelar</button>
        <button id="addr-save" type="button" class="btn-primary">Guardar y ubicar en el mapa</button>
      </div>
    </div>
  </div>
  <div id="exc-modal" class="sa-modal-backdrop hidden" role="dialog" aria-modal="true" aria-labelledby="exc-title">
    <div class="sa-modal">
      <h3 id="exc-title">Entrega con excepción</h3>
      <p id="exc-desc">Indicá el motivo obligatorio (mín. 5 caracteres).</p>
      <textarea id="exc-input" class="sa-modal-input" rows="3" maxlength="240" placeholder="Ej: GPS impreciso dentro de galería comercial..."></textarea>
      <div id="exc-error" class="sa-modal-error"></div>
      <div class="sa-modal-actions">
        <button id="exc-cancel" type="button" class="btn-refresh">Cancelar</button>
        <button id="exc-save" type="button" class="btn-primary">Confirmar entrega con excepción</button>
      </div>
    </div>
  </div>
  <script src="/vendor/leaflet/leaflet.js"></script>
  <script src="/js/clientes_mapa_geo.js"></script>
  <script src="/js/clientes_mapa_cadetes.js"></script>
  <script src="/js/clientes_mapa_geofence.js"></script>
  <script src="/js/clientes_mapa.js"></script>
</body>
</html>
"""


def mapa_clientes_habilitado_env() -> bool:
    """Evalúa el kill switch `STOCKAGENT_UI_MAPA_CLIENTES` (activo por defecto)."""
    raw = os.environ.get("STOCKAGENT_UI_MAPA_CLIENTES", "1").strip().lower()
    return raw not in ("0", "false", "no", "off")


def resolver_tema_mapa(theme_param: Optional[str], username: str) -> str:
    """Resuelve `'dark'` o `'light'` según query `?theme=`, preferencia del usuario o default dark."""
    norm = (theme_param or "").strip().lower()
    if norm in ("dark", "oscuro"):
        return "dark"
    if norm in ("light", "claro"):
        return "light"
    if username:
        prefs = obtener_preferencias_usuario(username)
        if "modo_oscuro" in prefs:
            return "dark" if bool(prefs["modo_oscuro"]) else "light"
    return "dark"


def _renderizar_html_mapa(tema: str) -> str:
    tema_seguro = "light" if tema == "light" else "dark"
    etiqueta_btn = "Modo oscuro" if tema_seguro == "light" else "Modo claro"
    return (
        _HTML_MAPA_CLIENTES_TEMPLATE
        .replace("__THEME__", tema_seguro)
        .replace("__THEME_BTN__", etiqueta_btn)
    )


def registrar_rutas_mapa_clientes(app) -> None:
    """Registra la vista protegida `GET /mapa-clientes` con validación SoD y tema sincronizado."""

    @app.get("/mapa-clientes")
    async def _vista_mapa_clientes(
        user: Annotated[Dict[str, Any], Depends(require_document_access)],
        theme: Optional[str] = Query(None, max_length=16),
    ) -> HTMLResponse:
        if not mapa_clientes_habilitado_env():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="El apartado Mapa de Clientes está deshabilitado por variable de entorno.",
            )
        rol = str(user.get("role", "")).strip().lower()
        if rol not in ROLES_LECTURA_MAPA:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permisos insuficientes (SoD). Roles habilitados: {', '.join(ROLES_LECTURA_MAPA)}",
            )
        username = str(user.get("username") or "").strip()
        tema = resolver_tema_mapa(theme, username)
        return HTMLResponse(
            content=_renderizar_html_mapa(tema),
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )

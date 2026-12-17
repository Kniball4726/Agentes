"""Ruta web protegida `/mapa-clientes` con Leaflet local (OpenStreetMap) y control SoD."""

from __future__ import annotations

import os
from typing import Annotated, Any, Dict

from fastapi import Depends, HTTPException, status
from starlette.responses import HTMLResponse

from ..api.deps import require_document_access
from ..api.v1.clientes_mapa import ROLES_LECTURA_MAPA

_HTML_MAPA_CLIENTES = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="referrer" content="strict-origin-when-cross-origin" />
  <title>StockAgent · Mapa de Clientes</title>
  <link rel="stylesheet" href="/vendor/leaflet/leaflet.css" />
  <style>
    :root {
      --bg: #f8fafc;
      --surface: #ffffff;
      --border: #e2e8f0;
      --text: #0f172a;
      --muted: #475569;
      --primary: #2563eb;
      --green: #16a34a;
      --amber: #d97706;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      height: 100vh;
      display: flex;
      flex-direction: column;
    }
    header {
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 10px 16px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 12px;
      justify-content: space-between;
    }
    .brand { display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 16px; }
    .kpis { display: flex; gap: 8px; flex-wrap: wrap; }
    .kpi {
      background: #f1f5f9;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 4px 10px;
      font-size: 12px;
      color: var(--muted);
    }
    .kpi strong { color: var(--text); margin-left: 4px; }
    .toolbar {
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 8px 16px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }
    .btn-group { display: inline-flex; border: 1px solid var(--border); border-radius: 8px; overflow: hidden; }
    .btn-filter {
      border: none;
      background: var(--surface);
      color: var(--muted);
      padding: 7px 12px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
    }
    .btn-filter.active { background: var(--primary); color: #fff; }
    .search-input {
      flex: 1;
      min-width: 220px;
      max-width: 360px;
      padding: 7px 12px;
      border: 1px solid var(--border);
      border-radius: 8px;
      font-size: 13px;
    }
    .btn-refresh {
      padding: 7px 12px;
      border: 1px solid var(--border);
      background: var(--surface);
      border-radius: 8px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
    }
    .btn-primary {
      padding: 7px 12px;
      border: 1px solid var(--primary);
      background: var(--primary);
      color: #fff;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
    }
    .btn-primary:disabled { opacity: 0.65; cursor: wait; }
    .btn-depot {
      padding: 7px 12px;
      border: 1px solid #b91c1c;
      background: #fef2f2;
      color: #991b1b;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 700;
      cursor: pointer;
    }
    .btn-depot:hover { background: #fee2e2; }
    .sort-select {
      padding: 7px 10px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      border-radius: 8px;
      font-size: 13px;
      font-weight: 600;
    }
    .hidden { display: none !important; }
    .status-bar { font-size: 12px; color: var(--muted); margin-left: auto; }
    .status-bar.status-error { color: #b91c1c; font-weight: 600; }
    main { flex: 1; display: flex; min-height: 0; }
    aside {
      width: 320px;
      max-width: 40vw;
      background: var(--surface);
      border-right: 1px solid var(--border);
      overflow-y: auto;
      padding: 10px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    #map { flex: 1; min-height: 360px; }
    .sa-client-card {
      width: 100%;
      text-align: left;
      background: #fff;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 10px;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .sa-client-card:hover { border-color: var(--primary); background: #eff6ff; }
    .sa-client-unlocated { opacity: 0.72; cursor: default; }
    .sa-client-header { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
    .sa-client-name { font-weight: 700; font-size: 13px; color: var(--text); }
    .sa-client-dir { font-size: 12px; color: var(--muted); }
    .sa-client-meta { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 2px; }
    .sa-card-actions { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 6px; }
    .sa-mini-btn {
      padding: 3px 8px;
      border: 1px solid var(--border);
      background: #f8fafc;
      color: var(--text);
      border-radius: 6px;
      font-size: 11px;
      font-weight: 600;
      cursor: pointer;
    }
    .sa-mini-btn:hover { border-color: var(--primary); color: var(--primary); background: #eff6ff; }
    .sa-mini-btn-primary { background: #eff6ff; border-color: #93c5fd; color: #1d4ed8; }
    .sa-modal-backdrop {
      position: fixed;
      inset: 0;
      background: rgba(15, 23, 42, 0.45);
      display: flex;
      align-items: center;
      justify-content: center;
      z-index: 2000;
      padding: 16px;
    }
    .sa-modal {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      width: 100%;
      max-width: 440px;
      padding: 18px;
      box-shadow: 0 20px 35px rgba(15, 23, 42, 0.2);
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .sa-modal h3 { margin: 0; font-size: 16px; color: var(--text); }
    .sa-modal p { margin: 0; font-size: 12px; color: var(--muted); }
    .sa-modal-input {
      width: 100%;
      padding: 9px 12px;
      border: 1px solid var(--border);
      border-radius: 8px;
      font-size: 14px;
    }
    .sa-modal-error { font-size: 12px; color: #b91c1c; min-height: 16px; }
    .sa-modal-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px; }
    .sa-badge {
      background: #e2e8f0;
      color: #334155;
      border-radius: 6px;
      padding: 1px 6px;
      font-size: 11px;
      font-weight: 600;
    }
    .sa-pill { border-radius: 999px; padding: 2px 8px; font-size: 11px; font-weight: 600; }
    .sa-pill-green { background: #dcfce7; color: #166534; }
    .sa-pill-amber { background: #fef3c7; color: #92400e; }
    .sa-pill-blue { background: #dbeafe; color: #1e40af; }
    .sa-pill-slate { background: #f1f5f9; color: #475569; }
    .sa-pill-depot { background: #dc2626; color: #fff; }
    .sa-pill-dist { background: #fee2e2; color: #991b1b; }
    .sa-empty { font-size: 13px; color: var(--muted); text-align: center; padding: 24px 8px; }
    .sa-popup { min-width: 210px; display: flex; flex-direction: column; gap: 6px; }
    .sa-popup-title { display: flex; align-items: center; gap: 6px; font-size: 14px; }
    .sa-popup-line { font-size: 12px; color: #1e293b; }
    .sa-popup-sub { font-size: 11px; color: #64748b; }
    .sa-popup-badges { display: flex; gap: 4px; flex-wrap: wrap; }
    .sa-popup-actions { margin-top: 4px; }
    .sa-btn-directions {
      display: inline-block;
      background: var(--primary);
      color: #fff !important;
      text-decoration: none;
      padding: 5px 10px;
      border-radius: 6px;
      font-size: 12px;
      font-weight: 600;
    }
    @media (max-width: 780px) {
      main { flex-direction: column-reverse; }
      aside { width: 100%; max-width: 100%; max-height: 36vh; border-right: none; border-top: 1px solid var(--border); }
    }
  </style>
</head>
<body>
  <header>
    <div class="brand">Mapa de Clientes · StockAgent (OpenStreetMap)</div>
    <div class="kpis">
      <span class="kpi">Ubicados<strong id="kpi-ubicados">0</strong></span>
      <span class="kpi">Pendientes<strong id="kpi-pendientes">0</strong></span>
      <span class="kpi">Sin dirección<strong id="kpi-sin-dir">0</strong></span>
      <span class="kpi">Total activos<strong id="kpi-total">0</strong></span>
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
  <script src="/vendor/leaflet/leaflet.js"></script>
  <script src="/js/clientes_mapa_geo.js"></script>
  <script src="/js/clientes_mapa.js"></script>
</body>
</html>
"""


def mapa_clientes_habilitado_env() -> bool:
    """Evalúa el kill switch `STOCKAGENT_UI_MAPA_CLIENTES` (activo por defecto)."""
    raw = os.environ.get("STOCKAGENT_UI_MAPA_CLIENTES", "1").strip().lower()
    return raw not in ("0", "false", "no", "off")


def registrar_rutas_mapa_clientes(app) -> None:
    """Registra la vista protegida `GET /mapa-clientes` con validación SoD."""

    @app.get("/mapa-clientes")
    async def _vista_mapa_clientes(
        user: Annotated[Dict[str, Any], Depends(require_document_access)],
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
        return HTMLResponse(
            content=_HTML_MAPA_CLIENTES,
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )

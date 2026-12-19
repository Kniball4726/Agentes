// StockAgent · Modo Cadete en Mapa Web HTTPS: GPS en vivo, geofencing y excepción auditada (Feature 029).
// Construcción DOM 100% segura vía textContent (anti-XSS).

(() => {
  "use strict";

  const PULSO_GPS_MIN_MS = 20000;

  /** @type {L.LeafletMap | null} */
  let mapaRef = null;
  /** @type {L.LayerGroup | null} */
  let capaPosicion = null;
  /** @type {boolean} */
  let modoActivo = false;
  /** @type {number} */
  let radioMetros = 200;
  /** @type {(() => Record<string, string>) | null} */
  let getHeadersFn = null;
  /** @type {((msg: string, isErr?: boolean) => void) | null} */
  let setEstadoFn = null;
  /** @type {(() => Promise<void>) | null} */
  let onReloadFn = null;
  /** @type {number | null} */
  let watchId = null;
  /** @type {{ lat: number; lng: number; accuracy: number | null } | null} */
  let posicionActual = null;
  /** @type {string} */
  let errorGps = "";
  /** @type {number} */
  let ultimoPulsoMs = 0;
  /** @type {AsignacionCadeteDTO[]} */
  let paradasEnReparto = [];
  /** @type {AsignacionCadeteDTO[]} */
  let paradasPendientes = [];
  /** @type {AsignacionCadeteDTO | null} */
  let paradaExcepcionActual = null;
  /** @type {boolean} */
  let modalVinculado = false;

  /**
   * @param {string} id
   * @returns {HTMLElement | null}
   */
  function byId(id) {
    return document.getElementById(id);
  }

  /**
   * @param {string} tag
   * @param {string} [className]
   * @param {string} [text]
   * @returns {HTMLElement}
   */
  function nodo(tag, className, text) {
    const n = document.createElement(tag);
    if (className) {
      n.className = className;
    }
    if (typeof text === "string") {
      n.textContent = text;
    }
    return n;
  }

  /**
   * @param {HTMLElement | null} el
   */
  function limpiar(el) {
    if (!el) {
      return;
    }
    while (el.firstChild) {
      el.removeChild(el.firstChild);
    }
  }

  /**
   * @param {number} lat1
   * @param {number} lng1
   * @param {number} lat2
   * @param {number} lng2
   * @returns {number}
   */
  function calcularDistanciaMetros(lat1, lng1, lat2, lng2) {
    if (window.StockAgentMapaGeo && typeof window.StockAgentMapaGeo.haversineKm === "function") {
      return Math.round(window.StockAgentMapaGeo.haversineKm(lat1, lng1, lat2, lng2) * 1000);
    }
    const R = 6371000;
    const rad = Math.PI / 180;
    const dLat = (lat2 - lat1) * rad;
    const dLng = (lng2 - lng1) * rad;
    const a =
      Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLng / 2) * Math.sin(dLng / 2);
    return Math.round(R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a)));
  }

  /**
   * @param {AsignacionCadeteDTO} parada
   * @returns {{ puedeNormal: boolean; distM: number | null; textoEstado: string; claseEstado: string }}
   */
  function evaluarEstadoParada(parada) {
    if (!parada.tiene_coordenadas || parada.lat === null || parada.lng === null) {
      return {
        puedeNormal: false,
        distM: null,
        textoEstado: "Sin coordenadas del cliente · Usar excepción",
        claseEstado: "sa-geo-badge warn",
      };
    }
    if (!posicionActual) {
      return {
        puedeNormal: false,
        distM: null,
        textoEstado: errorGps ? `GPS no disponible (${errorGps})` : "Obteniendo señal GPS...",
        claseEstado: "sa-geo-badge warn",
      };
    }
    const distM = calcularDistanciaMetros(
      posicionActual.lat,
      posicionActual.lng,
      parada.lat,
      parada.lng
    );
    if (distM <= radioMetros) {
      return {
        puedeNormal: true,
        distM,
        textoEstado: `En destino (a ${distM} m · radio ${radioMetros} m)`,
        claseEstado: "sa-geo-badge ok",
      };
    }
    return {
      puedeNormal: false,
      distM,
      textoEstado: `A ${distM} m del destino (radio: ${radioMetros} m)`,
      claseEstado: "sa-geo-badge warn",
    };
  }

  function generarTxId() {
    const rnd = Math.floor(Math.random() * 1e6)
      .toString()
      .padStart(6, "0");
    return `web-entr-${Date.now()}-${rnd}`;
  }

  function dibujarMiPosicion() {
    if (!mapaRef || !capaPosicion || typeof window.L === "undefined") {
      return;
    }
    capaPosicion.clearLayers();
    if (!posicionActual) {
      return;
    }
    const marker = window.L.circleMarker([posicionActual.lat, posicionActual.lng], {
      radius: 8,
      color: "#1d4ed8",
      weight: 3,
      fillColor: "#3b82f6",
      fillOpacity: 0.95,
    });
    marker.bindTooltip("Tu ubicación GPS", { direction: "top", offset: [0, -8] });
    marker.addTo(capaPosicion);
  }

  async function enviarPulsoUbicacionSiCorresponde() {
    if (!modoActivo || !posicionActual || !getHeadersFn || paradasEnReparto.length === 0) {
      return;
    }
    const ahora = Date.now();
    if (ahora - ultimoPulsoMs < PULSO_GPS_MIN_MS) {
      return;
    }
    ultimoPulsoMs = ahora;
    try {
      await fetch("/api/v1/reparto/ubicacion", {
        method: "POST",
        headers: { ...getHeadersFn(), "Content-Type": "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({
          lat: posicionActual.lat,
          lng: posicionActual.lng,
          accuracy_m: posicionActual.accuracy,
        }),
      });
    } catch (_err) {
      // Fallo transitorio de red: se reintenta en el próximo pulso.
    }
  }

  /**
   * @param {AsignacionCadeteDTO} parada
   */
  function abrirModalExcepcion(parada) {
    const modal = byId("exc-modal");
    const titulo = byId("exc-title");
    const desc = byId("exc-desc");
    const input = /** @type {HTMLTextAreaElement | null} */ (byId("exc-input"));
    const err = byId("exc-error");
    if (!modal || !titulo || !desc || !input || !err) {
      return;
    }
    paradaExcepcionActual = parada;
    const ev = evaluarEstadoParada(parada);
    titulo.textContent = `Entrega con excepción · #${parada.nota_pedido}`;
    desc.textContent = `${parada.cliente} — ${ev.textoEstado}. Indicá el motivo obligatorio (mín. 5 caracteres); se notificará al administrador.`;
    input.value = "";
    err.textContent = "";
    modal.classList.remove("hidden");
    input.focus();
  }

  function cerrarModalExcepcion() {
    const modal = byId("exc-modal");
    paradaExcepcionActual = null;
    if (modal) {
      modal.classList.add("hidden");
    }
  }

  /**
   * @param {AsignacionCadeteDTO} parada
   * @param {boolean} forzarExcepcion
   * @param {string} motivoExcepcion
   */
  async function confirmarEntrega(parada, forzarExcepcion, motivoExcepcion) {
    if (!getHeadersFn) {
      return false;
    }
    /** @type {Record<string, unknown>} */
    const body = {
      client_tx_id: generarTxId(),
      forzar_excepcion: Boolean(forzarExcepcion),
      motivo_excepcion: motivoExcepcion || "",
    };
    if (posicionActual) {
      body.lat = posicionActual.lat;
      body.lng = posicionActual.lng;
      body.accuracy_m = posicionActual.accuracy;
    }
    const resp = await fetch(`/api/v1/reparto/pedidos/${parada.pedido_id}/entregar`, {
      method: "POST",
      headers: { ...getHeadersFn(), "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify(body),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      const detalle = typeof data.detail === "string" ? data.detail : `HTTP ${resp.status}`;
      if (setEstadoFn) {
        setEstadoFn(detalle, true);
      }
      return detalle;
    }
    if (setEstadoFn) {
      const tag = data.es_excepcion ? " (con excepción auditada)" : " (verificada GPS)";
      setEstadoFn(`Entrega confirmada para #${parada.nota_pedido}${tag}.`, false);
    }
    await cargarAsignacionesCadete();
    if (onReloadFn) {
      await onReloadFn();
    }
    return true;
  }

  function renderPanelCadete() {
    const lista = byId("client-list");
    if (!lista || !modoActivo) {
      return;
    }
    limpiar(lista);

    const cabecera = nodo("div", "sa-cadete-header");
    cabecera.appendChild(nodo("div", "sa-cadete-header-title", "Mis Paradas de Reparto"));
    const gpsInfo = posicionActual
      ? `GPS activo (±${Math.round(posicionActual.accuracy || 0)} m) · Radio: ${radioMetros} m`
      : errorGps
        ? `GPS no disponible: ${errorGps}`
        : "Esperando ubicación GPS del navegador...";
    cabecera.appendChild(nodo("div", "sa-cadete-header-sub", gpsInfo));
    lista.appendChild(cabecera);

    if (paradasEnReparto.length === 0) {
      const vacio = nodo(
        "div",
        "sa-empty",
        paradasPendientes.length > 0
          ? `Tenés ${paradasPendientes.length} pedido(s) pendiente(s) de aceptación QR en 'Mis Entregas'.`
          : "No tenés entregas activas en este momento."
      );
      lista.appendChild(vacio);
      return;
    }

    paradasEnReparto.forEach((parada) => {
      const ev = evaluarEstadoParada(parada);
      const card = nodo("div", "sa-client-card sa-cadete-stop-card");

      const top = nodo("div", "sa-client-header");
      top.appendChild(nodo("span", "sa-client-name", `#${parada.nota_pedido} · ${parada.cliente}`));
      top.appendChild(nodo("span", "sa-badge", `${parada.bultos} bulto(s)`));
      card.appendChild(top);

      card.appendChild(nodo("div", "sa-client-dir", parada.direccion || "Sin dirección cargada"));
      card.appendChild(nodo("div", ev.claseEstado, ev.textoEstado));

      const acciones = nodo("div", "sa-card-actions");

      const btnEntregar = /** @type {HTMLButtonElement} */ (
        nodo("button", "sa-mini-btn sa-mini-btn-primary", "Registrar Entrega")
      );
      btnEntregar.type = "button";
      btnEntregar.disabled = !ev.puedeNormal;
      btnEntregar.addEventListener("click", (e) => {
        e.stopPropagation();
        btnEntregar.disabled = true;
        void confirmarEntrega(parada, false, "").then((res) => {
          if (res !== true) {
            btnEntregar.disabled = false;
          }
        });
      });
      acciones.appendChild(btnEntregar);

      if (!ev.puedeNormal) {
        const btnExc = /** @type {HTMLButtonElement} */ (
          nodo("button", "sa-mini-btn", "Registrar con excepción")
        );
        btnExc.type = "button";
        btnExc.addEventListener("click", (e) => {
          e.stopPropagation();
          abrirModalExcepcion(parada);
        });
        acciones.appendChild(btnExc);
      }

      if (parada.tiene_coordenadas && parada.lat !== null && parada.lng !== null) {
        const linkNav = /** @type {HTMLAnchorElement} */ (
          nodo("a", "sa-mini-btn", "Cómo llegar")
        );
        linkNav.href = `https://www.openstreetmap.org/directions?to=${parada.lat},${parada.lng}`;
        linkNav.target = "_blank";
        linkNav.rel = "noopener noreferrer";
        acciones.appendChild(linkNav);

        card.addEventListener("click", () => {
          if (mapaRef && parada.lat !== null && parada.lng !== null) {
            mapaRef.flyTo([parada.lat, parada.lng], 16, { duration: 0.5 });
          }
        });
      }

      card.appendChild(acciones);
      lista.appendChild(card);
    });
  }

  async function cargarAsignacionesCadete() {
    if (!modoActivo || !getHeadersFn) {
      return;
    }
    try {
      const resp = await fetch("/api/v1/reparto/mis-asignaciones", {
        method: "GET",
        headers: getHeadersFn(),
        credentials: "same-origin",
      });
      if (!resp.ok) {
        return;
      }
      const data = await resp.json();
      if (typeof data.radio_entrega_metros === "number" && Number.isFinite(data.radio_entrega_metros)) {
        radioMetros = data.radio_entrega_metros;
      }
      paradasPendientes = Array.isArray(data.pendientes) ? data.pendientes : [];
      paradasEnReparto = Array.isArray(data.en_reparto) ? data.en_reparto : [];
      renderPanelCadete();
    } catch (_err) {
      // Se reintentará al actualizar manualmente.
    }
  }

  function iniciarGeolocalizacion() {
    if (watchId !== null) {
      return;
    }
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      errorGps = "Navegador sin soporte de geolocalización";
      renderPanelCadete();
      return;
    }
    watchId = navigator.geolocation.watchPosition(
      (pos) => {
        errorGps = "";
        posicionActual = {
          lat: pos.coords.latitude,
          lng: pos.coords.longitude,
          accuracy: Number.isFinite(pos.coords.accuracy) ? pos.coords.accuracy : null,
        };
        dibujarMiPosicion();
        renderPanelCadete();
        void enviarPulsoUbicacionSiCorresponde();
      },
      (err) => {
        errorGps = err && err.message ? err.message : "Permiso denegado o señal débil";
        renderPanelCadete();
      },
      {
        enableHighAccuracy: true,
        maximumAge: 5000,
        timeout: 15000,
      }
    );
  }

  function vincularModalExcepcion() {
    if (modalVinculado) {
      return;
    }
    modalVinculado = true;
    const modal = byId("exc-modal");
    const btnCancel = byId("exc-cancel");
    const btnSave = /** @type {HTMLButtonElement | null} */ (byId("exc-save"));
    const input = /** @type {HTMLTextAreaElement | null} */ (byId("exc-input"));
    const errEl = byId("exc-error");

    if (btnCancel) {
      btnCancel.addEventListener("click", cerrarModalExcepcion);
    }
    if (modal) {
      modal.addEventListener("click", (ev) => {
        if (ev.target === modal) {
          cerrarModalExcepcion();
        }
      });
    }
    if (btnSave && input && errEl) {
      btnSave.addEventListener("click", () => {
        if (!paradaExcepcionActual) {
          return;
        }
        const motivo = input.value.trim();
        if (motivo.length < 5) {
          errEl.textContent = "Ingresá un motivo de al menos 5 caracteres.";
          return;
        }
        errEl.textContent = "";
        btnSave.disabled = true;
        const target = paradaExcepcionActual;
        void confirmarEntrega(target, true, motivo).then((res) => {
          btnSave.disabled = false;
          if (res === true) {
            cerrarModalExcepcion();
          } else if (typeof res === "string") {
            errEl.textContent = res;
          }
        });
      });
    }
  }

  function detener() {
    modoActivo = false;
    if (watchId !== null && typeof navigator !== "undefined" && navigator.geolocation) {
      navigator.geolocation.clearWatch(watchId);
      watchId = null;
    }
    if (capaPosicion) {
      capaPosicion.clearLayers();
    }
  }

  /**
   * Configura el modo cadete con GPS en vivo y geofencing de entrega.
   * @param {{ map: L.LeafletMap; esCadete: boolean; radioMetros?: number; getHeaders: () => Record<string, string>; onStatus?: (msg: string, isErr?: boolean) => void; onReload?: () => Promise<void> }} opts
   */
  function configurar(opts) {
    if (!opts || !opts.esCadete || !opts.map || typeof window.L === "undefined") {
      detener();
      return;
    }
    mapaRef = opts.map;
    getHeadersFn = opts.getHeaders;
    setEstadoFn = typeof opts.onStatus === "function" ? opts.onStatus : null;
    onReloadFn = typeof opts.onReload === "function" ? opts.onReload : null;
    if (typeof opts.radioMetros === "number" && Number.isFinite(opts.radioMetros)) {
      radioMetros = opts.radioMetros;
    }
    if (!capaPosicion) {
      capaPosicion = window.L.layerGroup().addTo(mapaRef);
    }
    modoActivo = true;
    vincularModalExcepcion();
    iniciarGeolocalizacion();
    void cargarAsignacionesCadete();
  }

  window.StockAgentMapaGeofence = {
    configurar,
    detener,
    refrescar: cargarAsignacionesCadete,
  };
})();

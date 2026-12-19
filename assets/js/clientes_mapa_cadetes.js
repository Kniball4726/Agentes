// StockAgent · Capa de seguimiento GPS en vivo de cadetes (exclusivo para administrador).
// Construcción DOM segura (textContent), sin HTML interpolado ni exposición a roles no autorizados.

(() => {
  "use strict";

  const INTERVALO_POLL_MS = 15000;

  /** @type {number | null} */
  let timerPoll = null;
  /** @type {L.LeafletMap | null} */
  let mapaRef = null;
  /** @type {L.LayerGroup | null} */
  let capaCadetes = null;
  /** @type {boolean} */
  let activo = false;
  /** @type {(() => Record<string, string>) | null} */
  let buildHeadersFn = null;
  /** @type {((msg: string, isErr?: boolean) => void) | null} */
  let setEstadoFn = null;

  /**
   * @param {string} tag
   * @param {string} [className]
   * @param {string} [text]
   * @returns {HTMLElement}
   */
  function crearNodo(tag, className, text) {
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
   * @param {{username: string, lat: number, lng: number, accuracy_m: number | null, reported_at: string, pedidos_en_reparto: number, frescura: string}} cadete
   * @returns {HTMLElement}
   */
  function construirPopupCadete(cadete) {
    const wrap = crearNodo("div", "sa-popup");
    const titulo = crearNodo("div", "sa-popup-title", `Cadete: ${cadete.username}`);
    wrap.appendChild(titulo);

    const estadoTexto = cadete.frescura === "en_vivo" ? "Señal en vivo" : "Señal desactualizada";
    const badge = crearNodo(
      "div",
      cadete.frescura === "en_vivo" ? "sa-cadete-badge ok" : "sa-cadete-badge stale",
      estadoTexto
    );
    wrap.appendChild(badge);

    wrap.appendChild(
      crearNodo("div", "sa-popup-row", `Paradas en reparto: ${cadete.pedidos_en_reparto}`)
    );
    wrap.appendChild(
      crearNodo("div", "sa-popup-row", `Última lectura: ${cadete.reported_at || "-"}`)
    );
    if (typeof cadete.accuracy_m === "number" && Number.isFinite(cadete.accuracy_m)) {
      wrap.appendChild(
        crearNodo("div", "sa-popup-row", `Precisión aprox.: ±${Math.round(cadete.accuracy_m)} m`)
      );
    }
    return wrap;
  }

  /**
   * @param {CadeteUbicacionDTO[]} cadetes
   */
  function renderCadetes(cadetes) {
    const capa = capaCadetes;
    if (!mapaRef || !capa || typeof window.L === "undefined") {
      return;
    }
    capa.clearLayers();
    cadetes.forEach((c) => {
      if (!Number.isFinite(c.lat) || !Number.isFinite(c.lng)) {
        return;
      }
      const esVivo = c.frescura === "en_vivo";
      const marker = window.L.circleMarker([c.lat, c.lng], {
        radius: 9,
        color: esVivo ? "#047857" : "#b45309",
        weight: 3,
        fillColor: esVivo ? "#10b981" : "#f59e0b",
        fillOpacity: 0.92,
      });
      marker.bindTooltip(`${c.username} (${c.pedidos_en_reparto})`, {
        direction: "top",
        offset: [0, -8],
      });
      marker.bindPopup(construirPopupCadete(c));
      marker.addTo(capa);
    });
  }

  async function refrescarUbicaciones() {
    if (!activo || !buildHeadersFn) {
      return;
    }
    if (typeof document !== "undefined" && document.visibilityState !== "visible") {
      return;
    }
    try {
      const resp = await fetch("/api/v1/reparto/ubicaciones", {
        method: "GET",
        headers: buildHeadersFn(),
        credentials: "same-origin",
      });
      if (resp.status === 401 || resp.status === 403) {
        detener();
        return;
      }
      if (!resp.ok) {
        return;
      }
      const data = await resp.json();
      /** @type {CadeteUbicacionDTO[]} */
      const lista = Array.isArray(data.cadetes) ? data.cadetes : [];
      renderCadetes(lista);
      if (lista.length > 0 && setEstadoFn) {
        const vivos = lista.filter((c) => c.frescura === "en_vivo").length;
        setEstadoFn(`${lista.length} cadete(s) en reparto (${vivos} en vivo)`, false);
      }
    } catch (_err) {
      // Fallo transitorio de red: se reintenta en el próximo ciclo.
    }
  }

  function detener() {
    activo = false;
    if (timerPoll !== null) {
      window.clearInterval(timerPoll);
      timerPoll = null;
    }
    if (capaCadetes) {
      capaCadetes.clearLayers();
    }
  }

  /**
   * Inicia o actualiza el polling de ubicaciones GPS (solo si `puedeVer === true`).
   * @param {{map: L.LeafletMap, puedeVer: boolean, getHeaders: () => Record<string, string>, onStatus?: (msg: string, isErr?: boolean) => void}} opts
   */
  function configurar(opts) {
    if (!opts || !opts.puedeVer || !opts.map || typeof window.L === "undefined") {
      detener();
      return;
    }
    mapaRef = opts.map;
    buildHeadersFn = opts.getHeaders;
    setEstadoFn = typeof opts.onStatus === "function" ? opts.onStatus : null;
    if (!capaCadetes) {
      capaCadetes = window.L.layerGroup().addTo(mapaRef);
    }
    if (!activo) {
      activo = true;
      void refrescarUbicaciones();
      timerPoll = window.setInterval(() => {
        void refrescarUbicaciones();
      }, INTERVALO_POLL_MS);
    }
  }

  if (typeof document !== "undefined") {
    document.addEventListener("visibilitychange", () => {
      if (activo && document.visibilityState === "visible") {
        void refrescarUbicaciones();
      }
    });
  }

  window.StockAgentMapaCadetes = {
    configurar,
    detener,
    refrescar: refrescarUbicaciones,
  };
})();

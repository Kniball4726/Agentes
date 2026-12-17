// StockAgent · Helpers geográficos puros, marcador del depósito y trazado de rutas Leaflet.
// Construcción estrictamente segura vía DOM (textContent), sin HTML interpolado.

(() => {
  "use strict";

  const RADIO_TIERRA_KM = 6371.0088;

  /**
   * Crea un nodo DOM con texto plano seguro (anti-XSS).
   * @param {string} tag
   * @param {string} [className]
   * @param {string} [text]
   * @returns {HTMLElement}
   */
  function crearNodo(tag, className, text) {
    const node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (typeof text === "string") {
      node.textContent = text;
    }
    return node;
  }

  /**
   * Calcula distancia geodésica Haversine en kilómetros.
   * @param {number} lat1
   * @param {number} lng1
   * @param {number} lat2
   * @param {number} lng2
   * @returns {number}
   */
  function haversineKm(lat1, lng1, lat2, lng2) {
    /** @param {number} deg */
    const toRad = (deg) => (deg * Math.PI) / 180;
    const phi1 = toRad(lat1);
    const phi2 = toRad(lat2);
    const dphi = toRad(lat2 - lat1);
    const dlambda = toRad(lng2 - lng1);
    const a =
      Math.sin(dphi / 2) ** 2 +
      Math.cos(phi1) * Math.cos(phi2) * Math.sin(dlambda / 2) ** 2;
    const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(Math.max(0, 1 - a)));
    return Math.round(RADIO_TIERRA_KM * c * 100) / 100;
  }

  /**
   * Formatea una distancia en kilómetros a texto amigable (`m` si < 1 km, `km` si >= 1 km).
   * @param {number | null | undefined} km
   * @returns {string}
   */
  function formatearDistanciaKm(km) {
    if (typeof km !== "number" || !Number.isFinite(km) || km < 0) {
      return "";
    }
    if (km < 1) {
      return `${Math.round(km * 1000)} m`;
    }
    return `${km.toFixed(1).replace(".", ",")} km`;
  }

  /**
   * Formatea duración vehicular en minutos a texto compacto (`~14 min` o `~1 h 12 min`).
   * @param {number | null | undefined} min
   * @returns {string}
   */
  function formatearDuracionMin(min) {
    if (typeof min !== "number" || !Number.isFinite(min) || min < 0) {
      return "";
    }
    const total = Math.round(min);
    if (total < 60) {
      return `~${Math.max(1, total)} min`;
    }
    const horas = Math.floor(total / 60);
    const resto = total % 60;
    return resto > 0 ? `~${horas} h ${resto} min` : `~${horas} h`;
  }

  /**
   * Ordena una copia de la lista de clientes por nombre o cercanía al depósito.
   * @param {ClienteMapaDTO[]} clientes
   * @param {string} modoOrden
   * @returns {ClienteMapaDTO[]}
   */
  function ordenarClientes(clientes, modoOrden) {
    const copia = clientes.slice();
    if (modoOrden === "cercania") {
      copia.sort((a, b) => {
        const da =
          typeof a.distancia_deposito_km === "number" && Number.isFinite(a.distancia_deposito_km)
            ? a.distancia_deposito_km
            : Number.POSITIVE_INFINITY;
        const db =
          typeof b.distancia_deposito_km === "number" && Number.isFinite(b.distancia_deposito_km)
            ? b.distancia_deposito_km
            : Number.POSITIVE_INFINITY;
        if (da !== db) {
          return da - db;
        }
        return (a.nombre || "").localeCompare(b.nombre || "", "es");
      });
      return copia;
    }
    copia.sort((a, b) => (a.nombre || "").localeCompare(b.nombre || "", "es"));
    return copia;
  }

  /**
   * Construye la URL de OpenStreetMap Directions saliendo desde el depósito hacia el cliente.
   * @param {DepositoMapaDTO | null} deposito
   * @param {number} cliLat
   * @param {number} cliLng
   * @returns {string}
   */
  function construirUrlComoLlegarOsm(deposito, cliLat, cliLng) {
    const cLat = encodeURIComponent(String(cliLat));
    const cLng = encodeURIComponent(String(cliLng));
    if (deposito && Number.isFinite(deposito.lat) && Number.isFinite(deposito.lng)) {
      const dLat = encodeURIComponent(String(deposito.lat));
      const dLng = encodeURIComponent(String(deposito.lng));
      return `https://www.openstreetmap.org/directions?engine=fossgis_osrm_car&route=${dLat},${dLng};${cLat},${cLng}`;
    }
    return `https://www.openstreetmap.org/directions?to=${cLat},${cLng}`;
  }

  /**
   * Construye el popup seguro del depósito origen.
   * @param {DepositoMapaDTO} deposito
   * @returns {HTMLElement}
   */
  function construirPopupDeposito(deposito) {
    const box = crearNodo("div", "sa-popup");
    const title = crearNodo("div", "sa-popup-title");
    title.appendChild(crearNodo("span", "sa-pill sa-pill-depot", "DEPÓSITO"));
    title.appendChild(crearNodo("strong", "", deposito.nombre || "Depósito Pasteur"));
    box.appendChild(title);
    if (deposito.direccion) {
      box.appendChild(crearNodo("div", "sa-popup-line", deposito.direccion));
    }
    box.appendChild(
      crearNodo(
        "div",
        "sa-popup-sub",
        `Punto de salida del sistema (${deposito.lat.toFixed(5)}, ${deposito.lng.toFixed(5)})`
      )
    );
    return box;
  }

  /**
   * Crea el marcador visual diferenciado del depósito sobre Leaflet.
   * @param {DepositoMapaDTO} deposito
   * @returns {L.Layer}
   */
  function crearMarcadorDeposito(deposito) {
    const marker = L.circleMarker([deposito.lat, deposito.lng], {
      radius: 12,
      color: "#7f1d1d",
      weight: 3,
      fillColor: "#dc2626",
      fillOpacity: 0.96,
    });
    marker.bindPopup(construirPopupDeposito(deposito), { maxWidth: 300 });
    marker.bindTooltip(`${deposito.nombre} · ${deposito.direccion}`, {
      direction: "top",
      offset: [0, -10],
    });
    return marker;
  }

  /**
   * Dibuja en `capaRuta` la polilínea por calles o línea guía punteada y devuelve sus límites.
   * @param {L.LayerGroup} capaRuta
   * @param {RutaClienteMapaApiResponse} ruta
   * @returns {L.LatLngBounds | null}
   */
  function dibujarRutaEnCapa(capaRuta, ruta) {
    capaRuta.clearLayers();
    if (!Array.isArray(ruta.geometria) || ruta.geometria.length < 2) {
      return null;
    }
    const esCalles = ruta.modo === "calles";
    const poly = L.polyline(ruta.geometria, {
      color: esCalles ? "#dc2626" : "#64748b",
      weight: esCalles ? 4 : 3,
      opacity: esCalles ? 0.92 : 0.85,
      dashArray: esCalles ? undefined : "8, 8",
    });
    poly.addTo(capaRuta);
    return L.latLngBounds(ruta.geometria);
  }

  window.StockAgentMapaGeo = {
    formatearDistanciaKm,
    formatearDuracionMin,
    haversineKm,
    ordenarClientes,
    construirUrlComoLlegarOsm,
    crearMarcadorDeposito,
    dibujarRutaEnCapa,
  };
})();

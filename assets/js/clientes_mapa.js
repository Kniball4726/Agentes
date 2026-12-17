// StockAgent · Mapa Interactivo de Clientes (OpenStreetMap + Leaflet local)
// Construcción estrictamente segura vía DOM (textContent), sin innerHTML con datos de usuario.

(() => {
  "use strict";

  /** @type {[number, number]} */
  const CENTRO_BUENOS_AIRES = [-34.6037, -58.3816];
  const ZOOM_INICIAL = 11;

  /** @type {string} */
  let filtroActual = "todos";
  /** @type {string} */
  let busquedaActual = "";
  /** @type {number | null} */
  let timerBusqueda = null;
  /** @type {Map<number, L.Layer>} */
  const marcadoresPorId = new Map();

  const paramsUrl = new URLSearchParams(window.location.search);
  const docToken = paramsUrl.get("dt") || "";

  /**
   * Obtiene un elemento del DOM por ID o devuelve null.
   * @param {string} id
   * @returns {HTMLElement | null}
   */
  function byId(id) {
    return document.getElementById(id);
  }

  /**
   * Crea un elemento DOM con texto plano seguro (anti-XSS).
   * @param {string} tag
   * @param {string} [className]
   * @param {string} [text]
   * @returns {HTMLElement}
   */
  function el(tag, className, text) {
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
   * Limpia todos los hijos de un nodo DOM sin usar innerHTML.
   * @param {HTMLElement | null} node
   */
  function clearNode(node) {
    if (!node) {
      return;
    }
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  /**
   * Muestra un mensaje de estado en la barra superior.
   * @param {string} texto
   * @param {boolean} [esError]
   */
  function setEstado(texto, esError) {
    const banner = byId("map-status");
    if (!banner) {
      return;
    }
    banner.textContent = texto;
    banner.classList.toggle("status-error", Boolean(esError));
  }

  /**
   * Calcula color y tamaño del pin según estado operativo del cliente.
   * @param {ClienteMapaDTO} cliente
   * @returns {{ color: string; fillColor: string; radius: number; etiqueta: string }}
   */
  function estiloPin(cliente) {
    if (cliente.pedidos_listos_despacho > 0) {
      return {
        color: "#14532d",
        fillColor: "#16a34a",
        radius: 10,
        etiqueta: `${cliente.pedidos_listos_despacho} listo(s) despacho`,
      };
    }
    if (cliente.pedidos_turno > 0) {
      return {
        color: "#78350f",
        fillColor: "#f59e0b",
        radius: 9,
        etiqueta: `${cliente.pedidos_turno} pedido(s) turno`,
      };
    }
    return {
      color: "#1e3a8a",
      fillColor: "#2563eb",
      radius: 7,
      etiqueta: "Sin pedidos activos",
    };
  }

  /**
   * Construye el contenido del popup de Leaflet con nodos DOM seguros (sin HTML interpolado).
   * @param {ClienteMapaDTO} cliente
   * @param {number} lat
   * @param {number} lng
   * @returns {HTMLElement}
   */
  function construirPopup(cliente, lat, lng) {
    const box = el("div", "sa-popup");

    const titleRow = el("div", "sa-popup-title");
    titleRow.appendChild(el("strong", "", cliente.nombre));
    if (cliente.codigo) {
      titleRow.appendChild(el("span", "sa-badge", `#${cliente.codigo}`));
    }
    box.appendChild(titleRow);

    if (cliente.direccion) {
      box.appendChild(el("div", "sa-popup-line", `Dirección: ${cliente.direccion}`));
    }
    if (cliente.direccion_normalizada && cliente.direccion_normalizada !== cliente.direccion) {
      box.appendChild(el("div", "sa-popup-sub", cliente.direccion_normalizada));
    }

    const badges = el("div", "sa-popup-badges");
    if (cliente.pedidos_listos_despacho > 0) {
      badges.appendChild(
        el("span", "sa-pill sa-pill-green", `Listos despacho: ${cliente.pedidos_listos_despacho}`)
      );
    }
    if (cliente.pedidos_turno > 0) {
      badges.appendChild(
        el("span", "sa-pill sa-pill-amber", `Pedidos turno: ${cliente.pedidos_turno}`)
      );
    }
    if (cliente.geocode_estado === "manual") {
      badges.appendChild(el("span", "sa-pill sa-pill-slate", "Ubicación manual"));
    }
    if (badges.childNodes.length > 0) {
      box.appendChild(badges);
    }

    const actions = el("div", "sa-popup-actions");
    const link = document.createElement("a");
    link.className = "sa-btn-directions";
    const latStr = encodeURIComponent(String(lat));
    const lngStr = encodeURIComponent(String(lng));
    link.href = `https://www.openstreetmap.org/directions?to=${latStr},${lngStr}`;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = "Cómo llegar (OSM)";
    actions.appendChild(link);
    box.appendChild(actions);

    return box;
  }

  /**
   * Actualiza los KPIs superiores de resumen.
   * @param {ClientesMapaResumenDTO} resumen
   */
  function renderResumen(resumen) {
    const mapa = [
      ["kpi-ubicados", String(resumen.ubicados)],
      ["kpi-pendientes", String(resumen.pendientes)],
      ["kpi-sin-dir", String(resumen.sin_direccion)],
      ["kpi-total", String(resumen.total)],
    ];
    for (const [id, valor] of mapa) {
      const node = byId(id);
      if (node) {
        node.textContent = valor;
      }
    }
  }

  /**
   * Aplica un pequeño desplazamiento radial determinístico si dos clientes comparten coordenadas idénticas.
   * @param {ClienteMapaDTO[]} clientesUbicados
   * @returns {Array<{ cliente: ClienteMapaDTO; lat: number; lng: number; grupoTotal: number }>}
   */
  function calcularPosicionesAgrupadas(clientesUbicados) {
    /** @type {Map<string, ClienteMapaDTO[]>} */
    const grupos = new Map();
    for (const c of clientesUbicados) {
      if (c.lat === null || c.lng === null) {
        continue;
      }
      const key = `${c.lat.toFixed(5)},${c.lng.toFixed(5)}`;
      const arr = grupos.get(key) || [];
      arr.push(c);
      grupos.set(key, arr);
    }

    /** @type {Array<{ cliente: ClienteMapaDTO; lat: number; lng: number; grupoTotal: number }>} */
    const resultado = [];
    for (const items of grupos.values()) {
      const total = items.length;
      items.forEach((cliente, idx) => {
        const baseLat = /** @type {number} */ (cliente.lat);
        const baseLng = /** @type {number} */ (cliente.lng);
        if (total === 1) {
          resultado.push({ cliente, lat: baseLat, lng: baseLng, grupoTotal: 1 });
          return;
        }
        const angulo = (2 * Math.PI * idx) / total;
        const radio = 0.00025;
        resultado.push({
          cliente,
          lat: baseLat + Math.cos(angulo) * radio,
          lng: baseLng + Math.sin(angulo) * radio,
          grupoTotal: total,
        });
      });
    }
    return resultado;
  }

  /**
   * Renderiza la lista lateral de clientes y vincula click -> zoom en el mapa.
   * @param {ClienteMapaDTO[]} clientes
   * @param {L.LeafletMap} map
   */
  function renderListaClientes(clientes, map) {
    const lista = byId("client-list");
    if (!lista) {
      return;
    }
    clearNode(lista);

    if (clientes.length === 0) {
      lista.appendChild(el("div", "sa-empty", "No hay clientes que coincidan con el filtro actual."));
      return;
    }

    for (const cliente of clientes) {
      const card = el("button", "sa-client-card");
      card.setAttribute("type", "button");

      const header = el("div", "sa-client-header");
      header.appendChild(el("span", "sa-client-name", cliente.nombre));
      if (cliente.codigo) {
        header.appendChild(el("span", "sa-badge", `#${cliente.codigo}`));
      }
      card.appendChild(header);

      const dirTexto = cliente.direccion || "Sin dirección cargada";
      card.appendChild(el("div", "sa-client-dir", dirTexto));

      const meta = el("div", "sa-client-meta");
      const ubicado = cliente.lat !== null && cliente.lng !== null;
      if (ubicado) {
        const est = estiloPin(cliente);
        meta.appendChild(el("span", "sa-pill sa-pill-blue", est.etiqueta));
      } else {
        const label =
          !cliente.direccion
            ? "Sin dirección"
            : cliente.geocode_estado === "sin_resultados"
              ? "No encontrado"
              : cliente.geocode_estado === "error"
                ? "Error geocodificación"
                : "Pendiente ubicar";
        meta.appendChild(el("span", "sa-pill sa-pill-slate", label));
      }
      card.appendChild(meta);

      if (ubicado && cliente.lat !== null && cliente.lng !== null) {
        const latNum = cliente.lat;
        const lngNum = cliente.lng;
        card.addEventListener("click", () => {
          map.flyTo([latNum, lngNum], 15, { duration: 0.6 });
          const marker = marcadoresPorId.get(cliente.id);
          if (marker) {
            marker.openPopup();
          }
        });
      } else {
        card.classList.add("sa-client-unlocated");
      }

      lista.appendChild(card);
    }
  }

  function inicializar() {
    const mapContainer = byId("map");
    if (!mapContainer || typeof L === "undefined") {
      setEstado("No se pudo inicializar el motor local de mapas Leaflet.", true);
      return;
    }

    const map = L.map(mapContainer, {
      center: CENTRO_BUENOS_AIRES,
      zoom: ZOOM_INICIAL,
      zoomControl: true,
    });

    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(map);

    const capaMarcadores = L.layerGroup().addTo(map);

    async function cargarClientes() {
      setEstado("Cargando clientes...", false);
      const query = new URLSearchParams();
      query.set("filtro", filtroActual);
      if (busquedaActual) {
        query.set("q", busquedaActual);
      }
      if (docToken) {
        query.set("dt", docToken);
      }

      try {
        const resp = await fetch(`/api/v1/clientes/mapa?${query.toString()}`, {
          method: "GET",
          headers: { Accept: "application/json" },
          credentials: "same-origin",
        });
        if (!resp.ok) {
          if (resp.status === 401 || resp.status === 403) {
            setEstado("Sesión expirada o sin permisos SoD para ver el Mapa de Clientes.", true);
          } else {
            setEstado(`Error al consultar clientes (HTTP ${resp.status}).`, true);
          }
          return;
        }
        /** @type {ClientesMapaApiResponse} */
        const data = await resp.json();
        renderResumen(data.resumen);
        capaMarcadores.clearLayers();
        marcadoresPorId.clear();

        const ubicados = data.clientes.filter(
          (c) => c.lat !== null && c.lng !== null && (c.geocode_estado === "ok" || c.geocode_estado === "manual")
        );
        const posiciones = calcularPosicionesAgrupadas(ubicados);

        /** @type {Array<[number, number]>} */
        const coordsBounds = [];
        for (const item of posiciones) {
          const est = estiloPin(item.cliente);
          const marker = L.circleMarker([item.lat, item.lng], {
            radius: est.radius,
            color: est.color,
            weight: 2,
            fillColor: est.fillColor,
            fillOpacity: 0.88,
          });
          marker.bindPopup(construirPopup(item.cliente, item.lat, item.lng), { maxWidth: 300 });
          marker.addTo(capaMarcadores);
          marcadoresPorId.set(item.cliente.id, marker);
          coordsBounds.push([item.lat, item.lng]);
        }

        renderListaClientes(data.clientes, map);

        if (coordsBounds.length > 0) {
          const bounds = L.latLngBounds(coordsBounds);
          if (bounds.isValid()) {
            map.fitBounds(bounds.pad(0.15), { padding: [32, 32], maxZoom: 15 });
          }
        }

        const estadoTexto = data.habilitado
          ? `Mostrando ${ubicados.length} cliente(s) ubicado(s) de ${data.clientes.length} en filtro '${data.filtro}' · Región: ${data.region_defecto}`
          : "Geolocalización pausada por administrador (solo coordenadas en caché).";
        setEstado(estadoTexto, false);
      } catch (_err) {
        setEstado("No se pudo conectar con el servidor StockAgent para cargar el mapa.", true);
      }
    }

    const botonesFiltro = document.querySelectorAll("[data-filtro]");
    botonesFiltro.forEach((btn) => {
      btn.addEventListener("click", () => {
        const valor = btn.getAttribute("data-filtro") || "todos";
        filtroActual = valor;
        botonesFiltro.forEach((b) => b.classList.toggle("active", b === btn));
        void cargarClientes();
      });
    });

    const inputBuscar = /** @type {HTMLInputElement | null} */ (byId("search-input"));
    if (inputBuscar) {
      inputBuscar.addEventListener("input", () => {
        if (timerBusqueda !== null) {
          window.clearTimeout(timerBusqueda);
        }
        timerBusqueda = window.setTimeout(() => {
          busquedaActual = inputBuscar.value.trim();
          void cargarClientes();
        }, 280);
      });
    }

    const btnRefrescar = byId("btn-refresh");
    if (btnRefrescar) {
      btnRefrescar.addEventListener("click", () => {
        void cargarClientes();
      });
    }

    void cargarClientes();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", inicializar);
  } else {
    inicializar();
  }
})();

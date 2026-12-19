// StockAgent · Mapa Interactivo de Clientes (OpenStreetMap + Leaflet local)
// Construcción estrictamente segura vía DOM (textContent), sin HTML interpolado con datos de usuario.

(() => {
  "use strict";

  /** @type {[number, number]} */
  const CENTRO_BUENOS_AIRES = [-34.60069, -58.40195];
  const ZOOM_INICIAL = 12;
  const MAX_AUTO_GEOCODIFICACION = 25;
  const PAUSA_NOMINATIM_MS = 1050;

  /** @type {DepositoMapaDTO} */
  const DEPOSITO_DEFECTO = {
    nombre: "Depósito Pasteur",
    direccion: "Pasteur 731, Buenos Aires, Argentina",
    lat: -34.60069,
    lng: -58.40195,
  };

  /** @type {string} */
  let filtroActual = "todos";
  /** @type {string} */
  let ordenActual = "nombre";
  /** @type {string} */
  let busquedaActual = "";
  /** @type {number | null} */
  let timerBusqueda = null;
  /** @type {boolean} */
  let puedeEditar = false;
  /** @type {boolean} */
  let habilitadoGeo = true;
  /** @type {string} */
  let regionDefecto = "Buenos Aires, Argentina";
  /** @type {DepositoMapaDTO} */
  let depositoActual = { ...DEPOSITO_DEFECTO };
  /** @type {boolean} */
  let autoGeoEjecutado = false;
  /** @type {boolean} */
  let geocodificando = false;
  /** @type {boolean} */
  let calculandoRuta = false;
  /** @type {ClienteMapaDTO[]} */
  let clientesActuales = [];
  /** @type {L.Layer | null} */
  let marcadorDeposito = null;
  /** @type {ClientesMapaResumenDTO} */
  let resumenActual = {
    total: 0,
    ubicados: 0,
    sin_direccion: 0,
    pendientes: 0,
    sin_resultados: 0,
    error: 0,
    manual: 0,
  };
  /** @type {ClienteMapaDTO | null} */
  let clienteEditando = null;
  /** @type {Map<number, L.Layer>} */
  const marcadoresPorId = new Map();

  const paramsUrl = new URLSearchParams(window.location.search);
  const docToken = paramsUrl.get("dt") || "";
  if (docToken && window.history && typeof window.history.replaceState === "function") {
    paramsUrl.delete("dt");
    const qsLimpia = paramsUrl.toString();
    const urlLimpia = `${window.location.pathname}${qsLimpia ? `?${qsLimpia}` : ""}${window.location.hash || ""}`;
    window.history.replaceState(null, "", urlLimpia);
  }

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
   * Limpia todos los hijos de un nodo DOM de forma segura.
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
   * Construye URL limpia de API sin exponer el token efímero en la query string.
   * @param {string} path
   * @param {URLSearchParams} [params]
   * @returns {string}
   */
  function buildApiUrl(path, params) {
    const query = params ? new URLSearchParams(params.toString()) : new URLSearchParams();
    const qs = query.toString();
    return qs ? `${path}?${qs}` : path;
  }

  /**
   * Construye cabeceras HTTP adjuntando el token efímero en `X-Doc-Token`.
   * @param {Record<string, string>} [extra]
   * @returns {Record<string, string>}
   */
  function buildApiHeaders(extra) {
    /** @type {Record<string, string>} */
    const headers = { Accept: "application/json", ...(extra || {}) };
    if (docToken) {
      headers["X-Doc-Token"] = docToken;
    }
    return headers;
  }

  /**
   * Espera la cantidad de milisegundos indicada.
   * @param {number} ms
   * @returns {Promise<void>}
   */
  function esperarMs(ms) {
    return new Promise((resolve) => {
      window.setTimeout(resolve, ms);
    });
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
   * Determina si un cliente ya cuenta con un pin válido en el mapa.
   * @param {ClienteMapaDTO} cliente
   * @returns {boolean}
   */
  function estaUbicado(cliente) {
    return (
      cliente.lat !== null &&
      cliente.lng !== null &&
      (cliente.geocode_estado === "ok" || cliente.geocode_estado === "manual")
    );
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
   * Construye el contenido del popup de Leaflet con nodos DOM seguros.
   * @param {ClienteMapaDTO} cliente
   * @param {number} lat
   * @param {number} lng
   * @param {(cliente: ClienteMapaDTO) => void} onEditarDireccion
   * @param {(cliente: ClienteMapaDTO) => void} onVerRuta
   * @returns {HTMLElement}
   */
  function construirPopup(cliente, lat, lng, onEditarDireccion, onVerRuta) {
    const geo = window.StockAgentMapaGeo;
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
    const distTxt = geo ? geo.formatearDistanciaKm(cliente.distancia_deposito_km) : "";
    if (distTxt) {
      badges.appendChild(el("span", "sa-pill sa-pill-dist", `A ${distTxt} del depósito`));
    }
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
    link.href = geo
      ? geo.construirUrlComoLlegarOsm(depositoActual, lat, lng)
      : `https://www.openstreetmap.org/directions?to=${encodeURIComponent(String(lat))},${encodeURIComponent(String(lng))}`;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = "Cómo llegar (OSM)";
    actions.appendChild(link);

    const btnRuta = el("button", "sa-mini-btn sa-mini-btn-primary", "Ver ruta por calles");
    btnRuta.setAttribute("type", "button");
    btnRuta.style.marginLeft = "6px";
    btnRuta.addEventListener("click", () => {
      onVerRuta(cliente);
    });
    actions.appendChild(btnRuta);

    if (puedeEditar) {
      const btnEdit = el("button", "sa-mini-btn", "Editar dirección");
      btnEdit.setAttribute("type", "button");
      btnEdit.style.marginLeft = "6px";
      btnEdit.addEventListener("click", () => {
        onEditarDireccion(cliente);
      });
      actions.appendChild(btnEdit);
    }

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
   * Clasifica el estado de un cliente en las cubetas del KPI resumen.
   * @param {string} direccion
   * @param {string} estado
   * @returns {"ubicados" | "sin_direccion" | "pendientes" | "sin_resultados" | "error"}
   */
  function categoriaResumen(direccion, estado) {
    if (estado === "ok" || estado === "manual") {
      return "ubicados";
    }
    if (!direccion.trim()) {
      return "sin_direccion";
    }
    if (estado === "sin_resultados") {
      return "sin_resultados";
    }
    if (estado === "error") {
      return "error";
    }
    return "pendientes";
  }

  /**
   * Ajusta el contador de KPIs en memoria tras actualizar un cliente.
   * @param {string} dirAnterior
   * @param {string} estadoAnterior
   * @param {string} dirNueva
   * @param {string} estadoNuevo
   */
  function ajustarResumenLocal(dirAnterior, estadoAnterior, dirNueva, estadoNuevo) {
    const catAntes = categoriaResumen(dirAnterior, estadoAnterior);
    const catDespues = categoriaResumen(dirNueva, estadoNuevo);
    if (catAntes !== catDespues) {
      resumenActual[catAntes] = Math.max(0, resumenActual[catAntes] - 1);
      resumenActual[catDespues] += 1;
    }
    if (estadoAnterior === "manual" && estadoNuevo !== "manual") {
      resumenActual.manual = Math.max(0, resumenActual.manual - 1);
    } else if (estadoAnterior !== "manual" && estadoNuevo === "manual") {
      resumenActual.manual += 1;
    }
    renderResumen(resumenActual);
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
   * Centra el mapa en el pin de un cliente y abre su popup.
   * @param {L.LeafletMap} map
   * @param {ClienteMapaDTO} cliente
   */
  function enfocarClienteEnMapa(map, cliente) {
    if (cliente.lat === null || cliente.lng === null) {
      return;
    }
    map.flyTo([cliente.lat, cliente.lng], 15, { duration: 0.6 });
    const marker = marcadoresPorId.get(cliente.id);
    if (marker) {
      marker.openPopup();
    }
  }

  /**
   * Renderiza la lista lateral de clientes con zoom al pin, distancia y acciones.
   * @param {ClienteMapaDTO[]} clientes
   * @param {L.LeafletMap} map
   * @param {(cliente: ClienteMapaDTO) => void} onEditarDireccion
   * @param {(cliente: ClienteMapaDTO) => void} onUbicarUno
   * @param {(cliente: ClienteMapaDTO) => void} onVerRuta
   */
  function renderListaClientes(clientes, map, onEditarDireccion, onUbicarUno, onVerRuta) {
    const lista = byId("client-list");
    if (!lista) {
      return;
    }
    clearNode(lista);

    if (clientes.length === 0) {
      lista.appendChild(el("div", "sa-empty", "No hay clientes que coincidan con el filtro actual."));
      return;
    }

    const geo = window.StockAgentMapaGeo;
    const ordenados = geo ? geo.ordenarClientes(clientes, ordenActual) : clientes;

    for (const cliente of ordenados) {
      const card = el("div", "sa-client-card");
      const ubicado = estaUbicado(cliente);

      const header = el("div", "sa-client-header");
      header.appendChild(el("span", "sa-client-name", cliente.nombre));
      if (cliente.codigo) {
        header.appendChild(el("span", "sa-badge", `#${cliente.codigo}`));
      }
      card.appendChild(header);

      const dirTexto = cliente.direccion || "Sin dirección cargada";
      card.appendChild(el("div", "sa-client-dir", dirTexto));

      const meta = el("div", "sa-client-meta");
      if (ubicado) {
        const distTxt = geo ? geo.formatearDistanciaKm(cliente.distancia_deposito_km) : "";
        if (distTxt) {
          meta.appendChild(el("span", "sa-pill sa-pill-dist", distTxt));
        }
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

      const actions = el("div", "sa-card-actions");
      if (ubicado) {
        const btnRuta = el("button", "sa-mini-btn sa-mini-btn-primary", "Ver ruta por calles");
        btnRuta.setAttribute("type", "button");
        btnRuta.addEventListener("click", (ev) => {
          ev.stopPropagation();
          onVerRuta(cliente);
        });
        actions.appendChild(btnRuta);
      }
      if (puedeEditar) {
        const btnDir = el(
          "button",
          "sa-mini-btn",
          cliente.direccion ? "Editar dirección" : "Agregar dirección"
        );
        btnDir.setAttribute("type", "button");
        btnDir.addEventListener("click", (ev) => {
          ev.stopPropagation();
          onEditarDireccion(cliente);
        });
        actions.appendChild(btnDir);

        if (!ubicado && cliente.direccion && habilitadoGeo) {
          const btnGeo = el("button", "sa-mini-btn sa-mini-btn-primary", "Ubicar ahora");
          btnGeo.setAttribute("type", "button");
          btnGeo.addEventListener("click", (ev) => {
            ev.stopPropagation();
            onUbicarUno(cliente);
          });
          actions.appendChild(btnGeo);
        }
      }
      if (actions.childNodes.length > 0) {
        card.appendChild(actions);
      }

      if (ubicado) {
        card.setAttribute("role", "button");
        card.setAttribute("tabindex", "0");
        card.addEventListener("click", () => {
          enfocarClienteEnMapa(map, cliente);
        });
        card.addEventListener("keydown", (ev) => {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            enfocarClienteEnMapa(map, cliente);
          }
        });
      } else {
        card.classList.add("sa-client-unlocated");
      }

      lista.appendChild(card);
    }
  }

  /**
   * Actualiza visibilidad y texto del botón "Ubicar pendientes" en la barra superior.
   */
  function actualizarBotonPendientes() {
    const btn = /** @type {HTMLButtonElement | null} */ (byId("btn-geocode-pending"));
    if (!btn) {
      return;
    }
    const pendientes = clientesActuales.filter(
      (c) =>
        Boolean((c.direccion || "").trim()) &&
        (c.geocode_estado === "pendiente" || c.geocode_estado === "error")
    );
    if (!puedeEditar || !habilitadoGeo || pendientes.length === 0) {
      btn.classList.add("hidden");
      return;
    }
    btn.classList.remove("hidden");
    btn.disabled = geocodificando;
    btn.textContent = geocodificando
      ? "Ubicando..."
      : `Ubicar pendientes (${pendientes.length})`;
  }

  /**
   * Aplica la respuesta de geocodificación sobre un cliente en memoria.
   * @param {number} clienteId
   * @param {GeocodificarClienteApiResponse} res
   * @returns {ClienteMapaDTO | null}
   */
  function aplicarResultadoGeocodificacion(clienteId, res) {
    const idx = clientesActuales.findIndex((c) => c.id === clienteId);
    if (idx < 0) {
      return null;
    }
    const anterior = clientesActuales[idx];
    ajustarResumenLocal(
      anterior.direccion || "",
      anterior.geocode_estado || "pendiente",
      res.direccion || "",
      res.geocode_estado || "pendiente"
    );
    const geo = window.StockAgentMapaGeo;
    const distNueva =
      geo && res.lat !== null && res.lng !== null
        ? geo.haversineKm(depositoActual.lat, depositoActual.lng, res.lat, res.lng)
        : null;
    const actualizado = {
      ...anterior,
      direccion: res.direccion,
      direccion_normalizada: res.direccion_normalizada,
      lat: res.lat,
      lng: res.lng,
      geocode_estado: res.geocode_estado,
      geocode_fuente: res.geocode_fuente,
      geocoded_at: res.geocoded_at,
      distancia_deposito_km: distNueva,
    };
    clientesActuales[idx] = actualizado;
    return actualizado;
  }

  /**
   * Solicita geocodificación individual al backend a partir de la dirección del cliente.
   * @param {number} clienteId
   * @param {boolean} forzar
   * @returns {Promise<GeocodificarClienteApiResponse>}
   */
  async function apiGeocodificarCliente(clienteId, forzar) {
    const resp = await fetch(buildApiUrl(`/api/v1/clientes/${clienteId}/geocodificar`), {
      method: "POST",
      headers: buildApiHeaders({ "Content-Type": "application/json" }),
      credentials: "same-origin",
      body: JSON.stringify({ forzar }),
    });
    if (!resp.ok) {
      throw new Error(`HTTP ${resp.status}`);
    }
    return /** @type {Promise<GeocodificarClienteApiResponse>} */ (resp.json());
  }

  /**
   * Consulta al backend la ruta vehicular desde el depósito hasta un cliente.
   * @param {number} clienteId
   * @returns {Promise<RutaClienteMapaApiResponse>}
   */
  async function apiObtenerRutaCliente(clienteId) {
    const resp = await fetch(buildApiUrl(`/api/v1/clientes/${clienteId}/ruta`), {
      method: "GET",
      headers: buildApiHeaders(),
      credentials: "same-origin",
    });
    if (!resp.ok) {
      throw new Error(`HTTP ${resp.status}`);
    }
    return /** @type {Promise<RutaClienteMapaApiResponse>} */ (resp.json());
  }

  /**
   * Guarda la dirección postal de un cliente y la geocodifica de inmediato.
   * @param {number} clienteId
   * @param {string} direccion
   * @returns {Promise<GeocodificarClienteApiResponse>}
   */
  async function apiGuardarDireccion(clienteId, direccion) {
    const resp = await fetch(buildApiUrl(`/api/v1/clientes/${clienteId}/direccion`), {
      method: "PUT",
      headers: buildApiHeaders({ "Content-Type": "application/json" }),
      credentials: "same-origin",
      body: JSON.stringify({ direccion, geocodificar: true }),
    });
    if (!resp.ok) {
      throw new Error(`HTTP ${resp.status}`);
    }
    return /** @type {Promise<GeocodificarClienteApiResponse>} */ (resp.json());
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
      referrerPolicy: "strict-origin-when-cross-origin",
    }).addTo(map);

    const capaRuta = L.layerGroup().addTo(map);
    const capaMarcadores = L.layerGroup().addTo(map);
    const capaDeposito = L.layerGroup().addTo(map);
    const btnLimpiarRuta = byId("btn-clear-route");

    function renderMarcadorDeposito() {
      capaDeposito.clearLayers();
      marcadorDeposito = null;
      const geo = window.StockAgentMapaGeo;
      if (!geo || !depositoActual) {
        return;
      }
      marcadorDeposito = geo.crearMarcadorDeposito(depositoActual);
      marcadorDeposito.addTo(capaDeposito);
      if (typeof marcadorDeposito.bringToFront === "function") {
        marcadorDeposito.bringToFront();
      }
    }

    /**
     * Limpia el trazado de ruta activo en el mapa.
     * @param {boolean} notificar
     */
    function limpiarRutaActiva(notificar) {
      capaRuta.clearLayers();
      if (btnLimpiarRuta) {
        btnLimpiarRuta.classList.add("hidden");
      }
      if (notificar) {
        setEstado("Ruta limpiada.", false);
      }
    }

    /**
     * Solicita y dibuja la ruta por calles (o línea guía punteada) desde el depósito al cliente.
     * @param {ClienteMapaDTO} cliente
     */
    async function mostrarRutaHaciaCliente(cliente) {
      if (calculandoRuta) {
        setEstado("Esperá a que finalice el cálculo de ruta actual...", false);
        return;
      }
      const geo = window.StockAgentMapaGeo;
      calculandoRuta = true;
      setEstado(`Calculando ruta por calles desde ${depositoActual.nombre} hacia ${cliente.nombre}...`, false);
      try {
        const res = await apiObtenerRutaCliente(cliente.id);
        if (res.deposito) {
          depositoActual = res.deposito;
          renderMarcadorDeposito();
        }
        const bounds = geo ? geo.dibujarRutaEnCapa(capaRuta, res) : null;
        if (btnLimpiarRuta) {
          btnLimpiarRuta.classList.remove("hidden");
        }
        if (bounds && bounds.isValid()) {
          map.fitBounds(bounds.pad(0.18), { padding: [36, 36], maxZoom: 16 });
        }
        if (marcadorDeposito && typeof marcadorDeposito.bringToFront === "function") {
          marcadorDeposito.bringToFront();
        }
        const distTxt = geo ? geo.formatearDistanciaKm(res.distancia_km) : `${res.distancia_km} km`;
        if (res.modo === "calles") {
          const durTxt = geo ? geo.formatearDuracionMin(res.duracion_min) : "";
          const sufijoCache = res.desde_cache ? " · caché" : "";
          setEstado(
            `Ruta por calles hacia ${res.cliente_nombre}: ${distTxt}${durTxt ? ` · ${durTxt}` : ""} (desde ${depositoActual.nombre}${sufijoCache})`,
            false
          );
        } else {
          setEstado(
            `${res.mensaje} (${res.cliente_nombre}: ${distTxt} en línea recta)`,
            true
          );
        }
      } catch (_err) {
        setEstado(`No se pudo calcular la ruta hacia ${cliente.nombre}.`, true);
      } finally {
        calculandoRuta = false;
      }
    }

    const modal = byId("addr-modal");
    const modalTitle = byId("addr-title");
    const modalInput = /** @type {HTMLInputElement | null} */ (byId("addr-input"));
    const modalError = byId("addr-error");
    const modalCancel = byId("addr-cancel");
    const modalSave = /** @type {HTMLButtonElement | null} */ (byId("addr-save"));

    /**
     * Abre el modal inline para cargar o corregir la dirección de un cliente.
     * @param {ClienteMapaDTO} cliente
     */
    function abrirModalDireccion(cliente) {
      if (!modal || !modalInput || !modalTitle || !modalError) {
        return;
      }
      clienteEditando = cliente;
      modalTitle.textContent = `Dirección · ${cliente.nombre}`;
      modalInput.value = cliente.direccion || "";
      modalError.textContent = "";
      modal.classList.remove("hidden");
      modalInput.focus();
    }

    function cerrarModalDireccion() {
      if (!modal) {
        return;
      }
      clienteEditando = null;
      modal.classList.add("hidden");
    }

    /**
     * Redibuja pines en el mapa, listado lateral y botón de pendientes.
     * @param {boolean} ajustarVista
     */
    function renderMapaYLista(ajustarVista) {
      capaMarcadores.clearLayers();
      marcadoresPorId.clear();

      const ubicados = clientesActuales.filter(estaUbicado);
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
        marker.bindPopup(
          construirPopup(
            item.cliente,
            item.lat,
            item.lng,
            abrirModalDireccion,
            (cli) => {
              void mostrarRutaHaciaCliente(cli);
            }
          ),
          { maxWidth: 320 }
        );
        marker.addTo(capaMarcadores);
        marcadoresPorId.set(item.cliente.id, marker);
        coordsBounds.push([item.lat, item.lng]);
      }

      renderMarcadorDeposito();
      if (depositoActual && Number.isFinite(depositoActual.lat) && Number.isFinite(depositoActual.lng)) {
        coordsBounds.push([depositoActual.lat, depositoActual.lng]);
      }

      renderListaClientes(
        clientesActuales,
        map,
        abrirModalDireccion,
        (cliente) => {
          void ubicarUnoSolo(cliente);
        },
        (cliente) => {
          void mostrarRutaHaciaCliente(cliente);
        }
      );
      actualizarBotonPendientes();

      if (ajustarVista && coordsBounds.length > 0) {
        const bounds = L.latLngBounds(coordsBounds);
        if (bounds.isValid()) {
          map.fitBounds(bounds.pad(0.15), { padding: [32, 32], maxZoom: 15 });
        }
      }
    }

    /**
     * Ubica un cliente individual a partir de su dirección y enfoca su pin.
     * @param {ClienteMapaDTO} cliente
     */
    async function ubicarUnoSolo(cliente) {
      if (geocodificando) {
        setEstado("Esperá a que termine la ubicación en curso...", false);
        return;
      }
      geocodificando = true;
      actualizarBotonPendientes();
      setEstado(`Ubicando a ${cliente.nombre} desde su dirección...`, false);
      try {
        const res = await apiGeocodificarCliente(cliente.id, true);
        const actualizado = aplicarResultadoGeocodificacion(cliente.id, res);
        renderMapaYLista(false);
        if (actualizado && estaUbicado(actualizado)) {
          enfocarClienteEnMapa(map, actualizado);
          setEstado(`${res.nombre}: ubicado correctamente en el mapa.`, false);
        } else {
          setEstado(`${res.nombre}: ${res.mensaje}`, true);
        }
      } catch (_err) {
        setEstado(`No se pudo ubicar a ${cliente.nombre}. Revisá la dirección o conexión.`, true);
      } finally {
        geocodificando = false;
        actualizarBotonPendientes();
      }
    }

    /**
     * Ubica progresivamente clientes pendientes desde su dirección (1 req/seg) dibujando pines en vivo.
     * @param {ClienteMapaDTO[]} candidatos
     */
    async function ubicarPendientesProgresivo(candidatos) {
      if (geocodificando || !puedeEditar || !habilitadoGeo || candidatos.length === 0) {
        return;
      }
      const lote = candidatos.slice(0, MAX_AUTO_GEOCODIFICACION);
      geocodificando = true;
      actualizarBotonPendientes();

      let ubicadosNuevos = 0;
      let sinResultados = 0;
      let errores = 0;

      try {
        for (let i = 0; i < lote.length; i += 1) {
          const cli = lote[i];
          setEstado(
            `Ubicando clientes desde su dirección (${i + 1}/${lote.length}): ${cli.nombre}...`,
            false
          );
          try {
            const res = await apiGeocodificarCliente(cli.id, false);
            aplicarResultadoGeocodificacion(cli.id, res);
            if (res.geocode_estado === "ok" || res.geocode_estado === "manual") {
              ubicadosNuevos += 1;
            } else if (res.geocode_estado === "sin_resultados") {
              sinResultados += 1;
            } else {
              errores += 1;
            }
            renderMapaYLista(false);
            if (!res.desde_cache && i < lote.length - 1) {
              await esperarMs(PAUSA_NOMINATIM_MS);
            }
          } catch (_err) {
            errores += 1;
          }
        }
      } finally {
        geocodificando = false;
        renderMapaYLista(ubicadosNuevos > 0);
        const totalUbicados = clientesActuales.filter(estaUbicado).length;
        setEstado(
          `Mapa listo: ${totalUbicados} cliente(s) ubicado(s) (+${ubicadosNuevos} nuevo(s), ${sinResultados} sin coincidencia, ${errores} error(es)).`,
          errores > 0 && ubicadosNuevos === 0
        );
      }
    }

    async function guardarDireccionModal() {
      if (!clienteEditando || !modalInput || !modalError || !modalSave) {
        return;
      }
      const nuevaDir = modalInput.value.trim();
      const target = clienteEditando;
      modalError.textContent = "";
      modalSave.disabled = true;
      modalSave.textContent = "Ubicando...";
      try {
        const res = await apiGuardarDireccion(target.id, nuevaDir);
        const actualizado = aplicarResultadoGeocodificacion(target.id, res);
        cerrarModalDireccion();
        renderMapaYLista(false);
        if (actualizado && estaUbicado(actualizado)) {
          enfocarClienteEnMapa(map, actualizado);
          setEstado(`${res.nombre}: dirección guardada y ubicada en el mapa.`, false);
        } else if (!nuevaDir) {
          setEstado(`${res.nombre}: dirección limpiada.`, false);
        } else {
          setEstado(`${res.nombre}: dirección guardada, pero ${res.mensaje}`, true);
        }
      } catch (_err) {
        modalError.textContent = "No se pudo guardar la dirección. Verificá tu sesión e intentá nuevamente.";
      } finally {
        modalSave.disabled = false;
        modalSave.textContent = "Guardar y ubicar en el mapa";
      }
    }

    if (modalCancel) {
      modalCancel.addEventListener("click", cerrarModalDireccion);
    }
    if (modalSave) {
      modalSave.addEventListener("click", () => {
        void guardarDireccionModal();
      });
    }
    if (modalInput) {
      modalInput.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter") {
          ev.preventDefault();
          void guardarDireccionModal();
        } else if (ev.key === "Escape") {
          cerrarModalDireccion();
        }
      });
    }
    if (modal) {
      modal.addEventListener("click", (ev) => {
        if (ev.target === modal) {
          cerrarModalDireccion();
        }
      });
    }

    async function cargarClientes() {
      setEstado("Cargando clientes en el mapa...", false);
      const query = new URLSearchParams();
      query.set("filtro", filtroActual);
      if (busquedaActual) {
        query.set("q", busquedaActual);
      }

      try {
        const resp = await fetch(buildApiUrl("/api/v1/clientes/mapa", query), {
          method: "GET",
          headers: buildApiHeaders(),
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
        puedeEditar = Boolean(data.puede_editar);
        habilitadoGeo = Boolean(data.habilitado);
        regionDefecto = data.region_defecto || regionDefecto;
        if (data.deposito && Number.isFinite(data.deposito.lat) && Number.isFinite(data.deposito.lng)) {
          depositoActual = { ...data.deposito };
        }
        resumenActual = { ...data.resumen };
        clientesActuales = Array.isArray(data.clientes) ? data.clientes : [];

        limpiarRutaActiva(false);
        renderResumen(resumenActual);
        renderMapaYLista(true);

        if (window.StockAgentMapaCadetes && typeof window.StockAgentMapaCadetes.configurar === "function") {
          window.StockAgentMapaCadetes.configurar({
            map,
            puedeVer: Boolean(data.puede_ver_cadetes),
            getHeaders: () => buildApiHeaders(),
            onStatus: (msg, isErr) => setEstado(msg, Boolean(isErr)),
          });
        }

        if (window.StockAgentMapaGeofence && typeof window.StockAgentMapaGeofence.configurar === "function") {
          window.StockAgentMapaGeofence.configurar({
            map,
            esCadete: Boolean(data.es_cadete),
            radioMetros: typeof data.radio_entrega_metros === "number" ? data.radio_entrega_metros : 200,
            getHeaders: () => buildApiHeaders(),
            onStatus: (msg, isErr) => setEstado(msg, Boolean(isErr)),
            onReload: () => cargarClientes(),
          });
        }

        const ubicadosCount = clientesActuales.filter(estaUbicado).length;
        const estadoTexto = habilitadoGeo
          ? `Mostrando ${ubicadosCount} cliente(s) ubicado(s) de ${clientesActuales.length} · Origen: ${depositoActual.nombre} (${depositoActual.direccion})`
          : "Geolocalización pausada por administrador (solo coordenadas en caché y distancias directas).";
        setEstado(estadoTexto, false);

        if (!autoGeoEjecutado && puedeEditar && habilitadoGeo) {
          autoGeoEjecutado = true;
          const pendientesAuto = clientesActuales.filter(
            (c) => Boolean((c.direccion || "").trim()) && c.geocode_estado === "pendiente"
          );
          if (pendientesAuto.length > 0) {
            void ubicarPendientesProgresivo(pendientesAuto);
          }
        }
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

    const btnPendientes = byId("btn-geocode-pending");
    if (btnPendientes) {
      btnPendientes.addEventListener("click", () => {
        const pendientes = clientesActuales.filter(
          (c) =>
            Boolean((c.direccion || "").trim()) &&
            (c.geocode_estado === "pendiente" || c.geocode_estado === "error")
        );
        void ubicarPendientesProgresivo(pendientes);
      });
    }

    const selectOrden = /** @type {HTMLSelectElement | null} */ (byId("sort-select"));
    if (selectOrden) {
      selectOrden.addEventListener("change", () => {
        ordenActual = selectOrden.value || "nombre";
        renderListaClientes(
          clientesActuales,
          map,
          abrirModalDireccion,
          (cliente) => {
            void ubicarUnoSolo(cliente);
          },
          (cliente) => {
            void mostrarRutaHaciaCliente(cliente);
          }
        );
      });
    }

    const btnCentrarDeposito = byId("btn-center-depot");
    if (btnCentrarDeposito) {
      btnCentrarDeposito.addEventListener("click", () => {
        if (!depositoActual) {
          return;
        }
        map.flyTo([depositoActual.lat, depositoActual.lng], 15, { duration: 0.6 });
        if (marcadorDeposito) {
          marcadorDeposito.openPopup();
        }
      });
    }

    if (btnLimpiarRuta) {
      btnLimpiarRuta.addEventListener("click", () => {
        limpiarRutaActiva(true);
      });
    }

    const btnTema = byId("btn-toggle-theme");
    if (btnTema) {
      const actualizarBotonTema = () => {
        const esOscuro = document.documentElement.dataset.theme === "dark";
        btnTema.textContent = esOscuro ? "Modo claro" : "Modo oscuro";
      };
      actualizarBotonTema();
      btnTema.addEventListener("click", () => {
        const esOscuro = document.documentElement.dataset.theme === "dark";
        document.documentElement.dataset.theme = esOscuro ? "light" : "dark";
        actualizarBotonTema();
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

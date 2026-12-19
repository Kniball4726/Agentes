declare namespace L {
  interface LatLngBounds {
    pad(bufferRatio: number): LatLngBounds;
    isValid(): boolean;
  }

  interface MapOptions {
    center?: [number, number];
    zoom?: number;
    zoomControl?: boolean;
  }

  interface TileLayerOptions {
    maxZoom?: number;
    attribution?: string;
    referrerPolicy?: string | boolean;
  }

  interface CircleMarkerOptions {
    radius?: number;
    color?: string;
    weight?: number;
    fillColor?: string;
    fillOpacity?: number;
  }

  interface PolylineOptions {
    color?: string;
    weight?: number;
    opacity?: number;
    dashArray?: string;
  }

  interface TooltipOptions {
    direction?: string;
    offset?: [number, number];
    permanent?: boolean;
  }

  interface Layer {
    addTo(target: LeafletMap | LayerGroup): this;
    bindPopup(content: HTMLElement | string, options?: { maxWidth?: number }): this;
    bindTooltip(content: string, options?: TooltipOptions): this;
    openPopup(): this;
    bringToFront?(): this;
  }

  interface LayerGroup {
    addTo(map: LeafletMap): this;
    clearLayers(): this;
  }

  interface LeafletMap {
    setView(center: [number, number], zoom: number): this;
    flyTo(center: [number, number], zoom: number, options?: { duration?: number }): this;
    fitBounds(bounds: LatLngBounds, options?: { padding?: [number, number]; maxZoom?: number }): this;
    invalidateSize(): this;
  }

  function map(element: string | HTMLElement, options?: MapOptions): LeafletMap;
  function tileLayer(urlTemplate: string, options?: TileLayerOptions): Layer;
  function layerGroup(): LayerGroup;
  function circleMarker(latlng: [number, number], options?: CircleMarkerOptions): Layer;
  function polyline(latlngs: Array<[number, number]>, options?: PolylineOptions): Layer;
  function latLngBounds(latlngs: Array<[number, number]>): LatLngBounds;
}

interface DepositoMapaDTO {
  nombre: string;
  direccion: string;
  lat: number;
  lng: number;
}

interface ClienteMapaDTO {
  id: number;
  nombre: string;
  codigo: string;
  direccion: string;
  direccion_normalizada: string;
  lat: number | null;
  lng: number | null;
  geocode_estado: string;
  geocode_fuente: string;
  geocoded_at: string;
  pedidos_turno: number;
  pedidos_listos_despacho: number;
  distancia_deposito_km?: number | null;
}

interface ClientesMapaResumenDTO {
  total: number;
  ubicados: number;
  sin_direccion: number;
  pendientes: number;
  sin_resultados: number;
  error: number;
  manual: number;
}

interface ClientesMapaApiResponse {
  filtro: string;
  busqueda: string;
  habilitado: boolean;
  region_defecto: string;
  puede_editar: boolean;
  puede_ver_cadetes?: boolean;
  es_cadete?: boolean;
  radio_entrega_metros?: number;
  deposito?: DepositoMapaDTO;
  resumen: ClientesMapaResumenDTO;
  clientes: ClienteMapaDTO[];
}

interface AsignacionCadeteDTO {
  pedido_id: number;
  nota_pedido: string;
  cliente: string;
  direccion: string;
  logistica?: string;
  bultos: number;
  estado_asignacion: string;
  lat: number | null;
  lng: number | null;
  tiene_coordenadas: boolean;
}

interface RutaClienteMapaApiResponse {
  cliente_id: number;
  cliente_nombre: string;
  deposito: DepositoMapaDTO;
  modo: "calles" | "linea_recta";
  distancia_km: number;
  distancia_linea_recta_km: number;
  duracion_min: number | null;
  geometria: Array<[number, number]>;
  desde_cache: boolean;
  fuente: string;
  mensaje: string;
}

interface GeocodificarClienteApiResponse {
  cliente_id: number;
  nombre: string;
  direccion: string;
  direccion_normalizada: string;
  lat: number | null;
  lng: number | null;
  geocode_estado: string;
  geocode_fuente: string;
  geocoded_at: string;
  desde_cache: boolean;
  mensaje: string;
}

interface StockAgentMapaGeoApi {
  formatearDistanciaKm(km: number | null | undefined): string;
  formatearDuracionMin(min: number | null | undefined): string;
  haversineKm(lat1: number, lng1: number, lat2: number, lng2: number): number;
  ordenarClientes(clientes: ClienteMapaDTO[], modoOrden: string): ClienteMapaDTO[];
  construirUrlComoLlegarOsm(deposito: DepositoMapaDTO | null, cliLat: number, cliLng: number): string;
  crearMarcadorDeposito(deposito: DepositoMapaDTO): L.Layer;
  dibujarRutaEnCapa(capaRuta: L.LayerGroup, ruta: RutaClienteMapaApiResponse): L.LatLngBounds | null;
}

interface CadeteUbicacionDTO {
  username: string;
  lat: number;
  lng: number;
  accuracy_m: number | null;
  reported_at: string;
  pedidos_en_reparto: number;
  frescura: "en_vivo" | "desactualizada" | string;
}

interface StockAgentMapaCadetesApi {
  configurar(opts: {
    map: L.LeafletMap;
    puedeVer: boolean;
    getHeaders: () => Record<string, string>;
    onStatus?: (msg: string, isErr?: boolean) => void;
  }): void;
  detener(): void;
  refrescar(): Promise<void>;
}

interface StockAgentMapaGeofenceApi {
  configurar(opts: {
    map: L.LeafletMap;
    esCadete: boolean;
    radioMetros?: number;
    getHeaders: () => Record<string, string>;
    onStatus?: (msg: string, isErr?: boolean) => void;
    onReload?: () => Promise<void>;
  }): void;
  detener(): void;
  refrescar(): Promise<void>;
}

interface Window {
  StockAgentMapaGeo?: StockAgentMapaGeoApi;
  StockAgentMapaCadetes?: StockAgentMapaCadetesApi;
  StockAgentMapaGeofence?: StockAgentMapaGeofenceApi;
}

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
  }

  interface CircleMarkerOptions {
    radius?: number;
    color?: string;
    weight?: number;
    fillColor?: string;
    fillOpacity?: number;
  }

  interface Layer {
    addTo(target: LeafletMap | LayerGroup): this;
    bindPopup(content: HTMLElement | string, options?: { maxWidth?: number }): this;
    openPopup(): this;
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
  function latLngBounds(latlngs: Array<[number, number]>): LatLngBounds;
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
  resumen: ClientesMapaResumenDTO;
  clientes: ClienteMapaDTO[];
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

interface StockAgentWarehouseBgAPI {
  setState(active: boolean, theme?: "dark" | "light", paused?: boolean): void;
  setTheme(theme: "dark" | "light"): void;
  setPaused(paused: boolean): void;
  stop(): void;
  isActive(): boolean;
}

interface Window {
  __saWarehouseBg?: StockAgentWarehouseBgAPI;
  __saPendingBgState?: { active: boolean; theme: "dark" | "light"; paused?: boolean } | null;
}

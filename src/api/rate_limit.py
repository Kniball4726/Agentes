"""Limitador de tasa por IP en memoria, thread-safe y con poda de claves acotada."""

from __future__ import annotations

import threading
import time
from typing import Callable, Dict, List

from fastapi import HTTPException, Request, status


def obtener_ip_cliente(request: Request | None) -> str:
    """Extrae la IP remota de la solicitud FastAPI/Starlette con respaldo seguro."""
    if request is not None and request.client and request.client.host:
        return str(request.client.host)
    return "unknown"


class SlidingWindowRateLimiter:
    """Ventana deslizante por clave/IP segura para hilos y con tope máximo en memoria."""

    def __init__(
        self,
        *,
        max_requests: int,
        window_seconds: float = 60.0,
        max_keys: int = 1024,
        detail: str = "Demasiadas solicitudes desde esta dirección IP. Espere unos instantes.",
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.max_requests = max(1, int(max_requests))
        self.window_seconds = max(1.0, float(window_seconds))
        self.max_keys = max(16, int(max_keys))
        self.detail = detail
        self._clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._buckets: Dict[str, List[float]] = {}

    @property
    def buckets(self) -> Dict[str, List[float]]:
        """Expone el diccionario interno para pruebas o limpieza controlada."""
        return self._buckets

    def clear(self) -> None:
        """Limpia todos los registros acumulados."""
        with self._lock:
            self._buckets.clear()

    def _podar_expirados_sin_lock(self, ahora: float) -> None:
        corte = ahora - self.window_seconds
        claves_vacias = [
            clave
            for clave, marcas in self._buckets.items()
            if not marcas or marcas[-1] <= corte
        ]
        for clave in claves_vacias:
            self._buckets.pop(clave, None)

        if len(self._buckets) >= self.max_keys:
            # Expulsar primero las claves con actividad más antigua para acotar memoria.
            ordenadas = sorted(
                self._buckets.items(),
                key=lambda par: par[1][-1] if par[1] else 0.0,
            )
            excedente = len(self._buckets) - self.max_keys + 1
            for clave, _ in ordenadas[:excedente]:
                self._buckets.pop(clave, None)

    def verificar(self, clave: str) -> None:
        """Registra un intento para `clave` o lanza HTTP 429 si superó el cupo."""
        key = (clave or "unknown").strip() or "unknown"
        ahora = self._clock()
        corte = ahora - self.window_seconds
        with self._lock:
            if len(self._buckets) >= self.max_keys:
                self._podar_expirados_sin_lock(ahora)

            marcas = [t for t in self._buckets.get(key, ()) if t > corte]
            if len(marcas) >= self.max_requests:
                self._buckets[key] = marcas
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=self.detail,
                )
            marcas.append(ahora)
            self._buckets[key] = marcas

    def verificar_request(self, request: Request | None) -> None:
        """Aplica el límite sobre la IP del cliente extraída de `request`."""
        self.verificar(obtener_ip_cliente(request))

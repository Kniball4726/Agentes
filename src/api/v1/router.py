"""Router principal unificado de la API REST v1 para StockAgent."""

from __future__ import annotations

from fastapi import APIRouter

from .auth import router as auth_router
from .auditoria import router as auditoria_router
from .productos import router as productos_router
from .inventario import router as inventario_router
from .despacho import router as despacho_router
from .escaner import router as escaner_router
from .escaner_planes import router as escaner_planes_router
from .sistema import router as sistema_router
from .documentos import router as documentos_router
from .clientes_mapa import router as clientes_mapa_router
from .reparto import router as reparto_router

api_v1_router = APIRouter(prefix="/api/v1")

api_v1_router.include_router(sistema_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(auditoria_router)
api_v1_router.include_router(productos_router)
api_v1_router.include_router(inventario_router)
api_v1_router.include_router(despacho_router)
api_v1_router.include_router(escaner_router)
api_v1_router.include_router(escaner_planes_router)
api_v1_router.include_router(documentos_router)
api_v1_router.include_router(clientes_mapa_router)
api_v1_router.include_router(reparto_router)

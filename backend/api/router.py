from fastapi import APIRouter

from backend.api import admin, climate, dashboard, exports, local_data, sbn, spatial_analysis, territories

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(territories.router)
api_router.include_router(local_data.router)
api_router.include_router(climate.router)
api_router.include_router(dashboard.router)
api_router.include_router(sbn.router)
api_router.include_router(exports.router)
api_router.include_router(spatial_analysis.router)
api_router.include_router(admin.router)

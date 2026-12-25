from pathlib import Path as FilePath
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response
from fastapi.responses import JSONResponse

from backend.api.dependencies import get_app_settings
from backend.config import Settings
from backend.processing.local_data import local_summary, soil_geojson, vegetation_geojson
from backend.processing.territory_map import territory_geojson
from backend.processing.risk_zones import municipality_risk

router = APIRouter(prefix='/local-data', tags=['local-data'])


@router.get('/municipalities/{ibge_id}')
def municipality_local_data(
    settings: Annotated[Settings, Depends(get_app_settings)],
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
) -> dict:
    return local_summary(FilePath(settings.local_data_dir), ibge_id)


@router.get('/municipalities/{ibge_id}/vegetation')
def municipality_vegetation(
    settings: Annotated[Settings, Depends(get_app_settings)],
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
) -> JSONResponse:
    return JSONResponse(vegetation_geojson(FilePath(settings.local_data_dir), ibge_id), media_type='application/geo+json')


@router.get('/municipalities/{ibge_id}/soil')
def municipality_soil(
    settings: Annotated[Settings, Depends(get_app_settings)],
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
) -> JSONResponse:
    return JSONResponse(soil_geojson(FilePath(settings.local_data_dir), ibge_id), media_type='application/geo+json')


@router.get('/municipalities/{ibge_id}/risk')
def municipality_risk_data(
    settings: Annotated[Settings, Depends(get_app_settings)],
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
) -> dict:
    return municipality_risk(settings.processed_data_dir, FilePath(settings.local_data_dir), ibge_id)


@router.get('/territories/geojson')
def local_territories_geojson(
    settings: Annotated[Settings, Depends(get_app_settings)],
    state: Annotated[str | None, Query(pattern=r'^[A-Z]{2}$')] = None,
) -> Response:
    payload = territory_geojson(FilePath(settings.local_data_dir), settings.cache_dir, state)
    return Response(content=payload, media_type='application/geo+json')

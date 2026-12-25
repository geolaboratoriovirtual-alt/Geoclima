from pathlib import Path as FilePath
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path

from backend.api.dependencies import get_app_settings
from backend.config import Settings
from backend.processing.climate_analog import climate_analog
from backend.processing.climate_projection import _municipal_point, climate_projection

router = APIRouter(prefix='/climate', tags=['climate'])


@router.get('/municipalities/{ibge_id}/location')
def municipality_location(
    settings: Annotated[Settings, Depends(get_app_settings)],
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
) -> dict:
    longitude, latitude = _municipal_point(FilePath(settings.local_data_dir), ibge_id)
    return {'ibge_id': ibge_id, 'longitude': longitude, 'latitude': latitude, 'method': 'Ponto interior da malha municipal local; não representa necessariamente a sede.'}


@router.get('/municipalities/{ibge_id}/analogs')
def municipality_analogs(
    settings: Annotated[Settings, Depends(get_app_settings)],
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
    period: Literal['2041-2060', '2061-2080'] = '2061-2080',
) -> dict:
    return climate_analog(FilePath(settings.local_data_dir), FilePath(settings.climate_data_dir), FilePath(settings.processed_data_dir), ibge_id, period)


@router.get('/municipalities/{ibge_id}/projection')
def municipality_projection(
    settings: Annotated[Settings, Depends(get_app_settings)],
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
    period: Literal['2041-2060', '2061-2080'] = '2041-2060',
) -> dict:
    return climate_projection(FilePath(settings.local_data_dir), FilePath(settings.climate_data_dir), ibge_id, period)

from pathlib import Path as FilePath
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from backend.api.dependencies import get_app_settings, get_database
from backend.database import Database
from backend.repository import Repository
from backend.config import Settings
from backend.processing.cemaden_pilot import result as cemaden_pilot_result
from backend.processing.climate_analog import climate_analog
from backend.processing.climate_projection import _municipal_point, climate_projection
from backend.processing.enso_pilot import pilot_result
from backend.processing.enso_national import national_result
from backend.processing.disaster_atlas import municipality_records as disaster_municipality_records, summary as disaster_summary
from backend.processing.nasa_projection import nasa_projection, nasa_projection_coverage

router = APIRouter(prefix='/climate', tags=['climate'])


@router.get('/municipalities/{ibge_id}/weather-records')
async def municipality_weather_records(
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
    database: Annotated[Database, Depends(get_database)],
) -> dict:
    async with database.session() as session:
        records = await Repository(session).municipality_weather(ibge_id)
    return {'ibge_id': ibge_id, 'records': records, 'note': 'Última coleta por fonte e produto; não é aviso oficial nem análise de risco.'}


@router.get('/municipalities/{ibge_id}/location')
def municipality_location(
    settings: Annotated[Settings, Depends(get_app_settings)],
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
) -> dict:
    longitude, latitude = _municipal_point(FilePath(settings.local_data_dir), ibge_id)
    return {'ibge_id': ibge_id, 'longitude': longitude, 'latitude': latitude, 'method': 'Ponto interior derivado da malha municipal IBGE 2025; não representa necessariamente a sede ou a média municipal.'}


@router.get('/municipalities/{ibge_id}/analogs')
def municipality_analogs(
    settings: Annotated[Settings, Depends(get_app_settings)],
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
    period: Literal['2041-2060', '2061-2080'] = '2061-2080',
) -> dict:
    return climate_analog(FilePath(settings.local_data_dir), FilePath(settings.climate_data_dir), FilePath(settings.processed_data_dir), ibge_id, period)


@router.get('/municipalities/{ibge_id}/enso-pilot')
def municipality_enso_pilot(
    settings: Annotated[Settings, Depends(get_app_settings)],
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
) -> dict:
    return pilot_result(FilePath(settings.processed_data_dir) / 'enso_pilot', ibge_id)


@router.get('/municipalities/{ibge_id}/enso')
def municipality_enso(
    settings: Annotated[Settings, Depends(get_app_settings)],
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
) -> dict:
    root = FilePath(settings.processed_data_dir)
    return national_result(root / 'enso_national', root / 'enso_pilot', ibge_id)


@router.get('/municipalities/{ibge_id}/cemaden-pilot')
def municipality_cemaden_pilot(
    settings: Annotated[Settings, Depends(get_app_settings)],
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
) -> dict:
    root = FilePath(settings.processed_data_dir)
    return cemaden_pilot_result(root / 'cemaden_pilot', root / 'enso_pilot', ibge_id)


@router.get('/disasters/summary')
def disasters_summary() -> dict:
    return disaster_summary()


@router.get('/municipalities/{ibge_id}/disasters')
def municipality_disasters(
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
    start_year: Annotated[int, Query(ge=1991, le=2025)] = 1991,
    end_year: Annotated[int, Query(ge=1991, le=2025)] = 2025,
    disaster_type: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1, le=100000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict:
    if start_year > end_year:
        raise HTTPException(status_code=422, detail='O ano inicial deve ser anterior ou igual ao ano final.')
    return disaster_municipality_records(ibge_id, start_year, end_year, disaster_type, page, page_size)


@router.get('/nasa-projection/coverage')
def nasa_coverage() -> dict:
    return nasa_projection_coverage()


@router.get('/municipalities/{ibge_id}/nasa-projection')
def municipality_nasa_projection(
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
) -> dict:
    return nasa_projection(ibge_id)


@router.get('/municipalities/{ibge_id}/projection')
def municipality_projection(
    settings: Annotated[Settings, Depends(get_app_settings)],
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
    period: Literal['2021-2040', '2041-2060', '2061-2080'] = '2041-2060',
    scenario: Literal['ssp126', 'ssp245'] = 'ssp245',
) -> dict:
    return climate_projection(FilePath(settings.local_data_dir), FilePath(settings.climate_data_dir), ibge_id, period, scenario)

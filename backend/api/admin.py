from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Path, Query
from fastapi.concurrency import run_in_threadpool

from backend.api.dependencies import get_collection_manager, require_admin
from backend.schemas import CollectionRunResponse
from backend.processing.climate_projection import _municipal_point
from backend.errors import SourceNotConfigured
from backend.services import CollectionManager

router = APIRouter(
    prefix="/admin/collections",
    tags=["administration"],
    dependencies=[Depends(require_admin)],
)


@router.get("")
async def collection_logs(
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[dict[str, Any]]:
    """Sem banco esta rota retorna 503, em vez de fingir histórico vazio."""
    return await manager.logs(limit)


@router.post("/{source}/run", response_model=CollectionRunResponse)
async def run_collection(
    source: str,
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
    product: Literal['stations'] | None = None,
) -> dict[str, Any]:
    if product and source != 'inmet':
        raise SourceNotConfigured('O catálogo de estações nesta rota pertence ao INMET.')
    result = await manager.run(source, {'product': product}) if product else await manager.run(source)
    return {
        "source": result.source,
        "status": result.status,
        "started_at": result.started_at.isoformat(),
        "finished_at": result.finished_at.isoformat(),
        "records_received": result.records_received,
        "records_persisted": result.records_persisted,
        "persisted": result.records_persisted > 0,
        "message": result.message,
        "details": result.details,
    }


@router.post('/{source}/municipalities/{ibge_id}')
async def collect_municipality_weather(
    source: Literal['inmet', 'open_meteo', 'nasa_power'],
    ibge_id: Annotated[str, Path(pattern=r'^[0-9]{7}$')],
    manager: Annotated[CollectionManager, Depends(get_collection_manager)],
    product: Literal['forecast', 'archive', 'daily_point'] = 'forecast',
    start: date | None = None,
    end: date | None = None,
) -> dict[str, Any]:
    allowed = {'inmet': {'forecast'}, 'open_meteo': {'forecast', 'archive'}, 'nasa_power': {'daily_point'}}
    if product not in allowed[source]:
        raise SourceNotConfigured('Produto incompatível com a fonte selecionada.')
    if product == 'forecast' and (start is not None or end is not None):
        raise SourceNotConfigured('Previsões não aceitam datas de histórico nesta consulta.')
    await manager.ibge.municipality(ibge_id)
    request: dict[str, Any] = {'ibge_id': ibge_id, 'product': product}
    if source != 'inmet':
        longitude, latitude = await run_in_threadpool(_municipal_point, manager.settings.local_data_dir, ibge_id)
        request.update(longitude=longitude, latitude=latitude)
    if start:
        request['start'] = start.isoformat()
    if end:
        request['end'] = end.isoformat()
    result = await manager.run(source, request)
    return {
        'source': result.source, 'status': result.status, 'records_received': result.records_received,
        'records_persisted': result.records_persisted, 'message': result.message,
        'details': result.details, 'data': result.payload,
    }
